# Experiment protocol for the thesis demo

The primary question is how a delay in completed-operation records changes
the first two hours of 30-minute output forecasts after M2 slows down.
The experiment assumes that the machine and buffer snapshot stays
immediately observable.

## Design fixed before the full run

- Replay a synthetic three-station line with waiting capacities `(3, 3)`.
  At minute 360, the mean M2 processing time for newly started operations
  rises from 1.00 to 1.40 minutes. Each seed defines one physical shift.
- Test fixed delays of 0, 5, 15, and 30 minutes added to operation completion
  timestamps. A record enters calibration only when its availability time
  is strictly earlier than the forecast origin. Compare the existing fixed,
  hourly periodic, and threshold-driven calibration rules.
- Share physical and forecast random streams within each shift across
  delays and policies. Forecast every 30 minutes from minute 120 to 690.
  Score output against final departures in the half-open next-30-minute
  window. Use two pilot seeds (2000–2001) with four rollouts per forecast
  and 24 separate full-run seeds (3000–3023) with 16 rollouts per forecast.
- The primary comparison is the threshold policy's MAE under 30-minute
  delay minus its MAE under zero-minute delay, averaged over origins 360,
  390, 420, and 450 within each shift. Summarize the shift differences
  with a two-sided 95% paired t interval. Also report MAE over origins
  360–690, update counts per shift, and the fraction recovering to within
  10% of 1.40 at two consecutive post-change origins.

## Fixed-cutoff illustration

At minute 390, replay the next 30 minutes from the observed shift snapshot
under two options. The first continues current processing. The second
multiplies the mean duration of newly started M2 operations by 6/7.
The current work in both options follows the same conditional residual
distribution and uses the same random draw. Use the threshold policy's
estimate for each delay and pair the two options' rollout streams.

Repeat the comparison in the same Gamma forecast model using the known
input means from the synthetic generator. This reference isolates the use
of fitted versus known means within one forecast model. The actual
trajectory for forecasting accuracy comes from the lognormal generator.
Use eight rollouts per option for the pilot and 128 for the full run.
Report expected additional parts and the signed difference from the
known-parameter reference, paired by shift. This illustration concerns
prospective output over one window under one engineering assumption.
