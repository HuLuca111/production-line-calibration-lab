"""Build the working-paper figure from the saved full-profile summaries."""

import argparse
import json
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence"


def interval_plot(axis, rows, color):
    for y, (_, interval) in enumerate(rows):
        mean = interval["mean"]
        axis.errorbar(mean, y, xerr=[[mean - interval["lower"]], [interval["upper"] - mean]],
                      marker="o", color=color, capsize=4, linewidth=1.8)
        axis.annotate(f"{mean:+.2f}", (mean, y), xytext=(0, 9), textcoords="offset points",
                      ha="center", fontsize=9)
    axis.set_yticks(range(len(rows)), [label for label, _ in rows])
    axis.set_ylim(len(rows) - 0.5, -0.65)
    axis.axvline(0, color="#87929a", linestyle=":", linewidth=1)
    axis.grid(axis="x", alpha=0.18)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.tick_params(axis="y", length=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/figures/paper-results.png")
    args = parser.parse_args()

    def read(experiment):
        return json.loads((args.evidence / experiment / "summary.json").read_text(encoding="utf-8"))

    original = read("thesis-demo")
    replication = read("replication")
    action = read("action-validation")
    stable = next(row for row in replication["contrasts"]
                  if row["scenario"] == "stable" and row["name"] == "threshold_constant30_minus_immediate")
    figure = Figure(figsize=(10.2, 3.35), layout="constrained")
    FigureCanvasAgg(figure)
    left, right = figure.subplots(1, 2)
    interval_plot(left, [("Original slowdown", original["primary"]),
                         ("Holdout slowdown", replication["primary"]),
                         ("Stable control", stable)], "#17665e")
    left.set(title="Effect of 30-minute reporting delay", xlabel="Change in early MAE (parts per forecast)")
    interval_plot(right, [(f"{row['delay_minutes']}-minute delay", row["forecast_minus_generator_paired_gain"])
                          for row in action["by_delay"]], "#9f482c")
    right.set(title="Bias in estimated M2 improvement", xlabel="Forecast gain minus realized gain (parts)")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.out, dpi=190)


if __name__ == "__main__":
    main()
