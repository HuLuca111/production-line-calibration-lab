"""Equal-budget telemetry and action experiment, with independent truth futures.

Run ``python -m line_calibration.decision_study --profile full --out PATH``.
All inference and truth counterfactuals use the existing SimPy line mechanics.
"""

import argparse
import csv
from dataclasses import asdict
from importlib.metadata import version
import json
from itertools import product
from math import sqrt
from pathlib import Path
import platform
from statistics import fmean
import time

import numpy as np

from line_calibration.decision_model import (
    ACTIONS, ACTION_FACTOR, BASELINE, CAPACITIES, DECISION_ORIGIN, HORIZON,
    LAG, NOMINAL, PACKET_CAP, PACKET_COST, POLICIES, SCENARIOS, STREAMS,
    DecisionConfig, available_view, fit_model, forecast_actions, make_history,
    rule_action, schedule_updates, truth_actions,
)
from line_calibration.study import mean_interval, write_csv

PROFILES = {
    "quick": DecisionConfig(replications=4, forecast_particles=4, truth_particles=16),
    "full": DecisionConfig(),
}


def _interval(values: list[float]) -> dict:
    if len(values) < 2:
        return {"mean": fmean(values) if values else None, "lower": None, "upper": None, "n": len(values)}
    return mean_interval(values)


def _proportion_interval(values: list[float]) -> dict:
    """95% Wilson score interval; zero observed events retain uncertainty."""
    count = len(values)
    if not count:
        return {"mean": None, "lower": None, "upper": None, "n": 0}
    proportion = fmean(values)
    z_squared = 1.959963984540054**2
    denominator = 1 + z_squared / count
    center = (proportion + z_squared / (2 * count)) / denominator
    half = sqrt(z_squared * (proportion * (1 - proportion) / count + z_squared / (4 * count**2))) / denominator
    return {"mean": proportion, "lower": max(0.0, center - half), "upper": min(1.0, center + half), "n": count}


def _condition_summary(rows: list[dict]) -> list[dict]:
    summaries = []
    for scenario in SCENARIOS:
        for stream in STREAMS:
            for policy in POLICIES:
                for chooser in ("simulation", "rule"):
                    group = [row for row in rows if (row["scenario"], row["stream"], row["policy"], row["chooser"]) == (scenario, stream, policy, chooser)]
                    resolved = [row for row in group if row["oracle_resolved"]]
                    summaries.append({
                        "scenario": scenario,
                        "stream": stream,
                        "policy": policy,
                        "chooser": chooser,
                        "regret": _interval([row["regret"] for row in group]),
                        "wrong_action_rate": _proportion_interval([float(row["wrong_action"]) for row in group]),
                        "wrong_action_rate_resolved_only": _proportion_interval([float(row["wrong_action"]) for row in resolved]),
                        "oracle_unresolved_rate": fmean(not row["oracle_resolved"] for row in group),
                        "oracle_unresolved_rate_ci": _proportion_interval([float(not row["oracle_resolved"]) for row in group]),
                        "intervention_rate": _proportion_interval([float(row["chosen_action"] != "keep") for row in group]),
                        "shared_forecast_early_mae": _interval([row["early_mae"] for row in group]),
                        "net_utility": _interval([row["net_utility"] for row in group]),
                        "mean_updates": fmean(row["updates"] for row in group),
                        "mean_telemetry_cost": fmean(row["telemetry_cost"] for row in group),
                        "mean_intervention_cost": fmean(row["intervention_cost"] for row in group),
                        "action_counts": {action.name: sum(row["chosen_action"] == action.name for row in group) for action in ACTIONS},
                    })
    return summaries


