"""Validate the forecast action against paired futures from the truth generator."""

import argparse
import csv
import json
from math import isfinite
from pathlib import Path

from line_calibration.calibration import MIDDLE_STATION
from line_calibration.forecast import SERVICE_CV
from line_calibration.line import Line
from line_calibration.study import (
    CAPACITIES,
    CHANGE_AT,
    HORIZON,
    NOMINAL_MEANS,
    SHIFTED_MEAN,
    mean_interval,
    truth_service_sampler,
    write_csv,
)
from line_calibration.thesis_demo import DECISION_ORIGIN, DELAYS, M2_DURATION_FACTOR

ACTION_END = DECISION_ORIGIN + HORIZON
DEFAULT_DECISIONS = Path(__file__).resolve().parents[2] / "docs/evidence/thesis-demo/decision.csv"


def _read_decisions(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"seed", "delay_minutes", "origin", "estimated_gain", "reference_gain"}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"Decision CSV must contain columns: {', '.join(sorted(required))}.")
        rows = list(reader)
    if not rows:
        raise ValueError("Decision CSV is empty.")
    return rows


def _validate_decisions(rows: list[dict[str, str]]) -> tuple[list[int], dict[tuple[int, int], dict[str, str]]]:
    by_key: dict[tuple[int, int], dict[str, str]] = {}
    for row in rows:
        try:
            seed, delay, origin = int(row["seed"]), int(row["delay_minutes"]), int(row["origin"])
            gains = (float(row["estimated_gain"]), float(row["reference_gain"]))
        except (TypeError, ValueError) as exc:
            raise ValueError("Decision CSV contains a malformed seed, delay, origin, or gain.") from exc
        if seed < 0 or not all(map(isfinite, gains)):
            raise ValueError("Expected a nonnegative shift seed and finite gains.")
        if delay not in DELAYS:
            raise ValueError(f"Unexpected delay {delay}; expected {list(DELAYS)}.")
        if origin != DECISION_ORIGIN:
            raise ValueError(f"Decision origin must be {DECISION_ORIGIN}, got {origin}.")
        key = (seed, delay)
        if key in by_key:
            raise ValueError(f"Duplicate decision row for seed {seed}, delay {delay}.")
        by_key[key] = row
    seeds = sorted({seed for seed, _ in by_key})
    if len(seeds) < 2:
        raise ValueError("At least two independent shift seeds are required for a t interval.")
    expected = {(seed, delay) for seed in seeds for delay in DELAYS}
    if set(by_key) != expected:
        raise ValueError("Each seed must have exactly one decision row for every expected delay.")
    for seed in seeds:
        if len({float(by_key[seed, d]["reference_gain"]) for d in DELAYS}) != 1:
            raise ValueError(f"Known-mean reference must be identical across delays for seed {seed}.")
    return seeds, by_key


def _paired_lines(seed: int) -> tuple[Line, Line]:
    base_duration = truth_service_sampler(seed, CHANGE_AT)
    improved_base_duration = truth_service_sampler(seed, CHANGE_AT)

    def improved_duration(station: int, started_at: float) -> float:
        duration = improved_base_duration(station, started_at)
        if station == MIDDLE_STATION and started_at >= DECISION_ORIGIN:
            return duration * M2_DURATION_FACTOR
        return duration

    return Line(CAPACITIES, base_duration), Line(CAPACITIES, improved_duration)


def run_action_validation(decisions: Path, output: Path) -> dict:
    """Compare single paired realized action gains to forecast gains by shift."""
    rows = _read_decisions(decisions)
    seeds, decision_rows = _validate_decisions(rows)
    paired = []
    for seed in seeds:
        baseline, improved = _paired_lines(seed)
        baseline.advance(DECISION_ORIGIN)
        improved.advance(DECISION_ORIGIN)
        if baseline.snapshot() != improved.snapshot() or baseline.departures != improved.departures:
            raise RuntimeError(f"Paired lines diverged before action cutoff for seed {seed}.")
        baseline_before = len(baseline.departures)
        improved_before = len(improved.departures)
        baseline.advance(ACTION_END)
        improved.advance(ACTION_END)
        base_count = len(baseline.departures) - baseline_before
        improved_count = len(improved.departures) - improved_before
        paired_gain = improved_count - base_count
        for delay in DELAYS:
            decision = decision_rows[seed, delay]
            estimated = float(decision["estimated_gain"])
            reference = float(decision["reference_gain"])
            paired.append({
                "seed": seed,
                "delay_minutes": delay,
                "origin": DECISION_ORIGIN,
                "baseline_completions": base_count,
                "action_completions": improved_count,
                "paired_actual_gain": paired_gain,
                "forecast_estimated_gain": estimated,
                "known_mean_gamma_reference_gain": reference,
                "estimated_minus_actual": estimated - paired_gain,
                "reference_minus_actual": reference - paired_gain,
            })

    by_delay = []
    for delay in DELAYS:
        group = [row for row in paired if row["delay_minutes"] == delay]
        actual = mean_interval([row["paired_actual_gain"] for row in group])
        estimated_error = mean_interval([row["estimated_minus_actual"] for row in group])
        reference_error = mean_interval([row["reference_minus_actual"] for row in group])
        by_delay.append({
            "delay_minutes": delay,
            "forecast_estimated_gain": mean_interval([row["forecast_estimated_gain"] for row in group]),
            "known_mean_gamma_reference_gain": mean_interval([row["known_mean_gamma_reference_gain"] for row in group]),
            "generator_paired_actual_gain": actual,
            "forecast_minus_generator_paired_gain": estimated_error,
            "gamma_reference_minus_generator_paired_gain": reference_error,
        })
    actual_by_seed = {seed: next(row["paired_actual_gain"] for row in paired if row["seed"] == seed) for seed in seeds}
    report = {
        "replications": len(seeds),
        "seeds": seeds,
        "origin": DECISION_ORIGIN,
        "action_window": f"[{DECISION_ORIGIN},{ACTION_END})",
        "protocol": {
            "buffer_capacities": list(CAPACITIES),
            "nominal_means": list(NOMINAL_MEANS),
            "m2_shifted_mean": SHIFTED_MEAN,
            "m2_change_at": CHANGE_AT,
            "service_cv": SERVICE_CV,
            "m2_duration_factor_at_or_after_origin": M2_DURATION_FACTOR,
            "delays": list(DELAYS),
            "paired_cutoff_state_and_departures_equal": True,
        },
        "generator_paired_actual_gain": mean_interval([actual_by_seed[seed] for seed in seeds]),
        "by_delay": by_delay,
        "interpretation": "Averaged single paired realized futures over independent synthetic shifts; this is not a shift-specific conditional expectation or a real factory trial.",
    }
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "paired-gains.csv", paired)
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", type=Path, default=DEFAULT_DECISIONS)
    parser.add_argument("--out", type=Path, default=Path("results/action-validation"))
    args = parser.parse_args()
    report = run_action_validation(args.decisions, args.out)
    gain = report["generator_paired_actual_gain"]
    print(f"Generator paired gain: {gain['mean']:+.3f} completions (95% CI {gain['lower']:+.3f} to {gain['upper']:+.3f}; n={gain['n']})")
    print(f"Results written to {args.out.resolve()}")


if __name__ == "__main__":
    main()
