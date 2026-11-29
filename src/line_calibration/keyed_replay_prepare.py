"""Prepare the pinned, attributed nine-part extract without a YAML dependency.

This intentionally narrow reader recognizes only the published source's exact
document separators, top-level event scalars, and double-quoted QR value. It
fails closed on missing/changed fields. It is not a general YAML parser.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import runpy
import urllib.request
import zipfile

from .keyed_replay import DEFAULT_DATA, Event, ROOT, clock_sensitivity

URL = "https://zenodo.org/api/records/7958478/files/turmv4_batch4.zip/content"
MD5 = "40b3d51613daa1bc8bb23a54b3223e41"
SHA256 = "b54da3ff0c43be4281bc1ffe997830fa8e83b333066845054cad927a9bafee2f"
INDEX = "turmv4_batch6/index.txt"


def scalar(document: str, name: str) -> str:
    match = re.search(r"^  " + re.escape(name) + r": (.+)$", document, re.MULTILINE)
    if not match:
        raise ValueError(f"Missing scalar {name}")
    value = match.group(1)
    if value.startswith('"'):
        return json.loads(value)
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    return value


def documents(text: str) -> list[tuple[int, int, str]]:
    starts = list(re.finditer(r"^---\r?\n", text, re.MULTILINE))
    return [(i + 1, text.count("\n", 0, m.start()) + 1,
             text[m.start():starts[i + 1].start() if i + 1 < len(starts) else len(text)])
            for i, m in enumerate(starts)]


def parse_trace(text: str, member: str) -> tuple[list[Event], list[dict]]:
    docs = documents(text)
    key_docs = []
    for number, line, doc in docs:
        match = re.search(r'^  - name: qr\n    value: ("[^"\n]+")$', doc, re.MULTILINE)
        if match:
            key_docs.append((number, line, doc, json.loads(match.group(1))))
    if not key_docs or len({r[3] for r in key_docs}) != 1:
        raise ValueError(f"Expected one stable explicit QR in {member}")
    number, line, key_doc, key = key_docs[0]
    instance = scalar(key_doc, "cpee:instance")
    key_time = datetime.fromisoformat(scalar(key_doc, "time:timestamp"))
    if key_time.tzinfo is None:
        raise ValueError("Source timestamp must carry an offset")
    # QR is repeated across all nine runs in this source. The explicitly named
    # CPEE instance is a production-run key; never promote QR to a serial key.
    events = [Event(instance, number, key_time, instance, "", "Production run initialization", "key", member, line)]
    raw = [{"source_member": member, "source_document": number, "source_line": line, "text": key_doc}]
    for number, line, doc in docs:
        if not doc.startswith("---\nevent:\n"):
            continue
        transition = scalar(doc, "lifecycle:transition")
        if transition not in {"start", "complete"}:
            continue
        when = datetime.fromisoformat(scalar(doc, "time:timestamp"))
        if when.tzinfo is None or when < key_time:
            raise ValueError("Operation precedes explicit key or lacks timezone")
        if scalar(doc, "cpee:instance") != instance:
            raise ValueError("Instance identity changes inside trace")
        events.append(Event(instance, number, when, instance, scalar(doc, "cpee:activity_uuid"),
                            scalar(doc, "concept:name"), transition, member, line))
        raw.append({"source_member": member, "source_document": number, "source_line": line, "text": doc})
    if len(events) == 1:
        raise ValueError("No actual lifecycle operations")
    return events, raw


def prepare(archive: Path, destination: Path) -> dict:
    blob = archive.read_bytes()
    if hashlib.md5(blob).hexdigest() != MD5:
        raise ValueError("Source archive MD5 mismatch")
    if hashlib.sha256(blob).hexdigest() != SHA256:
        raise ValueError("Source archive SHA-256 mismatch")
    all_events, raw_documents, members, links = [], [], [], []
    with zipfile.ZipFile(archive) as bundle:
        index = bundle.read(INDEX).decode("utf-8")
        instances = re.findall(r"^  Turm Single [^\n]+ \(([0-9a-f-]+)\) - \d+$", index, re.MULTILINE)
        if len(instances) != 9 or len(set(instances)) != 9:
            raise ValueError("Expected all nine root part instances")
        for instance in instances:
            member = f"turmv4_batch6/{instance}.xes.yaml"
            content = bundle.read(member)
            events, raw = parse_trace(content.decode("utf-8"), member)
            all_events.extend(events)
            raw_documents.extend(raw)
            source_text = content.decode("utf-8")
            qr = json.loads(re.search(r'^  - name: qr\n    value: ("[^"\n]+")$', source_text, re.MULTILINE).group(1))
            for number, line, doc in documents(source_text):
                if "  cpee:lifecycle:transition: task/instantiation\n" not in doc:
                    continue
                child = re.search(r"^    CPEE-INSTANCE-UUID: ([0-9a-f-]+)$", doc, re.MULTILINE)
                if not child:
                    raise ValueError("Missing explicit child instance foreign key")
                child_member = f"turmv4_batch6/{child.group(1)}.xes.yaml"
                child_content = bundle.read(child_member)
                if f"    cpee:instance: {child.group(1)}\n" not in child_content.decode("utf-8"):
                    raise ValueError("Child trace header does not match explicit foreign key")
                links.append({"production_run_id": instance, "activity_id": scalar(doc, "cpee:activity_uuid"),
                              "activity_name": scalar(doc, "concept:name"), "child_instance_id": child.group(1),
                              "source_member": member, "source_document": number, "source_line": line,
                              "child_member": child_member, "child_sha256": hashlib.sha256(child_content).hexdigest()})
                raw_documents.append({"source_member": member, "source_document": number, "source_line": line, "text": doc})
                raw_documents.append({"source_member": child_member, "source_document": 1, "source_line": 1,
                                      "text": documents(child_content.decode("utf-8"))[0][2]})
                if links[-1]["activity_name"] == "Turn":
                    queue_docs = [(n, ln, d, match.group(1))
                                  for n, ln, d in documents(child_content.decode("utf-8"))
                                  if (match := re.search(r"^  - name: queue\n    value: (.+)$", d, re.MULTILINE))]
                    if len(queue_docs) != 1:
                        raise ValueError("Expected one explicit machining queue record per Turn subprocess")
                    qn, qline, qdoc, queue = queue_docs[0]
                    links[-1].update({"machine_queue": queue, "queue_source_document": qn,
                                      "queue_source_line": qline, "queue_event_time": scalar(qdoc, "time:timestamp")})
                    raw_documents.append({"source_member": child_member, "source_document": qn,
                                          "source_line": qline, "text": qdoc})
            members.append({"member": member, "sha256": hashlib.sha256(content).hexdigest(),
                            "bytes": len(content), "instance": instance, "qr": qr,
                            "key_document": events[0].source_document, "key_line": events[0].source_line,
                            "operations": len(events) - 1})
        if len({e.key for e in all_events}) != 9:
            raise ValueError("Production run ID collision")
    destination.mkdir(parents=True, exist_ok=True)
    for name, records in (("events.jsonl", [{**asdict(e), "time": e.time.isoformat()} for e in all_events]),
                          ("source-documents.jsonl", raw_documents), ("instance-links.jsonl", links)):
        (destination / name).write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in records), encoding="utf-8", newline="\n")
    manifest = {"title": "XES Chess Pieces Production", "record": "7958478", "version": "4.0",
                "doi": "10.5281/zenodo.7958478", "record_url": "https://zenodo.org/records/7958478",
                "attribution": "Juergen Mangler and Matthias Ehrendorfer, Technical University of Munich (2023)",
                "license": "CC-BY-4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "source_url": URL, "source_md5": MD5, "source_sha256": hashlib.sha256(blob).hexdigest(),
                "source_bytes": len(blob), "selection": "All nine root Turm Single traces named in index.txt; first stable explicit QR initialization plus every start/complete lifecycle document. No outcome filtering.",
                "modifications": "Extracted source documents and lifecycle fields keyed by explicit CPEE production-run instance UUID. Child traces linked by task/instantiation CPEE-INSTANCE-UUID, not temporal overlap.",
                "key_semantics": "Unique production-run UUID; not an independently verified physical part serial number. QR is nonunique metadata.",
                "qr_counts": dict(Counter(m["qr"] for m in members)),
                "distinct_production_runs": len(members), "explicit_child_instance_links": len(links),
                "distinct_machine_queue_records": len({r["machine_queue"] for r in links if r.get("machine_queue")}),
                "index_member": INDEX, "index_sha256": hashlib.sha256(index.encode()).hexdigest(), "members": members,
                "clocks": "Source offsets preserved (+02:00); no cross-device clock synchronization evidence; receipt times absent.",
                "extract_sha256": {n: hashlib.sha256((destination / n).read_bytes()).hexdigest()
                                   for n in ("events.jsonl", "source-documents.jsonl", "instance-links.jsonl")}}
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def stgallen_audit(cache: Path, destination: Path) -> dict:
    """Audit originals read-only and quantify candidate association sensitivity."""
    import csv
    activities = json.loads((cache / "2024/camunda-activity.json").read_text(encoding="utf-8"))
    processes = json.loads((cache / "2024/camunda-process.json").read_text(encoding="utf-8"))
    ids = {r["id"] for r in processes}
    sensors = {}
    for name in ("training_tenhertz_log_20230411-095748.txt", "test_tenhertz_log_20230411-103455.txt"):
        keys: set[str] = set()
        sensor_ids: set[str] = set()
        count = 0
        with (cache / "2024" / name).open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                keys.update(row)
                sensor_ids.add(row["id"])
                count += 1
        sensors[name] = {"rows": count, "top_level_fields": sorted(keys),
                         "distinct_sensor_ids": len(sensor_ids),
                         "sensor_id_matches_process_ids": len(sensor_ids & ids),
                         "sensor_id_matches_activity_ids": len(sensor_ids & {r["id"] for r in activities}),
                         "matching_process_or_part_id_field": False,
                         "id_semantics": "ID is unique per sensor row and shares no values with process/activity IDs; no verified physical-part semantics are supplied"}
    normalized = ROOT / "data/stgallen"
    with (normalized / "observations.csv").open(encoding="utf-8", newline="") as handle:
        observations = list(csv.DictReader(handle))
    # Reuse the pinned-source preparation's BPMN mapping and original complete
    # workflow logs, rather than the time-truncated offline interval extract.
    read_intervals = runpy.run_path(str(ROOT / "scripts/prepare_stgallen.py"))["workflow_intervals"]
    intervals = []
    for dataset in sorted({r["dataset"] for r in observations}):
        year = "2022" if dataset == "2022" else "2024"
        original, _ = read_intervals(cache if year == "2022" else cache / "2024", year)
        intervals.extend({**r, "dataset": dataset, "start": r["start"].isoformat(), "end": r["end"].isoformat()}
                         for r in original)
    report = {"workflow_activities": len(activities), "workflow_processes": len(processes),
              "activity_to_process_exact_foreign_key_matches": sum(r["processInstanceId"] in ids for r in activities),
              "business_key_counts": dict(Counter(str(r.get("businessKey")) for r in processes)),
              "workflow_identity_is_physical_workpiece_identity": False, "sensor_profiles": sensors,
              "original_hashes": {name: hashlib.sha256((cache / "2024" / name).read_bytes()).hexdigest()
                                  for name in ("camunda-activity.json", "camunda-process.json", *sensors)},
              "sensitivity_scope": "Existing fixed offline sensor extract against ALL original workflow intervals; BPMN mapping reused from pinned prepare_stgallen.py. Offsets shift sensor time relative to workflow, not estimated corrections.",
              "clock_sensitivity": {d: clock_sensitivity([r for r in observations if r["dataset"] == d], intervals)
                                    for d in sorted({r["dataset"] for r in observations})}}
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=DEFAULT_DATA / "cache/turmv4_batch4.zip")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--out", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--stgallen-cache", type=Path)
    args = parser.parse_args()
    if args.download:
        args.archive.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(URL, args.archive)
    manifest = prepare(args.archive, args.out)
    if args.stgallen_cache:
        stgallen_audit(args.stgallen_cache, ROOT / "docs/evidence/keyed-stgallen-audit.json")
    print(f"Prepared {len(manifest['members'])} explicitly keyed production-run traces; QR is nonunique")


if __name__ == "__main__":
    main()
