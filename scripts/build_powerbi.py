"""Generate a self-contained Power BI project from the operations SQLite database."""
import argparse
import base64
import gzip
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from line_calibration.operations_dashboard import dashboard_data
from line_calibration.operations_db import read_run_kpis

SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric/"
SHIFTS = {"Shift": "string", "Scenario": "string", "Seed": "int64", "Parts per hour": "double",
          "P90 minutes": "double", "Mean WIP": "double", "M1 blocked": "double",
          "M2 processing": "double", "M3 starved": "double", "Finish logs received": "int64",
          "Finish logs expected": "int64", "Finish log coverage": "double",
          "Paired output change per hour": "double", "Paired P90 change minutes": "double"}
HOURS = {"Shift": "string", "Hour key": "string", "From minute": "int64",
         "Until minute": "int64", "Departures": "int64"}
EVENTS = {"Hour key": "string", "Job": "int64", "Sequence": "int64", "Station": "string",
          "Minute": "double", "Event": "string"}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def spec(kind, schema_version, **values):
    return {"$schema": f"{SCHEMAS}{kind}/{schema_version}/schema.json", **values}


def table(name, fields, rows):
    # Embedding the SQL snapshot makes Refresh portable across machines.
    source = json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()
    literal = base64.b64encode(gzip.compress(source, mtime=0)).decode()
    chunks = [json.dumps(literal[i:i + 4096]) for i in range(0, len(literal), 4096)]
    names = "{" + ", ".join(map(json.dumps, fields)) + "}"
    mtypes = {"string": "type text", "double": "type number", "int64": "Int64.Type"}
    types = ", ".join("{" + json.dumps(col) + ", " + mtypes[t] + "}" for col, t in fields.items())
    expression = ["let", "  Encoded = Text.Combine({" + ", ".join(chunks) + "}),",
                  "  Rows = Json.Document(Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.GZip)),",
                  f"  Typed = Table.TransformColumnTypes(Table.FromRows(Rows, {names}), {{{types}}}, \"en-US\")",
                  "in", "  Typed"]
    columns = []
    for col, kind in fields.items():
        column = dict(name=col, dataType=kind, sourceColumn=col, summarizeBy="none")
        if kind == "double":
            column["formatString"] = "0.0%" if col in {"M1 blocked", "M2 processing", "M3 starved", "Finish log coverage"} else "0.00"
        columns.append(column)
    return dict(name=name, columns=columns, partitions=[
        dict(name=name, mode="import", source=dict(type="m", expression=expression))
    ])


