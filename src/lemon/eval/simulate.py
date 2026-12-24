"""One seeded run with either detector."""

import argparse
import statistics
from typing import Protocol

from lemon.baseline import Baseline
from lemon.detector import DetectorConfig, SuspicionDetector
from lemon.eval.metrics import Alarm, score_alarms
from lemon.model import JobRecord, Outcome
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.faults import make_faults
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload
from lemon.threshold import ThresholdDetector


class Detector(Protocol):
    def observe(self, record: JobRecord) -> bool: ...


def summarise(config: SimConfig, detector: Detector, description: str) -> str:
    streams = make_streams(config.seed)
    machines = make_machines(config)
    workload = make_workload(config, machines, streams.workload, streams.noise)
    faults = make_faults(config, streams.faults)
    alarms: list[Alarm] = []
    outcomes: list[Outcome] = []

    def on_record(record: JobRecord) -> None:
        outcomes.append(record.outcome)
        if detector.observe(record):
            alarms.append(Alarm(record.machine_id, record.ended_at))

    stats = run_cluster(config, machines, workload, faults, on_record)
    score = score_alarms(alarms, faults, config.machines, config.hours)

    def hours(q: float) -> str:
        value = score.detection_quantile(q)
        return "not reached" if value is None else f"{value:.1f} h"

    wait = statistics.median(stats.waits) if stats.waits else 0.0
    return "\n".join(
        [
            f"config     {config}",
            f"detector   {description}",
            f"jobs       {len(outcomes)} ended, {outcomes.count(Outcome.TIMED_OUT)} timed out",
            f"queue      median wait {wait:.2f} h, backlog at {stats.had_backlog:.0%} of job ends",
            f"faults     {len(faults)} injected, {score.missed} missed",
            f"detection  median {hours(0.5)}, 90th percentile {hours(0.9)} (missed = never)",
            f"alarms     {score.false_alarms} false "
            f"({score.false_alarms_per_1000_machine_months:.1f} per 1,000 machine-months), "
            f"{score.late_alarms} after recovery",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SimConfig.seed)
    parser.add_argument("--machines", type=int, default=SimConfig.machines)
    parser.add_argument("--days", type=float, default=SimConfig.days)
    parser.add_argument("--slowdown", type=float, default=SimConfig.slowdown)
    parser.add_argument("--detector", choices=["score", "simple"], default="score")
    parser.add_argument("--threshold", type=float, default=DetectorConfig.threshold)
    parser.add_argument("--jobs", type=int, default=50, help="jobs in the moving average")
    parser.add_argument("--limit", type=float, default=0.15, help="average log slowdown to flag")
    args = parser.parse_args()
    config = SimConfig(
        seed=args.seed, machines=args.machines, days=args.days, slowdown=args.slowdown
    )
    if args.detector == "score":
        settings = DetectorConfig(threshold=args.threshold)
        detector = SuspicionDetector(Baseline(), settings)
        description = f"suspicion score, {settings}"
    else:
        detector = ThresholdDetector(Baseline(), args.jobs, args.limit)
        description = f"simple threshold, last {args.jobs} jobs, limit {args.limit}"
    print(summarise(config, detector, description))


if __name__ == "__main__":
    main()
