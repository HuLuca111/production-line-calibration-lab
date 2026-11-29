"""Rebuild the operations and research evidence from a locked checkout."""

import argparse
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(module: str, *args: str | Path) -> None:
    command = [sys.executable, "-m", module, *map(str, args)]
    print("Running", " ".join(command[2:]), flush=True)
    subprocess.run(command, check=True, cwd=ROOT)


def verify_action_baselines(output: Path) -> int:
    """Cross-check realized counterfactual controls against the original shift replay."""
    with (output / "thesis-demo/forecasts.csv").open(newline="", encoding="utf-8") as file:
        observed = {
            row["seed"]: int(row["actual_count"])
            for row in csv.DictReader(file)
            if row["origin"] == "390" and row["delay_minutes"] == "0" and row["policy"] == "threshold"
        }
    seen = set()
    with (output / "action-validation/paired-gains.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            seed = row["seed"]
            if int(row["baseline_completions"]) != observed[seed]:
                raise ValueError(f"Observed and counterfactual baseline output differ for shift {seed}")
            seen.add(seed)
    if seen != set(observed) or not seen:
        raise ValueError("Counterfactual evaluation and forecasts must cover the same shifts")
    return len(seen)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("quick", "full"), default="quick")
    parser.add_argument("--out", type=Path, default=Path("results/reproduction"))
    parser.add_argument("--cross-engine-python", type=Path,
                        help="Interpreter with benchmarks/cross_engine/requirements.lock installed.")
    args = parser.parse_args()
    output = args.out.resolve()
    # Resolve destinations before switching each subprocess to the checkout root.
    run("line_calibration", "operations", "--profile", args.profile, "--out", output / "operations")
    run("line_calibration", "thesis-demo", "--profile", args.profile, "--out", output / "thesis-demo")
    run("line_calibration.action_validation", "--decisions", output / "thesis-demo/decision.csv",
        "--out", output / "action-validation")
    run("line_calibration.replication", "--profile", args.profile, "--out", output / "replication")
    run("line_calibration.empirical", "--out", output / "empirical")
    run("line_calibration.physical_replay", "--out", output / "physical")
    run("line_calibration.decision_study", "--profile", args.profile, "--out", output / "decision")
    run("line_calibration.keyed_replay", "--out", output / "keyed")
    run("line_calibration.receipt_audit", "analyze", "--out", output / "receipts/summary.json")
    run("line_calibration.cnc_outcomes", "analyze", "--out", output / "cnc-outcomes.json")
    subprocess.run([sys.executable, str(ROOT / "scripts/verify_part_serials.py"),
                    "--output", str(output / "numbered-card-audit.json")], cwd=ROOT, check=True)
    run("line_calibration.channel_value", "--profile", args.profile, "--out", output / "channel-value")
    run("line_calibration.estimator_check", "--profile", args.profile, "--out", output / "estimator-check")
    subprocess.run([sys.executable, str(ROOT / "scripts/build_powerbi.py"), "--database",
                    str(output / "operations/operations.sqlite3"), "--out", str(output / "powerbi")],
                   cwd=ROOT, check=True)
    if args.cross_engine_python:
        subprocess.run([str(args.cross_engine_python.resolve()), str(ROOT / "benchmarks/cross_engine/run.py"),
                        "--profile", "full" if args.profile == "full" else "smoke",
                        "--output", str(output / "cross-engine.json")], cwd=ROOT, check=True)
    n = verify_action_baselines(output)
    print(f"Portfolio reproduced. Realized baseline output matched in {n} paired shifts.")


if __name__ == "__main__":
    main()
