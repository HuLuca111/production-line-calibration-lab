# NIST baseline PLC part trace

## What this evidence shows

The NIST baseline workcell capture has **60 controller rows**, each carrying a `Part Number`, a `Complete` flag, and 14 sequential PLC event timestamps from `PartAdded` through `PartRemoved`. The source test plan says 60 pre-numbered cards were loaded in order 1–60. In this capture, those values provide a useful within-run key linking events for each numbered physical card.

The key is the PLC `Part Number`, not a manufacturer-assigned serial number. `Complete=TRUE` means the workcell run completed for the card; it is not a QC inspection pass/fail label. All fields come from the same PLC record/source, so this is direct event-trace evidence, not an independent second-source verification. The dataset also lists one workcell video, but it does not key the video to any particular `Part Number`; no serial-to-photo claim is made.

## Offline audit

Run from this directory:

```powershell
python scripts/verify_part_serials.py --output data/part-serials/audit.json
```

The audit checks schema presence, row and distinct-key counts, repeated and conflicting keys, blank/zero/negative timestamp cells, event order within each row, and completion-flag values. It does not modify the source CSV, infer missing timestamps, join another source, or assert uniqueness across runs. The checked-in `audit.json` records the output from the included source file.

For the included baseline: there are 60 rows and 60 distinct `Part Number` values (1–60), no within-capture duplicate keys, 60 `TRUE` completion flags, no blank/zero/negative PLC event timestamp cells, and no row with decreasing PLC event timestamps. Cross-batch key collisions are **not assessable** because only one baseline run is included. The script preserves the published `PutputPartPlaced` header spelling.

PLC event timestamps are retained as source integers in `PartData.csv`; the audit only checks their order and sentinel conditions. The `UR3TimePartAdded` and `UR5TimePartAdded` fields are reported separately because the robot controllers have distinct device clocks; the audit does not compare those values with PLC timestamps.

## Provenance and reuse

- Dataset: NIST, [Process and robot data from a two robot workcell](https://doi.org/10.18434/mds2-2361), DOI `10.18434/mds2-2361`.
- Official landing page: [data.nist.gov](https://data.nist.gov/od/id/mds2-2361); the catalog marks the data public and lists the [NIST Open License](https://www.nist.gov/open/license).
- Extracted member: `PLC Data/PartData.csv` from the official [PLC Data.zip](https://data.nist.gov/od/ds/mds2-2361/PLC%20Data.zip).
- Collection context: the official NIST [README](https://data.nist.gov/od/ds/mds2-2361/README.txt) and [baseline test plan](https://data.nist.gov/od/ds/mds2-2361/Setup%20and%20Testplan.txt) describe the 60 pre-numbered cards and baseline run.
- Source archive SHA-256: `28DCAA79254FD67DADB419E3A16573355F09B58026F9CA23533B1CD02D05B258`.
- Extracted source member SHA-256 (original CRLF bytes): `7DEBD44A02B5C90221B36CC4843CF26DCD7FE5BA50E856D4325B66CAF9525606`.
- Included CSV SHA-256 (canonical LF bytes): `106DA5C3FB87E804C48D3CF6F066B25C4B001E1FFA65CB5DC8F3DBD07C8E3880`.
- Retrieval date: 2026-11-29. `source.json` contains machine-readable attribution and scope notes.

The included CSV has LF line endings for stable cross-platform hashing; only line endings were normalized. The dataset catalog says PLC data contain process and performance measurements; it describes `Part Number` as the part number counted from startup. The NIST README and test plan identify the baseline as 60 pre-numbered cards. This evidence supports event continuity for those numbered cards during the single captured run; it does not establish a reusable enterprise serial scheme or identify products outside this run.
