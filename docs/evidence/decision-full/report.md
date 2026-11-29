# Equal-budget decision experiment

Frozen protocol: [decision-study.md](../../decision-study.md). 80 independent shifts per scenario; 24 Gamma forecast particles and 128 independent lognormal truth futures per shift. Runtime: 543.5 seconds.

Continuous outcomes and paired differences use 95% t intervals over independent shifts. Marginal binary rates use 95% Wilson score intervals, including zero-event conditions. Lower regret is better. Utilities and regret are completed-item equivalents over 30 minutes. Wrong-action rates refer to a finite-Monte-Carlo conditional oracle; the unresolved fraction reports shifts whose top-two paired gap is at most 1.96 standard errors.

## Periodic updates: which stream helps when?

| Scenario | Fresh stream | Early MAE | Regret [95% CI] | Wrong action [Wilson 95% CI] | Oracle unresolved [Wilson 95% CI] | Updates | Net utility |
|---|---|---:|---|---:|---:|---:|---:|
| stable | states | 1.850 | 0.169 [0.051, 0.287] | 10.0% [5.2%, 18.5%] | 0.0% [0.0%, 4.6%] | 4.00 | 29.339 |
| stable | stations | 1.737 | 0.147 [0.043, 0.252] | 10.0% [5.2%, 18.5%] | 0.0% [0.0%, 4.6%] | 4.00 | 29.361 |
| stable | sink | 1.960 | 0.344 [0.148, 0.540] | 13.8% [7.9%, 23.0%] | 0.0% [0.0%, 4.6%] | 4.00 | 29.164 |
| abrupt_m2 | states | 6.145 | 0.168 [0.022, 0.314] | 6.2% [2.7%, 13.8%] | 0.0% [0.0%, 4.6%] | 4.00 | 21.126 |
| abrupt_m2 | stations | 6.151 | 0.065 [-0.026, 0.157] | 2.5% [0.7%, 8.7%] | 0.0% [0.0%, 4.6%] | 4.00 | 21.229 |
| abrupt_m2 | sink | 6.775 | 2.891 [2.604, 3.178] | 90.0% [81.5%, 94.8%] | 0.0% [0.0%, 4.6%] | 4.00 | 18.403 |
| gradual_m2 | states | 3.296 | 0.707 [0.432, 0.982] | 25.0% [16.8%, 35.5%] | 0.0% [0.0%, 4.6%] | 4.00 | 20.939 |
| gradual_m2 | stations | 3.219 | 0.790 [0.470, 1.110] | 25.0% [16.8%, 35.5%] | 0.0% [0.0%, 4.6%] | 4.00 | 20.857 |
| gradual_m2 | sink | 3.279 | 4.639 [4.433, 4.845] | 100.0% [95.4%, 100.0%] | 0.0% [0.0%, 4.6%] | 4.00 | 17.007 |
| bottleneck_shift | states | 6.468 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 4.6%] | 0.0% [0.0%, 4.6%] | 4.00 | 21.396 |
| bottleneck_shift | stations | 6.530 | 0.000 [0.000, 0.000] | 0.0% [0.0%, 4.6%] | 0.0% [0.0%, 4.6%] | 4.00 | 21.396 |
| bottleneck_shift | sink | 7.170 | 2.921 [2.593, 3.248] | 82.5% [72.7%, 89.3%] | 0.0% [0.0%, 4.6%] | 4.00 | 18.475 |

Paired stream differences in regret (negative favors the first stream):

