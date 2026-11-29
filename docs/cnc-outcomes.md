# What happened when a physical machining setting changed?

The University of Michigan SMART Lab machined wax blocks on a CNC mill under different programmed feed rates, clamp pressures and tool conditions. Each trial has a run identifier, a completion flag and, for completed work, a visual inspection outcome. The archived data cover all 18 trials. Four stopped before completion, 14 were inspected and 10 finished parts passed inspection. These outcomes let us check the engineering assumption that increasing a speed setting translates directly into useful output. [Public dataset and version history](https://www.kaggle.com/datasets/shasun/tool-wear-detection-in-cnc-mill) · [All run records](../data/cnc-smart/runs.csv)

The table includes every observed combination of material, clamp pressure and tool condition with trials at both 6 and 20 mm/s. The accepted count uses **all attempts** as its denominator. An aborted trial has no visual inspection result. Active layer time uses only finished trials and counts records labeled Layer 1–3 up/down × the source's nominal 100 ms sampling period.

| Tool, clamp | Accepted at 6 mm/s | Accepted at 20 mm/s | Layer time at 6 → 20 mm/s, completed runs | Source run IDs, low → high |
|---|---:|---:|---|---|
| Unworn, 3 bar | 1/1 | 0/1 | 107.2 s → no completion | 3 → 5 |
| Unworn, 4 bar | 1/1 | 1/1 | 99.1 s → 106.9 s | 1 → 2 |
| Worn, 3 bar | 1/1 | 0/1 | 76.9 s → no completion | 15 → 16 |
| Worn, 4 bar | 0/1 | 0/2 | 103.6 s → 41.2 s for the one completed trial | 6 → 7, 8 |

At 4 bar with a worn tool, the completed high-feed trial had fewer layer samples and failed visual inspection. Its companion trial at the same setting aborted. At 4 bar with an unworn tool both trials passed, and the high-feed trial actually had more recorded layer samples. For a plant pilot, measure accepted parts per attempted run, failures and elapsed time before assigning an output gain to faster service. With one or two trials in a cell, time only inferred from sample coverage, and no documented randomized assignment or per-run cost ledger, these comparisons cannot estimate a general effect, euros saved or the effect of improving M2 on the simulated line. [All denominators and computed comparisons](evidence/cnc-outcomes.json)

### Reproduce

```sh
uv run --locked python -m line_calibration.cnc_outcomes analyze --out results/cnc-outcomes.json
```

Source: *CNC Milling Dataset – University of Michigan SMART Lab*, April 2018, distributed as *CNC Mill Tool Wear*, version 4. The distributor lists CC0: Public Domain. `train.csv` records the trial conditions and labels; each source trace contributes its total and layer sample counts. The normalized table includes each trace's SHA-256. To rebuild it, obtain the [pinned source archive](https://www.kaggle.com/api/v1/datasets/download/shasun/tool-wear-detection-in-cnc-mill?datasetVersionNumber=4) and run `uv run --locked python -m line_calibration.cnc_outcomes extract --archive path/to/archive.zip --out results/runs.csv`. The extractor checks SHA-256 `28d0fc48295e1872d012dae32c413dc415453663d46292f3a952399842265cf0`. [Dataset metadata and license](https://www.kaggle.com/api/v1/datasets/view/shasun/tool-wear-detection-in-cnc-mill)
