# Forecasting production with late operation logs

Independent working paper | Production Line Calibration Lab | November 2026

## Abstract

Production forecasts often receive machine states and completed-operation records at different times. This study isolates the effect of delayed processing records after a simulated bottleneck change. A 30-minute delay increased early threshold-policy MAE by 0.70 parts per forecast across 24 shifts and by 0.88 (95% CI 0.70 to 1.06) across 32 independent holdout shifts. Under stable processing the holdout difference was close to zero. A delayed model also underestimated the simulated benefit of shortening bottleneck service. An external replay of 209 observed bottling-line hours found lower errors for a fixed training mean than for either recent-output baseline. A follow-up experiment selects among three capacity actions over 320 simulated histories. Under gradual drift, timely station completions and timely sink counts gave similar forecast errors but wrong-action rates of 25% and 100%, respectively. A physical laboratory replay audits station-level visibility under imposed transport delay.

### Research question

An engineer can see a machine processing a job while the record for its previous job is still in transit. A simulator initialized from the current buffer levels can therefore have a current view of work in process and an outdated estimate of processing speed. How much does this combination affect the next output forecast, particularly just after a bottleneck changes? How does it affect the estimated benefit of a local improvement?

The primary outcome is the change in early mean absolute error (MAE), in parts per 30-minute forecast, when completed-operation records arrive 30 minutes later. Two independent seed banks provide an initial estimate and a holdout replication under the same production mechanism. Secondary comparisons test other delivery patterns, a stable line and a direct output-count forecast. A prospective intervention and an external hourly replay examine the operational interpretation.

### Relation to previous work

Tan and Matta [1] formalize the cost of keeping a production twin synchronized. Gou, Matta and Tan [2] estimate when to update a performance prediction from limited system observations. Wang and colleagues [3] relate timing discrepancies between simulated and observed event logs to input drivers. These studies motivate an experiment in which the parameter-update rule, the age of available records and state observability can be controlled separately. Herps and colleagues [4] use simulation to evaluate manufacturing equipment and buffer design with industry data. Here the proposed engineering action has a known start time, allowing its forecast to be checked against paired simulated futures.

<!-- pagebreak -->

## Methods

### Plant, clocks and forecast

Unlimited input feeds three FIFO stations with two intermediate buffers of three waiting places each. A station that finishes work retains the job while its downstream buffer is full. That blocking time contributes to flow time and is excluded from measured processing time. Nominal station means are 0.95, 1.00 and 1.10 minutes. In the slowdown condition, M2 jobs starting at or after minute 360 have a mean of 1.40 minutes. The stable control keeps all three nominal means.

The generator draws independent lognormal durations by station with coefficient of variation 0.30. The forecasting simulator uses Gamma durations with the same coefficient. At origin t it observes the machine states, elapsed service ages and buffer contents. For ongoing work it samples the remaining processing time conditional on having survived to its observed age. For a job finishing at f with delivery delay d, the calibration rule can read its duration only if f + d < t. Future final departures are exposed to the scorer after prediction.

Forecast origins are spaced 30 minutes apart. The fixed policy uses the nominal M2 mean. The hourly policy refits on the hour. The threshold policy checks every origin and updates if the latest 20 visible completion times yield a mean processing duration at least 15% from the current estimate. Both adaptive rules require at least 10 new observations since the previous update. Under reordered delivery, the estimator sorts visible observations by service completion time. A simple comparator repeats the final departure count from the preceding 30 minutes and assumes a live sink counter.

### Paired design and estimand

At origins 360, 390, 420 and 450, each model predicts departures in the following half-open 30-minute interval. Sixteen rollouts approximate the conditional mean count. Each shift contributes one MAE, the average absolute difference between the predicted and realized counts across those four origins. Define D as threshold MAE with constant 30-minute delivery minus threshold MAE with immediate delivery within the same shift. Report the mean D and a two-sided Student t interval, using the standard deviation of the shift differences divided by the square root of the number of shifts.

Physical trajectories and forecast random inputs are shared across comparable conditions within a seed. The original experiment used seeds 3000-3023. The independent replication used seeds 50000-50031, a stable control, and a sensitivity condition with independent Uniform(0,60) delays for individual M2 jobs. The uniform distribution has mean 30 minutes and permits out-of-order reports. Secondary intervals describe individual contrasts without a multiple-testing adjustment.

