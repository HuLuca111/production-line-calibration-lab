"""Protect causal visibility, pairing, and exported statistical calculations."""

import csv
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean, stdev
from math import sqrt

import pytest
from scipy.stats import t


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def test_last_window_uses_only_pre_origin_departures():
    from line_calibration.replication import last_window_count

    assert last_window_count([29.9, 30, 59.9, 60, 61], 60) == 2


def test_heterogeneous_delays_are_exogenous_population_mean_matched_and_reordered():
    from line_calibration.replication import measurement_delay

    delays = [measurement_delay("heterogeneous_30", 50000, job) for job in range(1, 101)]
    assert all(0 <= value <= 60 for value in delays)
    many_delays = [measurement_delay("heterogeneous_30", 50000, job) for job in range(1, 10001)]
    assert fmean(many_delays) == pytest.approx(30, abs=1)
    assert len(set(delays)) > 90
    assert any(index + delays[index] > index + 1 + delays[index + 1] for index in range(99))
    assert delays != [measurement_delay("heterogeneous_30", 50001, job) for job in range(1, 101)]
    assert delays == [measurement_delay("heterogeneous_30", 50000, job) for job in range(1, 101)]
    assert measurement_delay("constant_30", 12, 99) == 30
    assert measurement_delay("immediate", 12, 99) == 0


def test_quick_command_exports_paired_auditable_reproducible_evidence(tmp_path: Path):
    command = [sys.executable, "-m", "line_calibration.replication", "--profile", "quick", "--out"]
    completed = subprocess.run(command + [str(tmp_path / "one")], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    completed = subprocess.run(command + [str(tmp_path / "two")], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    first = tmp_path / "one"
    for path in first.iterdir():
        assert b"\r\n" not in path.read_bytes(), "Evidence must stay byte-identical after LF-normalizing git checkout"
        assert path.read_bytes() == (tmp_path / "two" / path.name).read_bytes()
    summary = json.loads((first / "summary.json").read_text())
    assert summary["seeds"] == [49000, 49001]
    assert not set(summary["seeds"]) & set(summary["full_holdout_seeds"])
    forecasts = read_rows(first / "forecasts.csv")
    assert len(forecasts) == 192
    actuals, fixed, baseline = defaultdict(set), defaultdict(set), defaultdict(set)
    for row in forecasts:
        key = (row["scenario"], row["seed"], row["origin"])
        actuals[key].add(row["actual_count"])
        if row["policy"] == "fixed":
            fixed[key].add(row["forecast_count"])
        if row["policy"] == "last_window":
            baseline[key].add(row["forecast_count"])
        assert float(row["absolute_error"]) == pytest.approx(abs(float(row["forecast_count"]) - int(row["actual_count"])))
        assert float(row["max_visible_available_at"]) < int(row["origin"])
    assert all(len(values) == 1 for values in [*actuals.values(), *fixed.values(), *baseline.values()])
    assert len({row["actual_count"] for row in forecasts}) > 1

    runs = read_rows(first / "run-metrics.csv")
    lookup = {(r["scenario"], r["seed"], r["availability"], r["policy"]): float(r["early_mae"]) for r in runs}
    differences = [lookup["drift", str(seed), "constant_30", "threshold"] - lookup["drift", str(seed), "immediate", "threshold"] for seed in [49000, 49001]]
    primary = summary["primary"]
    assert primary["mean"] == pytest.approx(fmean(differences))
    assert primary["paired_sd"] == pytest.approx(stdev(differences))
    assert primary["paired_sd"] > 0
    half_width = t.ppf(.975, 1) * stdev(differences) / sqrt(2)
    assert primary["lower"] == pytest.approx(fmean(differences) - half_width)
    assert primary["upper"] == pytest.approx(fmean(differences) + half_width)
    for run in runs:
        errors = [float(row["absolute_error"]) for row in forecasts if all(row[key] == run[key] for key in ["scenario", "seed", "availability", "policy"])]
        assert float(run["early_mae"]) == pytest.approx(fmean(errors))

    records = read_rows(first / "example-m2-log.csv")
    traces = read_rows(first / "example-calibration.csv")
    for trace in traces:
        visible = sorted([record for record in records if record["scenario"] == trace["scenario"] and record["availability"] == trace["availability"] and float(record["available_at"]) < int(trace["origin"])], key=lambda record: (float(record["finished_at"]), int(record["job_id"])))
        assert int(trace["visible_m2_count"]) == len(visible)
        assert trace["window_job_ids"].split() == [record["job_id"] for record in visible[-20:]]
        assert float(trace["window_mean"]) == pytest.approx(fmean(float(record["duration"]) for record in visible[-20:]))
    audit = read_rows(first / "shift-audit.csv")
    truth_hashes = defaultdict(set)
    for row in audit:
        truth_hashes[row["scenario"], row["seed"]].add(row["truth_sha256"])
    assert all(len(values) == 1 for values in truth_hashes.values())
    assert len({row["truth_sha256"] for row in audit}) == 4
    assert all(int(row["reordered_adjacent_pairs"]) > 0 for row in audit if row["availability"] == "heterogeneous_30")
