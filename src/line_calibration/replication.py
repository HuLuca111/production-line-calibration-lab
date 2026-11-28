"""Frozen holdout replication; run with ``python -m line_calibration.replication``."""

import argparse
from bisect import bisect_left
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from math import sqrt
from pathlib import Path
from statistics import correlation, fmean, stdev

import numpy as np

from line_calibration.calibration import (
    MIDDLE_STATION, MIN_NEW_RECORDS, PERIOD_MINUTES, SHIFT_THRESHOLD, WINDOW_SIZE,
    Calibrator, Measurement, Policy, observed_before,
)
from line_calibration.forecast import SERVICE_CV, forecast_completions
from line_calibration.line import Line
from line_calibration.study import (
    CAPACITIES, CHANGE_AT, FIRST_ORIGIN, HORIZON, NOMINAL_MEANS, SHIFTED_MEAN,
    mean_interval, truth_service_sampler, write_csv,
)

EARLY_ORIGINS = (360, 390, 420, 450)
AVAILABILITY = ("immediate", "constant_30", "heterogeneous_30")
SCENARIOS = {"drift": CHANGE_AT, "stable": None}
PROFILES = {"quick": (range(49000, 49002), 4), "full": (range(50000, 50032), 16)}
POLICIES = (*[str(policy) for policy in Policy], "last_window")
ROOT = Path(__file__).resolve().parents[2]


def measurement_delay(availability: str, seed: int, job_id: int) -> float:
    """Independent exogenous Uniform[0,60] delays, keyed separately from service."""
    if availability == "immediate":
        return 0.0
    if availability == "constant_30":
        return 30.0
    if availability != "heterogeneous_30":
        raise ValueError(f"Unknown availability: {availability}")
    return float(np.random.default_rng(np.random.SeedSequence([seed, 81001, job_id])).uniform(0, 60))


def last_window_count(departures: list[float], origin: int) -> int:
    """Immediate final-sink sensor: count [origin-horizon, origin), no future access."""
    return bisect_left(departures, origin) - bisect_left(departures, origin - HORIZON)


