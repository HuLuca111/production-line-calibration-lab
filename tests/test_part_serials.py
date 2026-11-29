"""Offline checks for the NIST baseline PLC part trace."""

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_part_serials import DEFAULT_DATA, PLC_EVENTS, ROBOT_TIMES, audit_csv  # noqa: E402


def test_official_baseline_has_one_complete_unique_record_per_numbered_card():
    result = audit_csv(DEFAULT_DATA)

    assert result["row_count"] == 60
    assert result["input_file"] == "PartData.csv"
    assert result["input_sha256"] == "106DA5C3FB87E804C48D3CF6F066B25C4B001E1FFA65CB5DC8F3DBD07C8E3880"
    assert result["distinct_identifier_count"] == 60
    assert result["numeric_identifier_min"] == 1
    assert result["numeric_identifier_max"] == 60
    assert result["duplicate_identifier_count"] == 0
    assert result["complete_counts"] == {"TRUE": 60}
    assert result["blank_timestamp_cells"] == {}
    assert result["zero_timestamp_cells"] == {}
    assert result["rows_with_decreasing_plc_event_times"] == []
    assert result["cross_batch_collisions"] is None
    assert result["checks_pass"] is True


def test_conflicting_rows_for_same_part_number_are_counted(tmp_path):
    input_path = tmp_path / "conflict.csv"
    fields = ["Part Number", "Complete", *PLC_EVENTS, *ROBOT_TIMES]
    rows = [
        {"Part Number": "7", "Complete": "TRUE", **{name: str(i + 100) for i, name in enumerate(PLC_EVENTS)}, **{name: "100" for name in ROBOT_TIMES}},
        {"Part Number": "7", "Complete": "TRUE", **{name: str(i + 200) for i, name in enumerate(PLC_EVENTS)}, **{name: "200" for name in ROBOT_TIMES}},
    ]
    with input_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    result = audit_csv(input_path)

    assert result["duplicate_identifier_count"] == 1
    assert result["conflicting_duplicate_identifier_groups"] == 1
    assert result["identical_duplicate_identifier_groups"] == 0
    assert result["checks_pass"] is False


def test_missing_timestamp_is_reported_as_blank_not_zero(tmp_path):
    input_path = tmp_path / "missing.csv"
    fields = ["Part Number", "Complete", *PLC_EVENTS, *ROBOT_TIMES]
    row = {"Part Number": "9", "Complete": "TRUE", **{name: str(i + 1) for i, name in enumerate(PLC_EVENTS)}, **{name: "1" for name in ROBOT_TIMES}}
    row["TaskComplete"] = ""
    with input_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    result = audit_csv(input_path)

    assert result["blank_timestamp_cells"] == {"TaskComplete": 1}
    assert result["zero_timestamp_cells"] == {}
    assert result["checks_pass"] is False


def test_zero_timestamp_is_reported_separately_from_blank(tmp_path):
    input_path = tmp_path / "zero.csv"
    fields = ["Part Number", "Complete", *PLC_EVENTS, *ROBOT_TIMES]
    row = {"Part Number": "10", "Complete": "TRUE", **{name: str(i + 1) for i, name in enumerate(PLC_EVENTS)}, **{name: "1" for name in ROBOT_TIMES}}
    row["PartAdded"] = "0"
    with input_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    result = audit_csv(input_path)

    assert result["blank_timestamp_cells"] == {}
    assert result["zero_timestamp_cells"] == {"PartAdded": 1}
    assert result["checks_pass"] is False


def test_required_columns_are_enforced(tmp_path):
    input_path = tmp_path / "bad-schema.csv"
    input_path.write_text("Part Number,Complete\n1,TRUE\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        audit_csv(input_path)
