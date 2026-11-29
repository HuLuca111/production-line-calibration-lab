"""Optional, native NIST SimPROCESD cross-check of the SimPy serial line.

No NIST import occurs until its adapter runs. Only service inputs and output
observation are shared; queuing, blocking and event scheduling remain native.
"""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
import math
import random
from importlib.metadata import version


@dataclass(frozen=True)
class Scenario:
    name: str
    capacities: tuple[int, ...]
    means: tuple[float, ...]
    mode: str = "deterministic"
    cv: float = 0.5

    def __post_init__(self) -> None:
        if len(self.means) != len(self.capacities) + 1:
            raise ValueError("There must be one more station than intermediate buffers.")
        if any(type(c) is not int or c < 1 for c in self.capacities):
            raise ValueError("Buffer capacities must be positive integers.")
        if any(not math.isfinite(m) or m <= 0 for m in self.means):
            raise ValueError("Service means must be finite and positive.")
        if self.mode not in ("deterministic", "lognormal", "product_mix"):
            raise ValueError("Unknown service mode.")
        if not math.isfinite(self.cv) or self.cv <= 0:
            raise ValueError("CV must be finite and positive.")


@dataclass(frozen=True)
class Result:
    engine: str
    departures: tuple[float, ...]
    operations: tuple[tuple[int, int, float, float], ...]
    transfers: tuple[tuple[int, int, float], ...]
    machines: tuple[tuple[str, int | None], ...]
    queues: tuple[tuple[int, ...], ...]


def service_sampler(scenario: Scenario, seed: int) -> Callable[[int, float], float]:
    """Independent station streams; FIFO operation index identifies the job.

    AAB mix is deterministic: A factors (0.75, 1, 1.25), B factors
    (1.75, 1.5, 0.75), repeating by station when there are >3 stations.
    """
    streams = [random.Random(seed + 1_000_003 * s) for s in range(len(scenario.means))]
    counters = [0] * len(scenario.means)
    sigma = math.sqrt(math.log1p(scenario.cv**2))

    def sample(station: int, _start: float) -> float:
        counters[station] += 1
        mean = scenario.means[station]
        if scenario.mode == "lognormal":
            return streams[station].lognormvariate(math.log(mean) - sigma**2 / 2, sigma)
        if scenario.mode == "product_mix":
            is_b = counters[station] % 3 == 0
            factors = (1.75, 1.5, 0.75) if is_b else (0.75, 1.0, 1.25)
            return mean * factors[station % 3]
        return mean

    return sample


def run_simpy(scenario: Scenario, horizon: float, *, seed: int) -> Result:
    from .line import Line

    _check_horizon(horizon)
    line = Line(scenario.capacities, service_sampler(scenario, seed), trace=True)
    line.advance(horizon)
    snapshot = line.snapshot()
    return Result(
        "SimPy",
        tuple(line.departures),
        tuple(sorted((o.job_id, o.station, o.started_at, o.finished_at) for o in line.operations)),
        tuple(sorted((e.job_id, e.station, e.time) for e in line.trace if e.kind == "transfer")),
        tuple((str(m.status), m.job_id) for m in snapshot.machines),
        snapshot.queues,
    )


