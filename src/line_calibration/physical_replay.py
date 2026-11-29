"""Point-in-time station evidence replay from the physical St.Gallen factory.

Sensor event times are observed. Arrival times in this experiment are imposed;
neither event order in an exported file nor a motor flag proves a job identity.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "data/stgallen"


@dataclass(frozen=True)
class Observation:
    """A station sample, retaining its source line and separate task evidence."""

    dataset: str
    source_row: int
    time: datetime
    station: str
    motor_active: int | None
    current_state: str
    current_task: str

    @property
    def identity(self) -> tuple[str, int]:
        return self.dataset, self.source_row


@dataclass(frozen=True)
class Delivery:
    """One imposed delivery; duplicates retain the original observation ID."""

    observation: Observation
    received: datetime


def normalize_sensor(raw: dict, dataset: str, source_row: int) -> Observation:
    """Normalize source fields without turning motor evidence into busy state.

    2024 sensor timestamps omit offsets. The declared alignment assumption is
    UTC+02:00 for the April 11 recording, matching workflow export wall time.
    """
    fields = raw.get("fields", raw)
    when = datetime.fromisoformat(raw.get("time", raw.get("timestamp", "")).replace("Z", "+00:00"))
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone(timedelta(hours=2)))
    speeds = [float(v) for k, v in fields.items() if k.startswith("m") and k.endswith("_speed")]
    return Observation(dataset, source_row, when.astimezone(timezone.utc),
                       raw.get("station", raw.get("measurement", "")),
                       int(any(v != 0 for v in speeds)) if speeds else None,
                       str(fields.get("current_state", "")), str(fields.get("current_task", "")))


def load_observations(path: Path) -> list[Observation]:
    """Load normalized samples; verify the registered default extract hash."""
    if path.resolve() == (DEFAULT_DATA / "observations.csv").resolve():
        manifest = json.loads((DEFAULT_DATA / "manifest.json").read_text(encoding="utf-8"))
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest["extract_sha256"]:
            raise ValueError("Offline extract SHA-256 mismatch; regenerate from pinned sources")
    with path.open(encoding="utf-8", newline="") as handle:
        return [Observation(r["dataset"], int(r["source_row"]), datetime.fromisoformat(r["event_time"]),
                            r["station"], int(r["motor_active"]) if r["motor_active"] else None,
                            r["current_state"], r["current_task"]) for r in csv.DictReader(handle)]


def _deduplicate(deliveries: list[Delivery]) -> list[Delivery]:
    seen: dict[tuple[str, int], Observation] = {}
    unique = []
    for delivery in sorted(deliveries, key=lambda d: (d.received, d.observation.identity)):
        key = delivery.observation.identity
        if key in seen:
            if seen[key] != delivery.observation:
                raise ValueError(f"Conflicting observation identity {key}")
            continue
        seen[key] = delivery.observation
        unique.append(delivery)
    return unique


def as_of(deliveries: list[Delivery], decision: datetime) -> dict[str, Observation]:
    """Latest event per station with both event and receipt at/before decision.

    Late older events never replace newer station evidence. Equal-time ties use
    source line order, a deterministic convention rather than known causality.
    Identity conflicts are checked only among deliveries received by decision.
    """
    state: dict[str, Observation] = {}
    received = [d for d in deliveries if d.received <= decision]
    for delivery in _deduplicate(received):
        obs = delivery.observation
        if obs.time <= decision:
            previous = state.get(obs.station)
            if previous is None or (obs.time, obs.source_row) > (previous.time, previous.source_row):
                state[obs.station] = obs
    return state


def audit_deliveries(deliveries: list[Delivery], late_seconds: float = 1) -> dict:
    """Count delivery anomalies separately from physical sensor evidence."""
    unique = _deduplicate(deliveries)
    latest: dict[str, datetime] = {}
    disorder = 0
    for delivery in unique:
        obs = delivery.observation
        if obs.station in latest and obs.time < latest[obs.station]:
            disorder += 1
        latest[obs.station] = max(latest.get(obs.station, obs.time), obs.time)
    return {"deliveries": len(deliveries), "unique_observations": len(unique),
            "duplicate_deliveries": len(deliveries) - len(unique),
            "out_of_order_unique": disorder,
            "late_unique": sum((d.received - d.observation.time).total_seconds() > late_seconds for d in unique)}


def replay(observations: list[Observation], delays: tuple[int, ...] = (0, 2, 10),
           step_seconds: int = 5, freshness_seconds: float = 5) -> dict:
    """Replay a single recording at fixed decisions under synthetic latency.

    Every 17th source row incurs an extra ten seconds and every 101st row is
    redelivered one second later. These are synthetic transport stressors.
    A pure zero-delay baseline is retained to measure state availability loss.
    """
    if not observations or step_seconds <= 0 or freshness_seconds < 0 or any(d < 0 for d in delays):
        raise ValueError("Require observations, positive step, and nonnegative delays/freshness")
    if len({r.dataset for r in observations}) != 1:
        raise ValueError("Replay each source recording separately")
    stations = sorted({r.station for r in observations})
    start, end = min(r.time for r in observations), max(r.time for r in observations)
    baseline = [Delivery(r, r.time) for r in observations]
    decisions = []
    decision = start
    while decision <= end:
        decisions.append(decision)
        decision += timedelta(seconds=step_seconds)
    references = {t: as_of(baseline, t) for t in decisions}
    snapshots, scenarios = [], []
    for delay in delays:
        deliveries = []
        for obs in observations:
            # Delay zero is the idealized observed-event-time reference.
            extra = 10 if delay and obs.source_row % 17 == 0 else 0
            delivery = Delivery(obs, obs.time + timedelta(seconds=delay + extra))
            deliveries.append(delivery)
            if delay and obs.source_row % 101 == 0:
                deliveries.append(Delivery(obs, delivery.received + timedelta(seconds=1)))
        first_receipts = {d.observation.identity: d.received for d in _deduplicate(deliveries)}
        counts = {"station_decisions": 0, "unknown_station_state": 0,
                  "stale_station_state": 0, "motor_state_disagreements": 0,
                  "comparable_motor_states": 0, "behind_reference_event": 0}
        for decision in decisions:
            state = as_of(deliveries, decision)
            for station in stations:
                current, reference = state.get(station), references[decision].get(station)
                age = (decision - current.time).total_seconds() if current else None
                fresh = age is not None and age <= freshness_seconds
                counts["station_decisions"] += 1
                counts["unknown_station_state"] += current is None
                counts["stale_station_state"] += current is not None and not fresh
                counts["behind_reference_event"] += reference is not None and (
                    current is None or current.identity != reference.identity)
                if current and reference and current.motor_active is not None and reference.motor_active is not None:
                    counts["comparable_motor_states"] += 1
                    counts["motor_state_disagreements"] += current.motor_active != reference.motor_active
                snapshots.append({"dataset": observations[0].dataset, "delay_seconds": delay,
                                  "decision_time": decision.isoformat(), "station": station,
                                  "source_row": current.source_row if current else None,
                                  "event_time": current.time.isoformat() if current else None,
                                  "received_time": first_receipts[current.identity].isoformat() if current else None,
                                  "age_seconds": age, "fresh": fresh,
                                  "observed_motor_active": current.motor_active if current else None,
                                  "observed_controller_state": current.current_state if current else None,
                                  "observed_task_label": current.current_task if current else None})
        scenarios.append({"delay_seconds": delay, **counts, "arrival_audit": audit_deliveries(deliveries)})
    return {"summary": {"dataset": observations[0].dataset, "observations": len(observations),
                        "stations": stations, "start": start.isoformat(), "end": end.isoformat(),
                        "decision_step_seconds": step_seconds, "freshness_seconds": freshness_seconds,
                        "arrival_times": "imposed synthetic; not observed network latency",
                        "scenarios": scenarios}, "snapshots": snapshots}


def write_outputs(result: dict, destination: Path) -> None:
    """Write independently inspectable replay summary and decision rows."""
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "physical_summary.json").write_text(json.dumps(result["summary"], indent=2) + "\n", encoding="utf-8")
    with (destination / "physical_snapshots.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(result["snapshots"][0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(result["snapshots"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATA / "observations.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "results/physical-replay")
    parser.add_argument("--step-seconds", type=int, default=5)
    args = parser.parse_args()
    observations = load_observations(args.input)
    for dataset in sorted({r.dataset for r in observations}):
        result = replay([r for r in observations if r.dataset == dataset], step_seconds=args.step_seconds)
        write_outputs(result, args.out / dataset)
        print(f"{dataset}: {result['summary']['observations']} observations -> {args.out / dataset}")


if __name__ == "__main__":
    main()
