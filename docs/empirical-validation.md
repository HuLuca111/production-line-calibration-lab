# External check on recorded bottling-line output

This is a reproducible, exploratory replay of **real recorded hourly manufacturing output**. It tests simple output forecasts under artificially withheld observations. It does **not** validate the repository's discrete-event simulator, service-time assumptions, state reconstruction, or real ingestion delays.

The result is deliberately mixed: the frozen historical-mean baseline outperforms the two adaptive baselines, and a longer imposed delay sometimes improves their errors. These data do not establish that fresher observations always improve forecasts.

## Source and reuse

David, Gabriel Augusto; Monson, Paulo Monteiro de Carvalho; Soares Junior, Cristiano (2026). *Industrial Production Time-Series Dataset from a Beverage Bottling Line*, version 1.0. Zenodo. [doi:10.5281/zenodo.18146866](https://doi.org/10.5281/zenodo.18146866), [registered metadata](https://zenodo.org/api/records/18146866). License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

The authors describe an industrial filling machine monitored during real production by an IIoT system. The record links the associated article, *IoT-Driven Deep Learning for Enhanced Industrial Production Forecasting*, [doi:10.1109/JIOT.2024.3447579](https://doi.org/10.1109/JIOT.2024.3447579). This replay does not reproduce that article's experiments: the article's recommended daily `gallons_per_hour` column is not used here.

The repository retains the 128,423-byte source workbook, its public metadata, and a 6,451-byte extract from **only** `processed_hourly`. The source fields are `date`, `hour_start`, `hour_end`, and `production_gallons`. The extract combines Excel serial dates with integer hour starts to make ISO timestamps, preserving the quantity and its source unit label. It does not convert gallons to liters, infer bottle size, smooth values, remove zero rows, deduplicate quantities, or copy fields from other worksheets. There are no case, worker, customer, or machine identifiers in the extract. These are hourly totals, not individual completion events. Redistribution of the attributed extract is under CC BY 4.0; modifications must be identified and attribution retained.

Source workbook SHA-256: `0b1680dc522a74eb2f88e3e9881be44432eb73de2cd555084f5a8243923a359c`.

Extract SHA-256: `e88d0d4195b31875f5eb984676c1a148118d1f12c96dc4973f173a90bef25b39`.

## What is observed and what is imposed

The workbook provides 272 one-hour output totals on 56 calendar days, from July 22, 2022, 11:00 through February 10, 2023, 15:00. Their sum is 60,692 in the source's `production_gallons` units; 28 records explicitly equal zero. Timestamps have no specified timezone, so they remain naive source-local times.

There is no arrival, ingestion, or processing-start timestamp for these hourly records. Each total for `[a, a+1h)` is assumed available at `a+1h+d`, where `d` is an **imposed embargo** of 0, 1, 4, or 24 hours. Immediate availability at interval end is itself an experimental assumption. The claimed 20-second telemetry collection described by the provider does not supply measured row-level latency in this workbook.

One-hour resolution cannot support an honest 30-minute output target; the replay therefore uses a one-hour forecast horizon.

## Calendar, missingness, and information boundary

Forecast origins are every whole hour from July 22, 2022, 00:00 to February 11, 2023, 00:00 exclusive. This grid is fixed before looking up each target. Each forecast concerns `[origin, origin+1h)`.

Missing workbook rows are **unknown output**, not zero output or known downtime. Every origin remains in `empirical_calendar.csv`; an unknown target is blank. Only a provided source total can be scored, including all provided zero totals. Consequently, the reported errors are conditional on the provider's recording availability. A retrospective scoreability mask is not used to decide when to forecast. It cannot remove selection bias in the provider's sparse recording coverage.

All methods and delays are scored on the identical 209 recorded held-out timestamps. Held-out coverage is only **209 / 3,192 = 6.55%** of calendar origins, with 2,983 unknown outcomes, 26 explicit zero outcomes, 44 nonempty calendar days, and 19 nonempty ISO weeks. The log cannot establish performance during the other 93.45% of held-out calendar hours. Recorded days/weeks are useful blocks but are not proven independent production runs.

At an origin, an adaptive method can access only records with `interval_end + imposed_delay <= origin`. It never sees the current target or later records. Across unrecorded hours, the last available values remain stale; no synthetic zeros or actual downtime labels are added. With no historical record, the forecast is zero, a declared cold-start rule rather than a fitted value.

## Forecasts and chronological calibration

The held-out interval starts October 1, 2022, 00:00. Candidate rolling windows are fixed at 2, 4, 8, and 24 **recorded hourly observations**, not consecutive calendar hours. The selected window minimizes chronological training MAE under the immediate-observation scenario; each training prediction itself uses only earlier completed intervals. Ties select the smaller window.

The calibration labels must have interval ends no later than September 30, 2022, 00:00. This 24-hour gap ensures they would all have been available by the held-out boundary even under the largest embargo. There are 63 calibration records, ending September 28. Calibration selects `k=2` with training MAE 146.76984126984127; candidate MAEs for k=4, 8, and 24 are 164.47883597883597, 165.76366213151928, and 153.97843955395922. The common window and the frozen baseline mean are never refitted using held-out targets. Adaptive histories can update after a held-out observation becomes available.

The three baselines are:

- **Persistence:** last available hourly total.
- **Rolling mean:** mean of the last two available recorded hourly totals, or all available values when fewer exist.
- **Frozen training mean:** 247.36507936507937, estimated from the same 63 calibration records. It uses no new observations and therefore has identical predictions under every imposed delay.

This design and its calendar were chosen after inspecting the dataset schema and date coverage. This is an exploratory external check, not a preregistered confirmatory experiment.

## Held-out results

Errors are in the source's hourly `production_gallons` units. The common sample size is 209 for every row. Full-precision metrics, signed biases, week block differences, and uncertainty are in [empirical_summary.json](evidence/empirical/results/empirical_summary.json).

| Baseline | Imposed delay | MAE | RMSE |
| --- | ---: | ---: | ---: |
| Persistence | 0h | 168.622010 | 209.789254 |
| Persistence | 1h | 187.334928 | 230.945353 |
| Persistence | 4h | 165.789474 | 206.056688 |
| Persistence | 24h | 149.727273 | 186.131391 |
| Rolling mean, k=2 | 0h | 157.885167 | 194.809507 |
| Rolling mean, k=2 | 1h | 160.973684 | 199.433591 |
| Rolling mean, k=2 | 4h | 150.334928 | 185.708040 |
| Rolling mean, k=2 | 24h | 146.657895 | 180.169999 |
| Frozen training mean | all delays | **137.445736** | **164.418707** |

For persistence, the 1h-minus-immediate MAE difference is +18.71291866028708. Resampling paired nonempty calendar weeks gives an exploratory 95% percentile interval of [-2.9541774722317355, 37.05910456175373]. The 24h-minus-immediate difference is -18.894736842105264, interval [-34.8439003814554, -4.9918464603125985]. For the rolling mean, these differences are +3.088516746411483 and -11.227272727272727, with intervals [-10.433533930331908, 15.136845890410957] and [-23.87995258292032, 1.4180066287878732]. The full output includes the 4h comparison as well.

These exploratory intervals use 10,000 paired week-block resamples with NumPy RNG seed 20261128. Each resample sums the absolute-error difference and scored-hour count across sampled weeks, then divides their totals; this preserves the pooled-hour MAE estimand. They do not establish independent weeks, correct sparse-selection bias, handle long-range dependence, or adjust for multiple comparisons. Block totals are retained so a reviewer can inspect the variability directly.

The non-monotone delay results and the stronger frozen mean prevent a general fresh-data superiority claim. Plausible explanations include weak short-term persistence, sparse observation patterns, or stochastic error, but this replay does not identify their causes. It establishes that the temporal replay code runs on external industrial measurements and exposes a boundary where the synthetic experiment's conclusions need further testing.

## Reproduction and checks

Use a source checkout with the project's dependencies installed. The committed extract is resolved relative to the checkout's `src/line_calibration/empirical.py`; packaged-wheel data inclusion is not assumed. With no arguments, outputs go to `results/empirical`, preserving the checked-in evidence. `--input` may specify custom hourly data: its normalized record digest and original file digest are recorded, and unmatched data are explicitly marked as unverified custom input without inheriting the Zenodo DOI or source-workbook checksum.

```powershell
$env:PYTHONPATH = 'src'
python -m line_calibration.empirical --out docs/evidence/empirical/results
python -m pytest tests/test_empirical.py -q
```

Explicit acquisition is optional and needs network access. It downloads the pinned source, rejects a SHA-256 mismatch, then recreates the extract before replay:

```powershell
python -m line_calibration.empirical --acquire docs/evidence/empirical/production_raw.xlsx --input docs/evidence/empirical/hourly_production.csv --out docs/evidence/empirical/results
```

Outputs are `empirical_summary.json`, `empirical_calendar.csv` (4,896 origins, all predictions and known/unknown targets), `empirical_daily_scores.csv` (paired daily loss totals), and `empirical_report.md`. The workbook-to-extract equality check and tests cover exact availability boundaries, current/future target exclusion, delayed observations, missing-versus-zero outcomes, calibration isolation, the longest-embargo calibration gap, duplicate/invalid records, and round-trip output.

The test suite does not prove data completeness or manufacturing-state accuracy. No service distribution, machine status, physical bottleneck, WIP, real forecast deployment, or DES parameter is inferred from this input.
