"""Audit the committed Power BI snapshot without needing a Desktop installation."""
import base64
import csv
import gzip
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BI = ROOT / "powerbi"
EVIDENCE = ROOT / "docs/evidence/dashboard"


def test_full_powerbi_and_browser_snapshots_reconcile():
    model = json.loads((BI / "Operations.SemanticModel/model.bim").read_text())["model"]
    decoded = {}
    for table in model["tables"]:
        encoded = table["partitions"][0]["source"]["expression"][1]
        chunks = re.findall(r'"([A-Za-z0-9+/=]+)"', encoded)
        data = json.loads(gzip.decompress(base64.b64decode("".join(chunks))))
        headers = [col["name"] for col in table["columns"]]
        decoded[table["name"]] = [dict(zip(headers, row, strict=True)) for row in data]

    html = (EVIDENCE / "dashboard.html").read_text(encoding="utf-8")
    browser = json.loads(html.split('id="records">', 1)[1].split("</script>", 1)[0])
    with (EVIDENCE / "shift-metrics.csv").open(newline="") as f:
        sql = {(r["scenario"], int(r["seed"])): r for r in csv.DictReader(f)}
    shifts = {s["Shift"]: s for s in decoded["Shifts"]}
    assert len(shifts) == len(sql) == len(browser) == 72
    expected_hours, expected_events = [], []
    for row in browser:
        case, seed = row["scenario"], row["seed"]
        key = f"{case} / {seed}"
        shift = shifts[key]
        for field, col in [("mean_wip", "Mean WIP"), ("p90_flow_minutes", "P90 minutes"),
                           ("throughput_per_hour", "Parts per hour"), ("blocked_m1", "M1 blocked"),
                           ("starved_m3", "M3 starved"), ("m2_processing_utilization", "M2 processing"),
                           ("received_logs", "Finish logs received"), ("expected_logs", "Finish logs expected")]:
            assert shift[col] == pytest.approx(float(sql[case, seed][field]))
            assert shift[col] == row[field]
        for h in row["hours"]:
            hour = f"{key} / {h['start']:g}"
            expected_hours.append((key, hour, h["start"], h["end"], h["departures"]))
            expected_events.extend((hour, job, seq, f"M{station + 1}", t, kind)
                                   for seq, t, station, job, kind in h["events"])
    assert [tuple(r.values()) for r in decoded["Hours"]] == expected_hours
    assert [tuple(r.values()) for r in decoded["Trace"]] == expected_events
    assert len(expected_hours) == 432
    assert len(expected_events) == 4335
