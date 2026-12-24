"""Compares the versions on evaluation seeds, at their calibrated thresholds."""

import json
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import fmean

import numpy as np

from lemon.eval.calibrate import CALIBRATION_SEEDS, OUTPUT, SETTINGS, WORKERS, Setting
from lemon.eval.live import RunResult, run_live
from lemon.eval.metrics import pool
from lemon.eval.versions import Version
from lemon.sim.config import SimConfig

EVALUATION_SEEDS = range(2000, 2030)
TABLE = Path("results/compare.md")
CASES = [
    *((s, slowdown) for s in SETTINGS[:2] for slowdown in (0.05, 0.10, 0.20)),
    (SETTINGS[2], 0.10),
]


def _run(task: tuple[Setting, float, Version, float, int]) -> RunResult:
    setting, slowdown, version, threshold, seed = task
    return run_live(setting.config(seed, slowdown), version, threshold)


def median_hours(runs: Sequence[RunResult]) -> float:
    value = pool([r.score for r in runs]).detection_quantile(0.5)
    return float("inf") if value is None else value


def speedup_range(slow: Sequence[RunResult], fast: Sequence[RunResult]) -> tuple[float, float]:
    """A 95% range for the ratio of medians, from resampling whole runs.

    Both versions are resampled with the same seeds, because they faced the same faults.
    """
    rng = np.random.default_rng(0)
    ratios: list[float] = []
    for _ in range(1000):
        picks = [int(i) for i in rng.integers(0, len(slow), len(slow))]
        fast_median = median_hours([fast[i] for i in picks])
        slow_median = median_hours([slow[i] for i in picks])
        # Neither median exists when most faults are missed. Call that no speedup.
        ratios.append(1.0 if fast_median == float("inf") else slow_median / fast_median)
    ratios.sort()
    return ratios[25], ratios[974]


def show(hours: float | None) -> str:
    return "not reached" if hours is None or hours == float("inf") else f"{hours:.0f} h"


def compare(
    title: str, cases: Sequence[tuple[Setting, float]], thresholds: Path, table: Path
) -> None:
    """Run every version on every case and write the tables."""
    assert not set(CALIBRATION_SEEDS) & set(EVALUATION_SEEDS)
    saved = json.loads(thresholds.read_text())
    tasks = [
        (setting, slowdown, version, saved["thresholds"][setting.key][version.value], seed)
        for setting, slowdown in cases
        for version in Version
        for seed in EVALUATION_SEEDS
    ]
    with ProcessPoolExecutor(WORKERS) as executor:
        flat = list(executor.map(_run, tasks))
    n = len(EVALUATION_SEEDS)
    groups = [flat[i : i + n] for i in range(0, len(flat), n)]
    config = SimConfig()

    lines = [
        f"# {title}",
        "",
        f"- Seeds {EVALUATION_SEEDS.start}-{EVALUATION_SEEDS.stop - 1}, {n} runs per row. "
        f"Thresholds were set on seeds {saved['seeds'][0]}-{saved['seeds'][1]}, aiming for "
        f"{saved['target_rate']:.0f} false alarms per 1,000 machine-months.",
        f"- Each run: {config.machines} machines, {config.days:.0f} days, "
        f"{config.faulty_machines} faults. Flagged machines are quarantined.",
        "- Missed faults count as never detected in the median and 90th percentile.",
        "- Speedup is the watch-only median over the placement median, with a 95% range.",
    ]
    detection = [
        "",
        "## Detection",
        "",
        "| Cluster | Slowdown | Version | Median | 90th percentile | Missed "
        "| False alarms (per 1,000 machine-months) | Speedup |",
        "|---|---|---|---|---|---|---|---|",
    ]
    cost = [
        "",
        "## Cost",
        "",
        "Waits and hours are averages over the runs.",
        "",
        "| Cluster | Slowdown | Version | Mean wait | Median wait | 99th percentile wait "
        "| Urgent 99th percentile | Hours out of service | Fleet alerts "
        "| Suspects with no predictable job |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c, (setting, slowdown) in enumerate(cases):
        by_version = dict(zip(Version, groups[c * len(Version) :], strict=False))
        watch, placed = by_version[Version.WATCH], by_version[Version.PLACEMENT]
        for version, runs in by_version.items():
            score = pool([r.score for r in runs])
            speedup = ""
            if version is Version.PLACEMENT and median_hours(placed) < float("inf"):
                low, high = speedup_range(watch, placed)
                ratio = median_hours(watch) / median_hours(placed)
                speedup = f"{ratio:.1f}x ({low:.1f}-{high:.1f})"
            head = f"| {setting.key} | {slowdown:.0%} | {version.value} "
            detection.append(
                f"{head}| {show(score.detection_quantile(0.5))} "
                f"| {show(score.detection_quantile(0.9))} "
                f"| {score.missed} of {len(score.detection_hours)} | {score.false_alarms} "
                f"({score.false_alarms_per_1000_machine_months:.1f}) | {speedup} |"
            )
            choices = sum(r.swaps + r.shortfalls for r in runs)
            short = f"{sum(r.shortfalls for r in runs) / choices:.0%}" if choices else ""
            cost.append(
                f"{head}| {fmean(r.mean_wait for r in runs):.3f} h "
                f"| {fmean(r.median_wait for r in runs):.3f} h "
                f"| {fmean(r.p99_wait for r in runs):.2f} h "
                f"| {fmean(r.urgent_p99_wait for r in runs):.3f} h "
                f"| {fmean(r.hours_out for r in runs):.0f} "
                f"| {sum(r.fleet_alerts for r in runs)} | {short} |"
            )
    text = "\n".join(lines + detection + cost) + "\n"
    print(text, end="")
    table.write_text(text)


def main() -> None:
    compare("Simulated comparison", CASES, OUTPUT, TABLE)


if __name__ == "__main__":
    main()
