# Manufacturing Line Simulation and Operations Analytics

**A bottleneck moves. Which production data should reach the engineer first?**
At minute 160 the engineer can keep the line as it is, shorten M2 service or
shorten M3 service. In 80 simulated shifts with a gradual M2 slowdown, the
30-minute output forecast had similar early errors with timely station
completions (3.22 parts) and timely final departures (3.28). Yet the two
conditions chose the wrong action in **20/80** and **80/80** shifts,
respectively, against an independently simulated action ranking.
The compared policies paid for the same four updates. A shift-level paired
comparison found **3.85 fewer part-equivalents of decision loss** with station
completions (95% CI 3.45–4.25) under the original estimator.

![Paired change in decision loss by priority stream for four production scenarios](docs/figures/decision-priority.png)

**How much of that gap depends on the estimator?** On 32 new gradual-slowdown
histories, a ridge model trained on earlier simulations and given the four
previously delivered updates improved the sink policy by **2.77 part-equivalents**
(paired 95% interval 1.75–3.79). It still trailed the similarly trained station
policy by 1.75. Across 1,024 independently seeded histories, a separate
comparison could not reliably rank the original state and station policies
at equal acquisition prices. [Estimator and holdout](docs/estimator-check.md) ·
[Value per update](docs/channel-value.md)

Public data test the model's assumptions at different points in the production
process. Inspect client receipt times, nine keyed workflows, 60 numbered cards
in a robot workcell and the observed outcomes of 18 physical CNC trials.
[Evidence and limits](docs/validation-followup.md)

| Explore | What you can inspect |
|---|---|
| [Decision study and full results](docs/evidence/decision-full/report.md) · [Frozen design](docs/decision-study.md) | Four conditions, three actions, a simulation chooser and a transparent capacity rule. Inspect the information delivered at every decision. |
| [Physical station replay](docs/physical-replay.md) | Seven stations on the University of St.Gallen laboratory line. Trace the observation and its simulated receipt time back to a source row. |
| [Operations dashboard and SQL](docs/dashboard.md) · [Power BI project](powerbi/Operations.pbip) | Select a simulated shift and hour, inspect blocked jobs, and compare the same seed under both improvement options. |
| [Independent NIST engine](docs/cross-engine.md) | Reproduce 27 checks on deterministic flow, blocking, random service and two product types. |

### Earlier forecast study

How much does a delayed processing log cost a production forecast? After a
simulated bottleneck change, a 30-minute reporting delay increased the early
forecast error by **0.88 parts per 30-minute window** in 32 holdout shifts
(paired 95% CI 0.70 to 1.06). The effect was close to zero on a stable line.
An external replay of hourly bottling-line production found the lowest error
with a fixed training mean across 209 recorded test hours.

[Read the working paper (PDF)](docs/working-paper.pdf) ·
[Read online](docs/working-paper.md) ·
[Project profile for a CV](docs/project-profile.md) ·
[Supervisor brief](docs/thesis-demo-brief.md)

![Shift-level forecast error contrasts and M2 gain discrepancies](docs/figures/paper-results.png)

