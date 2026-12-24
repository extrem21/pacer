"""Repeats the comparison on simulated clusters that are less tidy.

Healthy machines get lasting speed differences, and some runs take far longer
than usual. The sizes come from job records of the container run named real-2:
healthy containers differed by about 2%, and about 8% of steady jobs had a long
tail. That laptop was overloaded, so this is a harsh test.
"""

from pathlib import Path

from lemon.eval.calibrate import Setting, calibrate
from lemon.eval.compare import compare
from lemon.eval.versions import Version

SMALL_DIFFERENCES = Setting(0.98, 0.15, machine_spread=0.01)
DIFFERENCES = Setting(0.98, 0.15, machine_spread=0.02)
OUTLIERS = Setting(0.98, 0.15, outlier_share=0.08)
BOTH = Setting(0.98, 0.15, machine_spread=0.02, outlier_share=0.08)
SETTINGS = (SMALL_DIFFERENCES, DIFFERENCES, OUTLIERS, BOTH)
CASES = [
    *((s, 0.10) for s in (SMALL_DIFFERENCES, DIFFERENCES, OUTLIERS)),
    *((BOTH, slowdown) for slowdown in (0.05, 0.10, 0.20)),
]
# Wider steps than on the tidy cluster, because these thresholds end up much higher.
START = {
    Version.SIMPLE: (0.12, 0.14),
    Version.WATCH: (15.0, 20.0),
    Version.PLACEMENT: (15.0, 20.0),
}
THRESHOLDS = Path("results/messy_thresholds.json")
TABLE = Path("results/messy.md")


def main() -> None:
    calibrate(SETTINGS, START, THRESHOLDS)
    compare("Simulated comparison on messy clusters", CASES, THRESHOLDS, TABLE)


if __name__ == "__main__":
    main()
