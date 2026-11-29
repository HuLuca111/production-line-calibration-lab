"""Offline integrity audit for the NIST baseline workcell PartData.csv."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


DEFAULT_DATA = Path(__file__).resolve().parents[1] / "data" / "part-serials" / "PartData.csv"
PLC_EVENTS = (
    "PartAdded",
    "PickFromInputAssigned",
    "InputPartPicked",
    "InputPartPlaced",
    "PlaceInWFComplete",
    "TaskAssigned",
    "TaskActionStart",
    "TaskActionComplete",
    "TaskComplete",
    "PickFromWFAssigned",
    "OutputPartPicked",
    "PutputPartPlaced",  # spelling is preserved as published in the CSV header
    "PlaceInOutputComplete",
    "PartRemoved",
)
ROBOT_TIMES = ("UR3TimePartAdded", "UR5TimePartAdded")
REQUIRED_COLUMNS = {"Part Number", "Complete", *PLC_EVENTS, *ROBOT_TIMES}


def audit_csv(path: Path) -> dict[str, Any]:
    """Read source rows and report key uniqueness, completeness, and ordering checks."""
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("CSV has no header")
        missing = sorted(REQUIRED_COLUMNS - set(reader.fieldnames))
        if missing:
            raise ValueError(f"CSV is missing required columns: {', '.join(missing)}")
        rows = list(reader)

    if not rows:
        raise ValueError("CSV has no data rows")

    identifiers: list[str] = []
    rows_by_id: dict[str, list[tuple[str, ...]]] = defaultdict(list)
    complete_counts: Counter[str] = Counter()
    empty_counts: Counter[str] = Counter()
    zero_counts: Counter[str] = Counter()
    negative_counts: Counter[str] = Counter()
    decreasing_rows: list[str] = []
    invalid_ids: list[int] = []
    invalid_complete: list[int] = []

    for index, row in enumerate(rows, start=2):
        identifier = (row.get("Part Number") or "").strip()
        if not identifier:
            invalid_ids.append(index)
        identifiers.append(identifier)
        rows_by_id[identifier].append(tuple((row.get(name) or "").strip() for name in reader.fieldnames))

        complete = (row.get("Complete") or "").strip().upper()
        if complete not in {"TRUE", "FALSE"}:
            invalid_complete.append(index)
        else:
            complete_counts[complete] += 1

        event_values: list[int] = []
        for name in PLC_EVENTS:
            value = (row.get(name) or "").strip()
            if not value:
                empty_counts[name] += 1
                continue
            try:
                parsed = int(value)
            except ValueError as error:
                raise ValueError(f"row {index}, {name} is not an integer timestamp") from error
            if parsed == 0:
                zero_counts[name] += 1
            elif parsed < 0:
                negative_counts[name] += 1
            event_values.append(parsed)
        if len(event_values) == len(PLC_EVENTS) and any(
            right < left for left, right in zip(event_values, event_values[1:])
        ):
            decreasing_rows.append(identifier)

        for name in ROBOT_TIMES:
            value = (row.get(name) or "").strip()
            if not value:
                empty_counts[name] += 1
            elif int(value) == 0:
                zero_counts[name] += 1
            elif int(value) < 0:
                negative_counts[name] += 1

    duplicate_ids = {key: len(value) for key, value in rows_by_id.items() if key and len(value) > 1}
    identical_duplicate_ids = sum(
        1 for key, value in rows_by_id.items() if key and len(value) > 1 and len(set(value)) == 1
    )
    conflicting_duplicate_ids = sum(
        1 for key, value in rows_by_id.items() if key and len(value) > 1 and len(set(value)) > 1
    )
    distinct_ids = len(set(identifier for identifier in identifiers if identifier))

    numeric_ids: list[int] = []
    for identifier in identifiers:
        if identifier:
            try:
                numeric_ids.append(int(identifier))
            except ValueError:
                pass

    return {
        "input_file": path.name,
        "input_sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper(),
        "row_count": len(rows),
        "identifier_field": "Part Number",
        "distinct_identifier_count": distinct_ids,
        "duplicate_identifier_count": len(duplicate_ids),
        "identical_duplicate_identifier_groups": identical_duplicate_ids,
        "conflicting_duplicate_identifier_groups": conflicting_duplicate_ids,
        "identifier_collisions": duplicate_ids,
        "identifier_blank_rows": len(invalid_ids),
        "numeric_identifier_min": min(numeric_ids) if numeric_ids else None,
        "numeric_identifier_max": max(numeric_ids) if numeric_ids else None,
        "complete_counts": dict(sorted(complete_counts.items())),
        "invalid_complete_rows": invalid_complete,
        "plc_event_columns": list(PLC_EVENTS),
        "robot_time_columns": list(ROBOT_TIMES),
        "blank_timestamp_cells": dict(sorted(empty_counts.items())),
        "zero_timestamp_cells": dict(sorted(zero_counts.items())),
        "negative_timestamp_cells": dict(sorted(negative_counts.items())),
        "rows_with_decreasing_plc_event_times": decreasing_rows,
        "cross_batch_collisions": None,
        "cross_batch_collision_note": "Only one baseline collection is included; cross-batch uniqueness cannot be assessed.",
        "checks_pass": not (
            invalid_ids
            or invalid_complete
            or duplicate_ids
            or empty_counts
            or zero_counts
            or negative_counts
            or decreasing_rows
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATA, help="PartData.csv path")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args()
    result = audit_csv(args.input)
    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
