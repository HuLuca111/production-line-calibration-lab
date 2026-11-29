"""Compare physical production changes using simulated service logs and SQL KPIs."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from line_calibration.line import Line
from line_calibration.operations_db import RunKpis, initialize_database, read_run_kpis, record_run
from line_calibration.operations_dashboard import create_event_table, record_events, write_dashboard
from line_calibration.study import (
    CAPACITIES,
    CHANGE_AT,
    END,
    SHIFTED_MEAN,
    mean_interval,
    truth_service_sampler,
    write_csv,
)


@dataclass(frozen=True)
class OperationsScenario:
    """One layout and M2 mean processing time after the slowdown."""

    name: str
    label: str
    capacities: tuple[int, int]
    post_change_m2_minutes: float


SCENARIOS = (
    OperationsScenario("baseline", "Baseline", CAPACITIES, SHIFTED_MEAN),
    OperationsScenario("extra_buffer", "Buffer +2", (5, 3), SHIFTED_MEAN),
    OperationsScenario("faster_m2", "Faster M2", CAPACITIES, 1.20),
)
REPLICATIONS = {"quick": 2, "full": 24}
FIRST_SEED = 1000


def simulate_shift(scenario: OperationsScenario, seed: int) -> Line:
    """Capture the full shift, including operations still processing at its end."""
    duration = truth_service_sampler(seed, CHANGE_AT, shifted_mean=scenario.post_change_m2_minutes)
    line = Line(scenario.capacities, duration, trace=True, record_operations=False)
    line.advance(END)
    return line


def summarize_scenarios(rows: list[RunKpis], seeds: tuple[int, ...], profile: str) -> dict:
    """Summarize run-level metrics and pair each throughput change by seed."""
    by_case_seed = {(row.scenario, row.seed): row for row in rows}
    expected = {(case.name, seed) for case in SCENARIOS for seed in seeds}
    if len(by_case_seed) != len(rows) or set(by_case_seed) != expected:
        raise ValueError("Expected one KPI row per scenario and seed with matching seeds")

    summaries = []
    for case in SCENARIOS:
        case_rows = [by_case_seed[case.name, seed] for seed in seeds]
        flow_times = [row.p90_flow_minutes for row in case_rows if row.p90_flow_minutes is not None]
        deltas = [
            row.throughput_per_hour - by_case_seed["baseline", row.seed].throughput_per_hour
            for row in case_rows
        ]
        summaries.append(
            {
                "scenario": case.name,
                "capacities": list(case.capacities),
                "post_change_m2_minutes": case.post_change_m2_minutes,
                "mean_throughput_per_hour": fmean(row.throughput_per_hour for row in case_rows),
                "mean_p90_flow_minutes": fmean(flow_times) if flow_times else None,
                "runs_with_completions": len(flow_times),
                "mean_processing_utilization": {
                    "M1": fmean(row.m1_processing_utilization for row in case_rows),
                    "M2": fmean(row.m2_processing_utilization for row in case_rows),
                    "M3": fmean(row.m3_processing_utilization for row in case_rows),
                },
                "throughput_delta_vs_baseline": mean_interval(deltas),
            }
        )

    return {
        "profile": profile,
        "observation_window_minutes": [CHANGE_AT, END],
        "seeds": list(seeds),
        "scenarios": summaries,
    }


def run_operations(output: Path, profile: str = "full") -> dict:
    """Simulate each layout, calculate SQL KPIs, and write the reproducible outputs."""
    seeds = tuple(range(FIRST_SEED, FIRST_SEED + REPLICATIONS[profile]))
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".operations-", dir=output) as staging:
        stage = Path(staging)
        simulator_counts = {}
        with closing(sqlite3.connect(stage / "operations.sqlite3")) as connection:
            initialize_database(connection)
            create_event_table(connection)
            for case in SCENARIOS:
                for seed in seeds:
                    line = simulate_shift(case, seed)
                    simulator_counts[case.name, seed] = sum(CHANGE_AT <= time < END for time in line.departures)
                    record_run(
                        connection,
                        scenario=case.name,
                        seed=seed,
                        capacities=case.capacities,
                        post_change_m2_minutes=case.post_change_m2_minutes,
                        observed_from=CHANGE_AT,
                        observed_until=END,
                        events=line.trace,
                    )
                    record_events(connection, case.name, seed, line.trace)
            rows = read_run_kpis(connection)
            write_dashboard(connection, rows, stage)

        for row in rows:
            if row.completed_jobs != simulator_counts[row.scenario, row.seed]:
                raise RuntimeError(f"SQL departure count disagrees with simulation for {row.scenario}/{row.seed}")

        summary = summarize_scenarios(rows, seeds, profile)
        write_csv(stage / "run-kpis.csv", (asdict(row) for row in rows))
        (stage / "scenario-summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        _plot_comparison(summary, stage / "operations-comparison.png")
        for artifact in stage.iterdir():
            artifact.replace(output / artifact.name)
    return summary


def _plot_comparison(summary: dict, output: Path) -> None:
    outcomes = summary["scenarios"]
    labels = [case.label for case in SCENARIOS]
    colors = ["#59667c", "#a26424", "#14756f"]
    figure = Figure(figsize=(12, 4.2), layout="constrained")
    FigureCanvasAgg(figure)
    throughput, flow, utilization = figure.subplots(1, 3)

    for index, outcome in enumerate(outcomes[1:], start=1):
        delta = outcome["throughput_delta_vs_baseline"]
        throughput.errorbar(
            index,
            delta["mean"],
            yerr=[[delta["mean"] - delta["lower"]], [delta["upper"] - delta["mean"]]],
            fmt="o",
            color=colors[index],
            capsize=4,
        )
    throughput.axhline(0, linewidth=1, color="#8090a0")
    throughput.set(
        title="Output change vs. baseline",
        ylabel="Parts/hour (paired 95% CI)",
        xticks=[1, 2],
        xticklabels=labels[1:],
        xlim=(0.65, 2.35),
    )

    flow.bar(labels, [outcome["mean_p90_flow_minutes"] for outcome in outcomes], color=colors)
    flow.set(title="Internal flow time", ylabel="Mean shift P90 (minutes)")

    stations = ["M1", "M2", "M3"]
    for index, outcome in enumerate(outcomes):
        utilization.bar(
            [station + (index - 1) * 0.23 for station in range(len(stations))],
            [outcome["mean_processing_utilization"][station] for station in stations],
            width=0.21,
            label=labels[index],
            color=colors[index],
        )
    utilization.set(title="Processing utilization", xticks=range(len(stations)), xticklabels=stations, ylim=(0, 1.05))
    utilization.yaxis.set_major_formatter(PercentFormatter(xmax=1))
    handles, legend_labels = utilization.get_legend_handles_labels()
    figure.legend(handles, legend_labels, loc="outside lower center", ncols=3, frameon=False)
    for axis in (throughput, flow, utilization):
        axis.set_axisbelow(True)
        axis.grid(axis="y", alpha=0.25)
    figure.suptitle(
        f"Production after the M2 slowdown  |  {len(summary['seeds'])} shifts per scenario",
        fontweight="bold",
    )
    figure.savefig(output, dpi=180)
