"""Shows why the baseline follows recent runs: a release that slows one job type everywhere.

No machine is faulty here, so every flag is a mistake. The first baseline took its
median from the last 500 runs. The current one uses the last 30.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import product
from pathlib import Path

from lemon.baseline import Baseline
from lemon.eval.calibrate import OUTPUT, SETTINGS
from lemon.eval.versions import Version, build
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload

SEEDS = (1, 2, 3)
JOB_TYPES = ("nightly-report", "index-build", "etl")
MEDIAN_RUNS = (500, 30)
VERSIONS = (Version.WATCH, Version.PLACEMENT)
FACTOR = 1.2
HOURS_AFTER = 72  # long enough for either baseline to catch up
TABLE = Path("results/release.md")


def count_flags(
    job_type: str, version: Version, threshold: float, recent: int = 30, seed: int = 1
) -> int:
    """Flags on a fault-free fleet in the three days after the release."""
    config = SimConfig(faulty_machines=0, days=14, seed=seed)
    streams = make_streams(config.seed)
    machines = make_machines(config)
    release = config.hours / 2
    jobs = [
        replace(j, true_hours=j.true_hours * FACTOR)
        if j.job.job_type == job_type and j.job.submitted_at > release
        else j
        for j in make_workload(config, machines, streams.workload, streams.noise)
    ]
    built = build(version, threshold, config.machines, Baseline(recent=recent))
    run_cluster(config, machines, jobs, [], built.controller)
    return sum(release < time < release + HOURS_AFTER for _, time in built.controller.flags)


def main() -> None:
    thresholds = json.loads(OUTPUT.read_text())["thresholds"][SETTINGS[0].key]
    rows = list(product(MEDIAN_RUNS, VERSIONS))
    tasks = [(k, v, thresholds[v.value], r, s) for r, v in rows for k in JOB_TYPES for s in SEEDS]
    with ProcessPoolExecutor(3) as executor:
        flags = list(executor.map(count_flags, *zip(*tasks, strict=True)))
    n = len(JOB_TYPES) * len(SEEDS)
    lines = [
        "# A release that slows one job type everywhere",
        "",
        f"- Simulated: 200 healthy machines. One job type becomes {FACTOR - 1:.0%} slower on all "
        "of them, so every flag is false.",
        f"- {n} runs per row: {', '.join(JOB_TYPES)}, on seeds {SEEDS[0]}-{SEEDS[-1]}.",
        f"- Counts flags in the {HOURS_AFTER} hours after the release, at the calibrated "
        "thresholds. A few may be ordinary false alarms.",
        "",
        "| Baseline median from | Version | False flags |",
        "|---|---|---|",
    ]
    for i, (recent, version) in enumerate(rows):
        lines.append(
            f"| last {recent} runs | {version.value} | {sum(flags[i * n : (i + 1) * n])} |"
        )
    text = "\n".join(lines) + "\n"
    print(text, end="")
    TABLE.write_text(text)


if __name__ == "__main__":
    main()
