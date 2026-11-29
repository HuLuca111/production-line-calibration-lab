"""Cross-engine checks; optional NIST integration runs in its pinned environment."""

import importlib.util
from dataclasses import replace

import pytest

from line_calibration.cross_engine import Scenario, blocked_minutes, compare, run_simpy, run_simprocesd, throughput


HAS_NIST = importlib.util.find_spec("simprocesd") is not None
nist_required = pytest.mark.skipif(not HAS_NIST, reason="Install benchmarks/cross_engine/requirements.lock")


def test_invalid_shape_rejected_before_either_engine_runs():
    with pytest.raises(ValueError, match="one more station"):
        Scenario("bad", (1,), (1.0,))


def test_baseline_retains_finished_job_while_buffer_is_full():
    scenario = Scenario("blocking", (1,), (1.0, 5.0))
    result = run_simpy(scenario, 4.5, seed=41)
    assert result.machines == (("blocked", 3), ("processing", 1))
    assert result.queues == ((2,),)
    assert (3, 0, 2.0, 3.0) in result.operations
    assert blocked_minutes(result, 4.5) == (1.5,)


def test_comparison_rejects_changed_departure_or_transfer_or_buffer_state():
    result = run_simpy(Scenario("blocking", (1,), (1.0, 5.0)), 14.5, seed=1)
    assert compare(result, result)["passed"]
    assert not compare(result, replace(result, departures=result.departures[:-1]))["passed"]
    assert not compare(result, replace(result, transfers=result.transfers[:-1]))["passed"]
    assert not compare(result, replace(result, queues=((),)))["passed"]
    changed = ((result.departures[0] + 0.1),) + result.departures[1:]
    assert not compare(result, replace(result, departures=changed))["passed"]


def test_throughput_uses_half_open_warmup_window():
    result = run_simpy(Scenario("timing", (1,), (1.0, 2.0)), 9.25, seed=1)
    assert throughput(result, 3.0, 9.0) == 30.0


@nist_required
def test_native_nist_buffer_blocks_after_service_and_preserves_fifo():
    scenario = Scenario("blocking", (1,), (1.0, 5.0))
    expected = run_simpy(scenario, 4.5, seed=41)
    actual = run_simprocesd(scenario, 4.5, seed=41)
    assert actual.machines == expected.machines
    assert actual.queues == expected.queues
    assert actual.operations == expected.operations
    assert compare(expected, actual)["passed"]


@nist_required
@pytest.mark.parametrize("capacity", [1, 3])
def test_native_engines_match_hand_calculated_departures(capacity):
    scenario = Scenario("deterministic", (capacity,), (1.0, 2.0))
    baseline = run_simpy(scenario, 9.25, seed=4)
    nist = run_simprocesd(scenario, 9.25, seed=4)
    assert baseline.departures == nist.departures == (3.0, 5.0, 7.0, 9.0)
    assert compare(baseline, nist)["passed"]


@nist_required
def test_half_open_measurement_removes_nist_inclusive_stop_event():
    scenario = Scenario("boundary", (1,), (1.0, 2.0))
    assert run_simpy(scenario, 7.0, seed=1).departures == (3.0, 5.0)
    assert run_simprocesd(scenario, 7.0, seed=1).departures == (3.0, 5.0)


@nist_required
@pytest.mark.parametrize("mode", ["lognormal", "product_mix"])
def test_native_engines_match_stochastic_and_job_dependent_service(mode):
    scenario = Scenario(mode, (1, 2), (1.0, 1.2, 0.9), mode=mode)
    baseline = run_simpy(scenario, 120.25, seed=171)
    nist = run_simprocesd(scenario, 120.25, seed=171)
    assert len(baseline.departures) > 40
    assert compare(baseline, nist)["passed"]


@nist_required
def test_nist_tie_breaker_does_not_change_callers_random_state():
    import random

    random.seed(185)
    before = random.getstate()
    run_simprocesd(Scenario("ties", (1,), (1.0, 1.0)), 12.25, seed=18)
    assert random.getstate() == before
