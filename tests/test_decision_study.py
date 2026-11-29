"""Small end-to-end run checks the statistical unit and written evidence."""

import csv
import json

import pytest

from line_calibration.decision_model import DecisionConfig
from line_calibration.decision_study import run_decision_study


def test_small_study_reports_paired_shifts_and_auditable_actions(tmp_path):
    config = DecisionConfig(replications=2, forecast_particles=2, truth_particles=4)
    report = run_decision_study(config, tmp_path)
    assert len(report["by_condition"]) == 4 * 3 * 3 * 2
    assert all(row["regret"]["n"] == 2 for row in report["by_condition"])
    assert all(row["regret"]["mean"] >= 0 for row in report["by_condition"])
    assert all(row["mean_updates"] <= 4 for row in report["by_condition"])
    with (tmp_path / "decisions.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 4 * 2 * 3 * 3 * 2
    assert {row["chosen_action"] for row in rows} <= {"keep", "m2", "m3"}
    assert all(float(row["net_utility"]) <= float(row["oracle_net_utility"]) + 1e-10 for row in rows)
    assert all(float(row["telemetry_cost"]) == 0.05 * int(row["updates"]) for row in rows)
    assert json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))["config"]["replications"] == 2
    assert (tmp_path / "report.md").exists()
    with (tmp_path / "truth-futures.csv").open(newline="", encoding="utf-8") as file:
        truth = list(csv.DictReader(file))
    for row in rows:
        matched = [future for future in truth if (future["scenario"], future["seed"]) == (row["scenario"], row["seed"])]
        gross_output = sum(int(future[row["chosen_action"]]) for future in matched) / len(matched)
        expected_net = gross_output - float(row["intervention_cost"]) - float(row["telemetry_cost"])
        assert float(row["net_utility"]) == pytest.approx(expected_net)
