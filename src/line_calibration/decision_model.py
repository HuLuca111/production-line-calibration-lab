"""Observable telemetry and matched counterfactual kernels for the decision study.

No decision-facing function accepts a scenario label or a truth future. Scenario
knowledge is confined to history generation and independent truth evaluation.
"""

from collections.abc import Callable
from dataclasses import dataclass
from math import log, log1p, sqrt

import numpy as np
from numpy.typing import NDArray
from scipy.stats import lognorm

from line_calibration.forecast import GAMMA_SHAPE, SERVICE_CV, remaining_service_times
from line_calibration.line import Line, Operation, Snapshot, Status

CAPACITIES = (3, 3)
NOMINAL = (0.90, 1.00, 1.10)
BASELINE = 100
DECISION_ORIGIN = 160
HORIZON = 30
LAG = 40
WINDOW = 20
GRID = 0.5
PACKET_CAP = 4
PACKET_COST = 0.05
ACTION_FACTOR = 0.75
SCENARIOS = ("stable", "abrupt_m2", "gradual_m2", "bottleneck_shift")
STREAMS = ("states", "stations", "sink")
POLICIES = ("fixed", "periodic", "state_trigger")
LOG_SIGMA = sqrt(log1p(SERVICE_CV**2))


@dataclass(frozen=True)
class Action:
    name: str
    station: int | None
    cost: float


ACTIONS = (Action("keep", None, 0.0), Action("m2", 1, 2.5), Action("m3", 2, 2.5))


@dataclass(frozen=True)
class DecisionConfig:
    replications: int = 80
    forecast_particles: int = 24
    truth_particles: int = 128
    first_seed: int = 4200

    def __post_init__(self) -> None:
        for name, minimum in (("replications", 2), ("forecast_particles", 1), ("truth_particles", 2)):
            value = getattr(self, name)
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer of at least {minimum}.")
        if type(self.first_seed) is not int or self.first_seed < 0:
            raise ValueError("first_seed must be a nonnegative integer.")


@dataclass(frozen=True)
class History:
    snapshots: tuple[Snapshot, ...]
    operations: tuple[Operation, ...]
    departures: tuple[float, ...]


@dataclass(frozen=True)
class Observation:
    """A delivered packet, without scenario labels or any latent duration."""

    snapshot: Snapshot
    state_samples: tuple[Snapshot, ...]
    operations: tuple[Operation, ...]
    departures: tuple[float, ...]
    cutoffs: dict[str, int]
    baseline_sink_rate: float


