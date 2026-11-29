# Does the sink result depend on the proportional estimator?

This bounded sensitivity check fits a simple learned action-gain predictor on the
published old simulations and evaluates it on new histories. It is an additional
diagnostic, not a replacement experiment or a new production estimator. The
recipe below was fixed before evaluating the heldout bank.

Run from this checkout with Python 3.12:

```powershell
.venv/Scripts/python.exe -m line_calibration.estimator_check --profile quick --out docs/evidence/estimator-check-quick --progress
.venv/Scripts/python.exe -m line_calibration.estimator_check --profile full --out docs/evidence/estimator-check-full --progress
.venv/Scripts/python.exe -m pytest tests/test_estimator_check.py -q
```

The quick profile is a smoke check: 2 independent histories per scenario, 4
original-estimator forecast particles and 8 truth particles. Full uses the first
32 histories per scenario in the independent
[channel-value seed bank](../src/line_calibration/channel_value.py), 24 forecast
particles and 96 matched truth particles. Quick and full share a prefix; never
pool them. No outcome is used to choose seeds, features, penalty, sample size or
intervention cost. Test seed IDs are checked against every training seed.

## Frozen estimator and information boundary

Training consists of all four scenarios at seeds 4200–4279, exactly 320 histories.
Targets are m2 and m3 mean output gains over keep, using all 128 published truth
particles per history from
[decision-full/truth-futures.csv](evidence/decision-full/truth-futures.csv).
Histories are regenerated with the unchanged simulator to recover legal packets.
Scenario and seed identify records for generation and audit only; neither enters
the feature vector. Training gains are outcomes, never decision-time features.

There is one ridge regression per stream, using the same recipe and training
rows. The fixed ridge penalty is 10 in the sum-of-squared-errors objective.
Each column is centered and scaled using its training mean and population
standard deviation; constant columns use scale one. Two centered response columns
are fitted together; their intercepts are unpenalized. No validation tuning,
test-driven model selection, scenario indicator, nonlinear expansion, interaction
term or feature selection is used. Saved models expose every coefficient and
scaling constant.

The feature extractor accepts the free baseline packet at minute 100 and the
four actual periodic deliveries at 110, 125, 145 and 160. Each is built through
the original `available_view`, preserving its stream-specific 40-minute lag and
20-minute windows. Every packet contributes the same 30 numeric fields:

- baseline sink rate and four consecutive five-minute departure counts;
- for each machine: completed service count and mean completed duration;
  fractions of coarse samples idle, processing and blocked; mean and last age;
- for each buffer: mean and last queue length.

The total is 150 features. Zero denotes an absent completed-duration sample,
paired with its completion-count feature. Job IDs, next-job counter, scenario,
seed, true service means, hidden residuals, true minute-160 state and post-origin
records are excluded. Delayed modalities remain delayed even when another stream
is timely. Keeping already delivered baseline/periodic packets is free; each
stream pays the identical four-packet telemetry charge 0.20. The simple learned
policy can exploit the past packet history; the original mechanistic estimator
retains its published behavior of fitting only the latest delivered view. This
tests estimator-plus-use-of-history sensitivity, not an isolated change to a
single proportional-scaling formula.

The decision is argmax of `[0, predicted_m2_gain - 2.5,
predicted_m3_gain - 2.5]`; ties prefer keep, then m2, then m3. The original
mechanistic policy is rerun on the identical heldout histories and final views,
with the published Gamma forecast and original seed construction. No code in
the original simulator or estimator is changed.

## Evaluation and uncertainty

All six policies (three streams × two estimators) see identical physical histories
and are evaluated against the same independent matched action futures. Truth uses
the unchanged `truth_actions` with `SeedSequence([seed, 303])`, exactly the
channel-value truth tape; repeated runs do not depend on a concurrently running
job or an external cache. Actions are picked from forecasts, never from test
truth. Primary utility is expected realized completed output minus intervention
cost 2.5 and four packet charges, over minute 160–190.

Per scenario, report learned minus original within each stream, learned sink
minus learned states and stations, and original sink minus original states and
stations for context. History-matched utility differences and truth Monte Carlo
SEs are exported. Descriptive 95% Student t intervals use independent histories,
not individual truth particles; they condition on the one fitted training set.
These exploratory intervals are unadjusted for the several comparisons.
Constant samples and n<2 have unresolved bounds rather than a zero-width claim
of population certainty. Wrong-action marginal rates receive Wilson intervals;
paired wrong-action and regret differences use descriptive t intervals.

Wrong action and regret use the best action under finite truth Monte Carlo means,
so they are secondary diagnostics: selecting that oracle can bias regret upward.
The fraction with a top-two net utility gap at most 1.96 paired Monte Carlo SEs
marks unstable oracle classifications. The direct utility contrast itself does
not maximize over truth. Do not interpret unresolved intervals as equivalence.

## Audit and limits

[Source](../src/line_calibration/estimator_check.py) and
[regressions](../tests/test_estimator_check.py) accompany generated protocol,
training-source/code SHA-256 hashes, seed bank, training targets, all train/test
features, feature names, coefficients, per-action forecasts, matched truth
futures, decisions, paired values and summaries. Output is staged and generated
files are replaced only after successful completion; prior evidence is untouched.

The learned policies receive an offline-training advantage from the same known
synthetic scenario families and known simulated outcome labels. Improvement
would show that the earlier sink result was sensitive to estimator choice and
history use in this simulator. It would not show that sink telemetry always
contains enough information, that localized telemetry has no inherent value, or
that the learned policy generalizes to unseen physical mechanisms or factories.
Failure to improve would not prove the proportional estimator optimal. The
finite 30-minute horizon, simulator mechanics, feature limitations, fixed
regularization, original forecast Monte Carlo noise and one fixed training set
all constrain interpretation.

## Observed full diagnostic

The [full evidence report](evidence/estimator-check-full/report.md) contains all
conditions and comparisons; [quick evidence](evidence/estimator-check-quick/report.md)
is a smoke check. Expected realized utility differences in completed-item
equivalents, with descriptive unadjusted 95% paired intervals:

| Scenario | Learned sink minus original sink | Learned sink minus learned states | Learned sink minus learned stations |
|---|---|---|---|
| Stable | −1.597 [−2.436, −0.758] | −1.750 [−2.638, −0.862] | −1.750 [−2.638, −0.862] |
| Abrupt M2 | −0.273 [−1.373, +0.827] | −2.694 [−3.621, −1.767] | −2.535 [−3.464, −1.606] |
| Gradual M2 | +2.771 [+1.754, +3.789] | −1.745 [−2.629, −0.862] | −1.745 [−2.629, −0.862] |
| Bottleneck shift | −0.447 [−1.798, +0.904] | −3.131 [−4.208, −2.053] | −3.131 [−4.208, −2.053] |

The learned sink policy improves markedly in the gradual scenario, showing that
the magnitude of the original sink result depends on estimator choice and
history use. This one frozen recipe provides no general rescue: it worsens
stable performance and still trails the learned localized policies in all four
synthetic scenarios. These results leave broader estimator optimality and
factory information value untested.
