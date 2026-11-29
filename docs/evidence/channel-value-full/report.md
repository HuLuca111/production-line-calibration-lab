# State versus station telemetry value

Frozen protocol: [channel-value.md](../../channel-value.md). Profile: full. 256 independent histories per scenario; 48 forecast / 96 matched independent truth particles. Runtime 832.1s.

Positive paired utility and break-even premium favor states. Premium is the extra acquisition cost per state packet relative to a station packet, in completed-item equivalents. Each stream buys four packets; equal base telemetry charges cancel. Prices exclude installation/bytes unless those costs are amortized into the external price.

## Primary periodic comparison at intervention cost 2.50

Intervals are 98.75% Student t intervals across independent histories, providing nominal Bonferroni 95% simultaneous coverage across the four scenarios. They include finite truth Monte Carlo noise and describe this 48-particle forecast procedure, not an exact-forecast limit.

| Scenario | States minus stations utility | Break-even premium / packet | Different decisions (95% Wilson interval) | Economic direction at supplied price | Equivalence |
|---|---|---|---:|---|---|
| stable | +0.004 [-0.070, +0.079] | +0.001 [-0.017, +0.020] | 12/256 [2.7%, 8.0%] | unresolved | unresolved |
| abrupt_m2 | +0.022 [-0.033, +0.076] | +0.005 [-0.008, +0.019] | 4/256 [0.6%, 3.9%] | unresolved | unresolved |
| gradual_m2 | +0.133 [-0.015, +0.281] | +0.033 [-0.004, +0.070] | 30/256 [8.3%, 16.2%] | unresolved | unresolved |
| bottleneck_shift | +0.000; uncertainty unresolved (constant sample) | +0.000; uncertainty unresolved (constant sample) | 0/256 [0.0%, 1.5%] | unresolved | unresolved |

No stream meets the prespecified prioritization criteria at the supplied acquisition price. Unresolved comparisons do not establish equality of the sensors or of their population policy values.

Supplied external state-minus-station price: +0.000 per packet. Compare that price to the entire break-even interval, rather than just its mean. No price was fitted to these outcomes.

Equivalence means the entire interval is inside ±0.20 items per decision (±0.05 per packet), an explicitly illustrative decision tolerance. This is not equality or a factory-derived economic threshold. Direction/equivalence requires at least 20 observed different decisions. Constant samples have no economic CI or equivalence verdict; zero sample differences cannot establish zero population value.

## Intervention-cost sensitivity (exploratory)

Actions are reselected from saved forecast counts at each price, and matched truth counts are rescored with the same price. Merely subtracting a different charge from the original chosen actions would answer a different question. These are unadjusted 95% intervals, not extra confirmatory tests.

| Scenario | Intervention cost | Utility difference | Break-even premium / packet | Different decisions | Direction | Equivalence (exploratory) |
|---|---:|---|---|---:|---|---|
| stable | 1.50 | -0.062 [-0.156, +0.032] | -0.016 [-0.039, +0.008] | 15 | unresolved | unresolved |
| stable | 3.50 | +0.029 [-0.034, +0.093] | +0.007 [-0.009, +0.023] | 29 | unresolved | within_prespecified_margin |
| abrupt_m2 | 1.50 | +0.014 [-0.014, +0.042] | +0.004 [-0.003, +0.010] | 1 | unresolved | unresolved |
| abrupt_m2 | 3.50 | -0.035 [-0.095, +0.026] | -0.009 [-0.024, +0.007] | 21 | unresolved | within_prespecified_margin |
| gradual_m2 | 1.50 | +0.122 [+0.018, +0.227] | +0.031 [+0.005, +0.057] | 12 | unresolved | unresolved |
| gradual_m2 | 3.50 | -0.046 [-0.130, +0.037] | -0.012 [-0.032, +0.009] | 34 | unresolved | within_prespecified_margin |
| bottleneck_shift | 1.50 | +0.000; uncertainty unresolved (constant sample) | +0.000; uncertainty unresolved (constant sample) | 0 | unresolved | unresolved |
| bottleneck_shift | 3.50 | +0.000; uncertainty unresolved (constant sample) | +0.000; uncertainty unresolved (constant sample) | 0 | unresolved | unresolved |

## Early forecast loss and finite horizon

MAE is the average absolute count error at origins 120 and 140 against the shared no-action history. The paired difference below is states minus stations (negative favors states). It is a diagnostic, not an economic ranking.

| Scenario | Early MAE difference (95% CI) |
|---|---|
| stable | +0.088 [+0.035, +0.140] |
| abrupt_m2 | -0.082 [-0.132, -0.031] |
| gradual_m2 | -0.047 [-0.105, +0.010] |
| bottleneck_shift | -0.079 [-0.133, -0.025] |

The decision occurs only at minute160 and counts output until190. No interventions are made at the early forecast origins; the first three packets therefore support diagnostics but do not incur avoided-loss benefits from earlier action. Starting queues, delayed state initialization, and end-of-window work affect this ranking. No value is assigned to work completed after190; a long-run operating or acquisition decision may rank streams differently.

## Limits and audit

This follows up the unresolved state/event contrast in an earlier exploratory experiment using a new independent seed bank. Only the periodic policy and these two streams are rerun. It does not retest sink controls, fluid rules, or refresh policies. Scenarios remain synthetic and the estimators remain those of the original study. Station packets contain service start/finish records; state packets contain coarse machine ages plus buffer state, so this comparison bundles different information and different reconstruction methods.

The target is difference in policy value, evaluated with independent matched action futures. No maximum over truth means is taken, avoiding finite-oracle selection bias. A per-history truth Monte Carlo SE is exported; particles are never treated as independent histories. History CIs still rely on a t approximation and may be fragile with rare discordance; the prespecified 20-disagreement gate is a conservative reporting rule, not a coverage theorem. Wilson disagreement intervals are descriptive 95% intervals. Unresolved comparisons remain unresolved.

`protocol.json` and `seed-bank.csv` are written before simulation; `action-counts.csv`, `truth-futures.csv`, `paired-values.csv` and `forecasts.csv` allow direct audit and cost rescoring. `summary.json` contains all intervals. Quick is a smoke check and shares a prefix of the full bank; never pool quick and full. Timestamps and elapsed runtime are execution metadata; reproducibility refers to seeds, simulated counts, chosen actions and numerical summaries. Normal repeated runs replace only generated artifacts after successful simulation in a temporary staging directory; failure leaves the prior complete set intact.
