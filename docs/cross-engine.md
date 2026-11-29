# Independent simulator benchmark

The baseline `line_calibration.line.Line` runs on SimPy 4.1.2. This benchmark
rebuilds the same serial line with the **actual NIST SimPROCESD 0.3.0** package:
native `System`, `Source`, `PartProcessor`, `Buffer` and `Sink` objects. The NIST
event scheduler and part-transfer implementation are unmodified. This is an
independent event-engine check, not a second invocation of the baseline.

NIST identifies this package and links its distribution on its
[software page](https://www.nist.gov/services-resources/software/simprocesd).
The [NIST release announcement](https://www.nist.gov/news-events/news/2024/09/nist-releases-new-version-simprocesd-software-discrete-event-manufacturing)
identifies version 0.3.0 and its native manufacturing objects. The downloaded
[PyPI distribution](https://pypi.org/project/simprocesd/0.3.0/) was
`simprocesd-0.3.0-py3-none-any.whl`, SHA256
`680022ae3bc27f5e9a4f4ad77f387af69393f4461145fffa198c0d29446dd3e1`.
The reports also hash the installed NIST event-loop source, baseline, adapter
and benchmark runner. The package wheel and local virtual environment are
ignored by Git; both are obtained through the optional installation below.

## Reproduce

Use Python 3.12. From the repository root, the complete PowerShell workflow is:

```powershell
python -m venv benchmarks/cross_engine/.venv
benchmarks/cross_engine/.venv/Scripts/python.exe -m pip install -r benchmarks/cross_engine/requirements.lock
$env:PYTHONPATH = (Resolve-Path src).Path
benchmarks/cross_engine/.venv/Scripts/python.exe -m pytest tests/test_cross_engine.py -q
benchmarks/cross_engine/.venv/Scripts/python.exe benchmarks/cross_engine/run.py --profile smoke
benchmarks/cross_engine/.venv/Scripts/python.exe benchmarks/cross_engine/run.py --profile full
benchmarks/cross_engine/.venv/Scripts/python.exe -m pip check
```

On POSIX, use `python3.12 -m venv benchmarks/cross_engine/.venv`, substitute
`benchmarks/cross_engine/.venv/bin/python` for the interpreter, and use
`PYTHONPATH=src` on the pytest command. The runner inserts this repository's
`src` path itself, so an editable installation pointing to another checkout
cannot silently select a different baseline. The environment has no inherited
system packages and does not change the project's default dependencies or lock.
Use `--output path/to/report.json` to retain another run. Every run writes a
JSON report and a deterministic-operation `.trace.csv` next to it, and exits
nonzero if a comparison or hand calculation fails.

## Matched model

| Property | Both engines |
| --- | --- |
| Initial state | Empty line, idle machines, simulation time zero |
| Supply and sink | Infinite raw supply; unrestricted final sink |
| Stations | One job on each machine, one server, strictly positive service duration |
| Buffers | Finite FIFO waiting capacity, excluding both neighboring machines |
| Blocking | After service: the completed job occupies its machine until downstream buffer space is available |
| Jobs | One route through every station, no loss, rework or overtaking |
| Times | Minutes; throughput expressed as completed units/hour |
| Measurement | Departures in the common half-open interval `[warmup, horizon)` |

The NIST source has zero generation delay and supplies the first processor at
time zero. Its extra waiting raw part is outside the modeled production line.
Both adapters receive the same per-station, per-job service draws. Local
`random.Random` streams separate stations and replications; the same seed does
not mean draws are taken from a shared global stream. The native receive-part
callback selects the next cycle time using the public API before processing
starts. The callbacks record timestamps and do not perform queue transfers.

Completed operations are compared by `(job_id, station)`, checking both start
and finish. Interstation transfers are compared separately; departures and
final machine/queue identities are also checked. Timestamp tolerance is
`1e-9` minutes. Blocking minutes sum service-finish-to-transfer waiting, including
the censored blocked job at the end of the run, over the entire run. NIST machine
state observation reads its pinned `_part`/`_output` slots; this observer is
version guarded. Native scheduling and storage state are never rewritten.

## Recorded evidence

The committed [smoke report](evidence/cross-engine-smoke.json) contains nine
paired comparisons: two deterministic cases, one product-mix case, and three
stochastic replications at each of two buffer configurations. Smoke runs use
600.25 minutes with a 60.25-minute warm-up for non-deterministic cases. The
[full report](evidence/cross-engine-full.json) contains 27 paired comparisons:
the same deterministic and product-mix cases and 12 stochastic replications
per capacity configuration. Full non-deterministic runs use 6000.25 minutes,
discarding the first 600.25 minutes. Seeds are `20261129 + 101*r`,
`r = 0,...,11`. Replication confidence intervals use Student's t distribution;
jobs are not treated as independent observations.

Both recorded runs pass every comparison. Maximum departure, operation and
interstation-transfer timestamp differences are **0.0 minutes**, and final
machine identities and FIFO queues agree in every case. The paired engine
throughput differences are zero in all replications. This equality is expected
under common service draws when the implementations have matching semantics;
it is not a claim that simulation uncertainty is zero.

| Full-run check | SimPy | NIST SimPROCESD |
| --- | ---: | ---: |
| Deterministic `(1,2)` minutes, one-slot buffer, `[0,30.25)` | 14 departures | 14 departures |
| Deterministic `(1,5)` minutes, one-slot buffer, `[0,60.25)` | 11 departures; 46.25 blocked minutes | 11 departures; 46.25 blocked minutes |
| Stochastic buffers `(1,1)`, mean rate and 95% CI | 46.6435 [46.4237, 46.8634] units/hour | 46.6435 [46.4237, 46.8634] units/hour |
| Stochastic buffers `(4,4)`, mean rate and 95% CI | 49.6139 [49.3729, 49.8549] units/hour | 49.6139 [49.3729, 49.8549] units/hour |
| AAB product mix, measured window | 3857 departures: A=2571, B=1286 | 3857 departures: A=2571, B=1286 |

The stochastic means are `(1.0, 1.2, 0.9)` minutes with independent lognormal
services, CV=0.5. Expanding both buffers from one to four slots improves paired
throughput by **2.9704 units/hour**, 95% CI **[2.8730, 3.0677]**, in both engines.
This is an engine/model consistency check, not a cost-adjusted capacity
recommendation.

The product mix repeats A,A,B. Multipliers on station service means are
`(0.75,1.0,1.25)` for A and `(1.75,1.5,0.75)` for B, so job type changes the
workload differently at different stations. Both lines have FIFO routing,
therefore operation sequence number identifies the same job at every station.
The full measured rate is 42.8556 units/hour in both engines. This case tests
product-dependent durations; no downtime or repair model is claimed.

Independent hand calculations check the deterministic departures:
`3,5,7,...,29` and `6,11,16,...,56`. Complete operation and transfer times for
these small cases are retained in the
[smoke trace](evidence/cross-engine-smoke.trace.csv) and
[full trace](evidence/cross-engine-full.trace.csv). At time 4.5 in the blocking
test, job 3 has finished station 0 at time 3 but remains on that machine,
job 2 occupies the one-slot buffer, and job 1 is still processing downstream.
The integration tests explicitly verify this state against both engines.

## Engine differences and scope

SimPy's `advance(t)` excludes events at exactly `t`; NIST's termination event
has the lowest priority and therefore includes them. NIST output records are
filtered to `time < horizon`. This normalizes throughput and completed-operation
measurements but does not rewind NIST state. Final state comparisons therefore
use stop times between events; an exact-boundary test verifies departures only.

NIST prioritizes equal-time events by event type and a random tie-breaking
weight, while SimPy uses its own scheduling order. The benchmark preserves
these schedulers and compares identified operations, transfers and settled
states rather than requiring the same ordering of zero-time internal callbacks.
The adapter seeds and restores Python's global RNG around the NIST run because
that engine uses it for event weights; runs must be serial, not threaded.

Default project tests skip the seven NIST integration cases when the optional
package is absent; four checks still run. In the pinned environment all
**11 tests passed**, and `pip check` reported no broken requirements. Checks
cover blocking, finite capacities 1 and 3, FIFO identity, hand-calculated
timestamps, exact-boundary output handling, lognormal services, product mix,
RNG-state preservation, and negative controls for mismatched output/state.

The evidence covers serial, positive-capacity, empty-start lines and these
service models. It does not independently validate snapshot resumption,
zero-buffer rendezvous, parallel routes, failures/repairs, calibration accuracy,
or factory economics. Finite warm-up and t intervals describe these runs, not
a proof of steady state or real-plant validity. The offline evidence is small
enough to review; stochastic raw operations are compared in memory and retained
as per-replication discrepancy summaries rather than large trace archives.
