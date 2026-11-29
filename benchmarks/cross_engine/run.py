"""Reproduce the native SimPy/NIST comparison without installing this project.

Run from any directory using the benchmark environment's Python interpreter.
"""

import argparse
import csv
from dataclasses import asdict
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import statistics
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from line_calibration.cross_engine import (  # noqa: E402
    Scenario,
    blocked_minutes,
    compare,
    run_simprocesd,
    run_simpy,
    throughput,
)


def interval(values: list[float]) -> dict:
    """Two-sided Student-t interval over independent replication rates."""
    from scipy.stats import t

    mean = statistics.mean(values)
    half_width = 0.0
    if len(values) > 1:
        half_width = float(t.ppf(0.975, len(values) - 1)) * statistics.stdev(values) / len(values)**0.5
    return {"mean": mean, "ci95_low": mean - half_width, "ci95_high": mean + half_width, "n": len(values)}


def run_case(scenario: Scenario, horizon: float, warmup: float, seed: int) -> tuple[dict, list[dict]]:
    baseline = run_simpy(scenario, horizon, seed=seed)
    nist = run_simprocesd(scenario, horizon, seed=seed)
    comparison = compare(baseline, nist)
    measurement = {
        "seed": seed,
        "horizon_minutes": horizon,
        "warmup_minutes": warmup,
        "parameters": asdict(scenario),
        "simpy_completed_total": len(baseline.departures),
        "nist_completed_total": len(nist.departures),
        "simpy_units_per_hour": throughput(baseline, warmup, horizon),
        "nist_units_per_hour": throughput(nist, warmup, horizon),
        "simpy_blocked_minutes": blocked_minutes(baseline, horizon),
        "nist_blocked_minutes": blocked_minutes(nist, horizon),
        "simpy_first_12_departures": baseline.departures[:12],
        "nist_first_12_departures": nist.departures[:12],
        "comparison": comparison,
    }
    if scenario.mode == "product_mix":
        measurement["measured_departures_by_product"] = {
            result.engine: {
                product: sum(
                    warmup <= time < horizon and ("B" if job % 3 == 0 else "A") == product
                    for job, time in enumerate(result.departures, 1)
                )
                for product in ("A", "B")
            }
            for result in (baseline, nist)
        }
    # Complete small trace, rather than an opaque assertion about engine output.
    rows = []
    if scenario.mode == "deterministic":
        for result in (baseline, nist):
            transfer_map = {(j, s): time for j, s, time in result.transfers}
            for job, station, start, finish in result.operations:
                rows.append({
                    "scenario": scenario.name, "engine": result.engine,
                    "job_id": job, "station": station,
                    "started_at": start, "finished_at": finish,
                    "transferred_at": transfer_map.get((job, station), "") if station < len(scenario.capacities) else finish,
                })
    return measurement, rows


def benchmark(profile: str) -> tuple[dict, list[dict]]:
    replications = 3 if profile == "smoke" else 12
    horizon = 600.25 if profile == "smoke" else 6000.25
    warmup = 60.25 if profile == "smoke" else 600.25
    rows = []
    cases = []
    for scenario, stop in (
        (Scenario("deterministic_timing", (1,), (1.0, 2.0)), 30.25),
        (Scenario("deterministic_blocking", (1,), (1.0, 5.0)), 60.25),
        (Scenario("product_mix_AAB", (1, 2), (1.0, 1.2, 0.9), mode="product_mix"), horizon),
    ):
        case, trace = run_case(scenario, stop, 0.0 if scenario.mode == "deterministic" else warmup, 20261129)
        cases.append(case)
        rows.extend(trace)
    summaries = {}
    for name, capacities in (("stochastic_tight", (1, 1)), ("stochastic_roomy", (4, 4))):
        scenario = Scenario(name, capacities, (1.0, 1.2, 0.9), mode="lognormal", cv=0.5)
        draws = []
        for index in range(replications):
            case, _ = run_case(scenario, horizon, warmup, 20261129 + 101 * index)
            cases.append(case)
            draws.append(case)
        summaries[name] = {
            "simpy_units_per_hour": interval([d["simpy_units_per_hour"] for d in draws]),
            "nist_units_per_hour": interval([d["nist_units_per_hour"] for d in draws]),
            "paired_nist_minus_simpy_units_per_hour": interval([
                d["nist_units_per_hour"] - d["simpy_units_per_hour"] for d in draws
            ]),
        }
    # Pairing the capacity change by replication avoids unrelated RNG noise.
    tight = [c for c in cases if c["parameters"]["name"] == "stochastic_tight"]
    roomy = [c for c in cases if c["parameters"]["name"] == "stochastic_roomy"]
    summaries["roomy_minus_tight_units_per_hour"] = interval([
        b["simpy_units_per_hour"] - a["simpy_units_per_hour"] for a, b in zip(tight, roomy)
    ])

    # Independent hand-calculated oracle in addition to cross-engine agreement.
    hand_checks = {
        "deterministic_timing_departures": cases[0]["simpy_first_12_departures"] == tuple(float(t) for t in range(3, 27, 2)),
        "deterministic_timing_total": cases[0]["simpy_completed_total"] == 14,
        "deterministic_blocking_departures": cases[1]["simpy_first_12_departures"] == tuple(float(t) for t in range(6, 57, 5)),
        "deterministic_blocking_total": cases[1]["simpy_completed_total"] == 11,
    }
    import simprocesd.model.simulation as native
    report = {
        "schema_version": 1,
        "profile": profile,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "dependencies": {name: metadata.version(name) for name in ("simpy", "simprocesd", "numpy", "scipy", "matplotlib", "dill")},
        "sources": {
            "nist_identity": "https://www.nist.gov/services-resources/software/simprocesd",
            "nist_release": "https://www.nist.gov/news-events/news/2024/09/nist-releases-new-version-simprocesd-software-discrete-event-manufacturing",
            "engine_distribution": "https://pypi.org/project/simprocesd/0.3.0/",
            "nist_wheel_sha256": "680022ae3bc27f5e9a4f4ad77f387af69393f4461145fffa198c0d29446dd3e1",
            "installed_native_event_loop_sha256": hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
            "baseline_source_sha256": hashlib.sha256((ROOT / "src/line_calibration/line.py").read_bytes()).hexdigest(),
            "adapter_source_sha256": hashlib.sha256((ROOT / "src/line_calibration/cross_engine.py").read_bytes()).hexdigest(),
            "runner_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
        "measurement": {
            "time_unit": "minutes", "throughput_unit": "units/hour",
            "window": "[warmup, horizon)", "timestamp_tolerance_minutes": 1e-9,
            "state_comparison": "final states; stops chosen between event times",
            "random_inputs": "same per-station, per-job draws in each engine; independent replication seeds",
            "confidence_interval": "two-sided Student t over independent replication rates, not individual jobs",
        },
        "hand_checks": hand_checks,
        "cases": cases,
        "summaries": summaries,
        "passed": all(hand_checks.values()) and all(c["comparison"]["passed"] for c in cases),
    }
    return report, rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or ROOT / f"docs/evidence/cross-engine-{args.profile}.json"
    report, rows = benchmark(args.profile)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    trace_path = output.with_suffix(".trace.csv")
    with trace_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=("scenario", "engine", "job_id", "station", "started_at", "finished_at", "transferred_at"))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"passed": report["passed"], "cases": len(report["cases"]), "output": str(output), "trace": str(trace_path), "summaries": report["summaries"]}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
