"""Simulates one version on one seed and scores it."""

from dataclasses import dataclass

import numpy as np

from lemon.eval.metrics import Alarm, Score, score_alarms
from lemon.eval.versions import Version, build
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.faults import make_faults
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import add_outliers, make_machines, make_speeds, make_workload


@dataclass(frozen=True)
class RunResult:
    score: Score
    jobs: int
    had_backlog: float
    mean_wait: float
    median_wait: float
    p99_wait: float
    urgent_p99_wait: float
    hours_out: float
    fleet_alerts: int
    swaps: int
    shortfalls: int


def run_live(config: SimConfig, version: Version, threshold: float) -> RunResult:
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = make_workload(config, machines, streams.workload, streams.noise)
    jobs = add_outliers(config, jobs, streams.outliers)
    speeds = make_speeds(config, machines, streams.speeds)
    faults = make_faults(config, streams.faults)
    built = build(version, threshold, config.machines)
    stats = run_cluster(config, machines, jobs, faults, built.controller, speeds)
    alarms = [Alarm(machine_id, time) for machine_id, time in built.controller.flags]

    def wait(waits: list[float], q: float) -> float:
        return float(np.quantile(waits, q)) if waits else 0.0

    return RunResult(
        score=score_alarms(alarms, faults, config.machines, config.hours),
        jobs=len(stats.placements),
        had_backlog=stats.had_backlog,
        mean_wait=float(np.mean(stats.waits)) if stats.waits else 0.0,
        median_wait=wait(stats.waits, 0.5),
        p99_wait=wait(stats.waits, 0.99),
        urgent_p99_wait=wait(stats.urgent_waits, 0.99),
        hours_out=stats.hours_out,
        fleet_alerts=built.quarantine.fleet_alerts,
        swaps=built.swap.swaps if built.swap else 0,
        shortfalls=built.swap.shortfalls if built.swap else 0,
    )
