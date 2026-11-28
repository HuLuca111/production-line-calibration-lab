# Source attribution and evidence

The original `production_raw.xlsx` and derived `hourly_production.csv` are from:

David, Gabriel Augusto; Monson, Paulo Monteiro de Carvalho; Soares Junior, Cristiano (2026). **Industrial Production Time-Series Dataset from a Beverage Bottling Line**, version 1.0. Zenodo. [https://doi.org/10.5281/zenodo.18146866](https://doi.org/10.5281/zenodo.18146866). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). These files retain that license; attribution and an indication of modifications are required when sharing the extract. No endorsement by the authors is implied.

Associated article: G. A. David et al., *IoT-Driven Deep Learning for Enhanced Industrial Production Forecasting*, IEEE Internet of Things Journal 11(23), 38486–38495 (2024), [doi:10.1109/JIOT.2024.3447579](https://doi.org/10.1109/JIOT.2024.3447579).

The downloaded workbook is unchanged. `beverage-source-metadata.json` is the public Zenodo API response, obtained November 28, 2026. `hourly_production.csv` extracts only the `processed_hourly` worksheet and combines its Excel serial date and integer starting hour into ISO timestamps. It retains all 272 source output quantities, including 28 explicit zeros. Missing hours are not added, and no units are converted. The output sums to 60,692 `production_gallons` as labeled by the source. No worker or case identifiers are included.

See `provenance.json` for acquisition URLs, pins, and transformations, and [the study description](../../empirical-validation.md) for methods and limits. No 4TU source or derivative is retained here.

Offline reproduction from the source checkout:

```powershell
$env:PYTHONPATH = 'src'
python -m line_calibration.empirical --out docs/evidence/empirical/results
```

Optional verified reacquisition:

```powershell
python -m line_calibration.empirical --acquire docs/evidence/empirical/production_raw.xlsx --input docs/evidence/empirical/hourly_production.csv --out docs/evidence/empirical/results
```

The `results` directory contains the complete deterministic output: all fixed-calendar forecast origins, missing outcomes left blank, held-out daily scores, all numerical summaries and week-block paired differences. The source records measured hourly output; every reporting delay in the replay is artificial. These results do not validate the synthetic manufacturing simulator.
