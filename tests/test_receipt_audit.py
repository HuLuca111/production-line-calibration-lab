from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json

import pytest

from line_calibration.receipt_audit import DEFAULT_INPUT, analyze, as_of, parse_current

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_published_receipt_summary_replays_from_frozen_acquisition():
    payload = DEFAULT_INPUT.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == "078482a5e74a6ebd755e5106dcd16974856c4e880d636bb5e277bbd0ad833713"
    result = analyze(json.loads(payload)["polls"])
    summary = DEFAULT_INPUT.parents[2] / "docs/evidence/receipts/summary.json"
    assert result == json.loads(summary.read_text(encoding="utf-8"))
    assert result["selected_item_observations"] == 360


def clock(seconds):
    return (BASE + timedelta(seconds=seconds)).isoformat()


def poll(instance, seq, event_s, received_s):
    return {"instance_id": instance, "created_utc": clock(received_s - .5),
            "received_utc": clock(received_s), "request_utc": clock(received_s - 1),
            "request_elapsed_ms": 1000.0,
            "observations": [{"device": "Mazak", "item": "x", "kind": "Position",
                              "sequence": seq, "event_utc": clock(event_s), "value": "1.0"}]}


def test_only_received_records_visible_and_old_session_expires():
    polls = [poll("A", 30, 0, 2), poll("A", 31, 2, 4), poll("B", 1, 6, 8)]
    assert as_of(polls, BASE) == {}
    assert as_of(polls, BASE + timedelta(seconds=3))[("Mazak", "x")]["sequence"] == 30
    assert as_of(polls, BASE + timedelta(seconds=4))[("Mazak", "x")]["sequence"] == 31
    assert as_of(polls, BASE + timedelta(seconds=8))[("Mazak", "x")]["sequence"] == 1


def test_poll_repetition_is_not_a_new_measurement_and_clock_skew_is_retained():
    one = poll("A", 30, -100, 1)
    repeated = poll("A", 30, -100, 2)
    changed = poll("A", 31, 5, 4)
    result = analyze([one, repeated, changed, poll("B", 1, 5, 8)])
    assert result["first_observed_changes"] == 1
    assert result["unchanged_item_observations"] == 1
    assert result["changed_observation_age_s"]["negative"] == 1
    assert result["changed_observation_age_s"]["median"] == -1
    at = BASE + timedelta(seconds=4)
    assert as_of([one, repeated, changed], at)[("Mazak", "x")]["sequence"] == 31
    assert as_of([one, repeated, changed], at, event_cutoff=at)[("Mazak", "x")]["sequence"] == 30
    assert result["constant_agent_minus_client_offset_s"] == {"lower": -.5, "upper": .5, "compatible": True}


def test_a_future_conflict_cannot_invalidate_earlier_evidence():
    a = poll("A", 10, 0, 1)
    b = deepcopy(a)
    b["received_utc"] = clock(2)
    b["observations"][0]["value"] = "99"
    assert as_of([a, b], BASE + timedelta(seconds=1))[("Mazak", "x")]["value"] == "1.0"
    with pytest.raises(ValueError, match="Conflicting"):
        analyze([a, b])


def test_clock_rollback_preserves_newer_agent_sequence():
    earlier = poll("A", 30, 2, 3)
    clock_rolled_back = poll("A", 31, 1, 4)
    assert as_of([earlier, clock_rolled_back], BASE + timedelta(seconds=4))[("Mazak", "x")]["sequence"] == 31


def test_xml_preserves_only_observation_facts_and_rejects_naive_timestamps():
    xml = b'''<MTConnectStreams xmlns="urn:mtconnect.org:MTConnectStreams:2.8">
    <Header instanceId="5" creationTime="2026-01-01T00:00:01Z"/><Streams>
    <DeviceStream name="Mazak" uuid="machine"><ComponentStream><Samples>
    <Position dataItemId="X" sequence="1" timestamp="2026-01-01T00:00:00Z">2.4</Position>
    </Samples><Events><Program dataItemId="prg" sequence="2" timestamp="2026-01-01T00:00:00Z">private</Program></Events>
    </ComponentStream></DeviceStream></Streams></MTConnectStreams>'''
    instance, created, rows = parse_current(xml)
    assert instance == "5" and len(rows) == 1 and rows[0]["device"] == "machine"
    with pytest.raises(ValueError, match="timezone"):
        parse_current(xml.replace(b"00:00:00Z", b"00:00:00"))