def _digest(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _protocol(profile: str) -> dict:
    seeds, rollouts = PROFILES[profile]
    sources = ("replication.py", "study.py", "calibration.py", "forecast.py", "line.py")
    document = ROOT / "docs" / "replication-protocol.md"
    return {
        "version": 1,
        "profile": profile,
        "seeds": list(seeds),
        "full_holdout_seeds": list(PROFILES["full"][0]),
        "rollouts_per_forecast": rollouts,
        "scenarios": SCENARIOS,
        "availability": list(AVAILABILITY),
        "policies": list(POLICIES),
        "origins": list(EARLY_ORIGINS),
        "calibration_origins": list(range(FIRST_ORIGIN, EARLY_ORIGINS[-1] + 1, HORIZON)),
        "truth_end": EARLY_ORIGINS[-1] + HORIZON,
        "horizon": HORIZON,
        "buffer_capacities": list(CAPACITIES),
        "nominal_means": list(NOMINAL_MEANS),
        "shifted_mean": SHIFTED_MEAN,
        "service_cv": SERVICE_CV,
        "window_size": WINDOW_SIZE,
        "minimum_new_records": MIN_NEW_RECORDS,
        "period_minutes": PERIOD_MINUTES,
        "shift_threshold": SHIFT_THRESHOLD,
        "heterogeneous_delay": "independent Uniform[0,60] per M2 job; population mean30; namespace 81001",
        "forecast_rng": "SeedSequence([shift_seed, 82001, origin]), identical across policies and availability",
        "visibility": "M2 completed records available_at < origin; windows sorted by completion time",
        "baseline_sensor": "immediate exact final-sink departures in [origin-30,origin)",
        "statistical_unit": "independent virtual shift; average four origin absolute errors first",
        "primary": "drift: threshold_constant30_minus_immediate",
        "interval": "two-sided unadjusted 95% Student t across shift-level paired differences",
        "hash_text_encoding": "UTF-8 with universal newlines normalized to LF",
        "protocol_document_sha256": sha256(document.read_text(encoding="utf-8").encode("utf-8")).hexdigest(),
        "source_sha256": {name: sha256((Path(__file__).parent / name).read_text(encoding="utf-8").encode("utf-8")).hexdigest() for name in sources},
        "dependency_versions": {name: version(name) for name in ("numpy", "scipy", "simpy")},
    }


def _run_shift(scenario: str, seed: int, rollouts: int, example: bool):
    """Separate prediction from scoring; future logs are filtered at every origin."""
    truth = Line(CAPACITIES, truth_service_sampler(seed, SCENARIOS[scenario]))
    snapshots = {}
    for origin in EARLY_ORIGINS:
        truth.advance(origin)
        snapshots[origin] = truth.snapshot()
    truth.advance(EARLY_ORIGINS[-1] + HORIZON)
    m2 = [operation for operation in truth.operations if operation.station == MIDDLE_STATION]
    truth_digest = _digest({"operations": [asdict(operation) for operation in truth.operations], "departures": truth.departures})
    forecasts, runs, audit, logs, trace = [], [], [], [], []
    # Fixed and identical estimated means reuse exactly the same Monte Carlo result.
    cache: dict[tuple[int, float], float] = {}
    for availability in AVAILABILITY:
        records = [Measurement(operation.job_id, operation.station, operation.started_at, operation.finished_at,
                               operation.finished_at + measurement_delay(availability, seed, operation.job_id))
                   for operation in m2]
        delays = [record.available_at - record.finished_at for record in records]
        audit.append({
            "scenario": scenario, "seed": seed, "availability": availability,
            "truth_sha256": truth_digest, "delay_sha256": _digest(delays),
            "m2_records": len(records), "mean_delay": fmean(delays),
            "min_delay": min(delays), "max_delay": max(delays),
            "reordered_adjacent_pairs": sum(left.available_at > right.available_at for left, right in zip(records, records[1:])),
        })
        if example:
            logs.extend({"scenario": scenario, "seed": seed, "availability": availability,
                         **asdict(record), "duration": record.duration} for record in records)
        calibrators = [Calibrator(policy) for policy in Policy]
        counters = {str(policy): [0, 0] for policy in Policy}
        pending = []
        for origin in range(FIRST_ORIGIN, EARLY_ORIGINS[-1] + 1, HORIZON):
            visible = observed_before(records, origin)
            window = visible[-WINDOW_SIZE:]
            max_available = max(record.available_at for record in visible)
            for calibrator in calibrators:
                before = calibrator.update_count
                previous_mean = calibrator.mean
                estimate = calibrator.update(origin, visible)
                updated = calibrator.update_count > before
                counters[str(calibrator.policy)][0] += updated
                counters[str(calibrator.policy)][1] += updated and origin < CHANGE_AT
                if example:
                    trace.append({
                        "scenario": scenario, "seed": seed, "availability": availability,
                        "policy": str(calibrator.policy), "origin": origin,
                        "visible_m2_count": len(visible), "max_visible_available_at": max_available,
                        "window_job_ids": " ".join(str(record.job_id) for record in window),
                        "window_mean": fmean(record.duration for record in window),
                        "previous_mean": previous_mean, "estimated_mean": estimate, "updated": updated,
                    })
                if origin not in EARLY_ORIGINS:
                    continue
                key = (origin, estimate)
                if key not in cache:
                    paired_seed = int(np.random.SeedSequence([seed, 82001, origin]).generate_state(1, dtype=np.uint64)[0])
                    cache[key] = fmean(forecast_completions(
                        snapshots[origin], CAPACITIES, (NOMINAL_MEANS[0], estimate, NOMINAL_MEANS[2]),
                        HORIZON, rollouts, paired_seed,
                    ))
                pending.append({
                    "scenario": scenario, "seed": seed, "availability": availability,
                    "policy": str(calibrator.policy), "origin": origin,
                    "forecast_count": cache[key], "estimated_mean": estimate,
                    "updated": updated, "visible_m2_count": len(visible),
                    "max_visible_available_at": max_available,
                })
            if origin in EARLY_ORIGINS:
                pending.append({
                    "scenario": scenario, "seed": seed, "availability": availability,
                    "policy": "last_window", "origin": origin,
                    "forecast_count": last_window_count(truth.departures, origin),
                    "estimated_mean": "", "updated": False,
                    "visible_m2_count": len(visible), "max_visible_available_at": max_available,
                })
        # Scoring uses future outcomes only after predictions have been finalized.
        for row in pending:
            actual = bisect_left(truth.departures, row["origin"] + HORIZON) - bisect_left(truth.departures, row["origin"])
            row.update(actual_count=actual, absolute_error=abs(row["forecast_count"] - actual))
        forecasts.extend(pending)
        for policy in POLICIES:
            group = [row for row in pending if row["policy"] == policy]
            updates, pre = counters.get(policy, [0, 0])
            runs.append({"scenario": scenario, "seed": seed, "availability": availability,
                         "policy": policy, "early_mae": fmean(row["absolute_error"] for row in group),
                         "updates": updates, "pre_change_updates": pre})
    return forecasts, runs, audit, logs, trace


def _contrasts(runs: list[dict], seeds: list[int]):
    lookup = {(row["scenario"], row["seed"], row["availability"], row["policy"]): row["early_mae"] for row in runs}
    contrasts, paired_rows = [], []
    for scenario in SCENARIOS:
        comparisons = [
            ("threshold_constant30_minus_immediate", "constant_30", "threshold", "immediate", "threshold"),
            ("threshold_heterogeneous_minus_constant30", "heterogeneous_30", "threshold", "constant_30", "threshold"),
            ("threshold_heterogeneous_minus_immediate", "heterogeneous_30", "threshold", "immediate", "threshold"),
        ]
        comparisons.extend((f"{availability}_threshold_minus_{other}", availability, "threshold", availability, other)
                           for availability in AVAILABILITY for other in ("periodic", "fixed", "last_window"))
        for name, left_avail, left_policy, right_avail, right_policy in comparisons:
            left = [lookup[scenario, seed, left_avail, left_policy] for seed in seeds]
            right = [lookup[scenario, seed, right_avail, right_policy] for seed in seeds]
            differences = [one - two for one, two in zip(left, right)]
            sd = stdev(differences)
            contrasts.append({
                "scenario": scenario, "name": name, **mean_interval(differences),
                "paired_sd": sd, "se": sd / sqrt(len(seeds)),
                "left_sd": stdev(left), "right_sd": stdev(right),
                "correlation": correlation(left, right) if stdev(left) > 0 and stdev(right) > 0 else None,
            })
            paired_rows.extend({"scenario": scenario, "seed": seed, "contrast": name,
                                "left_early_mae": one, "right_early_mae": two, "difference": one - two}
                               for seed, one, two in zip(seeds, left, right))
    return contrasts, paired_rows


def run_replication(output: Path, profile: str = "full", *, show_progress: bool = False) -> dict:
    """Write the fixed design manifest first, then generate all exported evidence."""
    protocol = _protocol(profile)
    seeds, rollouts = list(PROFILES[profile][0]), PROFILES[profile][1]
    output.mkdir(parents=True, exist_ok=True)
    (output / "protocol.json").write_bytes((json.dumps(protocol, indent=2) + "\n").encode("utf-8"))
    tables = [[], [], [], [], []]
    for scenario in SCENARIOS:
        for index, seed in enumerate(seeds):
            if show_progress:
                print(f"{scenario}: shift {index + 1}/{len(seeds)} seed {seed}", flush=True)
            for table, rows in zip(tables, _run_shift(scenario, seed, rollouts, index == 0)):
                table.extend(rows)
    forecasts, runs, audit, logs, trace = tables
    contrasts, paired_rows = _contrasts(runs, seeds)
    by_policy = []
    for scenario in SCENARIOS:
        for availability in AVAILABILITY:
            for policy in POLICIES:
                group = [row for row in runs if (row["scenario"], row["availability"], row["policy"]) == (scenario, availability, policy)]
                by_policy.append({"scenario": scenario, "availability": availability, "policy": policy,
                                  "early_mae": mean_interval([row["early_mae"] for row in group]),
                                  "mean_updates": fmean(row["updates"] for row in group),
                                  "mean_pre_change_updates": fmean(row["pre_change_updates"] for row in group)})
    primary = next(row for row in contrasts if row["scenario"] == "drift" and row["name"] == "threshold_constant30_minus_immediate")
    report = {"profile": profile, "seeds": seeds, "full_holdout_seeds": protocol["full_holdout_seeds"],
              "replications": len(seeds), "rollouts_per_forecast": rollouts,
              "protocol_sha256": _digest(protocol), "primary": primary,
              "contrasts": contrasts, "by_policy": by_policy,
              "audit": {"forecast_rows": len(forecasts), "run_rows": len(runs),
                        "paired_contrast_rows": len(paired_rows),
                        "strict_visibility_violations": sum(row["max_visible_available_at"] >= row["origin"] for row in forecasts),
                        "independent_shift_unit": True}}
    for filename, rows in (("forecasts.csv", forecasts), ("run-metrics.csv", runs),
                           ("paired-contrasts.csv", paired_rows), ("shift-audit.csv", audit),
                           ("example-m2-log.csv", logs), ("example-calibration.csv", trace)):
        path = output / filename
        write_csv(path, rows)
        # The shared CSV helper uses Excel CRLF; git normalizes text artifacts to LF.
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    (output / "summary.json").write_bytes((json.dumps(report, indent=2) + "\n").encode("utf-8"))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="full")
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    report = run_replication(arguments.out, arguments.profile, show_progress=True)
    print(json.dumps(report["primary"], indent=2))


if __name__ == "__main__":
    main()
