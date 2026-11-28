"""Integration checks for the paired operations study and release outputs."""

import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from line_calibration.operations import SCENARIOS, run_operations, simulate_shift, summarize_scenarios
from line_calibration.operations_db import RunKpis
from line_calibration.study import SCENARIOS as CALIBRATION_SCENARIOS
from line_calibration.study import run_trial


def test_operations_baseline_replays_the_calibration_truth() -> None:
    line = simulate_shift(SCENARIOS[0], seed=1000)
    _, observations = run_trial(CALIBRATION_SCENARIOS["drift"], seed=1000, rollouts=2)
    assert [
        (event.station, event.job_id, event.time) for event in line.trace if event.kind == "finish"
    ] == [(record.station, record.job_id, record.finished_at) for record in observations]
    assert line.departures == [record.finished_at for record in observations if record.station == 2]


def test_summary_pairs_differences_by_seed() -> None:
    rows = [
        RunKpis("baseline", 1000, 24, 4.0, 5.0, 0.8, 0.9, 0.7),
        RunKpis("baseline", 1001, 48, 8.0, 7.0, 0.8, 0.9, 0.7),
        RunKpis("extra_buffer", 1001, 60, 10.0, 8.0, 0.8, 0.9, 0.7),
        RunKpis("extra_buffer", 1000, 36, 6.0, 6.0, 0.8, 0.9, 0.7),
        RunKpis("faster_m2", 1000, 48, 8.0, 4.0, 0.8, 0.7, 0.7),
        RunKpis("faster_m2", 1001, 72, 12.0, 6.0, 0.8, 0.7, 0.7),
    ]
    summary = summarize_scenarios(rows, (1000, 1001), "quick")
    cases = {item["scenario"]: item for item in summary["scenarios"]}
    assert cases["baseline"]["mean_p90_flow_minutes"] == 6.0
    assert cases["extra_buffer"]["throughput_delta_vs_baseline"] == {
        "mean": 2.0, "lower": 2.0, "upper": 2.0, "n": 2,
    }
    assert cases["faster_m2"]["throughput_delta_vs_baseline"]["mean"] == 4.0
    with pytest.raises(ValueError, match="seeds"):
        summarize_scenarios(rows[:-1], (1000, 1001), "quick")


def test_quick_pipeline_is_reproducible_and_keeps_run_counts(tmp_path: Path) -> None:
    report = run_operations(tmp_path, "quick")
    assert report["seeds"] == [1000, 1001]
    assert report["observation_window_minutes"] == [360, 720]
    summary_path = tmp_path / "scenario-summary.json"
    original_summary = summary_path.read_bytes()
    assert json.loads(original_summary) == report
    with (tmp_path / "run-kpis.csv").open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))
    assert len(rows) == 6
    assert {(row["scenario"], row["seed"]) for row in rows} == {
        (case.name, str(seed)) for case in SCENARIOS for seed in (1000, 1001)
    }
    with closing(sqlite3.connect(tmp_path / "operations.sqlite3")) as database:
        assert database.execute("SELECT COUNT(*) FROM runs").fetchone() == (6,)
    assert (tmp_path / "operations-comparison.png").stat().st_size > 0
    run_operations(tmp_path, "quick")
    assert summary_path.read_bytes() == original_summary
