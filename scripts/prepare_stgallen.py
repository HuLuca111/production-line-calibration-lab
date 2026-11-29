"""Download pinned public sources, profile complete logs, reproduce offline data.

Run from repository root with PYTHONPATH=src, optionally pass --download.
Raw files remain ignored in data/stgallen/cache; only compact derivatives ship.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

from line_calibration.physical_replay import DEFAULT_DATA, normalize_sensor


SOURCES = {
    "2022": ("7440490", "1.0", {
        "cps_log.txt": "924631b17411c4061ec56599f546d76a2f11d0d601bb2aac58c4fd5813fa9e44",
        "wfms_log.txt": "b94e2629c23b255ae316c1cf7446607112ad7a06a01e8c4972735e9a71c239ff",
        "production_process.bpmn": "4371091fea77496755c612cde7f7b5ba13409bbf6484d422294d1e3d6474bfc3",
        "storage_process.bpmn": "916103186413cde0ded73c9ab6b9b02acb6cf796d4b32db25b71f5e5c3c472a7",
    }),
    "2024": ("14441997", "v1", {
        "test_tenhertz_log_20230411-103455.txt": "fabd61da05c55856a303165be8167d16de3976cd5da3874793f8b048659078f6",
        "training_tenhertz_log_20230411-095748.txt": "cef033e2c5b314362ab2738f1e90e78b9f3a46e4c76e0c2b644dd279e3d65c35",
        "camunda-activity.json": "4b076db16761a0ccc300b150afe2284bf57e8f8afd68fe2e3b130c6b6eaed154",
        "camunda-process.json": "e0c59de80c667baaa001fd44a1494874338dd5375f5b3db69040b53b3fc6cb07",
        "production_process.bpmn": "cb68fc08e5f22d7fcf39f9eae36372b2572d75a590dad33891d31881781491f7",
        "storage_process.bpmn": "8b1f62d8b02d0f4773d174c03cfbda8b720064d0d903230affcc25f224b3fb16",
    }),
}


def read_sensor(path: Path, dataset: str) -> tuple[list, list[dict]]:
    encoding = "utf-16" if dataset == "2022" else "utf-8"
    rows, rejected = [], []
    with path.open(encoding=encoding) as handle:
        for line_number, line in enumerate(handle, 1):
            raw = json.loads(line)
            # The source's line is the stable identity; 2022 has one-item arrays.
            if isinstance(raw, list):
                if len(raw) != 1:
                    raise ValueError("Expected one station per source line")
                raw = raw[0]
            try:
                rows.append(normalize_sensor(raw, dataset, line_number))
            except ValueError as error:
                rejected.append({"source_row": line_number, "reason": str(error)})
    return rows, rejected


def lane_map(directory: Path) -> dict[str, str]:
    ns = {"b": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
    mapping = {}
    for filename in ("production_process.bpmn", "storage_process.bpmn"):
        root = ET.parse(directory / filename).getroot()
        for lane in root.findall(".//b:lane", ns):
            station = lane.get("name", "")
            if station.endswith("_1"):
                for node in lane.findall("b:flowNodeRef", ns):
                    mapping[node.text] = station
        for task in root.findall(".//b:serviceTask", ns):
            machines = set(re.findall(r"machine=([a-z]+_\d+)", "".join(task.itertext())))
            if len(machines) == 1:
                mapping[task.get("id")] = machines.pop().upper()
    return mapping


def workflow_intervals(directory: Path, dataset: str) -> tuple[list[dict], dict]:
    mapping = lane_map(directory)
    if dataset == "2022":
        events = [json.loads(line)[0] for line in (directory / "wfms_log.txt").open(encoding="utf-16")]
        groups = {}
        for event in events:
            groups.setdefault(event["measurement"], []).append(event)
        intervals = []
        unmatched = 0
        for identity, pair in groups.items():
            task = pair[0]["fields"]["activityName"]
            start = [p for p in pair if p["fields"].get(task + "_executing") == 1]
            end = [p for p in pair if p["fields"].get(task + "_executing") == 0]
            if len(start) != 1 or len(end) != 1:
                unmatched += 1
                continue
            intervals.append({"activity_id": identity, "process_id": pair[0]["tags"]["processInstance"],
                              "activity_name": task, "station": mapping.get(identity.split(":")[0], ""),
                              "start": datetime.fromisoformat(start[0]["time"].replace("Z", "+00:00")),
                              "end": datetime.fromisoformat(end[0]["time"].replace("Z", "+00:00"))})
        return intervals, {"workflow_events": len(events), "activity_instances": len(groups),
                           "unpaired_activity_instances": unmatched}
    activities = json.loads((directory / "camunda-activity.json").read_text(encoding="utf-8"))
    processes = json.loads((directory / "camunda-process.json").read_text(encoding="utf-8"))
    intervals = [{"activity_id": r["id"], "process_id": r["processInstanceId"],
                  "activity_name": r["activityName"], "station": mapping.get(r["activityId"], ""),
                  "start": datetime.fromisoformat(r["startTime"]), "end": datetime.fromisoformat(r["endTime"])}
                 for r in activities if r.get("startTime") and r.get("endTime")]
    return intervals, {"workflow_activities": len(activities), "workflow_processes": len(processes),
                       "unpaired_activity_instances": len(activities) - len(intervals)}


def profile(rows: list, intervals: list[dict]) -> dict:
    previous, duplicates, disorder, gaps, counts = {}, 0, 0, [], Counter()
    seen = set()
    for row in rows:
        key = (row.station, row.time)
        duplicates += key in seen
        seen.add(key)
        if row.station in previous:
            gap = (row.time - previous[row.station]).total_seconds()
            disorder += gap < 0
            if gap > 0:
                gaps.append(gap)
        previous[row.station] = row.time
        counts[row.station] += 1
    start, end = min(r.time for r in rows), max(r.time for r in rows)
    relevant = [r for r in intervals if r["start"] <= end and r["end"] >= start]
    histogram = Counter()
    for row in rows:
        matches = [r for r in relevant if r["station"] == row.station and r["start"] <= row.time < r["end"]]
        histogram["no_interval" if not matches else "one_interval" if len(matches) == 1 else "multiple_intervals"] += 1
    return {"rows": len(rows), "stations": dict(sorted(counts.items())), "start": start.isoformat(),
            "end": end.isoformat(), "missing_motor_fields": sum(r.motor_active is None for r in rows),
            "missing_controller_state": sum(not r.current_state for r in rows),
            "empty_task_labels": sum(not r.current_task for r in rows),
            "sensor_job_id_available": False,
            "duplicate_station_event_times": duplicates, "source_order_regressions_per_station": disorder,
            "largest_positive_station_gap_seconds": max(gaps, default=None),
            "workflow_intervals_overlapping_recording": len(relevant),
            "mapped_workflow_intervals_overlapping_recording": sum(bool(r["station"]) for r in relevant),
            "offline_temporal_overlap_not_job_identity": dict(histogram)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    args.data.mkdir(parents=True, exist_ok=True)
    manifest = {"license": "CC-BY-4.0", "attribution": "Ronny Seiger, University of St.Gallen; see dataset records for contributors",
                "sources": [], "selection": "2022 all source rows; 2024 first source row per station per UTC second in [minimum event time, minimum+180 seconds). No outcome selection.",
                "timestamp_alignment": "2022 source Z; 2024 naive sensor time assumed UTC+02 for 2023-04-11, workflow offsets preserved; not independently synchronized",
                "station_mapping": "BPMN activity ID -> explicit connector machine= parameter, else BPMN lane name; same activity ID does not prove historical model equivalence",
                "activity_station_maps": {}, "profiles": {}}
    selected, selected_intervals = [], []
    for year, (record, version, files) in SOURCES.items():
        directory = args.data / "cache" / ("2024" if year == "2024" else "")
        directory.mkdir(parents=True, exist_ok=True)
        for filename, expected in files.items():
            path = directory / filename
            url = f"https://zenodo.org/api/records/{record}/files/{filename}/content"
            if args.download and not path.exists():
                urllib.request.urlretrieve(url, path)
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f"SHA-256 mismatch: {path}")
            manifest["sources"].append({"record": record, "version": version, "filename": filename,
                                        "url": url, "sha256": actual, "bytes": path.stat().st_size})
        intervals, workflow_stats = workflow_intervals(directory, year)
        manifest["activity_station_maps"][year] = lane_map(directory)
        sensor_files = ["cps_log.txt"] if year == "2022" else [
            "training_tenhertz_log_20230411-095748.txt", "test_tenhertz_log_20230411-103455.txt"]
        for filename in sensor_files:
            dataset = "2022" if year == "2022" else "2024-" + ("train" if filename.startswith("training") else "test")
            rows, rejected = read_sensor(directory / filename, year)
            # Change dataset identifier without altering source row identity.
            rows = [type(r)(dataset, r.source_row, r.time, r.station, r.motor_active, r.current_state, r.current_task) for r in rows]
            manifest["profiles"][dataset] = {**profile(rows, intervals), **workflow_stats,
                                            "rejected_source_rows": rejected,
                                            "source_lines": len(rows) + len(rejected)}
            start = min(r.time for r in rows)
            seen = set()
            sample = []
            for row in rows:
                key = (row.station, row.time.replace(microsecond=0))
                if year == "2022" or (row.time < start + timedelta(seconds=180) and key not in seen):
                    sample.append(row)
                    seen.add(key)
            selected.extend(sample)
            manifest["profiles"][dataset]["selected_sample"] = profile(sample, intervals)
            end = max(r.time for r in sample)
            selected_intervals.extend({"dataset": dataset, **r} for r in intervals if r["start"] <= end and r["end"] >= start)
            print(dataset, len(rows), "->", len(sample), flush=True)
    output = args.data / "observations.csv"
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["dataset", "source_row", "event_time", "station", "motor_active", "current_state", "current_task"])
        writer.writerows((r.dataset, r.source_row, r.time.isoformat(), r.station, r.motor_active, r.current_state, r.current_task) for r in selected)
    manifest["extract_sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    with (args.data / "workflow_intervals.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["dataset", "activity_id", "process_id", "activity_name", "station", "start", "end"], lineterminator="\n")
        writer.writeheader()
        writer.writerows({**r, "start": r["start"].isoformat(), "end": r["end"].isoformat()} for r in selected_intervals)
    manifest["workflow_extract_sha256"] = hashlib.sha256((args.data / "workflow_intervals.csv").read_bytes()).hexdigest()
    (args.data / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