def _paired_contrasts(rows: list[dict]) -> list[dict]:
    lookup = {(row["scenario"], row["seed"], row["stream"], row["policy"], row["chooser"]): row for row in rows}
    seeds = sorted({row["seed"] for row in rows})
    contrasts = []
    for scenario in SCENARIOS:
        comparisons = []
        for policy in POLICIES:
            for left, right in (("stations", "states"), ("sink", "states"), ("stations", "sink")):
                comparisons.append((f"{left} minus {right}; {policy}; simulation", (left, policy, "simulation"), (right, policy, "simulation")))
        for stream in STREAMS:
            for policy in POLICIES:
                comparisons.append((f"simulation minus rule; {stream}; {policy}", (stream, policy, "simulation"), (stream, policy, "rule")))
            for left in ("periodic", "state_trigger"):
                comparisons.append((f"{left} minus fixed; {stream}; simulation", (stream, left, "simulation"), (stream, "fixed", "simulation")))
        for label, left, right in comparisons:
            differences = [lookup[(scenario, seed, *left)]["regret"] - lookup[(scenario, seed, *right)]["regret"] for seed in seeds]
            mae_differences = [lookup[(scenario, seed, *left)]["early_mae"] - lookup[(scenario, seed, *right)]["early_mae"] for seed in seeds]
            contrasts.append({"scenario": scenario, "comparison": label, "regret_difference": _interval(differences), "shared_early_mae_difference": _interval(mae_differences)})
    return contrasts


def _format_interval(interval: dict) -> str:
    if interval["lower"] is None:
        return f"{interval['mean']:.3f} (n={interval['n']})" if interval["mean"] is not None else "unavailable"
    return f"{interval['mean']:.3f} [{interval['lower']:.3f}, {interval['upper']:.3f}]"


def _format_rate(interval: dict) -> str:
    if interval["mean"] is None:
        return "unavailable"
    return f"{interval['mean']:.1%} [{interval['lower']:.1%}, {interval['upper']:.1%}]"


