import numpy as np

from line_calibration.forecast import forecast_completions, remaining_service_times
from line_calibration.line import MachineState, Snapshot, Status


def test_remaining_time_is_conditioned_on_surviving_to_elapsed_time():
    quantiles = np.array([0.1, 0.5, 0.9])
    remaining = remaining_service_times(mean=1.0, elapsed=2.0, survival_quantiles=quantiles)
    assert np.all(remaining > 0)
    assert np.all(np.diff(remaining) < 0)
    assert remaining[1] < 0.2


def test_forecast_is_reproducible_and_leaves_snapshot_unchanged():
    snapshot = Snapshot(
        120.0,
        (MachineState(Status.BLOCKED, 3), MachineState(Status.PROCESSING, 1, 0.2)),
        ((2,),),
        4,
    )
    first = forecast_completions(snapshot, (1,), (1.0, 2.0), 10.0, 8, seed=42)
    second = forecast_completions(snapshot, (1,), (1.0, 2.0), 10.0, 8, seed=42)
    assert first == second
    assert len(first) == 8
    assert all(count > 0 for count in first)
    assert snapshot.queues == ((2,),)


def test_future_means_change_new_service_without_changing_in_progress_residuals(monkeypatch):
    import line_calibration.forecast as forecast_module

    snapshot = Snapshot(
        0.0,
        (MachineState(Status.PROCESSING, 1, 0.4), MachineState(Status.IDLE)),
        ((),),
        2,
    )
    sampled_residuals = []
    sample_residuals = forecast_module.remaining_service_times

    def capture_residuals(*args, **kwargs):
        residuals = sample_residuals(*args, **kwargs)
        sampled_residuals.append(residuals.copy())
        return residuals

    monkeypatch.setattr(forecast_module, "remaining_service_times", capture_residuals)
    baseline = forecast_completions(snapshot, (1,), (1.0, 1.0), 5.0, 1, seed=7)
    faster_future_station = forecast_completions(
        snapshot, (1,), (1.0, 1.0), 5.0, 1, seed=7, future_means=(1.0, 0.1)
    )

    assert np.array_equal(sampled_residuals[0], sampled_residuals[1])
    assert faster_future_station[0] > baseline[0]
