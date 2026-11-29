# Decision study: frozen protocol

This protocol is recorded before running its full experiment. The study asks
which single fresh telemetry stream improves a bounded intervention decision
when the other streams arrive late. It is a synthetic experiment and does not
estimate factory savings.

The serial FIFO SimPy line has three machines, buffers (3, 3), independent
lognormal service durations with CV 0.30, and nominal means (0.90, 1.00, 1.10)
minutes. All conditions share the same physical history. Four prespecified
scenarios are stable; M2 jumps to 1.60 at minute 110; M2 rises linearly from
1.00 to 1.60 during minutes 110–170; and a bottleneck shift where M2 is 1.55
during [110,135), then returns to 1.00 while M3 becomes 1.65. Changes apply to
operations starting after the change, including counterfactual futures.

At minute 100 all methods receive the same initial observation. Subsequent
paid packets contain one fresh stream: machine/buffer snapshots sampled every
0.5 minutes, station completion records with service start and finish, or sink
departure times. A packet also bundles the other streams delayed by 40 minutes,
with a lower cutoff of 100. Windows span 20 minutes. At a cutoff, operations
and departures exactly at that cutoff are excluded. Snapshot events follow
the existing simulator's half-open advance convention.

All stream conditions have the same maximum four packet budget, the same
0.05-completion charge per refresh, and no free live alarm feed. This equalizes
refresh opportunities and assumed price, **not bytes, number of scalar values,
or sensor installation expense**. Fixed uses only the initial packet; periodic
refreshes at 110, 125, 145 and 160. State-trigger checks every five minutes,
using only its cached packet: refresh after 20 minutes, or after 10 when cached
state shows blocking/starvation or a fitted service mean differs from nominal
by at least 20%. It can exhaust its budget early. Update counts and prices are
reported so savings cannot be inferred from an equal cap alone.

Station means use recent completed service durations with a small nominal
prior. State telemetry estimates service durations from the largest processing
age seen for each job before its observed completion, with half-grid correction.
Fresh sink output scales the last station-based mean vector proportionally by
the initial/current output-rate ratio; it cannot identify a changed station.
The estimator uses the freshest of station and state estimates, and uses sink
scaling only when sink data are fresher than those parameter sources. A stale
snapshot is simulated forward to the forecast origin. These simple observable
estimators are frozen rather than tuned to the experiment's scenario labels.

Early count MAE is the average error at minutes 120 and 140 for the following
30 minutes against the shared realized no-action path. Every method then
chooses at the same minute 160 among keep, shorten future M2 service by 25%,
or shorten future M3 service by 25%. Both interventions cost **2.50 completed
items**, keep costs zero, and service already underway is unaffected. Utility
is expected 30-minute output minus intervention and telemetry charges. The
SimPy chooser maximizes forecast utility. A transparent fluid-capacity rule
uses the same delivered observations and fitted means and maximizes
30 / max(adjusted means) minus the identical costs. It ignores transient queues.
Tie breaking is keep, M2, M3, in that order.

Each independent shift has its own truth history. Conditional action evaluation
starts from its actual minute-160 snapshot; its repeated lognormal truth futures
condition in-progress residuals on their service age and their true start-time
mean. Random draws are matched by station and future-operation index across
actions. Separate random-number namespaces drive histories, Gamma forecast
particles and evaluation futures. Forecasts never receive scenario labels,
the true current snapshot when it was not delivered, future records, or truth
evaluation draws. Forecast particle randomness is common across conditions
and actions; evaluation draws are common across all competing choosers.

Full defaults are 80 independent shifts per scenario, 24 forecast particles,
and 128 truth futures per shift. Quick defaults are 4, 4 and 16 and serve only
as a smoke check. The primary outcome is regret relative to the best conditional
truth mean among the three actions, with intervention cost included. Additional
outcomes are wrong-action frequency, early MAE, refreshes, telemetry charge,
intervention frequency and net utility. Continuous outcomes and paired contrasts
use 95% t intervals over independent shifts, never particles. Marginal binary
rates (wrong action, unresolved oracle and intervention) use 95% Wilson score
intervals, including conditions with zero observed events. This statistical
clarification was added during review before the full run completed; simulation
settings and all raw outcomes were preserved. The finite Monte
Carlo oracle has selection bias; its best-versus-runner-up paired standard error
and unresolved fraction are reported. This is not a proof of each shift's exact
optimal action. CIs are unadjusted exploratory intervals across many conditions.

Reproduce with `python -m line_calibration.decision_study --profile full --out
docs/evidence/decision-full`. The generated report interprets paired stream and
rule contrasts, including uncertainty; CSVs preserve per-shift outcomes and
delivered cutoffs. Quick tests and the ordinary repository suite should pass
before claiming the experiment reproducible.

Use `--summarize-only --out docs/evidence/decision-full` to rebuild intervals and
the report from the saved per-shift CSV without rerunning simulated futures.

Reporting update recorded at **2026-11-29 01:43 UTC**: quick and full summaries
were reaggregated with Wilson intervals from their existing CSVs. This is a
reversible reporting correction; the frozen simulation design, seeds and raw
stochastic outcomes were preserved. No workstation-specific byte hashes are
part of the scientific evidence, because Git normalizes text line endings.

## Recorded full-run findings

The [full report](evidence/decision-full/report.md) uses 80 independent shifts
per scenario, 24 forecast particles and 128 matched truth futures; it took
543.5 seconds. Periodic fresh sink data had more regret than fresh states by
2.723 completed items [95% paired CI 2.391, 3.055] after the abrupt change,
3.932 [3.579, 4.286] during gradual drift, and 2.921 [2.593, 3.248] after the
bottleneck shift. Stable stream contrasts and every states-versus-stations
contrast included zero. These experiments therefore support fresh localized
telemetry over this simple sink-only estimator under change, without
establishing an overall winner between states and station events.

Simulation also had no universal advantage over the same-input fluid rule.
With periodic fresh states it reduced stable-case regret by 0.760
[0.494, 1.027]; with periodic station records during gradual drift its regret
was 0.226 [0.061, 0.390] higher than the rule. Queue transients, estimation
noise, finite forecast particles and intervention costs all affect this
comparison. A stable line can rationally improve M3 to drain buffered work;
the protocol does not assume that a stable scenario implies keep.

No periodic state/event decision was wrong in the 80 bottleneck-shift shifts,
but its Wilson wrong-action interval is [0%, 4.58%]. Zero observed regret
produces a degenerate t interval and does not prove zero population regret.
All 128-future oracle gaps were resolved by the specified paired-SE rule in
this run, while finite-oracle selection bias and the synthetic assumptions
remain limitations.
