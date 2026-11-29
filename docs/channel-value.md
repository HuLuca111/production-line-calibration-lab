# Channel value: frozen confirmatory follow-up

Frozen before the new full run on 2026-11-29. The earlier 80-history study did
not resolve machine/buffer-state versus station-completion telemetry. This
follow-up increases independent histories for that one comparison, preserving
the original simulator, estimators and scenarios. It does not rerun sink,
rule or refresh-policy controls.

## Design and independent seed bank

Primary policy: periodic refreshes at 110, 125, 145 and 160, four purchased
packets for either stream. Other telemetry stays 40 minutes late, lower cutoff
100; windows span 20 minutes. Fresh states include machine/buffer snapshots on
the original half-minute grid. Fresh station completions include observed
service starts/finishes. Estimation, residual sampling, gamma forecasts,
lognormal truth and intervention mechanics reuse `decision_model.py` unchanged.
The decision is at minute 160, for output in [160,190), among keep, shorten future M2
services by 25%, or shorten future M3 services by 25%. Current services remain
unaffected. The primary intervention charge is 2.50 completed-item equivalents;
both streams incur the original 0.05 base charge for each packet.

Full: **256 independent histories in each of four scenarios**, **48 forecast
particles** and **96 independent matched truth particles** per history. Quick:
4/4/8, exclusively a smoke check. Scenarios are stable, abrupt M2 change,
gradual M2 change, and M2-to-M3 bottleneck shift, exactly as in the prior
[protocol](decision-study.md). Equal scenario weighting is not assumed to
represent a factory; no pooled universal ranking is selected.

The new bank comes from NumPy `SeedSequence(2026112901)`, spawning four scenario
namespaces then one namespace per history; one uint64 seed is generated from
each history namespace. We check uniqueness and no overlap with the original
4200–4279 seeds. Histories are disjoint across scenarios. Existing model
namespaces 101/202/303 isolate histories, forecast randomness and truth futures.
Quick uses a prefix of full and must never be pooled with full. The runtime
writes `protocol.json` and the complete `seed-bank.csv` **before simulation**
in its temporary staging directory, then publishes the completed artifact set.
No outcome-based sample-size changes or stopping are allowed.

## Primary estimand and economic interpretation

For each history, choose each stream's action using its own delivered
observations and mean forecast utility. Break exact utility ties in order
keep, M2, M3. Independently simulate the same true current state using matched
lognormal future draws across actions. Score both choices on those same truth
draws after subtracting their intervention charges. The primary paired
contrast is **states utility minus stations utility**, in completed items.
No maximum over noisy truth means is used; selected-oracle regret is unnecessary
for this question. Truth particles are never independent history replicates.

Divide the history contrast by **four** to obtain the **break-even additional
state acquisition cost per packet relative to a station packet**. A positive
value favors states if their extra cost lies below it. This compares the
four-packet packages purchased in this protocol; only the final packet informs
the sole final intervention. It is not the value of buying one final packet
under a different schedule. Installation, transmission volume and maintenance
must be converted into compatible per-packet costs externally.

`--price-premium` supplies that external state-minus-station acquisition price,
default 0. It may be negative and must be finite. It is an input for interpreting
results, never chosen to optimize a recommendation. Net economic contrast is
the paired utility contrast minus four times that input. Do not estimate a
price from the observed benefit and then treat it as independent evidence.

Four primary scenario intervals use Student t quantiles at **98.75%** confidence
(nominal Bonferroni overall 95% across four scenarios). Report both the utility interval
and its paired per-packet transform. Positive net interval supports states;
negative supports stations; otherwise the priority is unresolved. Directional
claims additionally require at least **20 different chosen actions**. This
prespecified reporting gate limits fragile rare-event claims; it is not a
mathematical guarantee of t coverage.

The illustrative equivalence tolerance is **±0.20 items per decision**, equal
to ±0.05 per packet. Call a scenario within that margin only when its entire
primary simultaneous interval lies within the margin and the same 20-disagreement
gate holds. This tolerance is declared rather than fitted to outcomes; it is
not a factory-derived willingness to pay. Exact equality cannot be established.
If paired observations are constant, suppress inferential economic endpoints
and mark priority/equivalence unresolved. Report the 95% Wilson decision-
disagreement interval: zero observed differences still allow rare unobserved
differences. An all-tie sample must not imply a zero-width population interval
or prove zero value. A failed superiority test is not evidence of equivalence.

The history-level t intervals include truth Monte Carlo variation as well as
history variability. Export each history's matched-truth SE and the aggregate
evaluation SE; these describe evaluation noise without removing forecast
noise. The target is the implemented finite 48-particle chooser, not a
perfect-information or infinite-particle procedure.

## Sensitivity and limitations

Prespecified intervention-cost sensitivities 1.50 and 3.50 reuse the exact same
forecast/truth count arrays. **Reselect actions** at each cost, then **rescore
truth utilities** at that cost. Their 95% intervals are exploratory and
unadjusted. Report when rankings change or remain unresolved. No simulation
rerun is needed simply to subtract a different deterministic charge.