def run_simprocesd(scenario: Scenario, horizon: float, *, seed: int) -> Result:
    """Use unmodified native Source, PartProcessor, Buffer and Sink objects.

    The pinned engine reads Python's global random generator for equal-time
    event priority. Save/restore that state; service draws use local RNGs.
    SimPROCESD includes events at its stopping time; observations are filtered
    to [0, horizon) to match Line.advance. State comparison needs a stop time
    strictly between events, as used by the benchmark.
    """
    from simprocesd.model import System
    from simprocesd.model.factory_floor import Buffer, PartGenerator, PartProcessor, Sink, Source

    if version("simprocesd") != "0.3.0":
        raise RuntimeError("The native state observer requires pinned simprocesd==0.3.0.")
    _check_horizon(horizon)
    previous_random = random.getstate()
    random.seed(seed ^ 0x51A7)
    try:
        system = System()
        source = Source(name="supply", part_generator=PartGenerator("job"), cycle_time=0)
        sample = service_sampler(scenario, seed)
        starts: dict[tuple[int, int], float] = {}
        operations: list[tuple[int, int, float, float]] = []
        transfers: list[tuple[int, int, float]] = []
        departures: list[float] = []
        processors = []
        buffers = []
        upstream = source

        def job_id(part) -> int:
            return int(part.name.rsplit("_", 1)[1])

        def start_callback(station: int):
            def receive(device, part):
                starts[job_id(part), station] = float(device.env.now)
                device.cycle_time = sample(station, float(device.env.now))
            return receive

        def finish_callback(station: int):
            def finish(device, part):
                job = job_id(part)
                operations.append((job, station, starts[job, station], float(device.env.now)))
            return finish

        def transfer_callback(station: int):
            def receive(device, part):
                transfers.append((job_id(part), station, float(device.env.now)))
            return receive

        for station in range(len(scenario.means)):
            processor = PartProcessor(name=f"M{station}", upstream=[upstream], cycle_time=1)
            processor.add_receive_part_callback(start_callback(station))
            processor.add_finish_processing_callback(finish_callback(station))
            processors.append(processor)
            if station < len(scenario.capacities):
                buffer = Buffer(name=f"B{station}", upstream=[processor], capacity=scenario.capacities[station])
                buffer.add_receive_part_callback(transfer_callback(station))
                buffers.append(buffer)
                upstream = buffer
            else:
                upstream = processor
        sink = Sink(name="sink", upstream=[upstream])
        sink.add_receive_part_callback(lambda device, _part: departures.append(float(device.env.now)))
        system.simulate(simulation_duration=horizon, print_summary=False)

        def machine_state(processor) -> tuple[str, int | None]:
            # Read-only instrumentation of pinned 0.3.0 state. No changes to
            # processing, capacity, transfer or scheduling implementation.
            if processor._output is not None:
                return ("blocked", job_id(processor._output))
            if processor._part is not None:
                return ("processing", job_id(processor._part))
            return ("idle", None)

        return Result(
            "NIST SimPROCESD",
            tuple(t for t in departures if t < horizon),
            tuple(sorted(o for o in operations if o[3] < horizon)),
            tuple(sorted(t for t in transfers if t[2] < horizon)),
            tuple(machine_state(p) for p in processors),
            tuple(tuple(job_id(p) for p in b.stored_parts) for b in buffers),
        )
    finally:
        random.setstate(previous_random)


def _check_horizon(horizon: float) -> None:
    if not math.isfinite(horizon) or horizon <= 0:
        raise ValueError("Horizon must be finite and positive.")


def compare(baseline: Result, candidate: Result, *, tolerance: float = 1e-9) -> dict:
    """Check full completed-operation timestamps and interstation transfers."""
    def max_error(first, second, identity_columns: int) -> float | None:
        if len(first) != len(second):
            return None
        maximum = 0.0
        for a, b in zip(first, second):
            if a[:identity_columns] != b[:identity_columns]:
                return None
            maximum = max(maximum, *(abs(x - y) for x, y in zip(a[identity_columns:], b[identity_columns:])))
        return maximum

    departure_error = max_error([(t,) for t in baseline.departures], [(t,) for t in candidate.departures], 0)
    operation_error = max_error(baseline.operations, candidate.operations, 2)
    transfer_error = max_error(baseline.transfers, candidate.transfers, 2)
    states_equal = baseline.machines == candidate.machines and baseline.queues == candidate.queues
    return {
        "departure_count_equal": len(baseline.departures) == len(candidate.departures),
        "max_departure_time_error": departure_error,
        "max_operation_time_error": operation_error,
        "max_transfer_time_error": transfer_error,
        "final_state_equal": states_equal,
        "passed": states_equal and all(e is not None and e <= tolerance for e in (departure_error, operation_error, transfer_error)),
    }


def throughput(result: Result, warmup: float, horizon: float) -> float:
    """Completed units per hour on the common half-open observation window."""
    if not 0 <= warmup < horizon:
        raise ValueError("Warm-up must be nonnegative and precede the horizon.")
    return sum(warmup <= t < horizon for t in result.departures) * 60 / (horizon - warmup)


def blocked_minutes(result: Result, horizon: float) -> tuple[float, ...]:
    """Completed processing until transfer, including right-censored blocking."""
    transfers = {(j, s): t for j, s, t in result.transfers}
    totals: dict[int, float] = defaultdict(float)
    for job, station, _start, finish in result.operations:
        if station < len(result.queues):
            totals[station] += max(0.0, transfers.get((job, station), horizon) - finish)
    return tuple(totals[s] for s in range(len(result.queues)))
