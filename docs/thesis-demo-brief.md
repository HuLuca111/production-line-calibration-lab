# How late operation logs affect a production forecast

**Supervisor discussion brief**

A line engineer wants to forecast output after M2 slows down and assess
whether shortening its processing time would help. This demo measures how
late completion records affect both estimates when the engineer can still
see the current machine and buffer state.

## Experiment

In a three-station SimPy line, M2's mean processing time rises from 1.00 to
1.40 minutes for operations starting from minute 360. Each of 24 independent
simulated shifts is replayed with the same physical events at log delays
of 0, 5, 15, and 30 minutes. At each forecast origin, only records already
available can update the model. The primary comparison averages absolute
errors over the first four 30-minute forecasts after the slowdown and
pairs the 30-minute and immediate-log conditions by shift.

## Results

- **Forecast accuracy.** With threshold-driven calibration, 30-minute
  delays raised early MAE from **1.93 to 2.63 parts per 30 minutes**.
  The paired difference was **+0.70** (95% CI **+0.45 to +0.96**).
  All 24 shifts recovered in both conditions. Mean time to the first of two
  consecutive estimates within 10% of the new mean rose from **40 to 70
  minutes**.
- **Estimated improvement.** At minute 390, the model estimated the next
  30 minutes of output with and without a 14.3% reduction in processing
  time for new M2 work. Estimated gains were **2.80 parts** with immediate
  logs and **0.47 parts** with 30-minute delays. The same Gamma model with
  known input means gave a reference gain of **2.89 parts**. The delayed
  estimate was **2.42 parts below** that reference (paired 95% CI **−2.53 to
  −2.31**).

![Example M2 estimate, early forecast errors, and estimated intervention gains](figures/thesis-demo.png)

## Thesis discussion

The results apply to a synthetic, single-product line with fixed logging
delays and immediate state snapshots. The action comparison uses a
specified reduction in processing time and a model-based reference.
The follow-up compares timely state, station and final-output data, then
tests a second estimator on previously unseen shifts. Under gradual drift,
retaining past packets and training the output-only decision model gained
2.77 part-equivalents over the original output rule. A separate client-side
capture of public machine telemetry found clock disagreement in every poll.
[Estimator results](estimator-check.md) · [Public-data evidence](validation-followup.md)

**Discussion question.** Which production timestamps and current-state
signals are typically available, and how could a thesis validate an
estimated capacity benefit against a real line?

[Protocol](thesis-demo-protocol.md) · [Results and confidence intervals](evidence/thesis-demo/summary.json) · [Reproduction and five-minute walkthrough](thesis-demo-walkthrough.md) · [Reading notes](thesis-demo-reading.md)