<!-- pagebreak -->

## Forecast and intervention results

The original 24-shift estimate of D was +0.70 parts per forecast (95% CI +0.45 to +0.96). On the 32 holdout shifts, immediate-log threshold MAE was 1.89 and constant-delay MAE was 2.77, giving **D = +0.88** (95% CI +0.70 to +1.06). In the stable control D was +0.001 (95% CI -0.019 to +0.022). The improvement from fresh records was concentrated around the imposed change.

With independent Uniform(0,60) delivery delays, threshold MAE was 2.88. Its difference from constant-30-minute delivery was +0.11 (95% CI -0.07 to +0.30). The immediately observable preceding-output baseline had MAE 2.30 in the slowdown scenario. The threshold policy averaged 0.42 fewer errors in parts per forecast with immediate M2 logs, and 0.46 more with constant delay. A live output counter can therefore be a competitive input during a reporting lag.

![Paired early error and engineering gain discrepancies](figures/paper-results.png)

Figure 1. Left, shift-paired constant-delay minus immediate-log threshold MAE. Right, mean forecast gain minus paired realized output gain on the original 24 shifts. Horizontal bars are two-sided 95% shift-level t intervals. All counts refer to 30-minute windows.

### A prospective capacity decision

At minute 390, two arms start from the same physical history. The action shortens the duration of each newly starting M2 operation by one seventh. Work that has already started retains its sampled duration. In the forecasting model both options share residual draws and future random inputs, with 128 rollouts per option. The lognormal generator independently replays both policies from shift start, checks the state and output history at the cutoff, and counts completed parts in minutes [390, 420).

Across the original 24 shifts, the generator produced **2.71** additional parts on average (95% CI 2.37 to 3.05). The threshold-calibrated model predicted **2.80** with immediate logs and **0.47** with a 30-minute delay. The delayed forecast underestimated the paired realized gain by **2.24 parts** on average (signed 95% CI -2.61 to -1.87). A Gamma forecast using the known means predicted 2.89. The engineering assumption fixes the achievable processing-time reduction. A physical investment appraisal would also require its cost, achievable speed and quality effects.

<!-- pagebreak -->

## External replay and interpretation

David, Monson and Soares Junior [5] released a bottling-line dataset with hourly production volumes. From the source workbook we retain the interval start and the recorded production_gallons field. There are 272 recorded hours spanning July 2022 to February 2023, including 28 explicit zeros. Unrecorded hours have unknown output. The model issues an hourly forecast throughout the test calendar. Evaluation uses each recorded target, including zeros.

At each hourly boundary a completed interval becomes visible when its end plus the imposed delay is at or before that boundary. This clock convention allows the preceding hourly total to be used immediately at the next boundary under zero delay. A rolling mean over the newest available recorded hours competes with last-observation persistence and the frozen training mean. Pre-October data selected two records from candidate windows of 2, 4, 8 and 24. Training labels were limited to those available by the test start even under the longest embargo. All arms scored the same 209 observed targets out of 3,192 hourly origins, across 44 days and 19 nonempty weeks.

The frozen training mean had the lowest MAE, 137.45 gallons per hourly total. The rolling predictor had MAE 157.89 with immediate reporting, 160.97 at a one-hour delay, 150.34 at four hours and 146.66 at 24 hours. The 24-hour minus immediate difference was -11.23 gallons (exploratory 95% week-block bootstrap interval -23.88 to +1.42). Errors are conditional on the 6.55% of test hours with recorded output. The repeated-week bootstrap retains observations within weeks and has limited precision with only 19 observed weeks.

### Scope of inference

The independent simulations test reproducibility under new random trajectories from a common generator. The exact machine snapshot, independent service durations, uninterrupted supply, one product and abrupt single-station change describe a favorable setting for calibration. Different latency distributions, product mix, downtime or partial state visibility can change both the size and direction of an effect. Finite rollouts contribute noise to each forecast. The intervals summarize variation across simulated shifts under the specified procedure.

The original M2 intervention check uses one paired realized future per shift. Individual realized gains therefore fluctuate around what could be expected from its starting state. The external source records production at an hourly resolution. Its publication contains no ingestion timestamps for estimating the operator's true reporting delay. Consequently, the external analysis can test a related availability question using real recorded outputs, while transferring the synthetic M2 effect size to a particular plant would require operation-level validation.

