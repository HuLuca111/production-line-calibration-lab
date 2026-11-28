"""Measure the effect of operation-log delay on a production forecast."""

import json
from dataclasses import asdict
from pathlib import Path
from statistics import fmean

import numpy as np

from line_calibration.calibration import (
    MIDDLE_STATION,
    MIN_NEW_RECORDS,
    PERIOD_MINUTES,
    SHIFT_THRESHOLD,
    WINDOW_SIZE,
    Measurement,
    Policy,
    observed_before,
)
from line_calibration.forecast import SERVICE_CV, forecast_completions
from line_calibration.line import Snapshot
from line_calibration.study import (
    CAPACITIES,
    CHANGE_AT,
    END,
    FIRST_ORIGIN,
    HORIZON,
    NOMINAL_MEANS,
    RECOVERY_TOLERANCE,
    SHIFTED_MEAN,
    ForecastRow,
    Scenario,
    mean_interval,
    run_trial,
    service_mean,
    summarize_run,
    write_csv,
)

DELAYS = (0, 5, 15, 30)
EARLY_ORIGINS = (360, 390, 420, 450)
DECISION_ORIGIN = 390
M2_DURATION_FACTOR = 6 / 7
PROFILES = {"quick": (range(2000, 2002), 4, 8), "full": (range(3000, 3024), 16, 128)}


def _m2_means(m2_mean: float) -> tuple[float, ...]:
    return (NOMINAL_MEANS[0], m2_mean, NOMINAL_MEANS[2])


def _action_counts(
    snapshot: Snapshot,
    ongoing_mean: float,
    new_mean: float,
    rollouts: int,
    seed: int,
) -> tuple[float, float]:
    ongoing_means = _m2_means(ongoing_mean)
    baseline = forecast_completions(
        snapshot, CAPACITIES, ongoing_means, HORIZON, rollouts, seed, future_means=_m2_means(new_mean)
    )
    faster = forecast_completions(
        snapshot, CAPACITIES, ongoing_means, HORIZON, rollouts, seed,
        future_means=_m2_means(new_mean * M2_DURATION_FACTOR),
    )
    return fmean(baseline), fmean(faster)


def _decision_rows(
    shift_seed: int,
    snapshot: Snapshot,
    threshold_rows: dict[int, list[ForecastRow]],
    rollouts: int,
) -> list[dict]:
    # Separate the intervention's Monte Carlo draws from the forecast study.
    seed = int(np.random.SeedSequence([shift_seed, DECISION_ORIGIN]).generate_state(1, dtype=np.uint64)[0])
    ongoing_m2 = service_mean(
        MIDDLE_STATION, snapshot.time - snapshot.machines[MIDDLE_STATION].elapsed, CHANGE_AT
    )
    reference_baseline, reference_faster = _action_counts(snapshot, ongoing_m2, SHIFTED_MEAN, rollouts, seed)
    reference_gain = reference_faster - reference_baseline
    rows = []
    for delay, forecasts in threshold_rows.items():
        estimate = next(row.estimated_mean for row in forecasts if row.origin == DECISION_ORIGIN)
        baseline, faster = _action_counts(snapshot, estimate, estimate, rollouts, seed)
        gain = faster - baseline
        rows.append({
            "seed": shift_seed,
            "delay_minutes": delay,
            "origin": DECISION_ORIGIN,
            "estimated_m2_mean": estimate,
            "baseline_count": baseline,
            "faster_m2_count": faster,
            "estimated_gain": gain,
            "reference_baseline_count": reference_baseline,
            "reference_faster_m2_count": reference_faster,
            "reference_gain": reference_gain,
            "error_vs_reference": gain - reference_gain,
        })
    return rows


def _trace_rows(delay: int, rows: list[ForecastRow], log: list[Measurement]) -> list[dict]:
    trace = []
    count_at_update = 0
    previous_mean = NOMINAL_MEANS[MIDDLE_STATION]
    for row in rows:
        visible = observed_before(log, row.origin)
        window = visible[-WINDOW_SIZE:]
        trace.append({
            **asdict(row),
            "delay_minutes": delay,
            "visible_m2_count": len(visible),
            "new_since_update": len(visible) - count_at_update,
            "window_count": len(window),
            "window_mean": fmean(event.duration for event in window) if window else None,
            "window_job_ids": " ".join(str(event.job_id) for event in window),
            "previous_mean": previous_mean,
        })
        if row.updated:
            count_at_update = len(visible)
        previous_mean = row.estimated_mean
    return trace


def _summarize_delays(runs: list[dict], seeds: list[int]) -> tuple[dict, list[dict]]:
    threshold_mae = {
        (row["seed"], row["delay_minutes"]): row["early_mae"]
        for row in runs if row["policy"] == Policy.THRESHOLD
    }
    primary = mean_interval([threshold_mae[seed, 30] - threshold_mae[seed, 0] for seed in seeds])
    summaries = []
    for delay in DELAYS:
        for policy in Policy:
            group = [row for row in runs if (row["delay_minutes"], row["policy"]) == (delay, policy)]
            recovered = [row["recovery_minutes"] for row in group if row["recovery_minutes"] is not None]
            summaries.append({
                "delay_minutes": delay,
                "policy": str(policy),
                "early_mae": mean_interval([row["early_mae"] for row in group]),
                "post_change_mae": mean_interval([row["post_change_mae"] for row in group]),
                "mean_updates": fmean(row["updates"] for row in group),
                "n_recovered": len(recovered),
                "recovered_fraction": len(recovered) / len(group),
                "mean_recovery_minutes_if_recovered": fmean(recovered) if recovered else None,
            })
    return primary, summaries


