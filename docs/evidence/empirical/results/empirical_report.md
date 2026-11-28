# External hourly manufacturing replay

Recorded bottling-line totals; reporting delays are imposed, not observed.
This evaluates forecasting baselines, not the synthetic discrete-event model.

Held-out recorded targets: 209 / 3192 calendar origins; 26 recorded zero targets; 44 nonempty days; 19 nonempty weeks.
Missing targets are unknown, not zero. Scoring is conditional on source recording availability.

| Model | MAE | RMSE |
| --- | ---: | ---: |
| persistence_delay_0h | 168.62200956937798 | 209.7892540157347 |
| rolling_delay_0h | 157.88516746411483 | 194.8095070039929 |
| frozen_training_mean_delay_0h | 137.4457355509987 | 164.418706957043 |
| persistence_delay_1h | 187.33492822966508 | 230.94535280204545 |
| rolling_delay_1h | 160.97368421052633 | 199.43359089439645 |
| frozen_training_mean_delay_1h | 137.4457355509987 | 164.418706957043 |
| persistence_delay_4h | 165.78947368421052 | 206.0566884419786 |
| rolling_delay_4h | 150.33492822966508 | 185.70803988130137 |
| frozen_training_mean_delay_4h | 137.4457355509987 | 164.418706957043 |
| persistence_delay_24h | 149.72727272727272 | 186.1313910570759 |
| rolling_delay_24h | 146.6578947368421 | 180.16999880362857 |
| frozen_training_mean_delay_24h | 137.4457355509987 | 164.418706957043 |

See empirical_summary.json for calibration, all block differences and exploratory uncertainty.
Week resampling does not establish independence or correct observation-selection bias.

Source: David, Gabriel Augusto; Monson, Paulo Monteiro de Carvalho; Soares Junior, Cristiano (2026). Industrial Production Time-Series Dataset from a Beverage Bottling Line, version 1.0. https://doi.org/10.5281/zenodo.18146866. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/.
Transformation: processed_hourly worksheet only; Excel dates converted to ISO timestamps; source production_gallons retained; no filling, smoothing or unit conversion.
