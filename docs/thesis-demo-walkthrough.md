# Five-minute supervisor demo

Open the [one-page brief](thesis-demo-brief.md) and the
[full-run figure](figures/thesis-demo.png) before the meeting. Run the
short profile from the repository root to demonstrate reproducibility.

```sh
uv sync --locked
uv run --locked python -m line_calibration thesis-demo --profile quick --out results/thesis-demo-quick
```

The short run checks whether the workflow works. Use the separate
24-shift full run for the numbers in the brief.

| Time | What to show and explain |
| --- | --- |
| 0:00–0:45 | Draw M1 → buffer → M2 → buffer → M3. M2 slows at minute 360. The model can see the line's current state but can only calibrate from completed records already received. |
| 0:45–2:00 | Open the example shift. At minute 390, 349 records are available with immediate logs and 327 with 30-minute delay. Threshold calibration estimates M2 processing time at 1.360 versus 1.000 minutes. |
| 2:00–3:15 | Show the middle panel. The full-run difference in early threshold MAE is +0.70 parts per 30 minutes. Explain why a shift, containing several forecasts, is the independent unit for the paired interval. |
| 3:15–4:15 | Show the right panels. At minute 390 the 30-minute-delay data yield an estimated M2 improvement of 0.47 additional parts against a same-model reference of 2.89. All intervention rollouts start from the same observed state for that shift. |
| 4:15–5:00 | Discuss how to define a real-data thesis, which log timestamps are available, and how to check an estimated benefit on a production line. |

## Hand-check one update

Use seed `3000` from the [M2 log](evidence/thesis-demo/example-m2-log.csv)
and [calibration trace](evidence/thesis-demo/example-trace.csv).

1. Find job 328. It finishes at minute **360.575**. With 30 minutes of delay
   it becomes available at about **390.575**, so origin 390 cannot use it.
   For a record exactly on the boundary, the strict cutoff also excludes it.
2. For origin 390 and 30-minute delay, average the durations of jobs
   **308–327**, the latest 20 visible M2 operations. The average is
   **0.9283** minutes. It differs from the current estimate of 1.000
   by about 7.17%, below the 15% update threshold.
3. At that same origin with immediate logs, the window mean is **1.3602**.
   It differs by about 36.02%, and enough new records are available,
   so the estimate updates. With 30-minute delay, the same window becomes
   visible for the minute-420 forecast.
4. Check the forecast against the observed output. The immediate and
   delayed forecasts for `[390, 420)` are **22.44** and **27.44** parts.
   The line produces **25**. The trace explains which data drive each
   estimate. The main result averages matched errors across 24 shifts.

## Full run and evidence

```sh
uv run --locked python -m line_calibration thesis-demo --profile full --out results/thesis-demo
```

The full command produces 5,760 forecast rows, 288 shift-policy rows and
96 paired action rows. It also writes the example log, calibration trace,
summary, and chart. The checked-in [shift metrics](evidence/thesis-demo/run-metrics.csv)
and [action comparisons](evidence/thesis-demo/decision.csv) support the brief.
