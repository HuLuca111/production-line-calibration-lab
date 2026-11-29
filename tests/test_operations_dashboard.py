import sqlite3

import pytest

from line_calibration.line import Line
from line_calibration.operations_db import initialize_database, read_run_kpis, record_run
from line_calibration.operations_dashboard import create_event_table, record_events, dashboard_data


def test_exact_blocking_wip_and_right_open_window():
    line = Line((1, 1), lambda station, t: (1, 3, 1)[station], trace=True)
    line.advance(9)
    with sqlite3.connect(":memory:") as db:
        initialize_database(db)
        create_event_table(db)
        record_run(db, scenario="fixture", seed=1, capacities=(1, 1),
                   post_change_m2_minutes=3, observed_from=4, observed_until=9,
                   events=line.trace)
        record_events(db, "fixture", 1, line.trace)
        [result] = dashboard_data(db, read_run_kpis(db))
    # Departures at 5 and 8. Jobs four and five start at 4 and 7.
    # WIP is 4, 3, 3, 4, 3 across the five one-minute intervals.
    assert result["completed_jobs"] == 2
    assert result["mean_wip"] == pytest.approx(17 / 5)
    assert result["blocked_m1"] == pytest.approx(3 / 5)
    assert result["starved_m3"] == pytest.approx(3 / 5)
    assert result["received_logs"] == 0
    assert result["expected_logs"] > 0
    assert sum(bucket["departures"] for bucket in result["hours"]) == 2
    assert result["hours"][0]["events"]
