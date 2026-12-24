"""Compares the versions on evaluation seeds, at their calibrated thresholds."""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from itertools import product
from pathlib import Path

from lemon.eval.calibrate import CALIBRATION_SEEDS, CONFIG, OUTPUT, WORKERS
from lemon.eval.metrics import Score, pool
from lemon.eval.replay import save_run
from lemon.eval.versions import WATCH, SimpleThreshold, Version
from lemon.sim.config import SimConfig

EVALUATION_SEEDS = range(2000, 2020)
SLOWDOWNS = (0.05, 0.10, 0.20)
TABLE = Path("results/compare.md")


def score_versions(settings: list[tuple[Version, float]], config: SimConfig) -> list[Score]:
    run = save_run(config)
    return [run.score(partial(v.build, threshold=t)) for v, t in settings]


def show(hours: float | None) -> str:
    return "not reached" if hours is None else f"{hours:.0f} h"


def main() -> None:
    assert not set(CALIBRATION_SEEDS) & set(EVALUATION_SEEDS)
    saved = json.loads(OUTPUT.read_text())
    settings: list[tuple[Version, float]] = [
        (SimpleThreshold(saved["simple_jobs"]), saved["simple_threshold"]),
        (WATCH, saved["watch_threshold"]),
    ]
    cases = list(product(SLOWDOWNS, EVALUATION_SEEDS))
    configs = [replace(CONFIG, slowdown=slowdown, seed=seed) for slowdown, seed in cases]
    with ProcessPoolExecutor(WORKERS) as executor:
        scores = list(executor.map(partial(score_versions, settings), configs))

    lines = [
        "# Simulated comparison",
        "",
        f"- Seeds {EVALUATION_SEEDS.start}-{EVALUATION_SEEDS.stop - 1}, "
        f"{len(EVALUATION_SEEDS)} runs per row. Thresholds were set on seeds "
        f"{saved['seeds'][0]}-{saved['seeds'][1]}, aiming for {saved['target_rate']:.0f} "
        "false alarms per 1,000 machine-months.",
        f"- Each run: {CONFIG.machines} machines, {CONFIG.days:.0f} days, "
        f"{CONFIG.faulty_machines} faults, load {CONFIG.load}.",
        "- Missed faults count as never detected in the median and 90th percentile.",
        "",
        "| Slowdown | Version | Median | 90th percentile | Missed | False alarms "
        "| Per 1,000 machine-months |",
        "|---|---|---|---|---|---|---|",
    ]
    for slowdown in SLOWDOWNS:
        rows = [s for (case, _), s in zip(cases, scores, strict=True) if case == slowdown]
        for v, (version, _) in enumerate(settings):
            total = pool([row[v] for row in rows])
            lines.append(
                f"| {slowdown:.0%} | {version.name} | {show(total.detection_quantile(0.5))} "
                f"| {show(total.detection_quantile(0.9))} "
                f"| {total.missed} of {len(total.detection_hours)} | {total.false_alarms} "
                f"| {total.false_alarms_per_1000_machine_months:.1f} |"
            )
    text = "\n".join(lines) + "\n"
    print(text, end="")
    TABLE.write_text(text)


if __name__ == "__main__":
    main()
