# Prioritize an M2 cycle-time trial

Start with a controlled trial to shorten M2 processing time. In the simulated
line, cutting M2's post-slowdown mean from 1.40 to 1.20 minutes increased
throughput by **6.93 parts per hour**. Two extra waiting slots upstream of M2
produced the same number of finished parts in all 24 pairs and increased
the mean shift P90 internal flow time by **2.95 minutes**.

## What the line data showed

In the six hours after the slowdown, M2 spent **99.9%** of the window processing.
The corresponding shares at M1 and M3 were **68.3%** and **79.7%**. The slowdown
sets a lower service rate at M2, and its near-continuous processing leaves
little idle time that extra upstream slots could prevent. With faster processing, M3's
utilization rose to **92.4%**, making it the next station to watch if output
increases further.

| Scenario | Parts/hour | Change vs. baseline, paired 95% CI | Mean shift P90 flow time |
| --- | ---: | ---: | ---: |
| Baseline | 43.51 | Reference | 9.50 min |
| Two additional upstream slots | 43.51 | +0.00 [0.00, 0.00] | 12.45 min |
| Faster M2 processing | 50.44 | +6.93 [6.79, 7.07] | 9.15 min |

Each scenario used the same 24 shift seeds. The buffer was installed before
the shift. The M2 mean changed for operations started at or after minute 360.
Throughput covers departures in minutes 360 through 720, with minute 720
excluded. Flow time runs from M1 start to final departure for the parts that
completed in that window. Processing utilization measures time spent on
service, with the intervals clipped to the window.

[Scenario comparison chart](figures/operations-comparison.png) ·
[Full results](evidence/operations-scenario-summary.json) ·
[Run-level KPI data](evidence/operations-run-kpis.csv)

## What to validate on the line

Measure M2 cycle times and stoppages on representative jobs, then test a
feasible cycle-time change. Compare good parts per hour, downstream
utilization and flow time against the current process. The simulation assumes
a single product and continuous material supply. A purchase decision also
needs the cost and achievable cycle time of the intervention, floor space
and quality data.

```sh
uv sync --locked
uv run --locked python -m line_calibration operations --profile full --out results/operations
```
