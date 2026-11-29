# Physical station replay: St.Gallen

This replay uses observations from a physical Fischertechnik factory at the University of St.Gallen. It reconstructs the last observable station sample at a decision time and measures how imposed message delay changes that evidence. It does not estimate real network latency, validate an intervention on the factory, or establish workpiece identity.

## Sources and reproducibility

Ronny Seiger's [2022 dataset, version 1.0](https://zenodo.org/records/7440490) supplies sensor/actuator readings and workflow events. Seiger's [2024 dataset, version v1](https://zenodo.org/records/14441997) supplies separate training and test recordings plus Camunda process/activity exports. Both records license the data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribution for the 2024 record also includes its named research contributors: Luciano Garcia-Banuelos, Mauricio Jacobo Gonzalez Gonzalez, Marco Franceschetti, and Alejandra Guadalupe Silva Trujillo. The normalized tables are modifications of those datasets.

All ten source files were downloaded, including the full 59,901,231-byte training and 115,149,795-byte test logs. [The manifest](../data/stgallen/manifest.json) pins the record, version, exact URL, byte size and SHA-256 of each file. Preparation verifies those hashes before extraction. Raw downloads remain in an ignored cache. No network is needed for replay.

```bash
uv sync --locked
uv run --locked python -m line_calibration.physical_replay --out results/physical-replay
uv run --locked pytest tests/test_physical_replay.py -q
```

To rebuild the sample from the pinned sources, use a network-enabled environment:

```bash
uv run --locked python scripts/prepare_stgallen.py --download
uv run --locked python -m line_calibration.physical_replay --out docs/evidence/physical
```

The script imports the installed package; `PYTHONPATH=src` is an alternative when running directly from a checkout. It fails on a source hash mismatch; remove an incomplete cached download before retrying. No additional dependency is required.

The offline [observations](../data/stgallen/observations.csv) retain all 5,515 source lines from 2022. Each 2024 sample takes the first source line per station per integer second during the first 180 seconds after the recording's earliest valid timestamp. This fixed rule uses no activity label or outcome. Each yields 1,267 rows (181 partially covered integer seconds per station). All seven stations are retained. The 465,976-byte observations file has a manifest-pinned hash. The separate [workflow intervals](../data/stgallen/workflow_intervals.csv) are retrospective audit data, never replay inputs.

## What is reconstructed

Each observation retains the source recording, original 1-based source line, event timestamp and station. `motor_active` means at least one `m*_speed` field is nonzero, including negative speed. Missing motor fields stay unknown. The environmental station `EC_1` has no such motors. A stopped motor is not evidence that a machine is idle: heating, waiting, transfer and controller behavior can have different meanings. The 2024 controller state and task label are kept as separately named observed fields. The 2022 data have neither field.

At decision time `t`, a row is eligible only when both its event time and imposed receipt time are at or before `t`. The output records both `event_time` and `received_time` for the selected row so either condition can be audited. The eligible row with the newest event time wins per station. Late older rows cannot roll station state backward. Equal-time station samples use the higher source line as a deterministic tie convention; this does not resolve their physical ordering. A state older than five seconds is marked stale, not reset to zero. No station sample is fabricated before its first eligible observation.

The scenarios use base delays of 0, 2 and 10 seconds. Zero is an idealized event-time reference. In the nonzero scenarios, each original source line divisible by 17 receives another ten seconds of delay, and each line divisible by 101 is redelivered one second later with the same identity. Delivery order is determined by these imposed receipts. `late_unique` means an imposed lag strictly greater than one second. The delivery audit counts duplicates and per-station event-time regressions after unique deliveries; source export order is audited separately in the manifest. These are transport stress tests, not measurements of the factory's messaging infrastructure.

The decision grid starts at each sample's earliest event and advances five seconds through its latest event. The experiment does not add a post-recording drain period. Source rows from the end can therefore remain undelivered at the last decision. Arrival audit counts describe the entire imposed delivery stream, including those receipts.

## Machine and job mapping audit

Station names in the source (`HBW_1`, `MM_1`, `OV_1`, `SM_1`, `VGR_1`, `WT_1`, `EC_1`) are preserved, rather than forced into the synthetic three-station line. A BPMN activity maps to an explicit `machine=` connector parameter when available, otherwise a station-named BPMN lane. The manifest records every resulting activity-ID mapping. BPMN versions and activity display names can differ from historical logs; ID reuse does not independently prove model equivalence.

Workflow process-instance IDs exist, but the sensor rows contain no matching process-instance or workpiece/job key. A retrospective station-and-time interval overlap is therefore only a candidate association. It is not a validated join, and workflow end times are never made visible to replay decisions. The intervals use `[start, end)` boundaries.

The 2022 timestamps explicitly use UTC. The 2024 sensor timestamps omit offsets; normalization assumes UTC+02:00 for the April 11, 2023 recording, consistent with the local wall-time/offset form of the workflow export. This is a declared alignment assumption, not independently measured clock synchronization. The workflow export includes unrelated earlier dates; only intervals intersecting the corresponding sensor recording are counted.

| Complete recording | Valid sensor rows | Missing motor fields | Empty task labels | No candidate workflow interval | One candidate | Multiple candidates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2022 | 5,515 | 2,214 | 5,515 | 5,081 | 434 | 0 |
| 2024 training | 139,901 | 20,303 | 119,845 | 128,627 | 11,274 | 0 |
| 2024 test | 268,934 | 39,037 | 229,913 | 247,185 | 21,749 | 0 |

The candidate proportions are 7.87%, 8.06% and 8.09%. Zero multiple candidates does not establish correctness; the absence of a shared key prevents verifying all candidate job identities. In each selected 2024 sample only 72/1,267 rows (5.68%) overlap a mapped workflow interval. The 2022 workflow export contains 55 paired activity instances; 48 intersect its sensor period and 42 of those map to stations. The complete 2024 periods intersect 110/220 workflow intervals, of which 75/150 have a mapping. Eight of the 1,727 exported 2024 activities have no complete start/end pair and are excluded from interval matching.

The 2022 source has 11 repeated station timestamps and eight regressions in source-file timestamp order. Its largest positive per-station gap is 118.41 seconds. These exports are not a complete continuously sampled production history. The 2024 logs have no repeated station timestamps or timestamp regressions among valid rows; maximum station gaps are 0.38 seconds in training and 0.33 seconds in test. Two test rows, original lines 72091 and 72092, contain `2023-04-11 10:5`, an invalid timestamp. Both are explicitly rejected and listed in the manifest; no time is inferred for them.

## Reconstruction evidence

The [checked-in evidence](evidence/physical/README.md) includes a summary and every decision row for all three offline recordings. Unknown means no sample was eligible; stale means a sample existed but was older than five seconds. Both are counted over station decisions, not over sensor rows.

| Sample | Delay | Station decisions | Unknown | Stale | Motor disagreements / comparable |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022 | 0 s | 2,331 | 4 | 644 | 0 / 1,994 |
| 2022 | 2 s + stress | 2,331 | 8 | 688 | 42 / 1,991 |
| 2022 | 10 s + stress | 2,331 | 18 | 2,313 | 138 / 1,982 |
| 2024 training sample | 0 s | 252 | 4 | 0 | 0 / 212 |
| 2024 training sample | 2 s + stress | 252 | 7 | 0 | 7 / 210 |
| 2024 training sample | 10 s + stress | 252 | 18 | 234 | 16 / 200 |
| 2024 test sample | 0 s | 252 | 5 | 0 | 0 / 212 |
| 2024 test sample | 2 s + stress | 252 | 7 | 0 | 9 / 210 |
| 2024 test sample | 10 s + stress | 252 | 19 | 233 | 13 / 200 |

Even the zero-delay 2022 reference has stale station evidence at 27.63% of decisions. Under the two-second experiment, motor disagreement among comparable states is 2.11% for 2022, 3.33% for the training sample, and 4.29% for the test sample. These are descriptive reconstruction results for the fixed excerpts. Training and test files remain separate, no parameter is selected on either file, and no claim about generalization, confidence intervals, real latency sensitivity or optimal scheduling follows from these short replay windows.

## Hand checks and tests

The source-row checks in `tests/test_physical_replay.py` use literal expected values independently inspected in the raw files:

| Source row | Station | Source time | Normalized UTC | Observed evidence |
| --- | --- | --- | --- | --- |
| 2022 `cps_log.txt`:2 | MM_1 | 2022-07-20T16:53:08.57Z | 16:53:08.570000Z | all three motor speeds zero |
| 2024 training:1 | MM_1 | 2023-04-11 09:57:48.72 | 07:57:48.720000Z (assumed offset) | motors zero, controller `ready` |
| 2024 test:1 | MM_1 | 2023-04-11 10:34:55.89 | 08:34:55.890000Z (assumed offset) | motors zero, controller `ready` |

Additional hand-derived fixtures check receipt and event-time visibility together, old late events, duplicate deliveries, conflicting identities, unknown/stale distinctions, negative motor speeds, malformed timestamp rejection and explicit BPMN connector mapping. A conflict in a future delivery cannot invalidate an earlier `as_of` read; conflicting identities are rejected once both deliveries have been received. A subprocess test runs the public CLI against all three offline recordings. It does not contact Zenodo.