Early forecast loss is average count MAE at origins 120 and 140 for the following
30 minutes against the shared realized no-action history. Report the paired
states-minus-stations difference with descriptive 95% t interval. Better early
MAE does not establish better action value. There are no early interventions,
so missed early corrective opportunities are not valued. The action horizon
ends at minute 190; queues, stale-state initialization, in-progress work and output
after minute 190 can change a longer-horizon conclusion. No horizon generalization is
claimed and no extra horizon grid is introduced.

These synthetic scenarios and their sensor/estimator bundles do not isolate a
pure information-theoretic sensor effect. Equal packets do not equal bytes or
installation costs. No stream need be universally preferable; unresolved
comparisons must be reported as unresolved. Existing evidence and algorithms
are preserved.

## Reproduction and audit

From this checkout, with its `src` on `PYTHONPATH`:

```powershell
python -m line_calibration.channel_value --profile quick --out docs/evidence/channel-value-quick
python -m line_calibration.channel_value --profile full --out docs/evidence/channel-value-full
```

Repeated runs to the same output directory are supported. Generated artifacts
are staged and replaced only after successful simulation and reporting; a
simulation failure preserves the prior complete set. A leftover protocol from
an interrupted older run does not block retry. Unrelated user files are retained.
Outputs: protocol/seed bank, per-particle forecast action counts with cutoffs,
matched truth action counts, per-history paired values at all three costs,
early predictions, `summary.json` and a readable `report.md`. Seeds in CSV are
uint64 and should be read as exact integers or strings, not spreadsheet floats.
Tests cover tie handling, cost-dependent choices and utility rescoring, external
price direction, independent/reproducible seeds, end-to-end evidence, repeated
runs and preservation of prior output on simulated failure. UTC timestamps and
elapsed runtimes are volatile execution metadata; the seed bank, simulated
counts, selected actions and statistical summaries are reproducible numerical
results. The initial full execution used the already frozen protocol directly;
staging was added while it ran and changes no simulated outcomes.

## Recorded full-run findings

The [full report](evidence/channel-value-full/report.md) contains 256 independent
histories per scenario, 48 forecast particles and 96 matched truth futures per
history; simulation runtime was 832.1 seconds. All four primary comparisons
remain **unresolved** at the prespecified external acquisition-price difference
of zero. This follow-up does not support prioritizing either stream generally.

The paired state-minus-station break-even acquisition premiums per packet
(nominal simultaneous 98.75% intervals) are:

| Scenario | Mean premium | Interval | Different chosen actions |
|---|---:|---|---:|
| Stable | +0.0011 | [-0.0174, +0.0197] | 12/256 |
| Abrupt M2 | +0.0055 | [-0.0082, +0.0191] | 4/256 |
| Gradual M2 | +0.0332 | [-0.0037, +0.0701] | 30/256 |
| Bottleneck shift | Observed 0 | Economic uncertainty unresolved | 0/256 |

All costs and premiums are completed-item equivalents. Compare an independently
chosen acquisition price to the entire premium interval. The stable and abrupt
utility intervals fall inside the illustrative ±0.20 decision margin, but
their 12 and 4 disagreements fail the frozen 20-disagreement gate; equivalence
is therefore not declared. The gradual interval extends beyond the margin.
All bottleneck-shift choices agree in this sample; its Wilson disagreement
interval is [0%, 1.48%]. This does not establish zero population value or justify
a zero-width break-even price interval.

Intervention cost matters. At cost 1.50, gradual drift has an exploratory
state advantage of +0.122 items [95% CI +0.018, +0.227], but only 12 discordant
decisions and no gated priority conclusion. At cost 3.50, its mean becomes
-0.046 [-0.130, +0.037]. At that higher cost, stable, abrupt and gradual
comparisons meet the illustrative equivalence margin using exploratory 95%
intervals; this is separate from the unresolved primary cost-2.50 result.
No sensitivity produces a supported stream priority at equal acquisition price.

Early MAE also ranks streams differently: states minus stations is +0.088
[95% CI +0.035, +0.140] in stable operation, -0.082 [-0.132, -0.031] for the
abrupt change, -0.047 [-0.105, +0.010] for gradual drift, and -0.079
[-0.133, -0.025] for the bottleneck shift. These descriptive forecast-loss
differences do not resolve final-action value. The study values only the
single intervention over [160,190), with no early-action or post-190 benefit.

An independent CSV audit reconstructed all 3,072 cost-specific paired rows
from 98,304 forecast action-count rows and 98,304 matched truth-future rows,
verified choices, utilities, premiums, Monte Carlo SEs and primary intervals,
and confirmed 1,024 unique independent history seeds. The fresh repository
suite passed 128 tests with 7 skips at this stage, including all 11 channel
tests. Prior algorithms and evidence were not modified; no redundant full
controls were rerun.
