# Action validation against the physical generator

This check compares forecast action estimates with realized paired outcomes from the same lognormal truth generator used in the calibration study. For each independent shift seed, it starts two lines at time zero with separately initialized but identical per-station random streams. The action arm scales newly started M2 service durations by `6/7` when the M2 service start is at or after minute 390. Services already in progress at minute 390 keep their original sampled durations.

The simulator advances both lines to minute 390, excluding events exactly at the cutoff, and checks that snapshots and departure histories match. It then counts departures in the half-open interval `[390, 420)`. The paired realized gain is the action count minus the baseline count. The report compares this gain with each delay condition's estimated gain and with the known-mean Gamma forecast reference gain from `decision.csv`; intervals are t intervals across independent shift seeds.

The benchmark averages one paired realized future per independent synthetic shift. It does not estimate the conditional expected gain for a particular shift at its minute-390 state, and it is not evidence from a real factory trial. A wide or nonzero discrepancy can reflect realized future variation as well as forecast error.

## Reproduce

From this directory, run:

```powershell
.venv\Scripts\python.exe -m line_calibration.action_validation `
  --decisions docs/evidence/thesis-demo/decision.csv `
  --out docs/evidence/action-validation
```

The default input is the full thesis-demo decision table. A compatible quick or full `decision.csv` can be supplied with `--decisions`; it must contain exactly one row for each of delays 0, 5, 15, and 30 at origin 390 for every included seed, with at least two seeds for interval calculation.

Outputs are [`docs/evidence/action-validation/summary.json`](evidence/action-validation/summary.json) and [`docs/evidence/action-validation/paired-gains.csv`](evidence/action-validation/paired-gains.csv).
