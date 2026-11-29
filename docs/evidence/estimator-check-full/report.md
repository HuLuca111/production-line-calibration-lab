# Estimator sensitivity on independent histories

Protocol: [estimator-check.md](../../estimator-check.md). This is a descriptive estimator diagnostic with offline simulated-family training. All policies pay four packet charges and intervention cost 2.5. Positive utility differences favor the first policy. Intervals are unadjusted 95% history-level t intervals; they include truth Monte Carlo noise, condition on the frozen training set, and do not establish field causality.

| Scenario | Stream | Policy | Expected realized utility [95% CI] | Finite-oracle wrong action [Wilson 95% CI] | Finite-oracle regret [95% CI] | Unresolved oracle fraction |
|---|---|---|---|---|---|---|
| stable | states | learned | +29.699 [+29.570, +29.828] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| stable | states | original | +29.553 [+29.285, +29.821] | 6.2% [1.7%, 20.1%] | +0.146 [-0.062, +0.354] | 0.0% |
| stable | stations | learned | +29.699 [+29.570, +29.828] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| stable | stations | original | +29.538 [+29.280, +29.796] | 6.2% [1.7%, 20.1%] | +0.161 [-0.068, +0.390] | 0.0% |
| stable | sink | learned | +27.949 [+27.054, +28.845] | 34.4% [20.4%, 51.7%] | +1.750 [+0.862, +2.638] | 0.0% |
| stable | sink | original | +29.546 [+29.296, +29.796] | 6.2% [1.7%, 20.1%] | +0.153 [-0.069, +0.376] | 0.0% |
| abrupt_m2 | states | learned | +21.406 [+21.238, +21.574] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | states | original | +21.406 [+21.238, +21.574] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | stations | learned | +21.247 [+20.913, +21.582] | 3.1% [0.6%, 15.7%] | +0.159 [-0.165, +0.483] | 0.0% |
| abrupt_m2 | stations | original | +21.406 [+21.238, +21.574] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| abrupt_m2 | sink | learned | +18.712 [+17.733, +19.692] | 53.1% [36.4%, 69.1%] | +2.694 [+1.767, +3.621] | 0.0% |
| abrupt_m2 | sink | original | +18.986 [+18.393, +19.578] | 75.0% [57.9%, 86.7%] | +2.421 [+1.829, +3.012] | 0.0% |
| gradual_m2 | states | learned | +21.740 [+21.564, +21.916] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| gradual_m2 | states | original | +21.141 [+20.726, +21.557] | 21.9% [11.0%, 38.8%] | +0.599 [+0.184, +1.013] | 0.0% |
| gradual_m2 | stations | learned | +21.740 [+21.564, +21.916] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| gradual_m2 | stations | original | +21.061 [+20.624, +21.498] | 25.0% [13.3%, 42.1%] | +0.679 [+0.248, +1.110] | 0.0% |
| gradual_m2 | sink | learned | +19.995 [+19.074, +20.916] | 34.4% [20.4%, 51.7%] | +1.745 [+0.862, +2.629] | 0.0% |
| gradual_m2 | sink | original | +17.223 [+16.814, +17.633] | 100.0% [89.3%, 100.0%] | +4.517 [+4.158, +4.876] | 0.0% |
| bottleneck_shift | states | learned | +21.400 [+21.274, +21.525] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | states | original | +21.400 [+21.274, +21.525] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | stations | learned | +21.400 [+21.274, +21.525] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | stations | original | +21.400 [+21.274, +21.525] | 0.0% [0.0%, 10.7%] | +0.000 [unresolved] | 0.0% |
| bottleneck_shift | sink | learned | +18.269 [+17.221, +19.317] | 53.1% [36.4%, 69.1%] | +3.131 [+2.053, +4.208] | 0.0% |
| bottleneck_shift | sink | original | +18.716 [+18.087, +19.345] | 75.0% [57.9%, 86.7%] | +2.684 [+2.075, +3.293] | 0.0% |