| Scenario | Comparison | Paired difference [95% CI] |
|---|---|---|
| stable | stations minus states; periodic; simulation | -0.021 [-0.142, 0.099] |
| stable | sink minus states; periodic; simulation | 0.175 [-0.062, 0.412] |
| stable | stations minus sink; periodic; simulation | -0.197 [-0.430, 0.037] |
| abrupt_m2 | stations minus states; periodic; simulation | -0.103 [-0.220, 0.014] |
| abrupt_m2 | sink minus states; periodic; simulation | 2.723 [2.391, 3.055] |
| abrupt_m2 | stations minus sink; periodic; simulation | -2.826 [-3.118, -2.534] |
| gradual_m2 | stations minus states; periodic; simulation | 0.083 [-0.112, 0.278] |
| gradual_m2 | sink minus states; periodic; simulation | 3.932 [3.579, 4.286] |
| gradual_m2 | stations minus sink; periodic; simulation | -3.849 [-4.252, -3.447] |
| bottleneck_shift | stations minus states; periodic; simulation | 0.000 [0.000, 0.000] |
| bottleneck_shift | sink minus states; periodic; simulation | 2.921 [2.593, 3.248] |
| bottleneck_shift | stations minus sink; periodic; simulation | -2.921 [-3.248, -2.593] |

## Same-input rule and refresh policy

