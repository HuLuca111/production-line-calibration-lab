"""Direct command-line coverage for operations runs."""

import csv
import subprocess
import sys
import types
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_operations_command_is_registered():
    result = subprocess.run(
        [sys.executable, "-m", "line_calibration", "--help"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    assert "operations" in result.stdout


@pytest.mark.parametrize(
    ("arguments", "expected_out", "expected_profile"),
    [
        ([], Path("results/operations"), "full"),
        (["--profile", "quick", "--out", "custom"], Path("custom"), "quick"),
    ],
)
def test_operations_passes_cli_options_to_runner(
    monkeypatch, capsys, arguments, expected_out, expected_profile
):
    from line_calibration import __main__

    calls = []
    operations = types.ModuleType("line_calibration.operations")
    operations.run_operations = lambda out, profile: calls.append((out, profile))
    monkeypatch.setitem(sys.modules, "line_calibration.operations", operations)
    monkeypatch.setattr(sys, "argv", ["line_calibration", "operations", *arguments])

    __main__.main()

    assert calls == [(expected_out, expected_profile)]
    assert str(expected_out.resolve()) in capsys.readouterr().out


def test_quick_operations_cli_writes_expected_artifacts(tmp_path):
    result = subprocess.run(
        [
            sys.executable, "-m", "line_calibration", "operations",
            "--profile", "quick", "--out", str(tmp_path),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    expected = (
        "operations.sqlite3",
        "run-kpis.csv",
        "scenario-summary.json",
        "operations-comparison.png",
    )
    assert all((tmp_path / name).is_file() for name in expected)
    with (tmp_path / "run-kpis.csv").open(newline="", encoding="utf-8") as kpis_file:
        assert len(list(csv.DictReader(kpis_file))) == 6
    assert str(tmp_path.resolve()) in result.stdout