### Conclusion

During an abrupt M2 slowdown, timely processing records improved short-horizon forecasts and the estimate of a prospective cycle-time change. The stable control and the sparse bottling series show why the size and operational value of that improvement depend on the operating regime, the available sensors and the strength of simple baselines. A plant-level study would need paired event and ingestion times, equipment state and an independently measured intervention outcome.

<!-- pagebreak -->

## Follow-up experiment: choosing a station to improve

At minute 160 of each simulated shift, a controller may keep operating, shorten new M2 jobs by 25%, or shorten new M3 jobs by 25%. Each intervention costs the equivalent of 2.5 finished parts. For each of four operating conditions, 80 independent histories are evaluated with 24 forecast draws and 128 separate truth draws per history. The truth simulator evaluates all three actions from the same actual state with matched future randomness. A fixed, periodic or state-triggered update policy supplies both a simulation chooser and a fluid-capacity rule. Each paid refresh gives one stream priority and delays the others by 40 minutes. Regret measures expected net output forgone by the selected action relative to the best estimated action.

![Paired stream effects on decision loss](figures/decision-priority.png)

Figure 2. Periodic updates and the simulation chooser. Points compare each fast stream to timely machine and buffer states. Larger positive values indicate more lost part-equivalents per decision. Whiskers show exploratory paired 95% intervals across shifts. Equal packet counts allow comparisons at the same assumed price. Payload sizes and physical collection costs differ.

In the gradual slowdown, timely completion logs and timely sink counts produced similar early output MAE (3.22 and 3.28 parts), yet wrong actions occurred in 20/80 and 80/80 shifts. Relative to fresh states, prioritizing sink counts cost an extra 2.72 part-equivalents per decision in the abrupt slowdown, 3.93 in the gradual slowdown and 2.92 after a bottleneck shift. The stable comparison included zero. Paired intervals for completion logs versus states also included zero in every condition. At this horizon the results support measuring station-level information when capacity changes. They leave the choice between those two station-level streams open. The assumed action costs, finite simulated reference and simplified telemetry-to-state mapping bound the interpretation.

<!-- pagebreak -->

## What the laboratory data can verify

The University of St.Gallen public factory recordings [6, 7] let us test the reconstruction of evidence available at a given instant. For each sensor row the replay retains its original line number, station, measured event time and motor observation. It computes a separate receipt time under a declared transport scenario. Workflow intervals supply retrospective candidates for station/activity matching. Sensor messages lack a shared workpiece key, and workflow labels never enter the online decision input.

Among 268,934 valid rows in the complete 2024 test recording, 21,749 overlap a mapped workflow interval. These temporal candidates cannot establish job identity. In the 180-second test excerpt, a two-second imposed delay with delivery perturbations changes motor status at 9 of 210 comparable station decisions (4.29%); the corresponding training excerpt has 7 of 210 (3.33%). A comparison can be unknown if the station has no applicable signal or no message has arrived. The 2024 local sensor clock is aligned to UTC using an assumed two-hour offset. The data support an audit of state visibility. Actual network delay and the economic benefit of intervening remain unmeasured.

Independent software verification uses NIST SimPROCESD 0.3.0 [8]. With matched job durations, both engines agreed on recorded service, transfer and departure times and final states in all 27 full-profile comparisons, including deterministic blocking, stochastic buffers and an AAB product mix. In a separate operations case, adding upstream buffer space raised mean WIP from 5.94 to 7.94 jobs while average throughput stayed at 43.51 parts/hour. The trace-backed dashboard links those estimates to their underlying SQL rows and simulated events.

<!-- pagebreak -->

## What changes under a different estimator?

A second estimator tests the interpretation of the gradual-slowdown result. At minute 160 the original estimator uses the latest delivered view. A ridge regression can also retain earlier delivered views. We trained one model per stream on simulated intervention outcomes from the original 320 histories and fixed the recipe before testing. Inputs exclude the scenario label, random seed, future events and true machine speed. All policies were scored on the same 96 matched future draws per new history. Training on known simulator families gives the learned policy an advantage a plant would need its own data to establish.

