import csv
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean

import pytest


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def test_thesis_demo_quick_preserves_pairing_and_exports_trace(tmp_path: Path):
    completed = subprocess.run(
        [sys.executable, "-m", "line_calibration", "thesis-demo", "--profile", "quick", "--out", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr

    report = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert report["seeds"] == [2000, 2001]
    assert report["protocol"]["early_origins"] == [360, 390, 420, 450]
    assert report["primary"]["n"] == 2

    runs = read_csv(tmp_path / "run-metrics.csv")
    assert len(runs) == 24
    assert {
        (int(row["seed"]), int(row["delay_minutes"]), row["policy"]) for row in runs
    } == {
        (seed, delay, policy)
        for seed in [2000, 2001]
        for delay in [0, 5, 15, 30]
        for policy in ["fixed", "periodic", "threshold"]
    }
    early_mae = {
        (int(row["seed"]), int(row["delay_minutes"])): float(row["early_mae"])
        for row in runs
        if row["policy"] == "threshold"
    }
    assert report["primary"]["mean"] == pytest.approx(
        fmean(early_mae[seed, 30] - early_mae[seed, 0] for seed in [2000, 2001])
    )

    forecasts = read_csv(tmp_path / "forecasts.csv")
    assert len(forecasts) == 480
    actuals = defaultdict(set)
    fixed = defaultdict(set)
    for row in forecasts:
        pair_key = (row["seed"], row["origin"])
        actuals[pair_key].add(row["actual_count"])
        if row["policy"] == "fixed":
            fixed[pair_key].add(row["forecast_count"])
    assert len(actuals) == len(fixed) == 40
    assert all(len(values) == 1 for values in actuals.values())
    assert all(len(values) == 1 for values in fixed.values())

    decisions = read_csv(tmp_path / "decision.csv")
    assert len(decisions) == 8
    assert {int(row["origin"]) for row in decisions} == {390}
    reference = defaultdict(set)
    for row in decisions:
        gain = float(row["faster_m2_count"]) - float(row["baseline_count"])
        assert float(row["estimated_gain"]) == pytest.approx(gain)
        assert float(row["error_vs_reference"]) == pytest.approx(gain - float(row["reference_gain"]))
        reference[row["seed"]].add(row["reference_gain"])
    assert all(len(values) == 1 for values in reference.values())

    trace = read_csv(tmp_path / "example-trace.csv")
    log = read_csv(tmp_path / "example-m2-log.csv")
    selected = next(row for row in trace if row["origin"] == "390" and row["delay_minutes"] == "30")
    visible = [row for row in log if float(row["finished_at"]) + 30 < 390]
    assert int(selected["visible_m2_count"]) == len(visible)
    assert selected["window_job_ids"].split() == [row["job_id"] for row in visible[-20:]]
    assert float(selected["window_mean"]) == pytest.approx(fmean(float(row["duration"]) for row in visible[-20:]))
    assert (tmp_path / "thesis-demo.png").stat().st_size > 0
