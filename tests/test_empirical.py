"""Checks for temporal isolation and missingness in the external hourly replay."""

from datetime import datetime, timedelta
import csv
import hashlib
import json
import sys

import pytest

from line_calibration.empirical import (
    HourlyRecord,
    extract_workbook,
    load_records,
    predict,
    replay,
    write_outputs,
)


BASE = datetime(2022, 7, 22)


def record(hour, value):
    return HourlyRecord(BASE + timedelta(hours=hour), value)


def test_current_interval_and_future_values_are_never_visible():
    history = [record(0, 10), record(1, 90), record(2, 999)]
    assert predict(history, BASE + timedelta(hours=1), delay_hours=0, window=1) == 10
    assert predict(history, BASE + timedelta(hours=1), delay_hours=1, window=1) == 0
    assert predict(history, BASE + timedelta(hours=2), delay_hours=1, window=1) == 10


def test_rolling_mean_uses_observed_hours_without_zero_imputation():
    history = [record(0, 10), record(3, 30), record(4, 0)]
    assert predict(history, BASE + timedelta(hours=4), delay_hours=0, window=2) == 20
    assert predict(history, BASE + timedelta(hours=5), delay_hours=0, window=2) == 15


def test_missing_targets_stay_unknown_and_recorded_zeros_are_scored():
    result = replay([record(0, 10), record(2, 0)], BASE, BASE + timedelta(hours=4), BASE)
    assert len(result["calendar"]) == 4
    assert [row["actual"] for row in result["calendar"]] == [10, None, 0, None]
    assert result["summary"]["test"]["recorded_targets"] == 2
    assert result["summary"]["test"]["recorded_zero_targets"] == 1
    assert result["summary"]["test"]["unknown_targets"] == 2


def test_test_outcomes_cannot_change_frozen_window_or_training_mean():
    training = [record(i, float(i % 3)) for i in range(48)]
    end_training = BASE + timedelta(hours=48)
    left = replay(training + [record(48, 1)], BASE, BASE + timedelta(hours=50), end_training)
    right = replay(training + [record(48, 1e9)], BASE, BASE + timedelta(hours=50), end_training)
    assert left["summary"]["calibration"] == right["summary"]["calibration"]
    assert left["calendar"][48] == {**right["calendar"][48], "actual": 1}


def test_shared_calibration_excludes_labels_still_under_longest_embargo():
    records = [record(0, 10), record(23, 30), record(24, 10000)]
    result = replay(records, BASE, BASE + timedelta(hours=49), BASE + timedelta(hours=48))
    assert result["summary"]["calibration"]["training_records"] == 2
    assert result["summary"]["calibration"]["frozen_training_mean"] == 20


def test_replay_retains_daily_blocks_for_paired_comparison():
    result = replay([record(0, 1), record(24, 2)], BASE, BASE + timedelta(hours=48), BASE)
    assert {row["date"] for row in result["daily_scores"]} == {"2022-07-22", "2022-07-23"}
    assert len(result["summary"]["test"]["models"]) == 12


@pytest.mark.parametrize("records", [[record(0, 1), record(0, 2)], [record(0, -1)], [record(0, float("nan"))]])
def test_invalid_hourly_records_are_rejected(records):
    with pytest.raises(ValueError):
        replay(records, BASE, BASE + timedelta(hours=1), BASE)


def test_processed_csv_roundtrip_and_full_output(tmp_path):
    source = tmp_path / "hourly.csv"
    source.write_text("interval_start,production_gallons\n2022-07-22T00:00:00,10\n2022-07-22T02:00:00,0\n", encoding="utf-8")
    records = load_records(source)
    result = replay(records, BASE, BASE + timedelta(hours=4), BASE)
    write_outputs(result, tmp_path / "out")
    rows = list(csv.DictReader((tmp_path / "out" / "empirical_calendar.csv").open()))
    assert rows[1]["actual"] == ""
    assert rows[2]["actual"] == "0.0"
    assert (tmp_path / "out" / "empirical_summary.json").is_file()
    assert (tmp_path / "out" / "empirical_daily_scores.csv").is_file()


def test_workbook_extraction_requires_pinned_archive(tmp_path):
    source = tmp_path / "fake.xlsx"
    source.write_bytes(b"not the registered dataset")
    with pytest.raises(ValueError, match="SHA-256"):
        extract_workbook(source, tmp_path / "hourly.csv")


def test_custom_records_do_not_inherit_the_zenodo_source_identity(tmp_path):
    result = replay([record(0, 1)], BASE, BASE + timedelta(hours=2), BASE)
    dataset = result["summary"]["dataset"]
    assert dataset["provenance_status"] == "unverified_custom_records"
    assert "doi" not in dataset
    assert "source_sha256" not in dataset
    assert len(dataset["normalized_records_sha256"]) == 64
    write_outputs(result, tmp_path)
    report = (tmp_path / "empirical_report.md").read_text(encoding="utf-8")
    assert "Custom hourly records" in report
    assert "10.5281/zenodo.18146866" not in report


def test_cli_default_preserves_evidence_and_reports_actual_custom_input_hash(tmp_path, monkeypatch, capsys):
    from line_calibration.empirical import main

    source = tmp_path / "custom.csv"
    source.write_text("interval_start,production_gallons\n2022-07-22T00:00:00,10\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["empirical", "--input", str(source)])
    main()
    stdout = capsys.readouterr().out
    assert len(stdout.splitlines()) == 1
    assert "results" in stdout
    summary = json.loads((tmp_path / "results/empirical/empirical_summary.json").read_text())
    assert summary["input_file"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert summary["dataset"]["provenance_status"] == "unverified_custom_records"


def test_downloaded_source_extracts_identical_committed_csv(tmp_path):
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    source = root / "docs/evidence/empirical/production_raw.xlsx"
    if not source.exists():
        pytest.skip("optional pinned source workbook is not stored in the repository")
    output = tmp_path / "hourly.csv"
    extract_workbook(source, output)
    assert output.read_bytes() == (root / "docs/evidence/empirical/hourly_production.csv").read_bytes()
