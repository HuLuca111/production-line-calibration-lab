# Physical replay evidence

Reproduce from the repository root:

```bash
uv run --locked python -m line_calibration.physical_replay --out docs/evidence/physical
```

The files are deterministic and require no network:

- [2022 summary](2022/physical_summary.json) and [station decisions](2022/physical_snapshots.csv): all 5,515 normalized physical observations.
- [2024 training summary](2024-train/physical_summary.json) and [station decisions](2024-train/physical_snapshots.csv): fixed first-180-second, one-per-station-second sample.
- [2024 test summary](2024-test/physical_summary.json) and [station decisions](2024-test/physical_snapshots.csv): the same selection rule, independently applied.

The [protocol and interpretation](../../physical-replay.md) explain the imposed delay, out-of-order and duplicate delivery scenarios. These arrival anomalies are synthetic. The [source manifest](../../../data/stgallen/manifest.json) records full-file audits, original source hashes, source export order anomalies, rejected source rows, mapping limitations and selection rules. The checked-in data are derived from Ronny Seiger's [2022](https://zenodo.org/records/7440490) and [2024](https://zenodo.org/records/14441997) St.Gallen datasets under CC BY 4.0.

`observed_motor_active` is motor evidence, not verified production busy/idle state. A missing value remains unknown. Workflow intervals are a retrospective join audit; no workflow completion label enters the as-of station state. The 2024 timestamps require the explicitly documented UTC+02 alignment assumption. No job-level causal or scheduling claim is supported by this replay.
