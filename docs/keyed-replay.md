# Explicitly keyed manufacturing production-run replay

This adds a source-linked replay of **nine real manufacturing production runs**, keyed by their original CPEE instance UUIDs. It does not establish nine independently identified physical workpieces. The source's QR field repeats the same value in every run, so treating QR as a unique part identifier would merge all nine histories incorrectly.

## Source and reuse

Juergen Mangler and Matthias Ehrendorfer (2023), [XES Chess Pieces Production, version 4.0](https://zenodo.org/records/7958478), DOI [10.5281/zenodo.7958478](https://doi.org/10.5281/zenodo.7958478), Technical University of Munich. The primary record explicitly licenses this dataset under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and describes nine manufactured aluminium rooks recorded on an EMCO MT45 lathe, ABB IRB-2600 robot, and Keyence optical micrometer. License and file checksum were verified against the primary record/API on 2026-11-29. These extracted, normalized tables are modifications; retain this attribution when redistributing them.

The archive is named `turmv4_batch4.zip`; its internal directory really is `turmv4_batch6/`. [The manifest](../data/keyed/manifest.json) pins its 16,614,700 bytes, published MD5, calculated SHA-256, every selected member's SHA-256, and derivative hashes. The published `index.txt` identifies all nine `Turm Single` root traces. Selection retains each run's explicit initialization and **all 116 start/complete lifecycle events**, without outcome selection. Only the first two root traces include the `Measure with Keyence` activity; the other seven are retained too.

The offline extract contains [125 normalized events](../data/keyed/events.jsonl), [original source documents](../data/keyed/source-documents.jsonl), and [56 explicit child-instance links](../data/keyed/instance-links.jsonl). Source document numbers start at one, including the header, and source lines point to the original document's `---` separator. Each link uses the source's `task/instantiation` → `raw.CPEE-INSTANCE-UUID` and verifies that the referenced member's trace header has that UUID. Original link documents and child headers are included offline. No station/time overlap is used to establish these foreign-key relationships.

Each run's `Turn` child additionally supplies a unique, explicit machine-data queue record, such as `MaxxTurn45/1682694012.7431962`. All nine queue identifiers and their original `Detection Machining` documents are retained with child source coordinates in the links/extract. These opaque machine queue keys improve traceability from a production run to its machining recording; they remain machine-recording identifiers, without independently verified physical serial-number semantics. Their numeric suffixes are not used as independently synchronized clocks.

The unique key is a **production-run instance**, not a work-order number or physical serial number. All nine run initializations set `qr = "*268MFA466*TZHZE 000"`. The same QR also appears in machine/measurement call parameters. This is evidence of QR propagation and collision, not independent scanner verification. The published record's assertion of nine manufactured parts does not repair the missing unique physical label in these traces.

An alternative investigated was Dafna Levy's [4TU Production Analysis with Process Mining Technology](https://data.4tu.nl/v2/articles/12697997), DOI 10.4121/uuid:68726926-5ac5-4fab-b873-ee76ea412399. Its primary metadata specifies **4TU General Terms of Use**, not CC BY. The linked [terms](https://doi.org/10.4121/resource:terms_of_use) restrict transformations to noncommercial use and add publication/redistribution conditions. Its data is not redistributed here or relabeled CC BY.

## Replay and hand example

```powershell
$env:PYTHONPATH = 'src'
uv run --locked python -m line_calibration.keyed_replay --out results/keyed-replay
uv run --locked pytest tests/test_keyed_replay.py -q
```

The run key becomes visible only when its source initialization document is visible. An operation event is eligible only when both its source event timestamp and imposed receipt timestamp are at or before the decision. Activity UUIDs maintain separate concurrent histories within a run; late older starts cannot undo newer completions. Repeated identical source-document deliveries are idempotent, and conflicting visible identities fail. Equal timestamps use original document order as a declared deterministic convention, not a causal ordering claim.

For run `14eb245e-9aba-446f-9624-2f110624dc65`, all source times below carry `+02:00`:

| Source document | Source line | Time on 2023-04-28 | Observed evidence |
| --- | ---: | --- | --- |
| 3 | 44 | 16:59:41.909 | Run instance and repeated QR initialized |
| 8 | 492 | 16:59:44.306 | `Turn` starts, activity `48a69586e4ce1a0ec93a08f71d728159` |
| 9 | 516 | 16:59:44.317 | `Create Program` starts concurrently |
| 18 | 774 | 16:59:48.330 | `Create Program` completes; `Turn` remains active |

At 16:59:44.306 with an imposed five-second delay, the initialization arrives at 16:59:46.909: this run remains unknown. At 16:59:48.330, initialization and `Turn`/`Create Program` starts have arrived, but document 18 will arrive at 16:59:53.330; both activities remain active in the delayed workflow evidence. The ideal event-time history has already completed `Create Program`. This is a hand-checkable evidence disagreement, not measured factory latency.

Decisions are every one of the 116 lifecycle event timestamps. Each scenario compares the same 564 run/decision pairs, including earlier runs whose histories remain visible. A zero-delay reference sees events at their source timestamps; it is an idealized retrospective reference, not an operational arrival log.

| Imposed delay | Unknown run/decisions | Workflow-state disagreements / 564 |
| ---: | ---: | ---: |
| 0 s | 0 | 0 |
| 5 s | 18 | 118 |
| 30 s | 54 | 170 |

[Checked summary](evidence/keyed/keyed-summary.json) and [decision-level results](evidence/keyed/keyed-snapshots.jsonl) retain run IDs, activity states, source document references, latest event time, and latest imposed receipt time. Full original event evidence is available in the extract rather than repeatedly copied into snapshots.

**Interpretation limit:** `activity/done` is completion of a workflow activity. A `fork_running` subprocess call can finish dispatch before its robot/machine finishes. These values are not machine busy/idle states, verified physical operation boundaries, quality outcomes, or evidence that interventions improved production. Exact child foreign keys provide traceability; the replay does not substitute child completion times for parent dispatch times.

## St.Gallen identity and clock check

The [read-only original-file audit](evidence/keyed-stgallen-audit.json) finds 1,727 Camunda activity rows with valid exact `processInstanceId → process.id` references across 176 processes. Of the process `businessKey` values, 152 are `default` and 24 are null. The source activity-instance ID and process-instance ID establish workflow identity; neither is evidence of an independently identified workpiece.

The audit scans all 139,901 training and 268,936 test sensor rows, preserving their full observed field-name sets and counts of unique row IDs and matches to workflow IDs. No shared process/workpiece identifier field is supplied. A count such as `amount_of_workpieces`, a task label, or a row UUID does not supply a physical serial-number key.

2022 source timestamps explicitly use UTC. The existing 2024 normalization assumes UTC+02:00 for naive sensor timestamps on 2023-04-11, while preserving the workflow's explicit offset. Neither independent clock synchronization nor historical receipt timestamps are supplied. The sensitivity calculation shifts normalized sensor time relative to **all original workflow intervals**, using the existing explicit BPMN station mapping and half-open `[start, end)` boundaries. It uses the fixed offline sensor sample (5,515 rows in 2022 and 1,267 in each 2024 recording); these counts are not whole-recording coverage estimates.

| Sensor shift relative to workflow | 2022 one-candidate rows | 2024 train one-candidate rows | 2024 test one-candidate rows |
| ---: | ---: | ---: | ---: |
| -7,200 s | 0 | 0 | 0 |
| -60 s | 344 | 55 | 55 |
| -5 s | 431 | 67 | 67 |
| 0 s | 434 | 72 | 72 |
| +5 s | 435 | 77 | 77 |
| +60 s | 290 | 75 | 75 |
| +7,200 s | 0 | 0 | 0 |

There are zero multiple-candidate rows at these offsets. The best overlap count is not an estimated clock correction. Every cell still yields **zero proven workpiece joins**, because clock alignment cannot create a missing common identifier.

## Rebuild provenance

Offline preparation uses only the standard library and an existing pinned archive. Its reader deliberately supports this exact source's simple scalar fields and document delimiters; it is not a general YAML parser and fails on unexpected structures.

```powershell
$env:PYTHONPATH = 'src'
uv run --locked python -m line_calibration.keyed_replay_prepare --archive data/keyed/cache/turmv4_batch4.zip
# Fetch public CC-BY archive first, if necessary:
uv run --locked python -m line_calibration.keyed_replay_prepare --download
# Optional original St.Gallen audit; download its pinned sources first:
uv run --locked python scripts/prepare_stgallen.py --download
uv run --locked python -m line_calibration.keyed_replay_prepare --stgallen-cache data/stgallen/cache
uv run --locked python -m line_calibration.keyed_replay --out docs/evidence/keyed
```

Archive download is optional; normal replay and tests need no network. The cache is ignored. Unit tests cover simultaneous distinct run identities, concurrent activities, delayed keys, future event exclusion, late older events, duplicate/conflicting identities, half-open and ambiguous candidate intervals, all nine QR collisions, and normalized event fields checked against the included original source documents.

Every generated extract and evidence file explicitly uses LF line endings on all platforms, so the embedded SHA-256 values survive this repository's LF checkout normalization.