def _summarize_decision(rows: list[dict], rollouts: int) -> dict:
    summaries = []
    for delay in DELAYS:
        group = [row for row in rows if row["delay_minutes"] == delay]
        summaries.append({
            "delay_minutes": delay,
            "gain": mean_interval([row["estimated_gain"] for row in group]),
            "error_vs_reference": mean_interval([row["error_vs_reference"] for row in group]),
        })
    return {
        "origin": DECISION_ORIGIN,
        "horizon": HORIZON,
        "m2_duration_factor": M2_DURATION_FACTOR,
        "rollouts_per_arm": rollouts,
        "reference": "Gamma forecast model with known synthetic-generator means",
        "reference_gain": mean_interval([row["reference_gain"] for row in rows if row["delay_minutes"] == 0]),
        "by_delay": summaries,
    }


def run_thesis_demo(output: Path, profile: str = "full", *, show_progress: bool = False) -> dict:
    """Export paired forecast evaluation, one replayable trace, and an M2 action example."""
    from line_calibration.thesis_demo_plot import plot_thesis_demo

    seed_range, rollouts, action_rollouts = PROFILES[profile]
    seeds = list(seed_range)
    output.mkdir(parents=True, exist_ok=True)
    forecasts = []
    runs = []
    decisions = []
    example = {}
    trace = []

    for index, seed in enumerate(seeds, start=1):
        if show_progress:
            print(f"Shift {index}/{len(seeds)} (seed {seed})", flush=True)
        snapshots: dict[int, Snapshot] = {}
        threshold_rows = {}
        for delay in DELAYS:
            scenario = Scenario(f"drift_delay_{delay}", CHANGE_AT, delay)
            rows, log = run_trial(scenario, seed, rollouts, snapshots=snapshots if delay == 0 else None)
            threshold_rows[delay] = [row for row in rows if row.policy == Policy.THRESHOLD]
            forecasts.extend(
                {**asdict(row), "delay_minutes": delay, "absolute_error": row.absolute_error} for row in rows
            )
            for metric in summarize_run(rows, scenario, seed):
                early_mae = fmean(
                    row.absolute_error for row in rows if row.policy == metric.policy and row.origin in EARLY_ORIGINS
                )
                runs.append({**asdict(metric), "delay_minutes": delay, "early_mae": early_mae})

            if index == 1:
                m2_log = [event for event in log if event.station == MIDDLE_STATION]
                trace.extend(_trace_rows(delay, threshold_rows[delay], m2_log))
                if delay == 0:
                    write_csv(output / "example-m2-log.csv", (
                        {"seed": seed, "job_id": event.job_id, "started_at": event.started_at,
                         "finished_at": event.finished_at, "duration": event.duration}
                        for event in m2_log
                    ))
        decisions.extend(_decision_rows(seed, snapshots[DECISION_ORIGIN], threshold_rows, action_rollouts))
        if index == 1:
            example = threshold_rows

    primary, summaries = _summarize_delays(runs, seeds)
    report = {
        "profile": profile,
        "replications": len(seeds),
        "seeds": seeds,
        "example_seed": seeds[0],
        "rollouts_per_forecast": rollouts,
        "protocol": {
            "delay_minutes": list(DELAYS),
            "buffer_capacities": list(CAPACITIES),
            "nominal_means": list(NOMINAL_MEANS),
            "m2_shifted_mean": SHIFTED_MEAN,
            "m2_change_at": CHANGE_AT,
            "service_cv": SERVICE_CV,
            "first_origin": FIRST_ORIGIN,
            "end": END,
            "horizon": HORIZON,
            "early_origins": list(EARLY_ORIGINS),
            "period_minutes": PERIOD_MINUTES,
            "window_size": WINDOW_SIZE,
            "minimum_new_records": MIN_NEW_RECORDS,
            "shift_threshold": SHIFT_THRESHOLD,
            "recovery_tolerance": RECOVERY_TOLERANCE,
            "observability": "immediate state snapshot and completed M2 records with available_at < origin",
        },
        "primary_comparison": "Threshold early MAE at 30-minute delay minus zero delay, paired by shift",
        "primary": primary,
        "by_delay_policy": summaries,
        "decision": _summarize_decision(decisions, action_rollouts),
    }
    write_csv(output / "forecasts.csv", forecasts)
    write_csv(output / "run-metrics.csv", runs)
    write_csv(output / "decision.csv", decisions)
    write_csv(output / "example-trace.csv", trace)
    plot_thesis_demo(output / "thesis-demo.png", example, report)
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
