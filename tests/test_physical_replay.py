"""Hand-derived checks for physical station replay and late arrival handling."""

from datetime import datetime, timedelta, timezone
import csv
import json
import runpy
import os
import subprocess
import sys

import pytest

from line_calibration.physical_replay import (
    Observation, Delivery, as_of, audit_deliveries, load_observations,
    normalize_sensor, replay, write_outputs, DEFAULT_DATA,
)


BASE = datetime(2022, 7, 20, tzinfo=timezone.utc)


def observation(row, second, motor, station="MM_1"):
    return Observation("fixture", row, BASE + timedelta(seconds=second), station, motor, "", "")


def test_delayed_newer_and_future_events_cannot_leak_or_roll_back_state():
    old = observation(1, 0, 0)
    newer = observation(2, 2, 1)
    future = observation(3, 99, 0)
    arrivals = [Delivery(newer, BASE + timedelta(seconds=3)),
                Delivery(old, BASE + timedelta(seconds=4)), Delivery(future, BASE)]
    assert as_of(arrivals, BASE + timedelta(seconds=2)) == {}
    assert as_of(arrivals, BASE + timedelta(seconds=4))["MM_1"] == newer
    assert as_of(arrivals, BASE + timedelta(seconds=100))["MM_1"] == future


def test_duplicate_out_of_order_and_late_are_counted_without_duplicate_weight():
    first, second = observation(1, 0, 0), observation(2, 2, 1)
    arrivals = [Delivery(second, BASE + timedelta(seconds=2)),
                Delivery(first, BASE + timedelta(seconds=5)),
                Delivery(second, BASE + timedelta(seconds=6))]
    assert audit_deliveries(arrivals, late_seconds=1) == {
        "deliveries": 3, "unique_observations": 2, "duplicate_deliveries": 1,
        "out_of_order_unique": 1, "late_unique": 1,
    }
    assert as_of(arrivals, BASE + timedelta(seconds=7))["MM_1"] == second


def test_motor_evidence_is_not_mislabeled_as_job_busy_and_missing_stays_unknown():
    raw = {"measurement": "MM_1", "tags": {"station": "MM_1"},
           "time": "2022-07-20T16:53:08.57Z", "fields": {"m1_speed": 0, "m2_speed": -5}}
    obs = normalize_sensor(raw, "2022", 2)
    assert obs.motor_active == 1
    assert obs.time.isoformat() == "2022-07-20T16:53:08.570000+00:00"
    assert normalize_sensor({**raw, "fields": {}}, "2022", 3).motor_active is None
    assert obs.current_task == ""


def test_replay_known_hand_rows_reports_unknown_and_stale_without_zero_fill():
    rows = [observation(1, 0, 0), observation(2, 2, 1)]
    result = replay(rows, delays=(0, 3), step_seconds=2, freshness_seconds=1)
    delayed = [r for r in result["snapshots"] if r["delay_seconds"] == 3]
    assert [(r["decision_time"], r["observed_motor_active"], r["fresh"])
            for r in delayed] == [(BASE.isoformat(), None, False),
                                 ((BASE + timedelta(seconds=2)).isoformat(), None, False)]
    direct = [r for r in result["snapshots"] if r["delay_seconds"] == 0]
    assert [r["observed_motor_active"] for r in direct] == [0, 1]
    assert [r["received_time"] for r in direct] == [BASE.isoformat(), (BASE + timedelta(seconds=2)).isoformat()]
    assert all(r["received_time"] is None for r in delayed)


def test_conflicting_duplicate_identity_is_rejected():
    with pytest.raises(ValueError, match="Conflicting"):
        as_of([Delivery(observation(1, 0, 0), BASE),
               Delivery(observation(1, 0, 1), BASE)], BASE)


