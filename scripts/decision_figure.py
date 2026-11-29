"""Plot paired channel contrasts from the published decision experiment."""
import argparse
import json
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

ROOT = Path(__file__).resolve().parents[1]


def plot(source: Path, destination: Path) -> None:
    report = json.loads(source.read_text(encoding="utf-8"))
    contrasts = {(r["scenario"], r["comparison"]): r["regret_difference"] for r in report["paired_contrasts"]}
    labels = {"stable": "Stable", "abrupt_m2": "Abrupt M2 slowdown",
              "gradual_m2": "Gradual M2 slowdown", "bottleneck_shift": "Bottleneck shifts to M3"}
    fig = Figure(figsize=(8.4, 3.5), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.subplots()
    ax.axvline(0, color="#57656a", linewidth=1)
    for name, label, color, offset, marker in [
        ("stations", "Station completions", "#10716d", -0.13, "o"),
        ("sink", "Final departures", "#a05222", 0.13, "s"),
    ]:
        for i, scenario in enumerate(labels):
            row = contrasts[scenario, f"{name} minus states; periodic; simulation"]
            x = row["mean"]
            ax.errorbar(x, i + offset, xerr=[[x - row["lower"]], [row["upper"] - x]],
                        fmt=marker, color=color, capsize=3, label=label if i == 0 else None)
    ax.set_yticks(range(len(labels)), labels.values())
    ax.set_ylim(3.55, -0.55)
    ax.set_xlabel("Additional decision loss vs. fresh machine states (part-equivalents per decision)")
    ax.set_title("Which stream should arrive first?", loc="left", fontweight="bold")
    ax.grid(axis="x", alpha=0.2)
    ax.spines[["right", "top", "left"]].set_visible(False)
    fig.legend(loc="outside lower center", ncols=2, frameon=False)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destination, dpi=165)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=ROOT / "docs/evidence/decision-full/summary.json")
    parser.add_argument("--out", type=Path, default=ROOT / "docs/figures/decision-priority.png")
    args = parser.parse_args()
    plot(args.summary, args.out)