def scenario_mean(scenario: str, station: int, started_at: float) -> float:
    """True service mean; called only by truth simulation and evaluation."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    if started_at >= 110:
        if scenario == "abrupt_m2" and station == 1:
            return 1.60
        if scenario == "gradual_m2" and station == 1:
            return 1.0 + 0.60 * min(1.0, (started_at - 110) / 60)
        if scenario == "bottleneck_shift":
            if station == 1 and started_at < 135:
                return 1.55
            if station == 2 and started_at >= 135:
                return 1.65
    return NOMINAL[station]


def make_history(scenario: str, seed: int) -> History:
    """One physical path, archived beyond decisions solely for later scoring."""
    streams = [np.random.default_rng(stream) for stream in np.random.SeedSequence([seed, 101]).spawn(3)]

    def duration(station: int, started: float) -> float:
        mean = scenario_mean(scenario, station, started)
        return float(streams[station].lognormal(log(mean) - LOG_SIGMA**2 / 2, LOG_SIGMA))

    line = Line(CAPACITIES, duration)
    snapshots = []
    for index in range(int((DECISION_ORIGIN + HORIZON) / GRID) + 1):
        line.advance(index * GRID)
        snapshots.append(line.snapshot())
    return History(tuple(snapshots), tuple(line.operations), tuple(line.departures))


def available_view(history: History, stream: str, refresh: int) -> Observation:
    """Enforce delivery cutoffs before constructing any decision-facing data."""
    if stream not in STREAMS or not BASELINE <= refresh <= DECISION_ORIGIN:
        raise ValueError("Expected a known stream and a refresh in [100,160].")
    cutoffs = {name: refresh if name == stream else max(BASELINE, refresh - LAG) for name in STREAMS}
    samples = tuple(state for state in history.snapshots if cutoffs["states"] - WINDOW <= state.time <= cutoffs["states"])
    if not samples or samples[-1].time != cutoffs["states"]:
        raise ValueError("History does not contain the delivered state cutoff.")
    operations = tuple(op for op in history.operations if cutoffs["stations"] - WINDOW <= op.finished_at < cutoffs["stations"])
    departures = tuple(time for time in history.departures if cutoffs["sink"] - WINDOW <= time < cutoffs["sink"])
    baseline_rate = sum(BASELINE - WINDOW <= time < BASELINE for time in history.departures) / WINDOW
    return Observation(samples[-1], samples, operations, departures, cutoffs, baseline_rate)


def fit_model(view: Observation) -> tuple[float, float, float]:
    """Estimate service means using delivered data, with no scenario lookup."""
    station_values: list[list[float]] = [[], [], []]
    for op in view.operations:
        station_values[op.station].append(op.finished_at - op.started_at)
    values = station_values
    parameter_cutoff = view.cutoffs["stations"]
    if view.cutoffs["states"] > parameter_cutoff:
        # Reconstruct completed processing from coarse machine ages. A job still
        # processing in the last sample is censored and contributes no duration.
        largest_age: dict[tuple[int, int], float] = {}
        for state in view.state_samples:
            for station, machine in enumerate(state.machines):
                if machine.status == Status.PROCESSING and machine.job_id is not None:
                    key = (station, machine.job_id)
                    largest_age[key] = max(largest_age.get(key, 0.0), machine.elapsed)
        censored = {(station, machine.job_id) for station, machine in enumerate(view.snapshot.machines) if machine.status == Status.PROCESSING}
        values = [[], [], []]
        for (station, job), age in largest_age.items():
            if (station, job) not in censored:
                values[station].append(age + GRID / 2)
        parameter_cutoff = view.cutoffs["states"]
    means = tuple((sum(items) + 3 * prior) / (len(items) + 3) for items, prior in zip(values, NOMINAL))
    if view.cutoffs["sink"] > parameter_cutoff:
        current_rate = len(view.departures) / WINDOW
        # Proportional scaling is deliberately unable to localize a bottleneck.
        ratio = min(2.5, max(0.65, view.baseline_sink_rate / max(0.1, current_rate)))
        means = tuple(mean * ratio for mean in means)
    return means


def schedule_updates(history: History, stream: str, policy: str, *, until: int = DECISION_ORIGIN) -> tuple[int, ...]:
    """Select refresh times using only cached observations; scouting is not free."""
    if stream not in STREAMS or policy not in POLICIES:
        raise ValueError("Unknown stream or update policy.")
    if policy == "fixed":
        return ()
    if policy == "periodic":
        return tuple(time for time in (110, 125, 145, 160) if time <= until)
    updates: list[int] = []
    last = BASELINE
    cached = available_view(history, stream, last)
    for time in range(105, min(until, DECISION_ORIGIN) + 1, 5):
        means = fit_model(cached)
        state = cached.snapshot
        pressure = (
            any(machine.status == Status.BLOCKED for machine in state.machines)
            or state.machines[-1].status == Status.IDLE
            or any(abs(mean / nominal - 1) >= 0.20 for mean, nominal in zip(means, NOMINAL))
        )
        if time - last >= 20 or (pressure and time - last >= 10):
            updates.append(time)
            last = time
            cached = available_view(history, stream, time)
            if len(updates) == PACKET_CAP:
                break
    return tuple(updates)


def rule_action(view: Observation, means: tuple[float, ...]) -> str:
    """Transparent fluid-capacity rule on the same fitted delivered inputs.

    The packet is accepted explicitly to make the shared-information boundary
    visible; this rule intentionally ignores its transient machine state.
    """
    if view.snapshot.time > DECISION_ORIGIN:
        raise ValueError("Rule received a future state.")
    utility = []
    for action in ACTIONS:
        adjusted = [mean * (ACTION_FACTOR if station == action.station else 1) for station, mean in enumerate(means)]
        utility.append(HORIZON / max(adjusted) - action.cost)
    return ACTIONS[int(np.argmax(utility))].name


def _gamma_residuals(snapshot: Snapshot, means: tuple[float, ...], quantiles: NDArray) -> tuple[float, ...]:
    return tuple(
        float(remaining_service_times(means[station], machine.elapsed, np.array([quantiles[station]]))[0])
        if machine.status == Status.PROCESSING else 0.0
        for station, machine in enumerate(snapshot.machines)
    )


def _future_line(snapshot: Snapshot, units: NDArray, residuals: tuple[float, ...], mean_at_start: Callable[[int, float], float], origin: int, action: Action, factor: float) -> Line:
    indices = [0, 0, 0]

    def duration(station: int, started: float) -> float:
        index = indices[station]
        indices[station] += 1
        if index >= units.shape[1]:
            raise RuntimeError("Preallocated random tape exhausted.")
        value = float(units[station, index]) * mean_at_start(station, started)
        return value * factor if station == action.station and started >= origin else value

    return Line(CAPACITIES, duration, snapshot=snapshot, remaining_duration=lambda station, _: residuals[station], record_operations=False)


def forecast_actions(view: Observation, means: tuple[float, ...], origin: int, particles: int, seed: int, *, action_factor: float = ACTION_FACTOR, actions: tuple[Action, ...] = ACTIONS) -> NDArray:
    """Gamma rollouts, including nowcasting from whatever state was delivered."""
    if origin < view.snapshot.time or particles < 1:
        raise ValueError("Forecast needs positive particles and no future snapshot.")
    rng = np.random.default_rng(np.random.SeedSequence([seed, 202]))
    now_units = rng.gamma(GAMMA_SHAPE, 1 / GAMMA_SHAPE, (particles, 3, 256))
    future_units = rng.gamma(GAMMA_SHAPE, 1 / GAMMA_SHAPE, (particles, 3, 256))
    quantiles = 1 - rng.random((particles, 2, 3))
    counts = np.empty((particles, len(actions)), dtype=np.float64)
    mean_at_start = lambda station, _: means[station]
    for index in range(particles):
        if view.snapshot.time < origin:
            residuals = _gamma_residuals(view.snapshot, means, quantiles[index, 0])
            nowcast = _future_line(view.snapshot, now_units[index], residuals, mean_at_start, origin, ACTIONS[0], action_factor)
            nowcast.advance(origin)
            state = nowcast.snapshot()
        else:
            state = view.snapshot
        residuals = _gamma_residuals(state, means, quantiles[index, 1])
        for action_index, action in enumerate(actions):
            line = _future_line(state, future_units[index], residuals, mean_at_start, origin, action, action_factor)
            line.advance(origin + HORIZON)
            counts[index, action_index] = len(line.departures)
    return counts


def truth_actions(scenario: str, snapshot: Snapshot, particles: int, seed: int, *, action_factor: float = ACTION_FACTOR) -> NDArray:
    """Independent matched lognormal futures from the same actual true state.

    Residuals condition on observable ages and scenario-specific means at the
    original service starts. Current jobs are unaffected by either intervention.
    """
    if particles < 1:
        raise ValueError("Truth evaluation needs at least one future.")
    rng = np.random.default_rng(np.random.SeedSequence([seed, 303]))
    units = rng.lognormal(-LOG_SIGMA**2 / 2, LOG_SIGMA, (particles, 3, 256))
    quantiles = 1 - rng.random((particles, 3))
    residuals = np.zeros((particles, 3))
    for station, machine in enumerate(snapshot.machines):
        if machine.status == Status.PROCESSING:
            mean = scenario_mean(scenario, station, snapshot.time - machine.elapsed)
            scale = mean * np.exp(-LOG_SIGMA**2 / 2)
            survival = lognorm.sf(machine.elapsed, LOG_SIGMA, scale=scale)
            residuals[:, station] = lognorm.isf(survival * quantiles[:, station], LOG_SIGMA, scale=scale) - machine.elapsed
    if not np.all(np.isfinite(residuals) & (residuals >= 0)):
        raise ValueError("Could not sample finite positive truth residuals.")
    counts = np.empty((particles, len(ACTIONS)), dtype=np.float64)
    for index in range(particles):
        for action_index, action in enumerate(ACTIONS):
            line = _future_line(snapshot, units[index], tuple(residuals[index]), lambda station, started: scenario_mean(scenario, station, started), int(snapshot.time), action, action_factor)
            line.advance(snapshot.time + HORIZON)
            counts[index, action_index] = len(line.departures)
    return counts
