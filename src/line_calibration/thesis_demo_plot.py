"""Render the thesis demo's example shift and cross-shift summaries."""

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


_POLICY_STYLE = {
    "fixed": ("Fixed", "#4c5965", "o"),
    "periodic": ("Periodic", "#0072b2", "s"),
    "threshold": ("Threshold", "#d55e00", "D"),
}
_DELAY_COLORS = {0: "#0072b2", 5: "#009e73", 15: "#d55e00", 30: "#7b61a8"}


def _interval(axis, x: float, interval: dict, *, color: str, marker: str = "o", label=None) -> None:
    mean = interval["mean"]
    axis.errorbar(
        x,
        mean,
        yerr=[[mean - interval["lower"]], [interval["upper"] - mean]],
        fmt=marker,
        color=color,
        capsize=3,
        markersize=5,
        label=label,
    )


def plot_thesis_demo(path: Path, example: dict[int, list], report: dict) -> None:
    """Save one static PNG summarizing tracking, early MAE, and engineering gain."""
    figure = Figure(figsize=(13.2, 5.2), layout="constrained")
    FigureCanvasAgg(figure)
    grid = figure.add_gridspec(2, 3, width_ratios=(1.08, 1.12, 1.0))
    tracking = figure.add_subplot(grid[:, 0])
    early = figure.add_subplot(grid[:, 1])
    gain_axis = figure.add_subplot(grid[0, 2])
    reference_axis = figure.add_subplot(grid[1, 2])

    for delay in (0, 5, 15, 30):
        rows = sorted(example.get(delay, []), key=lambda row: row.origin)
        if not rows:
            continue
        tracking.step(
            [row.origin for row in rows],
            [row.estimated_mean for row in rows],
            where="post",
            color=_DELAY_COLORS[delay],
            linewidth=1.8,
            label=f"{delay} min log delay",
        )
    tracking.step([120, 360, 720], [1.0, 1.4, 1.4], where="post", color="#222222",
                  linestyle="--", linewidth=1.5, label="True M2 mean")
    tracking.axvline(360, color="#858585", linewidth=1, alpha=0.75)
    tracking.set(
        title="Example shift: M2 mean",
        xlabel="Shift time (min)",
        ylabel="Mean processing time (min/part)",
        xlim=(120, 720),
        xticks=(120, 360, 600, 720),
    )
    tracking.legend(frameon=False, fontsize=8, loc="best")

    records = report["by_delay_policy"]
    delays = sorted({item["delay_minutes"] for item in records})
    policies = [policy for policy in _POLICY_STYLE if any(item["policy"] == policy for item in records)]
    offsets = {"fixed": -0.18, "periodic": 0.0, "threshold": 0.18}
    for policy in policies:
        label, color, marker = _POLICY_STYLE[policy]
        for delay in delays:
            item = next((row for row in records if row["delay_minutes"] == delay and row["policy"] == policy), None)
            if item is not None:
                _interval(early, delay + offsets[policy], item["early_mae"], color=color, marker=marker,
                          label=label if delay == delays[0] else None)
    early.set(
        title="Early forecast error by log delay",
        xlabel="Operation-log delay (min)",
        ylabel="Early MAE (parts per 30 min)",
        xticks=delays,
    )
    early.legend(frameon=False, fontsize=8)

    decision = report["decision"]
    by_delay = sorted(decision["by_delay"], key=lambda item: item["delay_minutes"])
    x = list(range(len(by_delay)))
    xlabels = [str(item["delay_minutes"]) for item in by_delay]
    for pos, item in zip(x, by_delay, strict=True):
        _interval(gain_axis, pos, item["gain"], color="#0072b2")
        _interval(reference_axis, pos, item["error_vs_reference"], color="#d55e00")
    reference_gain = decision["reference_gain"]
    gain_axis.axhspan(reference_gain["lower"], reference_gain["upper"], color="#009e73", alpha=0.13,
                      label=f"Reference 95% interval (n={reference_gain['n']})")
    gain_axis.axhline(reference_gain["mean"], color="#009e73", linewidth=1.4, linestyle="--",
                      label="Reference mean")
    gain_axis.set_title("Estimated throughput gain at minute 390")
    gain_axis.set_ylabel("Additional parts (390–420)")
    gain_axis.set_xticks(x, xlabels)
    gain_axis.set_xlabel("Log delay (min)")
    gain_axis.legend(frameon=False, fontsize=7, loc="best")
    reference_axis.axhline(0, color="#555555", linewidth=1, linestyle="--")
    reference_axis.set_title("Difference from reference gain")
    reference_axis.set_ylabel("Difference (parts, 390–420)")
    reference_axis.set_xticks(x, xlabels)
    reference_axis.set_xlabel("Log delay (min)")

    for axis in (tracking, early, gain_axis, reference_axis):
        axis.set_axisbelow(True)
        axis.grid(axis="y", color="#aeb7bf", alpha=0.3)
    replications = report.get("replications", report.get("replications_per_scenario", "unknown"))
    profile = report.get("profile", "unspecified")
    figure.suptitle(
        f"Calibration and M2 shortening demo  |  {replications} shifts per condition  |  profile: {profile}",
        fontweight="bold",
    )
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=180)