def _write_report(output: Path, report: dict) -> None:
    config = report["config"]
    portable_output = output.name if output.is_absolute() else output.as_posix()
    lines = [
        "# Equal-budget decision experiment", "",
        f"Frozen protocol: [decision-study.md](../../decision-study.md). {config['replications']} independent shifts per scenario; {config['forecast_particles']} Gamma forecast particles and {config['truth_particles']} independent lognormal truth futures per shift. Runtime: {report['runtime_seconds']:.1f} seconds.", "",
        "Continuous outcomes and paired differences use 95% t intervals over independent shifts. Marginal binary rates use 95% Wilson score intervals, including zero-event conditions. Lower regret is better. Utilities and regret are completed-item equivalents over 30 minutes. Wrong-action rates refer to a finite-Monte-Carlo conditional oracle; the unresolved fraction reports shifts whose top-two paired gap is at most 1.96 standard errors.", "",
        "## Periodic updates: which stream helps when?", "",
        "| Scenario | Fresh stream | Early MAE | Regret [95% CI] | Wrong action [Wilson 95% CI] | Oracle unresolved [Wilson 95% CI] | Updates | Net utility |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for row in report["by_condition"]:
        if row["chooser"] == "simulation" and row["policy"] == "periodic":
            lines.append(f"| {row['scenario']} | {row['stream']} | {row['shared_forecast_early_mae']['mean']:.3f} | {_format_interval(row['regret'])} | {_format_rate(row['wrong_action_rate'])} | {_format_rate(row['oracle_unresolved_rate_ci'])} | {row['mean_updates']:.2f} | {row['net_utility']['mean']:.3f} |")
    lines.extend(["", "Paired stream differences in regret (negative favors the first stream):", "", "| Scenario | Comparison | Paired difference [95% CI] |", "|---|---|---|"])
    for contrast in report["paired_contrasts"]:
        if "; periodic; simulation" in contrast["comparison"]:
            lines.append(f"| {contrast['scenario']} | {contrast['comparison']} | {_format_interval(contrast['regret_difference'])} |")
    lines.extend(["", "## Same-input rule and refresh policy", "", "| Scenario | Stream | Policy | Simulation regret | Rule regret | Simulation minus rule [95% CI] | Mean refreshes | Telemetry cost | Intervention cost (sim) | Net utility (sim) |", "|---|---|---|---:|---:|---|---:|---:|---:|---:|"])
    groups = {(row["scenario"], row["stream"], row["policy"], row["chooser"]): row for row in report["by_condition"]}
    contrasts = {(row["scenario"], row["comparison"]): row for row in report["paired_contrasts"]}
    for scenario in SCENARIOS:
        for stream in STREAMS:
            for policy in POLICIES:
                sim = groups[scenario, stream, policy, "simulation"]
                rule = groups[scenario, stream, policy, "rule"]
                difference = contrasts[scenario, f"simulation minus rule; {stream}; {policy}"]["regret_difference"]
                lines.append(f"| {scenario} | {stream} | {policy} | {sim['regret']['mean']:.3f} | {rule['regret']['mean']:.3f} | {_format_interval(difference)} | {sim['mean_updates']:.2f} | {sim['mean_telemetry_cost']:.3f} | {sim['mean_intervention_cost']:.3f} | {sim['net_utility']['mean']:.3f} |")
    lines.extend(["", "## Interpretation and limits", ""])
    for scenario in SCENARIOS:
        periodic = [groups[scenario, stream, "periodic", "simulation"] for stream in STREAMS]
        best = min(periodic, key=lambda row: row["regret"]["mean"])
        leaders = " and ".join(row["stream"] for row in periodic if abs(row["regret"]["mean"] - best["regret"]["mean"]) < 1e-10)
        lines.append(f"- **{scenario}:** lowest sample mean periodic regret is {best['regret']['mean']:.3f} for {leaders}. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.")
    lines.extend([
        "", "Machine states can help immediate queue initialization, station completions localize service changes, and sink output measures aggregate rate without locating the bottleneck. Which mechanism wins is an empirical result in the tables, rather than a universal stream ranking. Fixed conditions are intentionally identical across stream labels because they never purchase a fresh packet. A state-trigger can spend its four packets before the final decision and miss a later bottleneck change.",
        "", "The simple fluid rule receives exactly the same packet and fitted means as its simulation comparator and avoids forecast Monte Carlo noise, but ignores transient queues. Early MAE is the shared simulation forecast diagnostic for each observation condition; it is not a forecast made by the action-only fluid rule. Better count prediction does not guarantee a better action after intervention costs.",
        "", "Regret and wrong-action frequency use the best of three finite truth sample means, so regret has Monte Carlo selection bias; oracle gaps and paired standard errors are exported per shift. Between-shift confidence intervals do not remove that finite-oracle bias. Unresolved cases remain in the primary outcome, with a resolved-only wrong-action analysis exported separately. Gamma forecasts intentionally differ from lognormal truth. State reconstructions are coarse and sink fitting is non-identifiable. Equal packet caps and assumed prices do not equalize bytes or sensor installation costs. These are exploratory, unadjusted comparisons and have no real-factory causal interpretation.",
        "", "## Audit and reproduction", "",
        "- `decisions.csv`: chosen actions, all delivered cutoffs, early MAE, truth utilities, regret, oracle uncertainty, updates and costs for every shift/condition/chooser.",
        "- `forecasts.csv`: early predictions against shared realized output.",
        "- `truth-futures.csv`: independent matched action counts for every truth future.",
        "- `updates.csv`: every paid packet and its three delivery cutoffs.",
        "- `summary.json`: configuration, package versions, all condition intervals and prespecified paired contrasts.", "",
        f"```powershell\npython -m line_calibration.decision_study --replications {config['replications']} --forecast-particles {config['forecast_particles']} --truth-particles {config['truth_particles']} --first-seed {config['first_seed']} --out \"{portable_output}\"\n```", "",
    ])
    (output / "report.md").write_text("\n".join(lines), encoding="utf-8")


def _validate_decision_identities(rows: list[dict], config: DecisionConfig) -> None:
    """Require one row per configured shift and condition before aggregation."""
    expected = set(product(
        SCENARIOS,
        range(config.first_seed, config.first_seed + config.replications),
        STREAMS,
        POLICIES,
        ("simulation", "rule"),
    ))
    seen: set[tuple] = set()
    duplicate_count = 0
    for row in rows:
        try:
            key = (row["scenario"], int(row["seed"]), row["stream"], row["policy"], row["chooser"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Malformed decision identity in decisions.csv.") from exc
        duplicate_count += key in seen
        seen.add(key)
    missing = expected - seen
    unexpected = seen - expected
    if duplicate_count or missing or unexpected:
        raise ValueError(
            "Invalid decision identity table: "
            f"{duplicate_count} duplicate rows, {len(missing)} missing identities, "
            f"{len(unexpected)} unexpected identities."
        )


def rebuild_decision_summary(output: Path) -> dict:
    """Reaggregate exported shift rows without rerunning stochastic simulation."""
    report = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    with (output / "decisions.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    config = DecisionConfig(**report["config"])
    _validate_decision_identities(rows, config)
    for row in rows:
        for name in ("regret", "early_mae", "net_utility", "telemetry_cost", "intervention_cost"):
            row[name] = float(row[name])
        row["seed"] = int(row["seed"])
        row["updates"] = int(row["updates"])
        for name in ("wrong_action", "oracle_resolved"):
            if row[name] not in ("True", "False"):
                raise ValueError(f"Malformed Boolean {name} in decisions.csv.")
            row[name] = row[name] == "True"
    report["by_condition"] = _condition_summary(rows)
    report["paired_contrasts"] = _paired_contrasts(rows)
    report["protocol"]["marginal_binary_intervals"] = "95% Wilson score"
    report["protocol"]["continuous_and_paired_intervals"] = "95% Student t over independent shifts"
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    _write_report(output, report)
    return report


def run_decision_study(config: DecisionConfig, output: Path, *, show_progress: bool = False) -> dict:
    """Run independent shifts; reuse their histories across all competitors."""
    started = time.perf_counter()
    decisions: list[dict] = []
    forecasts: list[dict] = []
    futures: list[dict] = []
    updates: list[dict] = []
    costs = np.array([action.cost for action in ACTIONS])
    for scenario in SCENARIOS:
        for replication in range(config.replications):
            seed = config.first_seed + replication
            history = make_history(scenario, seed)
            snapshot = next(state for state in history.snapshots if state.time == DECISION_ORIGIN)
            truth = truth_actions(scenario, snapshot, config.truth_particles, seed)
            utilities = truth.mean(axis=0) - costs
            oracle = int(np.argmax(utilities))
            ranking = np.argsort(utilities)[::-1]
            top, runner = map(int, ranking[:2])
            paired_gap = truth[:, top] - costs[top] - truth[:, runner] + costs[runner]
            gap = float(paired_gap.mean())
            gap_se = float(paired_gap.std(ddof=1) / np.sqrt(config.truth_particles))
            resolved = gap > 1.96 * gap_se
            for particle, counts in enumerate(truth):
                futures.append({"scenario": scenario, "seed": seed, "future": particle, **{action.name: int(counts[index]) for index, action in enumerate(ACTIONS)}})
            # Identical delivered cutoffs and origins share particles, including
            # fixed conditions that are identical across stream labels.
            cache: dict[tuple, np.ndarray] = {}
            for stream in STREAMS:
                for policy in POLICIES:
                    schedule = schedule_updates(history, stream, policy)
                    for refresh in schedule:
                        cutoffs = available_view(history, stream, refresh).cutoffs
                        updates.append({"scenario": scenario, "seed": seed, "stream": stream, "policy": policy, "refresh": refresh, **{f"{key}_cutoff": value for key, value in cutoffs.items()}, "packet_cost": PACKET_COST})
                    early_errors = []
                    for origin in (120, 140):
                        refresh = max((time for time in schedule if time <= origin), default=BASELINE)
                        view = available_view(history, stream, refresh)
                        model = fit_model(view)
                        key = (origin, tuple(view.cutoffs.values()))
                        if key not in cache:
                            cache[key] = forecast_actions(view, model, origin, config.forecast_particles, seed + origin * 10000, actions=(ACTIONS[0],))
                        estimate = float(cache[key][:, 0].mean())
                        actual = sum(origin <= departure < origin + HORIZON for departure in history.departures)
                        error = abs(estimate - actual)
                        early_errors.append(error)
                        forecasts.append({"scenario": scenario, "seed": seed, "stream": stream, "policy": policy, "origin": origin, "last_refresh": refresh, "forecast_count": estimate, "actual_count": actual, "absolute_error": error})
                    refresh = max(schedule, default=BASELINE)
                    view = available_view(history, stream, refresh)
                    model = fit_model(view)
                    key = (DECISION_ORIGIN, tuple(view.cutoffs.values()))
                    if key not in cache:
                        cache[key] = forecast_actions(view, model, DECISION_ORIGIN, config.forecast_particles, seed + DECISION_ORIGIN * 10000)
                    predicted = cache[key].mean(axis=0) - costs
                    sim_choice = int(np.argmax(predicted))
                    rule_choice = next(index for index, action in enumerate(ACTIONS) if action.name == rule_action(view, model))
                    telemetry_cost = PACKET_COST * len(schedule)
                    for chooser, chosen in (("simulation", sim_choice), ("rule", rule_choice)):
                        decisions.append({
                            "scenario": scenario, "seed": seed, "stream": stream,
                            "policy": policy, "chooser": chooser, "origin": DECISION_ORIGIN,
                            "chosen_action": ACTIONS[chosen].name, "oracle_action": ACTIONS[oracle].name,
                            "net_utility": float(utilities[chosen] - telemetry_cost),
                            "oracle_net_utility": float(utilities[oracle] - telemetry_cost),
                            "regret": float(utilities[oracle] - utilities[chosen]),
                            "wrong_action": bool(utilities[oracle] - utilities[chosen] > 1e-10),
                            "oracle_gap": gap, "oracle_gap_se": gap_se, "oracle_resolved": resolved,
                            "early_mae": fmean(early_errors), "updates": len(schedule),
                            "telemetry_cost": telemetry_cost, "intervention_cost": ACTIONS[chosen].cost,
                            "last_refresh": refresh, **{f"{name}_cutoff": cutoff for name, cutoff in view.cutoffs.items()},
                            **{f"estimated_mean_m{index + 1}": mean for index, mean in enumerate(model)},
                            **{f"truth_utility_{action.name}": float(utilities[index]) for index, action in enumerate(ACTIONS)},
                            **{f"forecast_utility_{action.name}": float(predicted[index]) for index, action in enumerate(ACTIONS)},
                        })
            if show_progress and ((replication + 1) % 10 == 0 or replication + 1 == config.replications):
                print(f"{scenario}: {replication + 1}/{config.replications}; elapsed {time.perf_counter() - started:.1f}s", flush=True)
    report = {
        "config": asdict(config),
        "runtime_seconds": time.perf_counter() - started,
        "versions": {"python": platform.python_version(), **{package: version(package) for package in ("numpy", "scipy", "simpy")}},
        "protocol": {"scenarios": list(SCENARIOS), "streams": list(STREAMS), "policies": list(POLICIES), "capacities": list(CAPACITIES), "nominal_means": list(NOMINAL), "lag": LAG, "packet_cap": PACKET_CAP, "packet_cost": PACKET_COST, "action_factor": ACTION_FACTOR, "actions": [asdict(action) for action in ACTIONS], "decision_origin": DECISION_ORIGIN, "horizon": HORIZON, "statistical_unit": "independent shift", "marginal_binary_intervals": "95% Wilson score", "continuous_and_paired_intervals": "95% Student t over independent shifts", "truth_mc_oracle_warning": "Finite matched-future oracle; selection bias and unresolved gaps remain."},
        "by_condition": _condition_summary(decisions),
        "paired_contrasts": _paired_contrasts(decisions),
    }
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "decisions.csv", decisions)
    write_csv(output / "forecasts.csv", forecasts)
    write_csv(output / "truth-futures.csv", futures)
    write_csv(output / "updates.csv", updates)
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    _write_report(output, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=tuple(PROFILES), default="full")
    parser.add_argument("--quick", action="store_true", help="Alias for --profile quick.")
    parser.add_argument("--replications", type=int)
    parser.add_argument("--forecast-particles", type=int)
    parser.add_argument("--truth-particles", type=int)
    parser.add_argument("--first-seed", type=int)
    parser.add_argument("--out", type=Path, default=Path("results/decision-study"))
    parser.add_argument("--summarize-only", action="store_true", help="Rebuild summary/report from --out/decisions.csv; preserve all raw simulations.")
    args = parser.parse_args()
    if args.summarize_only:
        report = rebuild_decision_summary(args.out)
        print(f"Rebuilt {len(report['by_condition'])} condition summaries in {args.out.resolve()}")
        return
    profile = PROFILES["quick" if args.quick else args.profile]
    config = DecisionConfig(**{name: getattr(args, name) if getattr(args, name) is not None else getattr(profile, name) for name in asdict(profile)})
    report = run_decision_study(config, args.out, show_progress=True)
    print(f"Wrote {len(report['by_condition'])} condition summaries to {args.out.resolve()}")


if __name__ == "__main__":
    main()