On 32 new gradual-slowdown histories, the learned final-output policy gained 2.77 completed-item equivalents over the original output policy (paired 95% interval 1.75 to 3.79). On 32 stable histories, it lost 1.60 (0.76 to 2.44). Within the gradual scenario the learned station policy still exceeded the learned output policy by 1.75 (0.86 to 2.63). These exploratory intervals condition on one fitted training set. Interpreting the original loss gap therefore requires specifying the estimator and how much delivered history it uses.

### What could a faster connection be worth?

A separate, prespecified run compared timely station completions with timely machine and buffer states across 256 independently seeded histories per scenario. Both policies purchased four messages and paid the same action charge. Dividing their paired utility difference by four gives a break-even additional acquisition price per update. Under gradual drift the mean state premium was 0.033 completed-item equivalents per packet (98.75% interval -0.004 to 0.070). Under a moving bottleneck the policies chose the same action in all 256 histories; a Wilson 95% upper bound of 1.48% still permits rare disagreement. None of the four scenarios established a preferred stream at equal prices under the prespecified criteria.

### Checks with observed production data

Actual receipt timestamps from 24 requests to a public MTConnect service gave a median elapsed request time of 359 ms. All 24 server response clocks were ahead of their recorded local receipt. These measurements establish what this client had received by a decision time. A one-way factory delay would need synchronized clocks and a receiver in that factory. Independent data on nine production workflows showed 56 verifiable child-run links but a single repeated QR value. In a NIST workcell, pre-numbered cards supplied a different, within-run key linking 14 controller events for each of 60 items.

In 18 University of Michigan CNC trials, 14 runs completed and 10 produced acceptable inspected items. At 4 bar with a worn tool, one high-feed run stopped early and the other was rejected despite its shorter recorded layer time. This illustrates why a measured speed increase also needs a good-output denominator. These sources validate individual observations. Facility-specific intervention costs and realized financial returns remain open. [Data sources, protocols and full numerical results](https://github.com/HuLuca111/production-line-calibration-lab/blob/main/docs/validation-followup.md)

<!-- pagebreak -->

## Data, code and references

The open repository contains the SimPy model, independent station streams, SQLite event ledger and standalone KPI SQL, frozen holdout protocol, shift-level differences, empirical source attribution, tests and one-command reproduction instructions. The quick profile exercises the software. The full profile regenerates the numerical results used here. All dates on the empirical calendar and all simulated observation windows use the conventions recorded with their respective datasets. [Project and replication instructions](https://github.com/HuLuca111/production-line-calibration-lab)

The project used AI assistance for software implementation and preparation of the manuscript. The repository includes executable protocols, tests and underlying analysis tables. The report is a working paper.

### References

[1] B. Tan and A. Matta (2024). The digital twin synchronization problem: Framework, formulations, and analysis. IISE Transactions, 56(6), 652-665. [Publisher](https://doi.org/10.1080/24725854.2023.2253869)

[2] Y.-X. Gou, A. Matta and B. Tan (2026). An efficient data-driven method for the digital twin prediction update synchronization problem. IISE Transactions, 58(9), 1163-1181. [Publisher](https://doi.org/10.1080/24725854.2026.2616256)

[3] M. Wang, K. Winter, Q. V. Dang and R. Dijkman (2026). Detecting and explaining temporal behavioral deviations in business process simulation models. CAiSE Forum and Doctoral Consortium, 81-89. [Publisher](https://doi.org/10.1007/978-3-032-27997-2_10)

[4] K. Herps, Q.-V. Dang, T. G. Martagan and I. Adan (2022). A simulation-based approach to design an automated high-mix low-volume manufacturing system. Journal of Manufacturing Systems, 64, 1-18. [Publisher](https://doi.org/10.1016/j.jmsy.2022.05.013)

[5] G. A. David, P. M. de Carvalho Monson and C. Soares Junior (2026). Industrial Production Time-Series Dataset from a Beverage Bottling Line, version 1.0. Zenodo. [Data record and license](https://doi.org/10.5281/zenodo.18146866)

[6] R. Seiger (2022). Fischertechnik Smart Factory Model, University of St.Gallen. [Source and CC BY 4.0 license](https://zenodo.org/records/7440490)

[7] R. Seiger and contributors (2024). Smart factory sensor messages and process executions, University of St.Gallen. [Source and CC BY 4.0 license](https://zenodo.org/records/14441997)

[8] National Institute of Standards and Technology. SimPROCESD, version 0.3.0. [Software and distribution](https://www.nist.gov/services-resources/software/simprocesd)
