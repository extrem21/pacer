"""Sets each version's threshold to give the same false-alarm rate.

Uses calibration seeds only. The results are reported on different seeds.
"""

import json
import math
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from lemon.eval.live import RunResult, run_live
from lemon.eval.metrics import pool
from lemon.eval.versions import Version
from lemon.sim.config import SimConfig, with_predictable_share

CALIBRATION_SEEDS = range(1000, 1020)
TARGET_RATE = 10.0  # false alarms per 1,000 machines per month
WORKERS = 6
OUTPUT = Path("results/thresholds.json")
GRIDS = {
    Version.SIMPLE: (0.09, 0.11, 0.13),
    Version.WATCH: (7.0, 9.0, 11.0),
    Version.PLACEMENT: (8.0, 10.0, 12.0),
}


@dataclass(frozen=True)
class Setting:
    """A kind of cluster. Each needs its own thresholds."""

    load: float
    predictable: float  # share of jobs whose runtimes are steady

    @property
    def key(self) -> str:
        return f"load {self.load:.0%}, {self.predictable:.0%} predictable"

    def config(self, seed: int, slowdown: float = 0.10) -> SimConfig:
        base = replace(SimConfig(), load=self.load, seed=seed, slowdown=slowdown)
        return with_predictable_share(base, self.predictable)


SETTINGS = (Setting(0.98, 0.15), Setting(0.98, 0.05), Setting(0.95, 0.15))


def threshold_for_rate(grid: Sequence[float], rates: Sequence[float], target: float) -> float:
    """Where the false-alarm rate falls to the target, between two grid points.

    Rates fall roughly exponentially as thresholds rise, so interpolate their logs.
    """
    for i in range(len(grid) - 1, 0, -1):
        low, high = rates[i - 1], rates[i]
        if low >= target >= high:
            if high <= 0 or low == high:
                return grid[i]
            part = math.log(low / target) / math.log(low / high)
            return grid[i - 1] + part * (grid[i] - grid[i - 1])
    raise ValueError(f"target rate {target} is outside the grid: rates {list(rates)}")


def _run(task: tuple[Setting, Version, float, int]) -> RunResult:
    setting, version, threshold, seed = task
    return run_live(setting.config(seed), version, threshold)


def main() -> None:
    points = [(s, v, t) for s, v in product(SETTINGS, Version) for t in GRIDS[v]]
    tasks = [(s, v, t, seed) for s, v, t in points for seed in CALIBRATION_SEEDS]
    with ProcessPoolExecutor(WORKERS) as executor:
        results = dict(zip(tasks, executor.map(_run, tasks), strict=True))

    print(f"config  {SimConfig()}")
    print(f"seeds   {CALIBRATION_SEEDS.start}-{CALIBRATION_SEEDS.stop - 1}")
    print(f"target  {TARGET_RATE} false alarms per 1,000 machine-months")
    thresholds: dict[str, dict[str, float]] = {}
    for setting in SETTINGS:
        print(setting.key)
        thresholds[setting.key] = {}
        for version in Version:
            rates: list[float] = []
            for t in GRIDS[version]:
                score = pool([results[setting, version, t, s].score for s in CALIBRATION_SEEDS])
                rates.append(score.false_alarms_per_1000_machine_months)
            found = threshold_for_rate(GRIDS[version], rates, TARGET_RATE)
            thresholds[setting.key][version.value] = found
            tried = ", ".join(f"{t}: {r:.1f}" for t, r in zip(GRIDS[version], rates, strict=True))
            print(f"  {version.value:16} threshold {found:.4f}  (rates {tried})")

    OUTPUT.parent.mkdir(exist_ok=True)
    saved = {
        "seeds": [CALIBRATION_SEEDS.start, CALIBRATION_SEEDS.stop - 1],
        "target_rate": TARGET_RATE,
        "config": str(SimConfig()),
        "thresholds": thresholds,
    }
    OUTPUT.write_text(json.dumps(saved, indent=2) + "\n")


if __name__ == "__main__":
    main()
