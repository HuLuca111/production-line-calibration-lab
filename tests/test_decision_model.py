"""Decision-study safeguards: telemetry boundaries, matched actions and costs."""

from dataclasses import replace

import numpy as np
import pytest

from line_calibration.decision_model import (
    ACTIONS,
    DECISION_ORIGIN,
    DecisionConfig,
    available_view,
    fit_model,
    forecast_actions,
    make_history,
    rule_action,
    schedule_updates,
    truth_actions,
)
from line_calibration.line import MachineState, Snapshot, Status


@pytest.fixture(scope="module")
def history():
    return make_history("abrupt_m2", 4200)


def test_stream_packet_exposes_only_its_own_fresh_channel(history):
    for stream in ("states", "stations", "sink"):
        view = available_view(history, stream, 160)
        assert view.cutoffs[stream] == 160
        assert all(cutoff == 120 for key, cutoff in view.cutoffs.items() if key != stream)
        assert view.snapshot.time == view.cutoffs["states"]
        assert all(op.finished_at < view.cutoffs["stations"] for op in view.operations)
        assert all(time < view.cutoffs["sink"] for time in view.departures)


def test_future_history_cannot_change_visible_fit_or_update_schedule(history):
    # Deleting future records must not change anything available at minute 140.
    prefix = replace(
        history,
        snapshots=tuple(state for state in history.snapshots if state.time <= 140),
        operations=tuple(op for op in history.operations if op.finished_at < 140),
        departures=tuple(time for time in history.departures if time < 140),
    )
    for stream in ("states", "stations", "sink"):
        assert fit_model(available_view(history, stream, 140)) == fit_model(available_view(prefix, stream, 140))
        assert schedule_updates(history, stream, "state_trigger", until=140) == schedule_updates(prefix, stream, "state_trigger", until=140)


def test_fixed_leaves_budget_unused_and_trigger_never_exceeds_cap(history):
    assert schedule_updates(history, "states", "fixed") == ()
    assert len(schedule_updates(history, "states", "periodic")) == 4
    for stream in ("states", "stations", "sink"):
        updates = schedule_updates(history, stream, "state_trigger")
        assert 1 <= len(updates) <= 4
        assert updates == tuple(sorted(set(updates)))
        assert all(100 < time <= DECISION_ORIGIN for time in updates)


def test_counterfactuals_share_randomness_and_charge_equal_nonzero_cost(history):
    snapshot = next(state for state in history.snapshots if state.time == DECISION_ORIGIN)
    outcomes = truth_actions("abrupt_m2", snapshot, 12, 7, action_factor=1.0)
    assert np.array_equal(outcomes[:, 0], outcomes[:, 1])
    assert np.array_equal(outcomes[:, 0], outcomes[:, 2])
    costs = np.array([action.cost for action in ACTIONS])
    assert costs[0] == 0 < costs[1] == costs[2]
    utilities = outcomes - costs
    assert np.all(utilities[:, 0] > utilities[:, 1])
    assert np.all(utilities[:, 0] > utilities[:, 2])


def test_forecast_repeats_without_mutating_observations_and_respects_zero_effect(history):
    view = available_view(history, "stations", 140)
    model = fit_model(view)
    first = forecast_actions(view, model, 160, 8, 55, action_factor=1.0)
    second = forecast_actions(view, model, 160, 8, 55, action_factor=1.0)
    assert np.array_equal(first, second)
    assert np.array_equal(first[:, 0], first[:, 1])
    assert np.array_equal(first[:, 0], first[:, 2])
    assert view.snapshot.time == 100


def test_interventions_do_not_shorten_the_job_already_processing(monkeypatch):
    import line_calibration.decision_model as model

    monkeypatch.setattr(model, "HORIZON", 0.1)
    snapshot = Snapshot(
        160.0,
        (MachineState(Status.IDLE), MachineState(Status.IDLE), MachineState(Status.PROCESSING, 1, 0.0)),
        ((), ()),
        2,
    )
    # In this short interval upstream cannot supply another job. Even a 99%
    # speedup must leave the in-progress sink operation's departure unchanged.
    counts = truth_actions("stable", snapshot, 64, 42, action_factor=0.01)
    assert np.array_equal(counts[:, 0], counts[:, 2])
    assert counts[:, 0].sum() == 0


@pytest.mark.parametrize("kwargs", [{"replications": 1}, {"forecast_particles": 0}, {"truth_particles": 1}])
def test_config_rejects_unreportable_studies(kwargs):
    with pytest.raises(ValueError):
        DecisionConfig(**kwargs)


def test_transparent_rule_can_keep_or_target_either_station_without_oracle_inputs(history):
    view = available_view(history, "stations", 160)
    assert rule_action(view, (0.9, 1.0, 1.0)) == "keep"
    assert rule_action(view, (0.9, 1.8, 1.0)) == "m2"
    assert rule_action(view, (0.9, 1.0, 1.8)) == "m3"
