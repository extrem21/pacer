"""Draws the README chart from the saved comparison."""

# matplotlib leaves many of its arguments untyped.
# pyright: reportUnknownMemberType=false

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to a file, with no window

import matplotlib.pyplot as plt

from lemon.eval.calibrate import SETTINGS
from lemon.eval.compare import TABLE

OUTPUT = Path("results/detection.png")
BARS = {
    "simple threshold": ("moving average", "#257de0"),
    "watch only": ("score, watching only", "#f47230"),
    "with placement": ("score with placement", "#00b894"),
}
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BAR = 0.24


def medians(table: str, cluster: str) -> dict[tuple[str, str], float | None]:
    """(slowdown, version) -> median hours, or None if under half the faults were found."""
    found: dict[tuple[str, str], float | None] = {}
    for line in table.split("## Cost")[0].splitlines():
        cells = [cell.strip() for cell in line.split("|")[1:-1]]
        if cells and cells[0] == cluster:
            hours = cells[3].removesuffix(" h")
            found[cells[1], cells[2]] = None if hours == "not reached" else float(hours)
    return found


def main() -> None:
    data = medians(TABLE.read_text(), SETTINGS[0].key)
    slowdowns = list(dict.fromkeys(slowdown for slowdown, _ in data))
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 11, "text.color": INK})
    figure, axes = plt.subplots(figsize=(8.6, 4.8), dpi=200)
    for v, (version, (name, colour)) in enumerate(BARS.items()):
        for s, slowdown in enumerate(slowdowns):
            y = s + (v - 1) * (BAR + 0.02)
            hours = data[slowdown, version]
            if hours is None:
                axes.text(3, y, "found fewer than half", va="center", color=MUTED, fontsize=10)
                continue
            axes.barh(y, hours, BAR, color=colour, label=name if s == 1 else None)
            axes.text(hours + 3, y, f"{hours:.0f} h", va="center", color=INK, fontsize=10)
    axes.set_yticks(range(len(slowdowns)), [f"{s} slower" for s in slowdowns], color=INK)
    axes.set_ylim(len(slowdowns) - 0.5, -0.5)  # the smallest slowdown at the top
    axes.set_xlim(0, 280)
    axes.set_xlabel("Median hours from fault to detection", color=MUTED)
    axes.tick_params(axis="x", colors=MUTED, length=0)
    axes.tick_params(axis="y", length=0)
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.set_axisbelow(True)
    axes.spines[:].set_visible(False)
    figure.suptitle(
        "Sending predictable jobs to suspects finds slow machines sooner",
        x=0.02, ha="left", fontsize=14, fontweight="bold",
    )  # fmt: skip
    figure.text(
        0.02, 0.885, "Simulated: 200 machines, 98% load, 15% predictable jobs, 120 faults per bar",
        color=MUTED, fontsize=10.5,
    )  # fmt: skip
    figure.legend(loc="upper left", bbox_to_anchor=(0.012, 0.875), ncols=3, frameon=False)
    figure.subplots_adjust(left=0.13, right=0.98, top=0.78, bottom=0.12)
    figure.savefig(OUTPUT)
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
