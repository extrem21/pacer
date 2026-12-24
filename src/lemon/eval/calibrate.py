"""Sets each version's threshold to give the same false-alarm rate.

Uses calibration seeds only. The results are reported on different seeds.
"""

import json
import math
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import partial
from pathlib import Path

from lemon.eval.metrics import Score, pool
from lemon.eval.replay import save_run
from lemon.eval.versions import SIMPLE, WATCH, Version
from lemon.sim.config import SimConfig

CALIBRATION_SEEDS = range(1000, 1020)
TARGET_RATE = 10.0  # false alarms per 1,000 machines per month
CONFIG = SimConfig(slowdown=0.10)
WORKERS = 6
OUTPUT = Path("results/thresholds.json")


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


def score_grids(versions: Sequence[Version], seed: int) -> list[list[Score]]:
    run = save_run(replace(CONFIG, seed=seed))
    return [[run.score(partial(v.build, threshold=t)) for t in v.grid] for v in versions]


def main() -> None:
    versions: list[Version] = [*SIMPLE, WATCH]
    with ProcessPoolExecutor(WORKERS) as executor:
        by_seed = list(executor.map(partial(score_grids, versions), CALIBRATION_SEEDS))

    print(f"config  {CONFIG}")
    print(f"seeds   {CALIBRATION_SEEDS.start}-{CALIBRATION_SEEDS.stop - 1}")
    print(f"target  {TARGET_RATE} false alarms per 1,000 machine-months")
    thresholds: dict[str, float] = {}
    medians: dict[str, float] = {}
    for v, version in enumerate(versions):
        pooled = [pool([grids[v][t] for grids in by_seed]) for t in range(len(version.grid))]
        rates = [s.false_alarms_per_1000_machine_months for s in pooled]
        threshold = threshold_for_rate(version.grid, rates, TARGET_RATE)
        # Detection at the nearest grid point is close enough to choose a length by.
        nearest = min(range(len(rates)), key=lambda t: abs(version.grid[t] - threshold))
        median = pooled[nearest].detection_quantile(0.5)
        thresholds[version.name] = threshold
        medians[version.name] = math.inf if median is None else median
        print(f"{version.name:32} threshold {threshold:.4f}, median {medians[version.name]:.1f} h")

    best = min(SIMPLE, key=lambda s: medians[s.name])
    print(f"best simple threshold uses the last {best.jobs} jobs")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(
        json.dumps(
            {
                "config": {**asdict(CONFIG), "seed": None},
                "seeds": [CALIBRATION_SEEDS.start, CALIBRATION_SEEDS.stop - 1],
                "target_rate": TARGET_RATE,
                "simple_jobs": best.jobs,
                "simple_threshold": thresholds[best.name],
                "watch_threshold": thresholds[WATCH.name],
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