def build(db, root):
    rows = dashboard_data(db, read_run_kpis(db))
    baseline = {r["seed"]: r for r in rows if r["scenario"] == "baseline"}
    shifts, hours, events = [], [], []
    for r in rows:
        key = f"{r['scenario']} / {r['seed']}"
        b = baseline[r["seed"]]
        shifts.append([key, r["scenario"], r["seed"], r["throughput_per_hour"], r["p90_flow_minutes"],
                       r["mean_wip"], r["blocked_m1"], r["m2_processing_utilization"], r["starved_m3"],
                       r["received_logs"], r["expected_logs"], r["received_logs"] / r["expected_logs"] if r["expected_logs"] else None,
                       r["throughput_per_hour"] - b["throughput_per_hour"], r["p90_flow_minutes"] - b["p90_flow_minutes"]
                       if r["p90_flow_minutes"] is not None and b["p90_flow_minutes"] is not None else None])
        for h in r["hours"]:
            hour_key = f"{key} / {h['start']:g}"
            hours.append([key, hour_key, int(h["start"]), int(h["end"]), h["departures"]])
            events.extend([hour_key, job, seq, f"M{station + 1}", t, kind] for seq, t, station, job, kind in h["events"])
    tables = [table("Shifts", SHIFTS, shifts), table("Hours", HOURS, hours), table("Trace", EVENTS, events)]
    tables[1]["measures"] = [dict(name="Output", expression="SUM(Hours[Departures])", formatString="0")]
    relationships = [dict(name=str(uuid5(NAMESPACE_URL, f"operations/{child}/{key}")),
                          fromTable=child, fromColumn=key, toTable=parent, toColumn=key)
                     for child, parent, key in [("Trace", "Hours", "Hour key"), ("Hours", "Shifts", "Shift")]]
    model_dir = root / "Operations.SemanticModel"
    report = root / "Operations.Report"
    write_json(model_dir / "definition.pbism", spec("item/semanticModel/definitionProperties", "1.0.0", version="1.0", settings={}))
    write_json(model_dir / "model.bim", dict(compatibilityLevel=1600, model=dict(culture="en-US",
               defaultPowerBIDataSourceVersion="powerBI_V3", tables=tables, relationships=relationships)))
    write_json(root / "Operations.pbip", spec("pbip/pbipProperties", "1.0.0", version="1.0",
               artifacts=[{"report": {"path": report.name}}], settings={"enableAutoRecovery": True}))
    write_json(report / "definition.pbir", spec("item/report/definitionProperties", "2.0.0", version="4.0",
               datasetReference={"byPath": {"path": "../Operations.SemanticModel"}}))
    definition = report / "definition"
    prefix = "item/report/definition/"
    write_json(definition / "version.json", spec(prefix + "versionMetadata", "1.0.0", version="2.0.0"))
    write_json(definition / "report.json", spec(prefix + "report", "2.0.0", themeCollection={}))
    page_name = "OperationsOverview"
    page = definition / "pages" / page_name
    write_json(page.parent / "pages.json", spec(prefix + "pagesMetadata", "1.0.0", pageOrder=[page_name], activePageName=page_name))
    write_json(page / "page.json", spec(prefix + "page", "2.0.0", name=page_name, displayName="Production shift review",
               displayOption="FitToPage", width=1360, height=800))

    def projection(entity, prop, measure=False):
        return {"field": {"Measure" if measure else "Column": {"Expression": {"SourceRef": {"Entity": entity}},
                        "Property": prop}}, "queryRef": entity + "." + prop, "nativeQueryRef": prop}

    def visual(name, kind, caption, pos, roles):
        x, y, width, height = pos
        title = {"show": {"expr": {"Literal": {"Value": "true"}}},
                 "text": {"expr": {"Literal": {"Value": "'" + caption + "'"}}}}
        body = {"visualType": kind, "query": {"queryState": {k: {"projections": v} for k, v in roles.items()}},
                "visualContainerObjects": {"title": [{"properties": title}]}, "drillFilterOtherVisuals": True}
        write_json(page / "visuals" / name / "visual.json", spec(prefix + "visualContainer", "2.1.0", name=name,
                   position=dict(x=x, y=y, width=width, height=height, z=y * 10 + x, tabOrder=y * 10 + x), visual=body))

    visual("ChooseShift", "slicer", "Select a simulated layout and seed", (8, 8, 270, 173),
           {"Values": [projection("Shifts", "Shift")]})
    visual("ShiftMetrics", "tableEx", "Shift KPIs | minutes 360 to 720", (295, 8, 1053, 173),
           {"Values": [projection("Shifts", p) for p in ["Shift", "Parts per hour", "P90 minutes", "Mean WIP",
                      "M1 blocked", "M2 processing", "M3 starved", "Finish log coverage"]]})
    visual("HourlyOutput", "clusteredColumnChart", "Departures by hour | select a bar to trace jobs",
           (8, 195, 605, 295), {"Category": [projection("Hours", "From minute")], "Y": [projection("Hours", "Output", True)]})
    visual("MatchedChanges", "tableEx", "Check M2 cycle time against added buffer capacity | paired vs baseline",
           (630, 195, 718, 295), {"Values": [projection("Shifts", p) for p in
           ["Shift", "Paired output change per hour", "Paired P90 change minutes", "Finish logs received", "Finish logs expected"]]})
    visual("RawEvents", "tableEx", "Representative job path per selected hour | simulator event sequence",
           (8, 510, 1340, 278), {"Values": [projection("Trace", p) for p in EVENTS]})
    print(f"Embedded {len(shifts)} shifts, {len(hours)} hours and {len(events)} trace rows in {root}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        build(db, args.out)
