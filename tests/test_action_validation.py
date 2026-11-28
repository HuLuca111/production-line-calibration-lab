import csv
import json
from pathlib import Path

import pytest

from line_calibration.action_validation import _paired_lines, run_action_validation
from line_calibration.study import HORIZON
from line_calibration.thesis_demo import DECISION_ORIGIN, DELAYS


def write_decisions(path: Path, seeds=(41, 42), *, origin=DECISION_ORIGIN):
    fields = ["seed", "delay_minutes", "origin", "estimated_gain", "reference_gain"]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for seed in seeds:
            for delay in DELAYS:
                writer.writerow({"seed": seed, "delay_minutes": delay, "origin": origin,
                                 "estimated_gain": 1.0, "reference_gain": 1.5})


def test_paired_lines_are_identical_through_cutoff_and_change_only_future_m2():
    baseline, improved = _paired_lines(41)
    baseline.advance(DECISION_ORIGIN)
    improved.advance(DECISION_ORIGIN)
    assert baseline.snapshot() == improved.snapshot()
    assert baseline.departures == improved.departures

    baseline.advance(DECISION_ORIGIN + HORIZON)
    improved.advance(DECISION_ORIGIN + HORIZON)
    baseline_ongoing = [op for op in baseline.operations if op.station == 1 and op.started_at < DECISION_ORIGIN]
    improved_ongoing = [op for op in improved.operations if op.station == 1 and op.started_at < DECISION_ORIGIN]
    assert baseline_ongoing == improved_ongoing


def test_action_validation_exports_paired_realized_gains(tmp_path: Path):
    decisions = tmp_path / "decisions.csv"
    output = tmp_path / "out"
    write_decisions(decisions)
    report = run_action_validation(decisions, output)
    assert report["replications"] == 2
    assert report["generator_paired_actual_gain"]["n"] == 2
    assert len(report["by_delay"]) == 4
    assert report["interpretation"].startswith("Averaged single paired realized futures")
    exported = list(csv.DictReader((output / "paired-gains.csv").open(encoding="utf-8")))
    assert len(exported) == 8
    for seed in ("41", "42"):
        assert len({row["paired_actual_gain"] for row in exported if row["seed"] == seed}) == 1
    assert json.loads((output / "summary.json").read_text(encoding="utf-8")) == report


def test_rejects_mismatched_delay_rows_and_nondecision_origin(tmp_path: Path):
    decisions = tmp_path / "decisions.csv"
    write_decisions(decisions, origin=391)
    with pytest.raises(ValueError, match="Decision origin"):
        run_action_validation(decisions, tmp_path / "out")

    write_decisions(decisions)
    rows = list(csv.DictReader(decisions.open(encoding="utf-8")))
    with decisions.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows[:-1])
    with pytest.raises(ValueError, match="every expected delay"):
        run_action_validation(decisions, tmp_path / "out")


@pytest.mark.parametrize(("column", "value", "message"), [
    ("estimated_gain", "NaN", "finite gains"),
    ("reference_gain", "10.5", "identical across delays"),
])
def test_rejects_invalid_gain_references(tmp_path, column, value, message):
    decisions = tmp_path / "decisions.csv"
    write_decisions(decisions)
    with decisions.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    rows[0][column] = value
    with decisions.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match=message):
        run_action_validation(decisions, tmp_path / "out")
