"""Sets each version's threshold to give the same false-alarm rate.

Uses calibration seeds only. The results are reported on different seeds.
"""

import json
import math
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from itertools import pairwise, product
from pathlib import Path

from lemon.eval.live import RunResult, run_live
from lemon.eval.metrics import pool
from lemon.eval.versions import Version
from lemon.sim.config import SimConfig, with_predictable_share

CALIBRATION_SEEDS = range(1000, 1020)
TARGET_RATE = 10.0  # false alarms per 1,000 machines per month
WORKERS = 6
OUTPUT = Path("results/thresholds.json")
# The first two thresholds to try. The search steps outwards from them by their gap.
START = {
    Version.SIMPLE: (0.11, 0.12),
    Version.WATCH: (8.0, 9.0),
    Version.PLACEMENT: (8.0, 9.0),
}


@dataclass(frozen=True)
class Setting:
    """A kind of cluster. Each needs its own thresholds."""

    load: float
    predictable: float  # share of jobs whose runtimes are steady
    machine_spread: float = 0.0
    outlier_share: float = 0.0

    @property
    def key(self) -> str:
        text = f"load {self.load:.0%}, {self.predictable:.0%} predictable"
        if self.machine_spread:
            text += f", machines differ by {self.machine_spread:.0%}"
        if self.outlier_share:
            text += f", {self.outlier_share:.0%} outliers"
        return text

    def config(self, seed: int, slowdown: float = 0.10) -> SimConfig:
        base = replace(
            SimConfig(),
            load=self.load,
            seed=seed,
            slowdown=slowdown,
            machine_spread=self.machine_spread,
            outlier_share=self.outlier_share,
        )
        return with_predictable_share(base, self.predictable)


SETTINGS = (Setting(0.98, 0.15), Setting(0.98, 0.05), Setting(0.95, 0.15))


def next_threshold(rates: dict[float, float], target: float) -> float | None:
    """Where to try next, or None once two thresholds surround the target rate."""
    tried = sorted(rates)
    step = tried[1] - tried[0]
    if rates[tried[0]] < target:
        return round(tried[0] - step, 6)
    if rates[tried[-1]] > target:
        return round(tried[-1] + step, 6)
    return None


def threshold_for_rate(rates: dict[float, float], target: float) -> float:
    """Where the false-alarm rate falls to the target, between two tried thresholds.

    Rates fall roughly exponentially as thresholds rise, so interpolate their logs.
    """
    tried = sorted(rates)
    for left, right in reversed(list(pairwise(tried))):
        low, high = rates[left], rates[right]
        if low >= target >= high:
            if high <= 0 or low == high:
                return right
            return left + (right - left) * math.log(low / target) / math.log(low / high)
    raise ValueError(f"target rate {target} is not surrounded by {rates}")


def _run(task: tuple[Setting, Version, float, int]) -> RunResult:
    setting, version, threshold, seed = task
    return run_live(setting.config(seed), version, threshold)


def calibrate(
    settings: Sequence[Setting], start: Mapping[Version, tuple[float, float]], output: Path
) -> None:
    """Find every threshold and save them all to one file."""
    searches = list(product(settings, Version))
    rates: dict[tuple[Setting, Version], dict[float, float]] = {s: {} for s in searches}
    todo = [(s, v, t) for s, v in searches for t in start[v]]
    with ProcessPoolExecutor(WORKERS) as executor:
        while todo:
            tasks = [(*point, seed) for point in todo for seed in CALIBRATION_SEEDS]
            results = list(executor.map(_run, tasks))
            n = len(CALIBRATION_SEEDS)
            for i, (setting, version, t) in enumerate(todo):
                score = pool([r.score for r in results[i * n : (i + 1) * n]])
                rates[setting, version][t] = score.false_alarms_per_1000_machine_months
            following = [(s, v, next_threshold(rates[s, v], TARGET_RATE)) for s, v in searches]
            todo = [(s, v, t) for s, v, t in following if t is not None]

    print(f"config  {SimConfig()}")
    print(f"seeds   {CALIBRATION_SEEDS.start}-{CALIBRATION_SEEDS.stop - 1}")
    print(f"target  {TARGET_RATE} false alarms per 1,000 machine-months")
    thresholds: dict[str, dict[str, float]] = {s.key: {} for s in settings}
    for (setting, version), found_rates in rates.items():
        found = threshold_for_rate(found_rates, TARGET_RATE)
        thresholds[setting.key][version.value] = found
        tried = ", ".join(f"{t}: {r:.1f}" for t, r in sorted(found_rates.items()))
        print(f"{setting.key}, {version.value:16} threshold {found:.4f}  (rates {tried})")

    output.parent.mkdir(exist_ok=True)
    saved = {
        "seeds": [CALIBRATION_SEEDS.start, CALIBRATION_SEEDS.stop - 1],
        "target_rate": TARGET_RATE,
        "config": str(SimConfig()),
        "thresholds": thresholds,
    }
    output.write_text(json.dumps(saved, indent=2) + "\n")


def main() -> None:
    calibrate(SETTINGS, START, OUTPUT)


if __name__ == "__main__":
    main()
