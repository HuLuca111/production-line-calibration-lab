"""Hand-derived keyed-operation histories, independent of source summaries."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest

from line_calibration.keyed_replay import Event, as_of, load_events, clock_sensitivity
from line_calibration.keyed_replay_prepare import parse_trace, scalar

BASE = datetime(2023, 4, 28, tzinfo=timezone.utc)


def event(n, seconds, activity="a", transition="start", key="QR1"):
    return Event("trace", n, BASE + timedelta(seconds=seconds), key, activity,
                 "Turn", transition, "member.yaml", n * 10)


def test_concurrent_operations_are_keyed_and_cannot_erase_each_other():
    events = [event(1, 0, transition="key"), event(2, 1), event(3, 2, "b"),
              event(4, 3, transition="complete")]
    result = as_of([(e, e.time) for e in events], BASE + timedelta(seconds=4))
    assert result["QR1"]["active_activity_ids"] == ["b"]
    assert result["QR1"]["completed_activity_ids"] == ["a"]


def test_key_arrival_and_event_time_are_both_required():
    key, start = event(1, 0, transition="key"), event(2, 1)
    deliveries = [(key, BASE + timedelta(seconds=5)), (start, BASE)]
    assert as_of(deliveries, BASE + timedelta(seconds=2)) == {}
    assert as_of(deliveries, BASE + timedelta(seconds=5))["QR1"]["active_activity_ids"] == ["a"]
    assert as_of([(key, BASE), (event(3, 99), BASE)], BASE)["QR1"]["active_activity_ids"] == []


def test_late_start_does_not_undo_complete_and_duplicate_is_idempotent():
    key, start, end = event(1, 0, transition="key"), event(2, 1), event(3, 2, transition="complete")
    deliveries = [(key, BASE), (end, BASE + timedelta(seconds=2)),
                  (start, BASE + timedelta(seconds=3)), (end, BASE + timedelta(seconds=4))]
    assert as_of(deliveries, BASE + timedelta(seconds=4))["QR1"]["completed_activity_ids"] == ["a"]
    assert as_of(deliveries, BASE + timedelta(seconds=4))["QR1"]["active_activity_ids"] == []


def test_conflicting_identity_and_multiple_keys_fail():
    key = event(1, 0, transition="key")
    with pytest.raises(ValueError, match="Conflicting"):
        as_of([(key, BASE), (replace(key, key="other"), BASE)], BASE)
    with pytest.raises(ValueError, match="Multiple"):
        as_of([(key, BASE), (event(2, 0, transition="key", key="other"), BASE)], BASE)


def test_identical_times_and_names_never_join_distinct_production_runs():
    first = [event(1, 0, transition="key"), event(2, 1)]
    second = [replace(e, instance="trace2", key="QR2", source_member="second.yaml") for e in first]
    result = as_of([(e, e.time) for e in first + second], BASE + timedelta(seconds=2))
    assert set(result) == {"QR1", "QR2"}
    assert all(r["active_activity_ids"] == ["a"] for r in result.values())


def test_clock_sensitivity_uses_half_open_intervals_without_asserting_identity():
    observations = [{"dataset": "d", "station": "M", "event_time": BASE.isoformat()}]
    intervals = [{"dataset": "d", "station": "M", "start": BASE.isoformat(),
                  "end": (BASE + timedelta(seconds=1)).isoformat()}]
    result = clock_sensitivity(observations, intervals, (-1, 0, 1))
    assert [r["one_candidate"] for r in result] == [0, 1, 0]
    assert all(r["proven_workpiece_joins"] == 0 for r in result)
    ambiguous = clock_sensitivity(observations, intervals * 2, (0,))
    assert ambiguous[0]["multiple_candidates"] == 1


def test_parser_requires_explicit_key_and_earlier_key_time():
    header = "---\nlog:\n  trace:\n    cpee:instance: instance\n---\nevent:\n"
    fields = "  cpee:instance: instance\n  lifecycle:transition: start\n  cpee:activity_uuid: act\n  concept:name: Turn\n  time:timestamp: '2023-04-28T10:00:00+02:00'\n"
    with pytest.raises(ValueError, match="explicit QR"):
        parse_trace(header + fields, "m.yaml")


def test_attributed_extract_has_nine_run_keys_but_one_colliding_qr():
    root = Path(__file__).resolve().parents[1]
    events = load_events(root / "data/keyed")
    assert len({e.key for e in events if e.transition == "key"}) == 9
    assert len({e.instance for e in events}) == 9
    assert all(e.source_member.endswith(".xes.yaml") and e.source_line > 0 for e in events)
    manifest = json.loads((root / "data/keyed/manifest.json").read_text())
    assert all(b"\r\n" not in (root / "data/keyed" / name).read_bytes()
               for name in ("manifest.json", "events.jsonl", "source-documents.jsonl", "instance-links.jsonl"))
    assert manifest["license"] == "CC-BY-4.0"
    assert manifest["qr_counts"] == {"*268MFA466*TZHZE 000": 9}
    assert manifest["explicit_child_instance_links"] > 9
    links = list(map(json.loads, (root / "data/keyed/instance-links.jsonl").read_text().splitlines()))
    machine_links = [r for r in links if r.get("machine_queue")]
    assert len(machine_links) == len({r["machine_queue"] for r in machine_links}) == 9
    raw = {(r["source_member"], r["source_document"]): r
           for r in map(json.loads, (root / "data/keyed/source-documents.jsonl").read_text().splitlines())}
    for e in events:
        doc = raw[e.identity]
        assert doc["source_line"] == e.source_line
        assert scalar(doc["text"], "cpee:instance") == e.instance == e.key
        assert datetime.fromisoformat(scalar(doc["text"], "time:timestamp")) == e.time
        if e.transition != "key":
            assert scalar(doc["text"], "cpee:activity_uuid") == e.activity
