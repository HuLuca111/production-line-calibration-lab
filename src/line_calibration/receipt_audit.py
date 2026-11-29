"""Measure when public MTConnect observations actually reach a polling client."""
import argparse
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ENDPOINT = "https://demo.mtconnect.org/Mazak/current"
DEFAULT_INPUT = Path(__file__).resolve().parents[2] / "data/mtconnect/capture.json"
KINDS = {"Position", "Load", "RotaryVelocity", "SpindleSpeed", "PathFeedrate", "Execution"}


def utc(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError(f"Timestamp requires a timezone: {value}")
    return stamp.astimezone(timezone.utc)


def parse_current(body: bytes) -> tuple[str, str, list[dict]]:
    root = ElementTree.fromstring(body)
    header = root.find("{*}Header")
    if header is None or root.tag.split("}")[-1] != "MTConnectStreams":
        raise ValueError("Expected an MTConnectStreams document with a Header")
    created = utc(header.attrib["creationTime"]).isoformat()
    rows = []
    for device in root.findall(".//{*}DeviceStream"):
        for node in device.iter():
            kind = node.tag.split("}")[-1]
            if kind in KINDS:
                rows.append(dict(device=device.attrib["uuid"], item=node.attrib["dataItemId"],
                                 kind=kind, sequence=int(node.attrib["sequence"]),
                                 event_utc=utc(node.attrib["timestamp"]).isoformat(),
                                 value=(node.text or "").strip()))
    if not rows:
        raise ValueError("No retained telemetry items in the response")
    return header.attrib["instanceId"], created, rows


def capture(count: int, interval: float) -> dict:
    if count < 1 or not math.isfinite(interval) or interval < 0:
        raise ValueError("Use a positive poll count and a finite nonnegative interval")
    polls = []
    for index in range(count):
        if index:
            time.sleep(interval)
        started = datetime.now(timezone.utc)
        start_ns = time.monotonic_ns()
        request = Request(ENDPOINT, headers={"Accept": "application/xml", "Cache-Control": "no-cache",
                                            "User-Agent": "production-line-calibration-lab/receipt-audit"})
        with urlopen(request, timeout=15) as reply:
            body = reply.read()
            received = datetime.now(timezone.utc)
            elapsed = (time.monotonic_ns() - start_ns) / 1e6
            http_date = reply.headers.get("Date")
        instance, created, observations = parse_current(body)
        polls.append(dict(poll=index + 1, instance_id=instance, request_utc=started.isoformat(),
                          received_utc=received.isoformat(), request_elapsed_ms=elapsed,
                          created_utc=created, http_date=http_date, body_bytes=len(body),
                          body_sha256=hashlib.sha256(body).hexdigest(), observations=observations))
    return dict(endpoint=ENDPOINT, retained_kinds=sorted(KINDS), interval_after_read_s=interval, polls=polls)


def _ordered(polls: list[dict]) -> list[dict]:
    return sorted(polls, key=lambda poll: utc(poll["received_utc"]))


def _remember(seen: dict, instance: str, row: dict) -> None:
    key = instance, row["sequence"]
    previous = seen.setdefault(key, row)
    if previous != row:
        raise ValueError(f"Conflicting payload for agent instance and sequence {key}")


def as_of(polls: list[dict], decision: datetime, *, event_cutoff: datetime | None = None) -> dict[tuple[str, str], dict]:
    """Latest eligible agent sequence at local receipt cutoff, optionally capped by event time."""
    if decision.utcoffset() is None or (event_cutoff is not None and event_cutoff.utcoffset() is None):
        raise ValueError("Decision and event cutoffs require timezones")
    state, seen = {}, {}
    instance = None
    for poll in _ordered(polls):
        if utc(poll["received_utc"]) > decision:
            break
        if poll["instance_id"] != instance:
            state.clear()
            instance = poll["instance_id"]
        for row in poll["observations"]:
            _remember(seen, instance, row)
            key = row["device"], row["item"]
            event = utc(row["event_utc"])
            if event_cutoff is None or event <= event_cutoff:
                if key not in state or row["sequence"] > state[key]["sequence"]:
                    state[key] = row
    return state


def _summary(values: list[float]) -> dict:
    if not values:
        return dict(n=0, minimum=None, median=None, p90=None, maximum=None, negative=0)
    ordered = sorted(values)
    return dict(n=len(values), minimum=ordered[0], median=median(ordered),
                p90=ordered[math.ceil(.9 * len(ordered)) - 1], maximum=ordered[-1],
                negative=sum(x < 0 for x in ordered))


def analyze(polls: list[dict]) -> dict:
    if not polls:
        raise ValueError("A capture needs at least one poll")
    unique, latest = {}, {}
    elapsed, publication_age, change_age, observations = [], [], [], 0
    lower_offsets, upper_offsets = [], []
    repeated, regressions = 0, 0
    for poll in _ordered(polls):
        instance = poll["instance_id"]
        received = utc(poll["received_utc"])
        elapsed.append(poll["request_elapsed_ms"])
        created = utc(poll["created_utc"])
        sent = utc(poll["request_utc"])
        publication_age.append((received - created).total_seconds())
        lower_offsets.append((created - received).total_seconds())
        upper_offsets.append((created - sent).total_seconds())
        for row in poll["observations"]:
            observations += 1
            identity = instance, row["sequence"]
            known = identity in unique
            _remember(unique, instance, row)
            series = instance, row["device"], row["item"]
            if known:
                repeated += 1
            elif series in latest:
                if row["sequence"] < latest[series]:
                    regressions += 1
                change_age.append((received - utc(row["event_utc"])).total_seconds())
            latest[series] = max(row["sequence"], latest.get(series, row["sequence"]))
    lower, upper = max(lower_offsets), min(upper_offsets)
    return dict(polls=len(polls), selected_item_observations=observations, unique_sequences=len(unique),
                initial_item_observations=len(latest), unchanged_item_observations=repeated,
                first_observed_changes=len(change_age), sequence_regressions=regressions,
                agent_instances=len({p["instance_id"] for p in polls}), request_elapsed_ms=_summary(elapsed),
                response_creation_to_client_s=_summary(publication_age),
                constant_agent_minus_client_offset_s=dict(lower=lower, upper=upper, compatible=lower <= upper),
                changed_observation_age_s=_summary(change_age))


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temporary:
        staged = Path(temporary) / "payload.json"
        staged.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
        staged.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    live = modes.add_parser("capture", help="Collect a new series from the public demonstration agent")
    live.add_argument("--polls", type=int, default=24)
    live.add_argument("--interval", type=float, default=2)
    live.add_argument("--out", type=Path, required=True)
    offline = modes.add_parser("analyze", help="Replay a saved acquisition without network access")
    offline.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    offline.add_argument("--out", type=Path, required=True)
    offline.add_argument("--as-of", help="UTC or offset-aware decision instant")
    offline.add_argument("--event-cutoff", help="Optional separate source-clock cutoff, used with --as-of")
    args = parser.parse_args()
    if args.mode == "capture":
        result = capture(args.polls, args.interval)
    else:
        document = json.loads(args.input.read_text(encoding="utf-8"))
        result = analyze(document["polls"])
        if args.event_cutoff and not args.as_of:
            parser.error("--event-cutoff requires --as-of")
        if args.as_of:
            result["as_of_utc"] = utc(args.as_of).isoformat()
            cutoff = utc(args.event_cutoff) if args.event_cutoff else None
            result["event_cutoff_utc"] = cutoff.isoformat() if cutoff else None
            result["visible_items"] = list(as_of(document["polls"], utc(args.as_of), event_cutoff=cutoff).values())
    write_json(args.out, result)


if __name__ == "__main__":
    main()
