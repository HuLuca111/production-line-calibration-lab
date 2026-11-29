# Equal-budget decision experiment

Frozen protocol: [decision-study.md](../../decision-study.md). 4 independent shifts per scenario; 4 Gamma forecast particles and 16 independent lognormal truth futures per shift. Runtime: 3.1 seconds.

Continuous outcomes and paired differences use 95% t intervals over independent shifts. Marginal binary rates use 95% Wilson score intervals, including zero-event conditions. Lower regret is better. Utilities and regret are completed-item equivalents over 30 minutes. Wrong-action rates refer to a finite-Monte-Carlo conditional oracle; the unresolved fraction reports shifts whose top-two paired gap is at most 1.96 standard errors.

## Periodic updates: which stream helps when?

| Scenario | Fresh stream | Early MAE | Regret [95% CI] | Wrong action [Wilson 95% CI] | Oracle unresolved [Wilson 95% CI] | Updates | Net utility |
|---|---|---:|---|---:|---:|---:|---:|
| stable | states | 1.250 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 29.206 |
| stable | stations | 1.344 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 29.206 |
| stable | sink | 1.188 | 1.156 [-1.090, 3.403] | 50.0% [15.0%, 85.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 28.050 |
| abrupt_m2 | states | 6.625 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 21.347 |
| abrupt_m2 | stations | 6.531 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 21.347 |
| abrupt_m2 | sink | 6.938 | 2.078 [-0.177, 4.333] | 75.0% [30.1%, 95.4%] | 0.0% [0.0%, 49.0%] | 4.00 | 19.269 |
| gradual_m2 | states | 3.750 | 1.312 [-1.111, 3.736] | 50.0% [15.0%, 85.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 20.081 |
| gradual_m2 | stations | 3.719 | 0.703 [-1.535, 2.941] | 25.0% [4.6%, 69.9%] | 0.0% [0.0%, 49.0%] | 4.00 | 20.691 |
| gradual_m2 | sink | 3.062 | 3.828 [1.488, 6.168] | 100.0% [51.0%, 100.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 17.566 |
| bottleneck_shift | states | 7.688 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 21.253 |
| bottleneck_shift | stations | 7.625 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 49.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 21.253 |
| bottleneck_shift | sink | 7.812 | 4.047 [2.106, 5.988] | 100.0% [51.0%, 100.0%] | 0.0% [0.0%, 49.0%] | 4.00 | 17.206 |

Paired stream differences in regret (negative favors the first stream):

| Scenario | Comparison | Paired difference [95% CI] |
|---|---|---|
| stable | stations minus states; periodic; simulation | 0.000 [0.000, 0.000] |
| stable | sink minus states; periodic; simulation | 1.156 [-1.090, 3.403] |
| stable | stations minus sink; periodic; simulation | -1.156 [-3.403, 1.090] |
| abrupt_m2 | stations minus states; periodic; simulation | 0.000 [0.000, 0.000] |
| abrupt_m2 | sink minus states; periodic; simulation | 2.078 [-0.177, 4.333] |
| abrupt_m2 | stations minus sink; periodic; simulation | -2.078 [-4.333, 0.177] |
| gradual_m2 | stations minus states; periodic; simulation | -0.609 [-2.549, 1.330] |
| gradual_m2 | sink minus states; periodic; simulation | 2.516 [-0.697, 5.728] |
| gradual_m2 | stations minus sink; periodic; simulation | -3.125 [-5.057, -1.193] |
| bottleneck_shift | stations minus states; periodic; simulation | 0.000 [0.000, 0.000] |
| bottleneck_shift | sink minus states; periodic; simulation | 4.047 [2.106, 5.988] |
| bottleneck_shift | stations minus sink; periodic; simulation | -4.047 [-5.988, -2.106] |

## Same-input rule and refresh policy

| Scenario | Stream | Policy | Simulation regret | Rule regret | Simulation minus rule [95% CI] | Mean refreshes | Telemetry cost | Intervention cost (sim) | Net utility (sim) |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| stable | states | fixed | 0.438 | 1.141 | -0.703 [-2.941, 1.535] | 0.00 | 0.000 | 1.875 | 28.969 |
| stable | states | periodic | 0.000 | 1.047 | -1.047 [-3.022, 0.928] | 4.00 | 0.200 | 2.500 | 29.206 |
| stable | states | state_trigger | 0.000 | 1.047 | -1.047 [-3.022, 0.928] | 3.50 | 0.175 | 2.500 | 29.231 |
| stable | stations | fixed | 0.438 | 1.141 | -0.703 [-2.941, 1.535] | 0.00 | 0.000 | 1.875 | 28.969 |
| stable | stations | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 29.206 |
| stable | stations | state_trigger | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 3.25 | 0.163 | 2.500 | 29.244 |
| stable | sink | fixed | 0.438 | 1.141 | -0.703 [-2.941, 1.535] | 0.00 | 0.000 | 1.875 | 28.969 |
| stable | sink | periodic | 1.156 | 2.469 | -1.312 [-3.736, 1.111] | 4.00 | 0.200 | 1.250 | 28.050 |
| stable | sink | state_trigger | 0.438 | 1.750 | -1.312 [-3.736, 1.111] | 3.25 | 0.163 | 1.875 | 28.806 |
| abrupt_m2 | states | fixed | 4.391 | 3.859 | 0.531 [-1.159, 2.222] | 0.00 | 0.000 | 1.875 | 17.156 |
| abrupt_m2 | states | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.347 |
| abrupt_m2 | states | state_trigger | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.347 |
| abrupt_m2 | stations | fixed | 4.391 | 3.859 | 0.531 [-1.159, 2.222] | 0.00 | 0.000 | 1.875 | 17.156 |
| abrupt_m2 | stations | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.347 |
| abrupt_m2 | stations | state_trigger | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.347 |
| abrupt_m2 | sink | fixed | 4.391 | 3.859 | 0.531 [-1.159, 2.222] | 0.00 | 0.000 | 1.875 | 17.156 |
| abrupt_m2 | sink | periodic | 2.078 | 0.656 | 1.422 [-1.229, 4.072] | 4.00 | 0.200 | 0.625 | 19.269 |
| abrupt_m2 | sink | state_trigger | 2.672 | 1.281 | 1.391 [-1.218, 4.000] | 4.00 | 0.200 | 1.250 | 18.675 |
| gradual_m2 | states | fixed | 4.422 | 3.812 | 0.609 [-1.330, 2.549] | 0.00 | 0.000 | 1.875 | 17.172 |
| gradual_m2 | states | periodic | 1.312 | 1.281 | 0.031 [-3.542, 3.605] | 4.00 | 0.200 | 1.250 | 20.081 |
| gradual_m2 | states | state_trigger | 1.312 | 1.281 | 0.031 [-3.542, 3.605] | 3.50 | 0.175 | 1.250 | 20.106 |
| gradual_m2 | stations | fixed | 4.422 | 3.812 | 0.609 [-1.330, 2.549] | 0.00 | 0.000 | 1.875 | 17.172 |
| gradual_m2 | stations | periodic | 0.703 | 1.281 | -0.578 [-4.660, 3.503] | 4.00 | 0.200 | 1.875 | 20.691 |
| gradual_m2 | stations | state_trigger | 1.375 | 1.953 | -0.578 [-4.660, 3.503] | 3.50 | 0.175 | 1.250 | 20.044 |
| gradual_m2 | sink | fixed | 4.422 | 3.812 | 0.609 [-1.330, 2.549] | 0.00 | 0.000 | 1.875 | 17.172 |
| gradual_m2 | sink | periodic | 3.828 | 2.656 | 1.172 [-0.985, 3.329] | 4.00 | 0.200 | 1.250 | 17.566 |
| gradual_m2 | sink | state_trigger | 4.422 | 3.250 | 1.172 [-0.985, 3.329] | 3.50 | 0.175 | 1.875 | 16.997 |
| bottleneck_shift | states | fixed | 0.844 | 1.703 | -0.859 [-3.594, 1.876] | 0.00 | 0.000 | 1.875 | 20.609 |
| bottleneck_shift | states | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.253 |
| bottleneck_shift | states | state_trigger | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 3.75 | 0.188 | 2.500 | 21.266 |
| bottleneck_shift | stations | fixed | 0.844 | 1.703 | -0.859 [-3.594, 1.876] | 0.00 | 0.000 | 1.875 | 20.609 |
| bottleneck_shift | stations | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.253 |
| bottleneck_shift | stations | state_trigger | 0.844 | 1.719 | -0.875 [-3.660, 1.910] | 3.75 | 0.188 | 1.875 | 20.422 |
| bottleneck_shift | sink | fixed | 0.844 | 1.703 | -0.859 [-3.594, 1.876] | 0.00 | 0.000 | 1.875 | 20.609 |
| bottleneck_shift | sink | periodic | 4.047 | 4.047 | 0.000 [-3.248, 3.248] | 4.00 | 0.200 | 0.625 | 17.206 |
| bottleneck_shift | sink | state_trigger | 3.203 | 3.422 | -0.219 [-4.056, 3.619] | 4.00 | 0.200 | 1.250 | 18.050 |

## Interpretation and limits

- **stable:** lowest sample mean periodic regret is 0.000 for states and stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
- **abrupt_m2:** lowest sample mean periodic regret is 0.000 for states and stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
- **gradual_m2:** lowest sample mean periodic regret is 0.703 for stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
- **bottleneck_shift:** lowest sample mean periodic regret is 0.000 for states and stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.

Machine states can help immediate queue initialization, station completions localize service changes, and sink output measures aggregate rate without locating the bottleneck. Which mechanism wins is an empirical result in the tables, rather than a universal stream ranking. Fixed conditions are intentionally identical across stream labels because they never purchase a fresh packet. A state-trigger can spend its four packets before the final decision and miss a later bottleneck change.

The simple fluid rule receives exactly the same packet and fitted means as its simulation comparator and avoids forecast Monte Carlo noise, but ignores transient queues. Early MAE is the shared simulation forecast diagnostic for each observation condition; it is not a forecast made by the action-only fluid rule. Better count prediction does not guarantee a better action after intervention costs.

Regret and wrong-action frequency use the best of three finite truth sample means, so regret has Monte Carlo selection bias; oracle gaps and paired standard errors are exported per shift. Between-shift confidence intervals do not remove that finite-oracle bias. Unresolved cases remain in the primary outcome, with a resolved-only wrong-action analysis exported separately. Gamma forecasts intentionally differ from lognormal truth. State reconstructions are coarse and sink fitting is non-identifiable. Equal packet caps and assumed prices do not equalize bytes or sensor installation costs. These are exploratory, unadjusted comparisons and have no real-factory causal interpretation.

## Audit and reproduction

- `decisions.csv`: chosen actions, all delivered cutoffs, early MAE, truth utilities, regret, oracle uncertainty, updates and costs for every shift/condition/chooser.
- `forecasts.csv`: early predictions against shared realized output.
- `truth-futures.csv`: independent matched action counts for every truth future.
- `updates.csv`: every paid packet and its three delivery cutoffs.
- `summary.json`: configuration, package versions, all condition intervals and prespecified paired contrasts.

```powershell
python -m line_calibration.decision_study --replications 4 --forecast-particles 4 --truth-particles 16 --first-seed 4200 --out "docs/evidence/decision-quick"
```
