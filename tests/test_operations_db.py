import sqlite3
from dataclasses import FrozenInstanceError

import pytest

from line_calibration.line import Event
from line_calibration.operations_db import initialize_database, read_run_kpis, record_run


def event(time, station, job_id, kind):
    return Event(time, station, job_id, kind)


def database():
    connection = sqlite3.connect(":memory:")
    initialize_database(connection)
    return connection


def test_kpis_use_window_departures_full_history_p90_and_clipped_service():
    connection = database()
    events = [
        # Three completed jobs give a nearest-rank p90 equal to the largest flow.
        event(0, 0, 1, "start"), event(2, 0, 1, "finish"),
        event(3, 1, 1, "start"), event(5, 1, 1, "finish"),
        event(8, 2, 1, "start"), event(10, 2, 1, "finish"),
        event(6, 0, 2, "start"), event(7, 0, 2, "finish"),
        event(7, 1, 2, "start"), event(11, 1, 2, "finish"),
        event(12, 2, 2, "start"), event(18, 2, 2, "finish"),
        event(8, 0, 3, "start"), event(12, 0, 3, "finish"),
        event(13, 1, 3, "start"), event(14, 1, 3, "finish"),
        event(19, 2, 3, "start"), event(20, 2, 3, "finish"),
        # In flight at the observation boundary: its service is clipped at 20.
        event(19, 0, 4, "start"),
        event(20, 0, 5, "start"), event(21, 0, 5, "finish"),
        event(9, 0, 100, "blocked"), event(10, 1, 100, "transfer"),
    ]
    record_run(
        connection,
        scenario="fixture",
        seed=7,
        capacities=(1, 2),
        post_change_m2_minutes=0,
        observed_from=10,
        observed_until=20,
        events=events,
    )

    result = read_run_kpis(connection)
    assert len(result) == 1
    kpi = result[0]
    assert (kpi.scenario, kpi.seed, kpi.completed_jobs) == ("fixture", 7, 2)
    assert kpi.throughput_per_hour == pytest.approx(12.0)
    assert kpi.p90_flow_minutes == pytest.approx(12.0)
    assert kpi.m1_processing_utilization == pytest.approx(0.3)
    assert kpi.m2_processing_utilization == pytest.approx(0.2)
    assert kpi.m3_processing_utilization == pytest.approx(0.7)
    with pytest.raises(FrozenInstanceError):
        kpi.seed = 9


def test_no_completions_produces_null_p90_and_zero_throughput():
    connection = database()
    record_run(
        connection,
        scenario="empty",
        seed=1,
        capacities=(1, 1),
        post_change_m2_minutes=0,
        observed_from=5,
        observed_until=10,
        events=[event(4, 0, 1, "start"), event(6, 0, 1, "finish")],
    )
    kpi = read_run_kpis(connection)[0]
    assert kpi.completed_jobs == 0
    assert kpi.throughput_per_hour == 0
    assert kpi.p90_flow_minutes is None
    assert kpi.m1_processing_utilization == pytest.approx(0.2)
    assert kpi.m2_processing_utilization == 0


@pytest.mark.parametrize(
    "events",
    [
        [event(1, 0, 1, "finish")],  # orphan finish
        [event(1, 0, 1, "start"), event(2, 0, 1, "start")],  # duplicate start
        [event(1, 0, 1, "start"), event(2, 0, 1, "finish"), event(3, 0, 1, "finish")],
        [event(1, 3, 1, "start")],  # invalid station
        [event(float("nan"), 0, 1, "start")],
        [event(2, 0, 1, "start"), event(1, 0, 1, "finish")],  # reversed times
        [event(1, 2, 1, "start"), event(2, 2, 1, "finish")],  # final op without M1
    ],
)
def test_rejects_malformed_service_traces_transactionally(events):
    connection = database()
    with pytest.raises(ValueError):
        record_run(
            connection,
            scenario="bad",
            seed=1,
            capacities=(1, 1),
            post_change_m2_minutes=0,
            observed_from=0,
            observed_until=10,
            events=events,
        )
    assert read_run_kpis(connection) == []


def test_duplicate_run_key_is_rejected_without_partial_rows():
    connection = database()
    kwargs = dict(
        scenario="same", seed=1, capacities=(1, 1), post_change_m2_minutes=0,
        observed_from=0, observed_until=10,
        events=[event(1, 0, 1, "start"), event(2, 0, 1, "finish")],
    )
    record_run(connection, **kwargs)
    with pytest.raises(sqlite3.IntegrityError):
        record_run(connection, **kwargs)
    assert len(read_run_kpis(connection)) == 1
