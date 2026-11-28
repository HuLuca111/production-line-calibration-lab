"""External hourly-output replay, separate from the synthetic line simulator.

Run from a source checkout: ``python -m line_calibration.empirical --out results``.
The default input is an attributed CC BY 4.0 extract in docs/evidence/empirical.
Missing source hours are unknown; only explicit recorded zeros are zero output.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import fmean
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import numpy as np


SOURCE_URL = "https://zenodo.org/api/records/18146866/files/production_raw.xlsx/content"
SOURCE_SHA256 = "0b1680dc522a74eb2f88e3e9881be44432eb73de2cd555084f5a8243923a359c"
EXTRACT_SHA256 = "e88d0d4195b31875f5eb984676c1a148118d1f12c96dc4973f173a90bef25b39"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "docs/evidence/empirical/hourly_production.csv"
START = datetime(2022, 7, 22)
TRAIN_END = datetime(2022, 10, 1)
END = datetime(2023, 2, 11)
DELAYS = (0, 1, 4, 24)
WINDOWS = (2, 4, 8, 24)
HOUR = timedelta(hours=1)


@dataclass(frozen=True)
class HourlyRecord:
    """A recorded one-hour total; the source does not specify a timezone."""

    start: datetime
    value: float


def _validate(records: list[HourlyRecord]) -> None:
    if len({r.start for r in records}) != len(records):
        raise ValueError("Duplicate hourly timestamps")
    for record in records:
        if record.start.tzinfo is not None or record.start.minute or record.start.second or record.start.microsecond:
            raise ValueError("Expected naive timestamps aligned to whole source hours")
        if not math.isfinite(record.value) or record.value < 0:
            raise ValueError("Recorded output must be finite and nonnegative")


def _records_digest(records: list[HourlyRecord]) -> str:
    """Hash normalized semantic rows, independent of CSV newline conventions."""
    handle = io.StringIO(newline="")
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["interval_start", "production_gallons"])
    writer.writerows((r.start.isoformat(), format(r.value, ".15g")) for r in records)
    return hashlib.sha256(handle.getvalue().encode("utf-8")).hexdigest()


def load_records(path: Path) -> list[HourlyRecord]:
    """Load the compact source extract without filling absent intervals."""
    with path.open(encoding="utf-8", newline="") as handle:
        records = [HourlyRecord(datetime.fromisoformat(r["interval_start"]), float(r["production_gallons"]))
                   for r in csv.DictReader(handle)]
    _validate(records)
    return sorted(records, key=lambda r: r.start)


def extract_workbook(source: Path, destination: Path) -> None:
    """Extract only processed_hourly after checking the exact registered source.

    Excel serial dates use the 1899-12-30 epoch. In this workbook hour_start
    and hour_end are integer hours, not fractional-day Excel time values.
    The other worksheets, formulas, identifiers and workbook metadata are unused.
    """
    content = source.read_bytes()
    if hashlib.sha256(content).hexdigest() != SOURCE_SHA256:
        raise ValueError("Source SHA-256 does not match the pinned Zenodo workbook")
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(source) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        first_sheet = workbook.find("m:sheets/m:sheet", ns)
        if first_sheet is None or first_sheet.get("name") != "processed_hourly":
            raise ValueError("Unexpected workbook sheet ordering")
        shared = ["".join(node.itertext()) for node in ET.fromstring(
            archive.read("xl/sharedStrings.xml")).findall("m:si", ns)]
        rows = []
        for row in ET.fromstring(archive.read("xl/worksheets/sheet1.xml")).findall("m:sheetData/m:row", ns):
            cells = {}
            for cell in row.findall("m:c", ns):
                value = cell.find("m:v", ns)
                text = value.text if value is not None else ""
                cells[cell.get("r", "").rstrip("0123456789")] = shared[int(text)] if cell.get("t") == "s" else text
            rows.append(cells)
    if [rows[0].get(c) for c in "ABCD"] != ["date", "hour_start", "hour_end", "production_gallons"]:
        raise ValueError("Unexpected hourly source columns")
    records = []
    for row in rows[1:]:
        if float(row["C"]) - float(row["B"]) != 1:
            raise ValueError("Source interval is not one hour")
        stamp = datetime(1899, 12, 30) + timedelta(days=float(row["A"]), hours=float(row["B"]))
        records.append(HourlyRecord(stamp, float(row["D"])))
    _validate(records)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["interval_start", "production_gallons"])
        writer.writerows((r.start.isoformat(), format(r.value, ".15g")) for r in sorted(records, key=lambda r: r.start))


def predict(records: list[HourlyRecord], origin: datetime, *, delay_hours: int, window: int) -> float:
    """Mean of the last k available hourly records; no history gives zero.

    A total for [start,start+1h) is usable at start+1h+imposed_delay.
    No observation is imputed across gaps; stale records remain available.
    """
    if delay_hours < 0 or window < 1:
        raise ValueError("Delay must be nonnegative and window positive")
    visible = sorted((r for r in records if r.start + HOUR + timedelta(hours=delay_hours) <= origin),
                     key=lambda r: r.start)
    return fmean(r.value for r in visible[-window:]) if visible else 0.0


def replay(records: list[HourlyRecord], start: datetime = START, end: datetime = END,
           train_end: datetime = TRAIN_END) -> dict:
    """Forecast a fixed hourly calendar and score only known held-out targets.

    Select k on chronological training MAE using immediate observations, then
    freeze k and a training-mean comparator before the held-out interval.
    Past test observations can update rolling histories, never calibration.
    """
    _validate(records)
    if not start <= train_end <= end or start >= end:
        raise ValueError("Expected start <= train_end <= end and start < end")
    for stamp in (start, train_end, end):
        if stamp.tzinfo is not None or stamp.minute or stamp.second or stamp.microsecond:
            raise ValueError("Replay boundaries must be naive whole hours")
    records = sorted(records, key=lambda r: r.start)
    # Share one fitted comparator across arms only after even the largest
    # imposed embargo would have released every calibration label.
    calibration_end = train_end - timedelta(hours=max(DELAYS))
    training = [r for r in records if start <= r.start and r.start + HOUR <= calibration_end]
    tuning = {k: fmean(abs(predict(records, r.start, delay_hours=0, window=k) - r.value)
                      for r in training) if training else 0.0 for k in WINDOWS}
    chosen = min(WINDOWS, key=lambda k: (tuning[k], k))
    frozen_mean = fmean(r.value for r in training) if training else 0.0
    indexed = {r.start: r.value for r in records}
    calendar = []
    origin = start
    while origin < end:
        row = {"origin": origin.isoformat(), "split": "train" if origin < train_end else "test",
               "actual": indexed.get(origin)}
        for delay in DELAYS:
            row[f"persistence_delay_{delay}h"] = predict(records, origin, delay_hours=delay, window=1)
            row[f"rolling_delay_{delay}h"] = predict(records, origin, delay_hours=delay, window=chosen)
            # A frozen baseline only becomes available after training ends.
            row[f"frozen_training_mean_delay_{delay}h"] = frozen_mean if origin >= train_end else None
        calendar.append(row)
        origin += HOUR
    test_rows = [r for r in calendar if r["split"] == "test"]
    scored = [r for r in test_rows if r["actual"] is not None]
    model_names = [key for key in calendar[0] if "_delay_" in key]
    daily = []
    for day in sorted({row["origin"][:10] for row in scored}):
        group = [row for row in scored if row["origin"].startswith(day)]
        for model in model_names:
            errors = [row[model] - row["actual"] for row in group]
            daily.append({"date": day, "model": model, "n": len(group),
                          "absolute_error_sum": sum(abs(e) for e in errors),
                          "squared_error_sum": sum(e * e for e in errors), "bias_sum": sum(errors)})
    metrics = {}
    for model in model_names:
        errors = [row[model] - row["actual"] for row in scored]
        metrics[model] = {"n": len(errors), "mae": fmean(abs(e) for e in errors) if errors else None,
                          "rmse": math.sqrt(fmean(e * e for e in errors)) if errors else None,
                          "mean_error": fmean(errors) if errors else None}
    paired = _paired_week_blocks(scored)
    digest = _records_digest(records)
    dataset = {"records": len(records), "recorded_zeros": sum(r.value == 0 for r in records),
               "normalized_records_sha256": digest}
    if digest == EXTRACT_SHA256:
        dataset.update({"provenance_status": "verified_canonical_extract", "doi": "10.5281/zenodo.18146866",
                        "version": "1.0", "license": "CC BY 4.0", "source_sha256": SOURCE_SHA256,
                        "units": "source production_gallons; no liters conversion"})
    else:
        dataset.update({"provenance_status": "unverified_custom_records", "units": "custom input units (unspecified)"})
    summary = {
        "dataset": dataset,
        "design": {"calendar_start": start.isoformat(), "train_end_exclusive": train_end.isoformat(),
                   "calendar_end_exclusive": end.isoformat(), "horizon_hours": 1, "imposed_delays_hours": list(DELAYS),
                   "missing_hours": "unknown, never zero-filled", "availability": "interval end + imposed delay",
                   "no_history_forecast": 0, "empty_training_fallback_window": min(WINDOWS),
                   "scope": "external recorded-output baseline replay; not DES validation or measured ingestion latency"},
        "calibration": {"criterion": "chronological immediate-observation training MAE", "training_records": len(training),
                        "latest_label_interval_end": calibration_end.isoformat(),
                        "candidate_windows_records": list(WINDOWS), "training_mae_by_window": tuning,
                        "selected_window_records": chosen, "frozen_training_mean": frozen_mean},
        "test": {"calendar_origins": len(test_rows), "recorded_targets": len(scored),
                 "unknown_targets": len(test_rows) - len(scored),
                 "recorded_zero_targets": sum(r["actual"] == 0 for r in scored),
                 "recorded_target_coverage": len(scored) / len(test_rows) if test_rows else None,
                 "nonempty_calendar_days": len({r["origin"][:10] for r in scored}),
                 "nonempty_iso_weeks": len({datetime.fromisoformat(r["origin"]).isocalendar()[:2] for r in scored}),
                 "models": metrics, "paired_delay_minus_immediate_mae": paired}}
    return {"summary": summary, "calendar": calendar, "daily_scores": daily}


def _paired_week_blocks(rows: list[dict]) -> dict:
    """Descriptive paired differences with an exploratory week-block bootstrap."""
    weeks = sorted({datetime.fromisoformat(r["origin"]).isocalendar()[:2] for r in rows})
    result = {}
    for model in ("persistence", "rolling", "frozen_training_mean"):
        for delay in DELAYS[1:]:
            blocks = []
            for week in weeks:
                group = [r for r in rows if datetime.fromisoformat(r["origin"]).isocalendar()[:2] == week]
                diff = sum(abs(r[f"{model}_delay_{delay}h"] - r["actual"])
                           - abs(r[f"{model}_delay_0h"] - r["actual"]) for r in group)
                blocks.append((diff, len(group)))
            key = f"{model}_delay_{delay}h"
            if not blocks:
                result[key] = {"difference": None, "week_blocks": []}
                continue
            values = np.array(blocks, dtype=float)
            indices = np.random.default_rng(20261128).integers(0, len(weeks), size=(10000, len(weeks)))
            samples = values[indices].sum(axis=1)
            low, high = np.quantile(samples[:, 0] / samples[:, 1], [0.025, 0.975])
            result[key] = {"difference": float(values[:, 0].sum() / values[:, 1].sum()),
                           "exploratory_95_percent_week_bootstrap": [float(low), float(high)],
                           "week_blocks": [{"iso_week": f"{w[0]}-W{w[1]:02}", "n": n, "absolute_error_difference_sum": d}
                                           for w, (d, n) in zip(weeks, blocks, strict=True)]}
    return result


def write_outputs(result: dict, out: Path) -> None:
    """Write full-precision machine-readable outcomes and a short report."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "empirical_summary.json").write_text(json.dumps(result["summary"], indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for name, rows in (("calendar", result["calendar"]), ("daily_scores", result["daily_scores"])):
        with (out / f"empirical_{name}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["date", "model", "n", "absolute_error_sum", "squared_error_sum", "bias_sum"], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    summary = result["summary"]
    test = summary["test"]
    canonical = summary["dataset"]["provenance_status"] == "verified_canonical_extract"
    description = "Recorded bottling-line totals" if canonical else "Custom hourly records (source provenance unverified)"
    lines = ["# External hourly manufacturing replay", "", f"{description}; reporting delays are imposed, not observed.",
             "This evaluates forecasting baselines, not the synthetic discrete-event model.", "",
             f"Held-out recorded targets: {test['recorded_targets']} / {test['calendar_origins']} calendar origins; "
             f"{test['recorded_zero_targets']} recorded zero targets; {test['nonempty_calendar_days']} nonempty days; "
             f"{test['nonempty_iso_weeks']} nonempty weeks.",
             "Missing targets are unknown, not zero. Scoring is conditional on source recording availability.", "",
             "| Model | MAE | RMSE |", "| --- | ---: | ---: |"]
    for name, metrics in test["models"].items():
        lines.append(f"| {name} | {metrics['mae']} | {metrics['rmse']} |")
    lines.extend(["", "See empirical_summary.json for calibration, all block differences and exploratory uncertainty.",
                  "Week resampling does not establish independence or correct observation-selection bias."])
    if canonical:
        lines.extend(["", "Source: David, Gabriel Augusto; Monson, Paulo Monteiro de Carvalho; Soares Junior, Cristiano (2026). "
                  "Industrial Production Time-Series Dataset from a Beverage Bottling Line, version 1.0. "
                  "https://doi.org/10.5281/zenodo.18146866. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/.",
                  "Transformation: processed_hourly worksheet only; Excel dates converted to ISO timestamps; "
                      "source production_gallons retained; no filling, smoothing or unit conversion."])
    (out / "empirical_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    """Replay offline, or explicitly acquire and extract the pinned workbook."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/empirical"))
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--acquire", type=Path, metavar="XLSX", help="download and verify pinned source, then prepare --input")
    args = parser.parse_args()
    if args.acquire is not None:
        args.acquire.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
            raise ValueError("Downloaded source SHA-256 mismatch")
        args.acquire.write_bytes(data)
        extract_workbook(args.acquire, args.input)
    result = replay(load_records(args.input))
    result["summary"]["input_file"] = {"name": args.input.name,
                                        "sha256": hashlib.sha256(args.input.read_bytes()).hexdigest()}
    write_outputs(result, args.out)
    test = result["summary"]["test"]
    coverage = test["recorded_target_coverage"]
    scores = []
    for label, model in (("persistence", "persistence"), ("rolling", "rolling"),
                         ("frozen_mean", "frozen_training_mean")):
        mae = test["models"][f"{model}_delay_0h"]["mae"]
        scores.append(f"{label}={mae:.3f}" if mae is not None else f"{label}=n/a")
    print(f"Held out: {test['recorded_targets']}/{test['calendar_origins']} recorded hours "
          f"({coverage:.2%}); rolling k={result['summary']['calibration']['selected_window_records']}; "
          f"immediate MAE: {', '.join(scores)}; output: {args.out}")


if __name__ == "__main__":
    main()
