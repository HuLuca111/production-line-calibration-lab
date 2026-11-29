from line_calibration.cnc_outcomes import read_runs, summarize, DEFAULT_RUNS


def test_public_run_outcomes_preserve_aborts_and_unobserved_inspections():
    rows = read_runs(DEFAULT_RUNS)
    assert len(rows) == len({r["run"] for r in rows}) == 18
    assert rows[0]["layer_samples"] == 991
    assert rows[4]["completed"] is False and rows[4]["inspection_passed"] is None
    summary = summarize(rows)
    assert summary["attempts"] == 18
    assert summary["completed"] == 14
    assert summary["inspected"] == 14
    comparison = next(x for x in summary["matched_settings"] if x["tool"] == "unworn" and x["clamp_bar"] == 3)
    assert comparison["6_mm_s"]["accepted"] == 1
    assert comparison["20_mm_s"]["aborted"] == 1
    assert comparison["20_mm_s"]["mean_completed_layer_seconds"] is None
    assert comparison["20_mm_s"]["inspected"] == 0