def test_future_conflicting_delivery_cannot_invalidate_historical_state():
    original, conflicting = observation(1, 0, 0), observation(1, 0, 1)
    arrivals = [Delivery(original, BASE),
                Delivery(conflicting, BASE + timedelta(seconds=10))]
    assert as_of(arrivals, BASE - timedelta(seconds=1)) == {}
    assert as_of(arrivals, BASE + timedelta(seconds=9))["MM_1"] == original
    with pytest.raises(ValueError, match="Conflicting"):
        as_of(arrivals, BASE + timedelta(seconds=10))


def test_malformed_source_timestamps_are_audited_without_inventing_times(tmp_path):
    prepare = runpy.run_path(str(DEFAULT_DATA.parents[1] / "scripts/prepare_stgallen.py"))
    source = tmp_path / "sensor.jsonl"
    source.write_text('{"station":"MM_1","timestamp":"2023-04-11 10:5"}\n'
                      '{"station":"MM_1","timestamp":"2023-04-11 10:50:01.00","m1_speed":1}\n')
    rows, rejected = prepare["read_sensor"](source, "2024")
    assert len(rows) == 1 and rows[0].source_row == 2
    assert rejected[0]["source_row"] == 1
    assert "isoformat" in rejected[0]["reason"]


def test_workflow_station_mapping_reads_explicit_connector_machine(tmp_path):
    prepare = runpy.run_path(str(DEFAULT_DATA.parents[1] / "scripts/prepare_stgallen.py"))
    xml = ('<definitions xmlns="http://www.omg.org/spec/BPMN/20100524/MODEL">'
           '<serviceTask id="Activity_0kh9pn6"><extensionElements>'
           '<url>http://localhost/mm/mill?machine=mm_1&amp;time=1</url>'
           '</extensionElements></serviceTask></definitions>')
    for name in ("production_process.bpmn", "storage_process.bpmn"):
        (tmp_path / name).write_text(xml)
    assert prepare["lane_map"](tmp_path) == {"Activity_0kh9pn6": "MM_1"}


def test_pinned_offline_rows_and_cli_outputs(tmp_path):
    rows = load_observations(DEFAULT_DATA / "observations.csv")
    # Original UTF-16 cps_log.txt source line 2, inspected before extraction.
    hand = next(r for r in rows if r.dataset == "2022" and r.source_row == 2)
    assert hand.station == "MM_1"
    assert hand.time.isoformat() == "2022-07-20T16:53:08.570000+00:00"
    assert hand.motor_active == 0
    train = next(r for r in rows if r.dataset == "2024-train" and r.source_row == 1)
    test = next(r for r in rows if r.dataset == "2024-test" and r.source_row == 1)
    assert (train.time.isoformat(), train.station, train.motor_active, train.current_state) == (
        "2023-04-11T07:57:48.720000+00:00", "MM_1", 0, "ready")
    assert (test.time.isoformat(), test.station, test.motor_active, test.current_state) == (
        "2023-04-11T08:34:55.890000+00:00", "MM_1", 0, "ready")
    result = replay([r for r in rows if r.dataset == "2022"], delays=(0, 2))
    write_outputs(result, tmp_path)
    assert json.loads((tmp_path / "physical_summary.json").read_text())["observations"] == 5515
    assert list(csv.DictReader((tmp_path / "physical_snapshots.csv").open()))


def test_public_cli_runs_offline_for_all_three_source_recordings(tmp_path):
    root = DEFAULT_DATA.parents[1]
    completed = subprocess.run([sys.executable, "-m", "line_calibration.physical_replay", "--out", str(tmp_path),
                                "--step-seconds", "60"], cwd=root,
                               env={**os.environ, "PYTHONPATH": str(root / "src")},
                               text=True, capture_output=True, check=True)
    assert "2024-test: 1267 observations" in completed.stdout
    summary = json.loads((tmp_path / "2022/physical_summary.json").read_text())
    assert summary["scenarios"][1]["arrival_audit"]["duplicate_deliveries"] == 54
