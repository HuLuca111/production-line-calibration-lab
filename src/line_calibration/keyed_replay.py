"""Replay explicitly run-keyed physical production workflow evidence.

Lifecycle states are workflow states, not independently measured machine busy
states. Receipt times are imposed experiments, not historical network latency.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data/keyed"


@dataclass(frozen=True)
class Event:
    instance: str
    source_document: int
    time: datetime
    key: str
    activity: str
    name: str
    transition: str
    source_member: str
    source_line: int

    @property
    def identity(self) -> tuple[str, int]:
        return self.source_member, self.source_document


def load_events(directory: Path = DEFAULT_DATA) -> list[Event]:
    """Load a hash-verified derivative; retain coordinates in original members."""
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    for filename, expected in manifest["extract_sha256"].items():
        if hashlib.sha256((directory / filename).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Extract SHA-256 mismatch: {filename}")
    records = [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    return [Event(**{**r, "time": datetime.fromisoformat(r["time"])}) for r in records]


def as_of(deliveries: list[tuple[Event, datetime]], decision: datetime) -> dict[str, dict]:
    """Reconstruct each observed production run's concurrent activity states.

    Exact instance identity joins events to run initialization; time never joins
    two identities. Both key initialization and lifecycle events must be visible.
    """
    visible: dict[tuple[str, int], Event] = {}
    for event, receipt in deliveries:
        if receipt > decision or event.time > decision:
            continue
        if event.identity in visible and visible[event.identity] != event:
            raise ValueError(f"Conflicting event identity: {event.identity}")
        visible[event.identity] = event
    keys: dict[str, str] = {}
    for event in visible.values():
        if event.transition == "key":
            if event.instance in keys and keys[event.instance] != event.key:
                raise ValueError(f"Multiple run keys for instance {event.instance}")
            keys[event.instance] = event.key
    state: dict[str, dict[str, Event]] = {key: {} for key in keys.values()}
    for event in sorted(visible.values(), key=lambda e: (e.time, e.source_member, e.source_document)):
        if event.transition == "key" or event.instance not in keys:
            continue
        key = keys[event.instance]
        if key != event.key:
            raise ValueError("Event run key disagrees with explicit instance key")
        state[key][event.activity] = event
    return {key: {
        "active_activity_ids": sorted(a for a, e in tasks.items() if e.transition == "start"),
        "completed_activity_ids": sorted(a for a, e in tasks.items() if e.transition == "complete"),
        "evidence": [{**asdict(e), "time": e.time.isoformat()} for _, e in sorted(tasks.items())],
    } for key, tasks in sorted(state.items())}


def clock_sensitivity(observations: list[dict], intervals: list[dict], offsets=(-7200, -60, -5, 0, 5, 60, 7200)) -> list[dict]:
    """Shift normalized sensor time relative to workflow; only audit candidates."""
    parsed: dict[tuple[str, str], list[tuple[datetime, datetime]]] = {}
    for row in intervals:
        if row["station"]:
            parsed.setdefault((row["dataset"], row["station"]), []).append(
                (datetime.fromisoformat(row["start"]), datetime.fromisoformat(row["end"])))
    result = []
    for offset in offsets:
        counts = {"no_candidate": 0, "one_candidate": 0, "multiple_candidates": 0}
        for row in observations:
            when = datetime.fromisoformat(row["event_time"]) + timedelta(seconds=offset)
            matches = sum(start <= when < end for start, end in parsed.get((row["dataset"], row["station"]), []))
            counts["no_candidate" if matches == 0 else "one_candidate" if matches == 1 else "multiple_candidates"] += 1
        result.append({"sensor_shift_seconds": offset, "rows": len(observations), **counts,
                       "proven_workpiece_joins": 0})
    return result


def replay(events: list[Event], delays=(0, 5, 30)) -> dict:
    """Evaluate imposed delivery delay at every observed lifecycle decision time."""
    decisions = sorted({e.time for e in events if e.transition != "key"})
    snapshots, scenarios = [], []
    reference = {t: as_of([(e, e.time) for e in events], t) for t in decisions}
    for delay in delays:
        if delay < 0:
            raise ValueError("Delivery delays must be nonnegative")
        deliveries = [(e, e.time + timedelta(seconds=delay)) for e in events]
        comparisons, disagreements, unknown = 0, 0, 0
        for decision in decisions:
            state = as_of(deliveries, decision)
            for key, target in reference[decision].items():
                current = state.get(key)
                comparisons += 1
                unknown += current is None
                differs = current != target
                disagreements += differs
                evidence = current["evidence"] if current else []
                latest = max((datetime.fromisoformat(e["time"]) for e in evidence), default=None)
                snapshots.append({"delay_seconds": delay, "decision_time": decision.isoformat(),
                                  "production_run_id": key, "key_observed": current is not None,
                                  "workflow_state_differs": differs,
                                  "active_activity_ids": current["active_activity_ids"] if current else None,
                                  "completed_activity_ids": current["completed_activity_ids"] if current else None,
                                  "evidence_document_numbers": [e["source_document"] for e in evidence],
                                  "latest_event_time": latest.isoformat() if latest else None,
                                  "latest_imposed_receipt_time": (latest + timedelta(seconds=delay)).isoformat() if latest else None})
        scenarios.append({"delay_seconds": delay, "key_decisions": comparisons,
                          "unknown_key_decisions": unknown, "workflow_state_disagreements": disagreements})
    return {"summary": {"source": "https://zenodo.org/records/7958478", "production_runs": len({e.key for e in events}),
                        "events_including_key_initializations": len(events), "decision_times": len(decisions),
                        "receipt_times": "imposed synthetic, not onsite latency",
                        "state_semantics": "workflow activity start/done, not physical completion or scanner validation",
                        "scenarios": scenarios}, "snapshots": snapshots}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, default=ROOT / "results/keyed-replay")
    args = parser.parse_args()
    result = replay(load_events(args.data))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "keyed-summary.json").write_text(json.dumps(result["summary"], indent=2) + "\n", encoding="utf-8", newline="\n")
    (args.out / "keyed-snapshots.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in result["snapshots"]), encoding="utf-8", newline="\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
