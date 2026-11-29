# Estimator sensitivity on independent histories

Protocol: [estimator-check.md](../../estimator-check.md). This is a descriptive estimator diagnostic with offline simulated-family training. All policies pay four packet charges and intervention cost 2.5. Positive utility differences favor the first policy. Intervals are unadjusted 95% history-level t intervals; they include truth Monte Carlo noise, condition on the frozen training set, and do not establish field causality.

| Scenario | Stream | Policy | Expected realized utility [95% CI] | Finite-oracle wrong action [Wilson 95% CI] | Finite-oracle regret [95% CI] | Unresolved oracle fraction |
|---|---|---|---|---|---|---|
| stable | states | learned | +29.613 [+20.877, +38.348] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| stable | states | original | +29.613 [+20.877, +38.348] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| stable | stations | learned | +29.613 [+20.877, +38.348] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| stable | stations | original | +29.613 [+20.877, +38.348] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| stable | sink | learned | +27.113 [+4.083, +50.142] | 50.0% [9.5%, 90.5%] | +2.500 [-29.266, +34.266] | 0.0% |
| stable | sink | original | +29.613 [+20.877, +38.348] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | states | learned | +21.488 [+17.517, +25.458] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | states | original | +21.488 [+17.517, +25.458] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | stations | learned | +21.488 [+17.517, +25.458] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | stations | original | +21.488 [+17.517, +25.458] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | sink | learned | +16.488 [+14.105, +18.870] | 100.0% [34.2%, 100.0%] | +5.000 [+3.412, +6.588] | 0.0% |
| abrupt_m2 | sink | original | +18.675 [+13.910, +23.440] | 100.0% [34.2%, 100.0%] | +2.812 [+2.018, +3.607] | 0.0% |
| gradual_m2 | states | learned | +22.113 [+13.377, +30.848] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| gradual_m2 | states | original | +20.800 [-4.612, +46.212] | 50.0% [9.5%, 90.5%] | +1.312 [-15.364, +17.989] | 0.0% |
| gradual_m2 | stations | learned | +22.113 [+13.377, +30.848] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| gradual_m2 | stations | original | +22.113 [+13.377, +30.848] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| gradual_m2 | sink | learned | +16.988 [+11.429, +22.546] | 100.0% [34.2%, 100.0%] | +5.125 [+1.948, +8.302] | 0.0% |
| gradual_m2 | sink | original | +18.113 [+9.377, +26.848] | 100.0% [34.2%, 100.0%] | +4.000 [-13.471, +21.471] | 0.0% |
| bottleneck_shift | states | learned | +21.238 [+18.855, +23.620] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | states | original | +21.238 [+18.855, +23.620] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | stations | learned | +21.238 [+18.855, +23.620] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | stations | original | +21.238 [+18.855, +23.620] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | sink | learned | +21.238 [+18.855, +23.620] | 0.0% [0.0%, 65.8%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | sink | original | +16.738 [-3.116, +36.591] | 100.0% [34.2%, 100.0%] | +4.500 [-12.971, +21.971] | 0.0% |

| Scenario | Comparison | Paired utility difference [95% CI] | Paired wrong-action difference [95% CI] | Paired regret difference [95% CI] | Different choices |
|---|---|---|---|---|---|
| stable | learned:states minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| stable | learned:stations minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| stable | learned:sink minus original:sink | -2.500 [-34.266, +29.266] | +0.500 [-5.853, +6.853] | +2.500 [-29.266, +34.266] | 1/2 |
| stable | learned:sink minus learned:states | -2.500 [-34.266, +29.266] | +0.500 [-5.853, +6.853] | +2.500 [-29.266, +34.266] | 1/2 |
| stable | learned:sink minus learned:stations | -2.500 [-34.266, +29.266] | +0.500 [-5.853, +6.853] | +2.500 [-29.266, +34.266] | 1/2 |
| stable | original:sink minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| stable | original:sink minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| abrupt_m2 | learned:states minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| abrupt_m2 | learned:stations minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| abrupt_m2 | learned:sink minus original:sink | -2.188 [-4.570, +0.195] | +0.000 [unresolved] | +2.188 [-0.195, +4.570] | 2/2 |
| abrupt_m2 | learned:sink minus learned:states | -5.000 [-6.588, -3.412] | +1.000 [unresolved] | +5.000 [+3.412, +6.588] | 2/2 |
| abrupt_m2 | learned:sink minus learned:stations | -5.000 [-6.588, -3.412] | +1.000 [unresolved] | +5.000 [+3.412, +6.588] | 2/2 |
| abrupt_m2 | original:sink minus original:states | -2.812 [-3.607, -2.018] | +1.000 [unresolved] | +2.812 [+2.018, +3.607] | 2/2 |
| abrupt_m2 | original:sink minus original:stations | -2.812 [-3.607, -2.018] | +1.000 [unresolved] | +2.812 [+2.018, +3.607] | 2/2 |
| gradual_m2 | learned:states minus original:states | +1.312 [-15.364, +17.989] | -0.500 [-6.853, +5.853] | -1.312 [-17.989, +15.364] | 1/2 |
| gradual_m2 | learned:stations minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| gradual_m2 | learned:sink minus original:sink | -1.125 [-15.419, +13.169] | +0.000 [unresolved] | +1.125 [-13.169, +15.419] | 1/2 |
| gradual_m2 | learned:sink minus learned:states | -5.125 [-8.302, -1.948] | +1.000 [unresolved] | +5.125 [+1.948, +8.302] | 2/2 |
| gradual_m2 | learned:sink minus learned:stations | -5.125 [-8.302, -1.948] | +1.000 [unresolved] | +5.125 [+1.948, +8.302] | 2/2 |
| gradual_m2 | original:sink minus original:states | -2.688 [-36.835, +31.460] | +0.500 [-5.853, +6.853] | +2.688 [-31.460, +36.835] | 1/2 |
| gradual_m2 | original:sink minus original:stations | -4.000 [-21.471, +13.471] | +1.000 [unresolved] | +4.000 [-13.471, +21.471] | 2/2 |
| bottleneck_shift | learned:states minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| bottleneck_shift | learned:stations minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| bottleneck_shift | learned:sink minus original:sink | +4.500 [-12.971, +21.971] | -1.000 [unresolved] | -4.500 [-21.971, +12.971] | 2/2 |
| bottleneck_shift | learned:sink minus learned:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| bottleneck_shift | learned:sink minus learned:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/2 |
| bottleneck_shift | original:sink minus original:states | -4.500 [-21.971, +12.971] | +1.000 [unresolved] | +4.500 [-12.971, +21.971] | 2/2 |
| bottleneck_shift | original:sink minus original:stations | -4.500 [-21.971, +12.971] | +1.000 [unresolved] | +4.500 [-12.971, +21.971] | 2/2 |

Utility contrasts use identical truth particles and avoid maximizing over truth to define the policy value. Wrong action and regret use a finite-Monte-Carlo oracle and can be unstable when its top actions are close; oracle maximization can bias regret upward. Constant contrast samples have unresolved interval bounds. The learned policy has access to past delivered packets and an offline training advantage from known simulated families. These comparisons cannot establish inherent information value or a factory acquisition ranking. Quick and full share a test prefix and must not be pooled.

Audit: [protocol.json](protocol.json), [seed-bank.csv](seed-bank.csv), [training-targets.csv](training-targets.csv), [features.csv](features.csv), [feature-names.json](feature-names.json), [models.json](models.json), [action-values.csv](action-values.csv), [truth-futures.csv](truth-futures.csv), [decisions.csv](decisions.csv), [paired-values.csv](paired-values.csv), [summary.json](summary.json).
