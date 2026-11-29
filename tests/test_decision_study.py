"""Small end-to-end run checks the statistical unit and written evidence."""

import csv
import hashlib
import json

import pytest

from line_calibration.decision_model import DecisionConfig
from line_calibration.decision_study import rebuild_decision_summary, run_decision_study


def test_binary_boundary_intervals_retain_uncertainty_with_no_events_or_all_events():
    import line_calibration.decision_study as study

    zero = study._proportion_interval([0.0] * 80)
    all_events = study._proportion_interval([1.0] * 80)
    assert zero["mean"] == 0
    assert zero["lower"] == pytest.approx(0)
    assert 0.04 < zero["upper"] < 0.05
    assert all_events["mean"] == 1
    assert 0.95 < all_events["lower"] < 0.96
    assert all_events["upper"] == pytest.approx(1)
    assert zero["n"] == all_events["n"] == 80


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
    raw_files = ("decisions.csv", "forecasts.csv", "truth-futures.csv", "updates.csv")
    before = {name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() for name in raw_files}
    rebuilt = rebuild_decision_summary(tmp_path)
    assert rebuilt["by_condition"] == report["by_condition"]
    assert rebuilt["paired_contrasts"] == report["paired_contrasts"]
    assert {name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest() for name in raw_files} == before
