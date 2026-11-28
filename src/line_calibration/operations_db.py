"""SQLite persistence and SQL-backed run KPIs for operations traces."""

import math
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from importlib.resources import files

from line_calibration.line import Event


@dataclass(frozen=True)
class RunKpis:
    scenario: str
    seed: int
    completed_jobs: int
    throughput_per_hour: float
    p90_flow_minutes: float | None
    m1_processing_utilization: float
    m2_processing_utilization: float
    m3_processing_utilization: float


def initialize_database(connection: sqlite3.Connection) -> None:
    """Create the run and operation tables if they do not already exist."""
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS runs (
            scenario TEXT NOT NULL,
            seed INTEGER NOT NULL,
            buffer_m1_m2 INTEGER NOT NULL,
            buffer_m2_m3 INTEGER NOT NULL,
            post_change_m2_minutes REAL NOT NULL,
            observed_from REAL NOT NULL,
            observed_until REAL NOT NULL,
            PRIMARY KEY (scenario, seed),
            CHECK (observed_until > observed_from)
        );
        CREATE TABLE IF NOT EXISTS operations (
            scenario TEXT NOT NULL,
            seed INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            station INTEGER NOT NULL CHECK (station BETWEEN 0 AND 2),
            started_at REAL NOT NULL,
            finished_at REAL,
            PRIMARY KEY (scenario, seed, job_id, station),
            FOREIGN KEY (scenario, seed) REFERENCES runs(scenario, seed),
            CHECK (finished_at IS NULL OR finished_at >= started_at)
        );
        """
    )


def record_run(
    connection: sqlite3.Connection,
    *,
    scenario: str,
    seed: int,
    capacities: tuple[int, int],
    post_change_m2_minutes: float,
    observed_from: float,
    observed_until: float,
    events: Iterable[Event],
) -> None:
    """Validate and atomically store a run and its service intervals."""
    if not isinstance(scenario, str) or not scenario:
        raise ValueError("Scenario must be a nonempty string.")
    if type(seed) is not int:
        raise ValueError("Seed must be an integer.")
    if len(capacities) != 2 or any(type(value) is not int or value < 1 for value in capacities):
        raise ValueError("Capacities must contain two positive integers.")
    post_change_m2_minutes = _finite(post_change_m2_minutes, "post-change time")
    observed_from = _finite(observed_from, "observation start")
    observed_until = _finite(observed_until, "observation end")
    if observed_from < 0 or observed_until <= observed_from:
        raise ValueError("Observation bounds must be nonnegative and increasing.")

    starts: dict[tuple[int, int], float] = {}
    finishes: dict[tuple[int, int], float] = {}
    for item in events:
        if item.kind not in ("start", "finish"):
            continue
        time = _finite(item.time, "event time")
        if time < 0 or type(item.station) is not int or not 0 <= item.station <= 2:
            raise ValueError("Service events require a nonnegative time and station 0, 1, or 2.")
        if type(item.job_id) is not int or item.job_id < 1:
            raise ValueError("Service events require a positive integer job ID.")
        key = (item.job_id, item.station)
        target = starts if item.kind == "start" else finishes
        if key in target:
            raise ValueError(f"Duplicate {item.kind} for job {item.job_id}, station {item.station}.")
        target[key] = time

    if not finishes.keys() <= starts.keys():
        raise ValueError("Every finish must have a matching start.")
    if any(finish < starts[key] for key, finish in finishes.items()):
        raise ValueError("An operation cannot finish before it starts.")
    started_jobs = {job_id for job_id, station in starts if station == 0}
    if any(station == 2 and job_id not in started_jobs for job_id, station in starts):
        raise ValueError("A final-station operation requires an M1 start.")

    rows = [
        (scenario, seed, job_id, station, start, finishes.get((job_id, station)))
        for (job_id, station), start in sorted(starts.items())
    ]
    with connection:
        connection.execute(
            """INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (scenario, seed, capacities[0], capacities[1], post_change_m2_minutes,
             observed_from, observed_until),
        )
        connection.executemany(
            """INSERT INTO operations VALUES (?, ?, ?, ?, ?, ?)""", rows
        )


def read_run_kpis(connection: sqlite3.Connection) -> list[RunKpis]:
    """Read KPIs calculated by the packaged SQLite query."""
    query = files(__package__).joinpath("operations_kpis.sql").read_text(encoding="utf-8")
    return [RunKpis(*row) for row in connection.execute(query)]


def _finite(value: float, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be finite.") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite.")
    return number
