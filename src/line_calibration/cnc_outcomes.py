"""Observed process-setting and quality outcomes in the 18 SMART Lab milling experiments."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

DEFAULT_RUNS = Path(__file__).resolve().parents[2] / "data/cnc-smart/runs.csv"
ARCHIVE_SHA256 = "28d0fc48295e1872d012dae32c413dc415453663d46292f3a952399842265cf0"


def extract(archive: Path, out: Path) -> None:
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Expected the pinned SMART Lab version 4 archive")
    records = []
    with ZipFile(archive) as z:
        metadata = csv.DictReader(io.StringIO(z.read("train.csv").decode(), newline=""))
        for row in metadata:
            run = int(row["No"])
            member = f"experiment_{run:02d}.csv"
            body = z.read(member)
            trace = csv.DictReader(io.StringIO(body.decode(), newline=""))
            phases = [r["Machining_Process"].strip().lower() for r in trace]
            records.append(dict(run=run, material=row["material"], tool=row["tool_condition"],
                                clamp_bar=row["clamp_pressure"], feed_mm_s=row["feedrate"],
                                completed=row["machining_finalized"], inspection_passed=row["passed_visual_inspection"],
                                samples=len(phases), layer_samples=sum(p.startswith("layer ") for p in phases),
                                trace_sha256=hashlib.sha256(body).hexdigest()))
    if sorted(r["run"] for r in records) != list(range(1, 19)):
        raise ValueError("Expected exactly one metadata row for each of the 18 experiments")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read_runs(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for r in rows:
        for k in ("run", "feed_mm_s", "samples", "layer_samples"):
            r[k] = int(r[k])
        r["clamp_bar"] = float(r["clamp_bar"])
        r["completed"] = {"yes": True, "no": False}[r["completed"]]
        r["inspection_passed"] = {"yes": True, "no": False, "": None}[r["inspection_passed"]]
    return rows


def outcomes(rows):
    finished = [r for r in rows if r["completed"]]
    inspected = [r for r in finished if r["inspection_passed"] is not None]
    return dict(runs=[r["run"] for r in rows], attempts=len(rows), completed=len(finished),
                aborted=len(rows) - len(finished), inspected=len(inspected),
                accepted=sum(r["inspection_passed"] for r in inspected),
                mean_completed_layer_seconds=mean(r["layer_samples"] for r in finished) / 10 if finished else None)


def summarize(rows: list[dict]) -> dict:
    comparisons = []
    for material, tool, clamp in sorted({(r["material"], r["tool"], r["clamp_bar"]) for r in rows}):
        matched = [r for r in rows if (r["material"], r["tool"], r["clamp_bar"]) == (material, tool, clamp)]
        low = [r for r in matched if r["feed_mm_s"] == 6]
        high = [r for r in matched if r["feed_mm_s"] == 20]
        if low and high:
            comparisons.append(dict(material=material, tool=tool, clamp_bar=clamp,
                                    **{"6_mm_s": outcomes(low), "20_mm_s": outcomes(high)}))
    return dict(**outcomes(rows), matched_settings=comparisons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prep = modes.add_parser("extract")
    prep.add_argument("--archive", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    audit = modes.add_parser("analyze")
    audit.add_argument("--runs", type=Path, default=DEFAULT_RUNS)
    audit.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "extract":
        extract(args.archive, args.out)
    else:
        result = summarize(read_runs(args.runs))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