| Scenario | Comparison | Paired utility difference [95% CI] | Paired wrong-action difference [95% CI] | Paired regret difference [95% CI] | Different choices |
|---|---|---|---|---|---|
| stable | learned:states minus original:states | +0.146 [-0.062, +0.354] | -0.062 [-0.151, +0.026] | -0.146 [-0.354, +0.062] | 2/32 |
| stable | learned:stations minus original:stations | +0.161 [-0.068, +0.390] | -0.062 [-0.151, +0.026] | -0.161 [-0.390, +0.068] | 2/32 |
| stable | learned:sink minus original:sink | -1.597 [-2.436, -0.758] | +0.281 [+0.117, +0.446] | +1.597 [+0.758, +2.436] | 11/32 |
| stable | learned:sink minus learned:states | -1.750 [-2.638, -0.862] | +0.344 [+0.170, +0.518] | +1.750 [+0.862, +2.638] | 11/32 |
| stable | learned:sink minus learned:stations | -1.750 [-2.638, -0.862] | +0.344 [+0.170, +0.518] | +1.750 [+0.862, +2.638] | 11/32 |
| stable | original:sink minus original:states | -0.007 [-0.321, +0.307] | +0.000 [-0.130, +0.130] | +0.007 [-0.307, +0.321] | 4/32 |
| stable | original:sink minus original:stations | +0.008 [-0.322, +0.337] | +0.000 [-0.130, +0.130] | -0.008 [-0.337, +0.322] | 4/32 |
| abrupt_m2 | learned:states minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/32 |
| abrupt_m2 | learned:stations minus original:stations | -0.159 [-0.483, +0.165] | +0.031 [-0.032, +0.095] | +0.159 [-0.165, +0.483] | 1/32 |
| abrupt_m2 | learned:sink minus original:sink | -0.273 [-1.373, +0.827] | -0.219 [-0.438, +0.001] | +0.273 [-0.827, +1.373] | 26/32 |
| abrupt_m2 | learned:sink minus learned:states | -2.694 [-3.621, -1.767] | +0.531 [+0.348, +0.714] | +2.694 [+1.767, +3.621] | 17/32 |
| abrupt_m2 | learned:sink minus learned:stations | -2.535 [-3.464, -1.606] | +0.500 [+0.317, +0.683] | +2.535 [+1.606, +3.464] | 16/32 |
| abrupt_m2 | original:sink minus original:states | -2.421 [-3.012, -1.829] | +0.750 [+0.591, +0.909] | +2.421 [+1.829, +3.012] | 24/32 |
| abrupt_m2 | original:sink minus original:stations | -2.421 [-3.012, -1.829] | +0.750 [+0.591, +0.909] | +2.421 [+1.829, +3.012] | 24/32 |
| gradual_m2 | learned:states minus original:states | +0.599 [+0.184, +1.013] | -0.219 [-0.370, -0.067] | -0.599 [-1.013, -0.184] | 7/32 |
| gradual_m2 | learned:stations minus original:stations | +0.679 [+0.248, +1.110] | -0.250 [-0.409, -0.091] | -0.679 [-1.110, -0.248] | 8/32 |
| gradual_m2 | learned:sink minus original:sink | +2.771 [+1.754, +3.789] | -0.656 [-0.830, -0.482] | -2.771 [-3.789, -1.754] | 25/32 |
| gradual_m2 | learned:sink minus learned:states | -1.745 [-2.629, -0.862] | +0.344 [+0.170, +0.518] | +1.745 [+0.862, +2.629] | 11/32 |
| gradual_m2 | learned:sink minus learned:stations | -1.745 [-2.629, -0.862] | +0.344 [+0.170, +0.518] | +1.745 [+0.862, +2.629] | 11/32 |
| gradual_m2 | original:sink minus original:states | -3.918 [-4.486, -3.350] | +0.781 [+0.630, +0.933] | +3.918 [+3.350, +4.486] | 30/32 |
| gradual_m2 | original:sink minus original:stations | -3.838 [-4.453, -3.223] | +0.750 [+0.591, +0.909] | +3.838 [+3.223, +4.453] | 29/32 |
| bottleneck_shift | learned:states minus original:states | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/32 |
| bottleneck_shift | learned:stations minus original:stations | +0.000 [unresolved] | +0.000 [unresolved] | +0.000 [unresolved] | 0/32 |
| bottleneck_shift | learned:sink minus original:sink | -0.447 [-1.798, +0.904] | -0.219 [-0.489, +0.052] | +0.447 [-0.904, +1.798] | 29/32 |
| bottleneck_shift | learned:sink minus learned:states | -3.131 [-4.208, -2.053] | +0.531 [+0.348, +0.714] | +3.131 [+2.053, +4.208] | 17/32 |
| bottleneck_shift | learned:sink minus learned:stations | -3.131 [-4.208, -2.053] | +0.531 [+0.348, +0.714] | +3.131 [+2.053, +4.208] | 17/32 |
| bottleneck_shift | original:sink minus original:states | -2.684 [-3.293, -2.075] | +0.750 [+0.591, +0.909] | +2.684 [+2.075, +3.293] | 24/32 |
| bottleneck_shift | original:sink minus original:stations | -2.684 [-3.293, -2.075] | +0.750 [+0.591, +0.909] | +2.684 [+2.075, +3.293] | 24/32 |

Utility contrasts use identical truth particles and avoid maximizing over truth to define the policy value. Wrong action and regret use a finite-Monte-Carlo oracle and can be unstable when its top actions are close; oracle maximization can bias regret upward. Constant contrast samples have unresolved interval bounds. The learned policy has access to past delivered packets and an offline training advantage from known simulated families. These comparisons cannot establish inherent information value or a factory acquisition ranking. Quick and full share a test prefix and must not be pooled.

Audit: [protocol.json](protocol.json), [seed-bank.csv](seed-bank.csv), [training-targets.csv](training-targets.csv), [features.csv](features.csv), [feature-names.json](feature-names.json), [models.json](models.json), [action-values.csv](action-values.csv), [truth-futures.csv](truth-futures.csv), [decisions.csv](decisions.csv), [paired-values.csv](paired-values.csv), [summary.json](summary.json).
