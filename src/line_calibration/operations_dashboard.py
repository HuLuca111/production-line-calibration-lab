"""Trace-backed shift metrics and portable operations dashboard."""
import json
import sqlite3
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path

from line_calibration.line import Event
from line_calibration.operations_db import RunKpis
from line_calibration.study import write_csv


def create_event_table(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE events (
            scenario TEXT NOT NULL, seed INTEGER NOT NULL, seq INTEGER NOT NULL,
            event_time REAL NOT NULL, station INTEGER NOT NULL, job_id INTEGER NOT NULL,
            kind TEXT NOT NULL, PRIMARY KEY (scenario, seed, seq),
            FOREIGN KEY (scenario, seed) REFERENCES runs(scenario, seed)
        );
        CREATE INDEX event_by_job ON events(scenario, seed, job_id, station, kind);
        CREATE INDEX event_by_clock ON events(scenario, seed, event_time);
    """)


def record_events(db: sqlite3.Connection, scenario: str, seed: int, trace: list[Event]) -> None:
    with db:
        db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?)", (
            (scenario, seed, seq, e.time, e.station, e.job_id, e.kind) for seq, e in enumerate(trace)
        ))


def hourly_trace(db: sqlite3.Connection, scenario: str, seed: int, start: float, end: float) -> list[dict]:
    hours = []
    while start < end:
        stop = min(end, start + 60)
        args = (scenario, seed, start, stop)
        count, job, departing_job = db.execute("""
            SELECT COUNT(CASE WHEN kind='departure' THEN 1 END),
                   MIN(CASE WHEN kind='blocked' THEN job_id END),
                   MIN(CASE WHEN kind='departure' THEN job_id END)
            FROM events WHERE scenario=? AND seed=? AND event_time>=? AND event_time<?
        """, args).fetchone()
        # A representative blocked job when one exists, otherwise a departing job.
        trace = db.execute("""
            SELECT seq,event_time,station,job_id,kind FROM events
            WHERE scenario=? AND seed=? AND job_id=? ORDER BY seq
        """, (scenario, seed, job if job is not None else departing_job))
        hours.append(dict(start=start, end=stop, departures=count, events=list(trace)))
        start = stop
    return hours


def dashboard_data(db: sqlite3.Connection, kpis: list[RunKpis]) -> list[dict]:
    rows = {(k.scenario, k.seed): dict(asdict(k), expected_logs=0, received_logs=0) for k in kpis}
    query = files(__package__).joinpath("dashboard_kpis.sql").read_text(encoding="utf-8")
    for case, seed, start, end, wip, station, blocked, starved, expected, received in db.execute(query):
        row = rows[case, seed]
        row.update(window_start=start, window_end=end, mean_wip=wip)
        row[f"blocked_m{station + 1}"] = blocked
        row[f"starved_m{station + 1}"] = starved
        row["expected_logs"] += expected
        row["received_logs"] += received
    for (case, seed), row in rows.items():
        row["hours"] = hourly_trace(db, case, seed, row["window_start"], row["window_end"])
        if sum(hour["departures"] for hour in row["hours"]) != row["completed_jobs"]:
            raise ValueError(f"Raw departures disagree with SQL shift output for {case}/{seed}")
    return list(rows.values())


def write_dashboard(db: sqlite3.Connection, kpis: list[RunKpis], output: Path) -> None:
    rows = dashboard_data(db, kpis)
    write_csv(output / "shift-metrics.csv", ({k: v for k, v in row.items() if k != "hours"} for row in rows))
    template = files(__package__).joinpath("dashboard.html").read_text(encoding="utf-8")
    payload = json.dumps(rows, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    (output / "dashboard.html").write_text(template.replace("__SHIFT_DATA__", payload), encoding="utf-8")