### Reproduce the portfolio

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked python scripts/reproduce.py --profile quick --out results/quick-reproduction
uv run --locked python scripts/reproduce.py --profile full --out results/full-reproduction
```

The full command rebuilds the SQLite database, interactive dashboard, Power BI
project, original forecast and intervention studies, 32-shift holdout, public
data replays and audits, three-action experiment, channel-cost comparison and
estimator sensitivity check. The 24-shift
forecast and the intervention control are reconciled seed by seed. Quick uses
fewer Monte Carlo draws and the same public data. To include the NIST engine
in the same command, add `--cross-engine-python PATH/TO/PYTHON` pointing to
the [pinned benchmark environment](docs/cross-engine.md).

[Holdout protocol](docs/replication-protocol.md) ·
[Intervention evaluation](docs/action-validation.md) ·
[External data, coverage and results](docs/empirical-validation.md) ·
[SQL KPI query](src/line_calibration/operations_kpis.sql)

To rebuild the paper's figures and typeset the Markdown manuscript, run
`uv run --locked python scripts/paper_figure.py`,
`uv run --locked python scripts/decision_figure.py` and
`uv run --with reportlab==4.4.9 python scripts/render_paper.py`.

## Thesis demo on delayed operation logs

Replay the same synthetic shifts at four log delays, measure early forecast
errors after M2 slows, and examine how the available data change the estimated
gain from shortening new M2 operations. The experiment assumes immediate
visibility of the machine and buffer state.

```sh
uv run --locked python -m line_calibration thesis-demo --profile quick --out results/thesis-demo-quick
uv run --locked python -m line_calibration thesis-demo --profile full --out results/thesis-demo
```

The quick profile exports 24 shift-policy rows for a local smoke test. The
full profile exports 288 and uses a separate set of seeds. Both export
individual forecasts, paired action comparisons, an example M2 log and update
trace, a JSON summary, and a figure.

[One-page thesis brief](docs/thesis-demo-brief.md) ·
[Five-minute walkthrough](docs/thesis-demo-walkthrough.md) ·
[Experiment protocol](docs/thesis-demo-protocol.md) ·
[Reading notes](docs/thesis-demo-reading.md)

## Production operations case

Across 24 paired simulated shifts, a shorter M2 processing time raised throughput
from **43.51 to 50.44 parts per hour**. The gain was **6.93 parts per hour**
(paired 95% CI 6.79 to 7.07). Adding two upstream slots produced identical
departure counts in all 24 pairs and increased the mean shift P90 internal flow
time from **9.50 to 12.45 minutes**.

![Output change, internal flow time and processing utilization by scenario](docs/figures/operations-comparison.png)

Run the comparison and review the SQL pipeline.

```sh
uv sync --locked
uv run --locked python -m line_calibration operations --profile quick --out results/operations-quick
uv run --locked python -m line_calibration operations --profile full --out results/operations
```

The full run creates a SQLite database, a BI-ready run KPI CSV, a JSON scenario
summary and one comparison chart. The quick profile writes six run rows. The
full profile writes 72. The database holds synthetic runs and service intervals,
and the SQL query can be executed against it on its own.

[Read the engineering brief](docs/operations-brief.md) ·
[Inspect the KPI SQL](src/line_calibration/operations_kpis.sql) ·
[Review the full-run summary](docs/evidence/operations-scenario-summary.json) ·
[Download the per-shift KPI CSV](docs/evidence/operations-run-kpis.csv)

## Calibration study results

With a 15-minute operation-log delay, the threshold policy updated **2.96 times
per shift**, compared with **10.00** for the periodic policy. Their paired
post-change MAE difference (threshold minus periodic) was **−0.051 parts per
30 minutes**, with a 95% confidence interval of **−0.227 to +0.124**. The interval
contains zero. The threshold policy took 96.25 minutes on average to recover its
estimate under delay, compared with 77.50 minutes for the periodic policy.

![Mean rolling forecast error across stable and drift scenarios](docs/figures/forecast-error.png)

[Read the technical report (PDF)](docs/technical-report.pdf) ·
[Read the report in Markdown](docs/technical-report.md) ·
[See the second figure](docs/figures/calibration-tradeoff.png) ·
[Inspect the full-run summary](docs/evidence/summary.json) ·
[Inspect per-shift metrics](docs/evidence/run-metrics.csv)

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these
commands from the repository root. uv can provision Python 3.12 and installs the
dependencies from the committed lockfile.

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked python -m line_calibration demo
uv run --locked python -m line_calibration study --profile quick --out results/quick
uv run --locked python -m line_calibration study --profile full --out results/full
```

The deterministic demo uses a one-slot buffer and two stations taking one and two
minutes per part. The first three parts leave at **3, 5, and 7 minutes**. At minute 4,
M1 finishes part 4 and holds it until M2 takes part 3 from the buffer at minute 5.
The separate stochastic check uses the same topology with two independent
exponential service times of mean one minute. It compares the simulated throughput
to the analytic value of **45 parts per hour**.

The quick profile runs two shifts per scenario and four simulation rollouts per
forecast. The full profile uses 24 independent shifts per scenario and 16 rollouts.
Use the full profile for reported results. The commands require no external data.

## Experiment

```text
Unlimited input -> M1 -> [3 waiting slots] -> M2 -> [3 waiting slots] -> M3 -> Output
```

- The virtual line starts from nominal means of 0.95, 1.00 and 1.10 minutes per
  operation. In the drift scenarios, M2 operations starting at or after minute 360
  have a mean of 1.40 minutes. The time already sampled for an operation in progress
  stays attached to that operation.
- Every 30 minutes after the warm-up, each policy sees the same observable machine
  and buffer state. The delay scenario holds operation records for 15 minutes.
  Machine state snapshots are assumed to be available at the forecast origin.
- The forecast uses a Gamma service model to predict the output of a synthetic line
  with lognormal service times. Only the M2 mean can change. The fixed model keeps
  the initial estimate. The periodic model checks on the hour. The threshold model
  checks at each forecast origin for a relative shift of at least 15%. An update
  needs a full window of 20 M2 records, including at least 10 new ones since the last
  update.
- Each forecast uses only records available strictly before its origin. Performance
  is scored against the number of departures in the next half-open 30-minute
  window. Paired confidence intervals use one mean-error difference per independent
  shift.

## Outputs

| File | Contents |
| --- | --- |
| `forecasts.csv` | Forecasts, realised counts, model estimates and updates by origin |
| `run-metrics.csv` | Post-change MAE, update counts and recovery time by run and policy |
| `example-operation-log.csv` | One delayed virtual shift with processing and availability timestamps |
| `summary.json` | Fixed protocol, seeds, primary contrast and descriptive metrics |
| `forecast-error.png` | Forecast error over time in each scenario |
| `calibration-tradeoff.png` | M2 estimate and the forecast-error/update-frequency trade-off |

Start with `src/line_calibration/line.py` to follow the SimPy processes. Then read
`calibration.py` for the update rules, `forecast.py` for snapshot-based forecasting,
and `study.py` for the replay and scoring protocol.