| Scenario | Stream | Policy | Simulation regret | Rule regret | Simulation minus rule [95% CI] | Mean refreshes | Telemetry cost | Intervention cost (sim) | Net utility (sim) |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| stable | states | fixed | 0.650 | 1.558 | -0.908 [-1.193, -0.623] | 0.00 | 0.000 | 2.000 | 29.058 |
| stable | states | periodic | 0.169 | 0.929 | -0.760 [-1.027, -0.494] | 4.00 | 0.200 | 2.281 | 29.339 |
| stable | states | state_trigger | 0.389 | 1.295 | -0.906 [-1.188, -0.625] | 3.27 | 0.164 | 2.062 | 29.155 |
| stable | stations | fixed | 0.650 | 1.558 | -0.908 [-1.193, -0.623] | 0.00 | 0.000 | 2.000 | 29.058 |
| stable | stations | periodic | 0.147 | 0.836 | -0.689 [-0.945, -0.432] | 4.00 | 0.200 | 2.250 | 29.361 |
| stable | stations | state_trigger | 0.251 | 0.930 | -0.679 [-0.939, -0.419] | 3.23 | 0.161 | 2.219 | 29.296 |
| stable | sink | fixed | 0.650 | 1.558 | -0.908 [-1.193, -0.623] | 0.00 | 0.000 | 2.000 | 29.058 |
| stable | sink | periodic | 0.344 | 1.142 | -0.798 [-1.064, -0.531] | 4.00 | 0.200 | 2.156 | 29.164 |
| stable | sink | state_trigger | 0.310 | 1.190 | -0.880 [-1.156, -0.605] | 3.35 | 0.168 | 2.188 | 29.230 |
| abrupt_m2 | states | fixed | 4.491 | 3.690 | 0.801 [0.556, 1.046] | 0.00 | 0.000 | 2.000 | 17.003 |
| abrupt_m2 | states | periodic | 0.168 | 0.135 | 0.033 [-0.033, 0.099] | 4.00 | 0.200 | 2.344 | 21.126 |
| abrupt_m2 | states | state_trigger | 0.104 | 0.036 | 0.068 [-0.027, 0.164] | 4.00 | 0.200 | 2.406 | 21.190 |
| abrupt_m2 | stations | fixed | 4.491 | 3.690 | 0.801 [0.556, 1.046] | 0.00 | 0.000 | 2.000 | 17.003 |
| abrupt_m2 | stations | periodic | 0.065 | 0.000 | 0.065 [-0.026, 0.157] | 4.00 | 0.200 | 2.438 | 21.229 |
| abrupt_m2 | stations | state_trigger | 0.100 | 0.035 | 0.065 [-0.026, 0.157] | 4.00 | 0.200 | 2.406 | 21.194 |
| abrupt_m2 | sink | fixed | 4.491 | 3.690 | 0.801 [0.556, 1.046] | 0.00 | 0.000 | 2.000 | 17.003 |
| abrupt_m2 | sink | periodic | 2.891 | 2.313 | 0.578 [0.324, 0.832] | 4.00 | 0.200 | 0.656 | 18.403 |
| abrupt_m2 | sink | state_trigger | 3.542 | 2.785 | 0.757 [0.492, 1.022] | 3.99 | 0.199 | 1.156 | 17.753 |
| gradual_m2 | states | fixed | 4.508 | 3.711 | 0.797 [0.554, 1.040] | 0.00 | 0.000 | 2.000 | 17.338 |
| gradual_m2 | states | periodic | 0.707 | 0.707 | 0.000 [-0.140, 0.140] | 4.00 | 0.200 | 1.875 | 20.939 |
| gradual_m2 | states | state_trigger | 0.981 | 0.918 | 0.062 [-0.073, 0.198] | 3.60 | 0.180 | 1.688 | 20.685 |
| gradual_m2 | stations | fixed | 4.508 | 3.711 | 0.797 [0.554, 1.040] | 0.00 | 0.000 | 2.000 | 17.338 |
| gradual_m2 | stations | periodic | 0.790 | 0.564 | 0.226 [0.061, 0.390] | 4.00 | 0.200 | 1.969 | 20.857 |
| gradual_m2 | stations | state_trigger | 1.096 | 0.849 | 0.247 [0.080, 0.413] | 3.44 | 0.172 | 1.812 | 20.579 |
| gradual_m2 | sink | fixed | 4.508 | 3.711 | 0.797 [0.554, 1.040] | 0.00 | 0.000 | 2.000 | 17.338 |
| gradual_m2 | sink | periodic | 4.639 | 3.760 | 0.879 [0.632, 1.127] | 4.00 | 0.200 | 2.000 | 17.007 |
| gradual_m2 | sink | state_trigger | 4.695 | 3.760 | 0.936 [0.686, 1.186] | 3.39 | 0.169 | 2.062 | 16.982 |
| bottleneck_shift | states | fixed | 0.826 | 1.996 | -1.170 [-1.529, -0.812] | 0.00 | 0.000 | 2.000 | 20.770 |
| bottleneck_shift | states | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.396 |
| bottleneck_shift | states | state_trigger | 0.310 | 0.607 | -0.297 [-0.512, -0.082] | 3.98 | 0.199 | 2.438 | 21.087 |
| bottleneck_shift | stations | fixed | 0.826 | 1.996 | -1.170 [-1.529, -0.812] | 0.00 | 0.000 | 2.000 | 20.770 |
| bottleneck_shift | stations | periodic | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 4.00 | 0.200 | 2.500 | 21.396 |
| bottleneck_shift | stations | state_trigger | 1.041 | 1.271 | -0.230 [-0.413, -0.047] | 3.84 | 0.192 | 2.281 | 20.363 |
| bottleneck_shift | sink | fixed | 0.826 | 1.996 | -1.170 [-1.529, -0.812] | 0.00 | 0.000 | 2.000 | 20.770 |
| bottleneck_shift | sink | periodic | 2.921 | 3.702 | -0.782 [-1.089, -0.475] | 4.00 | 0.200 | 0.562 | 18.475 |
| bottleneck_shift | sink | state_trigger | 2.144 | 3.176 | -1.032 [-1.377, -0.687] | 4.00 | 0.200 | 0.969 | 19.252 |

## Interpretation and limits

- **stable:** lowest sample mean periodic regret is 0.147 for stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
- **abrupt_m2:** lowest sample mean periodic regret is 0.065 for stations. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
- **gradual_m2:** lowest sample mean periodic regret is 0.707 for states. Use the paired intervals above to assess whether an advantage is distinguishable from shift noise; a rank alone is not evidence of superiority.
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
python -m line_calibration.decision_study --replications 80 --forecast-particles 24 --truth-particles 128 --first-seed 4200 --out "docs/evidence/decision-full"
```
