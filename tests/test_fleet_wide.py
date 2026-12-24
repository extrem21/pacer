"""A release that slows a job type on every machine is no machine's fault."""

from dataclasses import replace

import pytest

from lemon.baseline import Baseline
from lemon.detector import DetectorConfig, SuspicionDetector
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload


def count_flags(release_factor: float, job_type: str) -> int:
    """Flags on a fault-free fleet where a release slows one job type everywhere."""
    config = SimConfig(faulty_machines=0, days=14)
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = [
        replace(j, true_hours=j.true_hours * release_factor)
        if j.job.job_type == job_type and j.job.submitted_at > config.hours / 2
        else j
        for j in make_workload(config, machines, streams.workload, streams.noise)
    ]
    detector = SuspicionDetector(Baseline(), DetectorConfig())
    flags: list[bool] = []
    run_cluster(config, machines, jobs, [], lambda r: flags.append(detector.observe(r)))
    return sum(flags)


@pytest.mark.parametrize("job_type", ["nightly-report", "index-build", "etl"])
def test_a_fleet_wide_slowdown_blames_no_machine(job_type: str) -> None:
    assert count_flags(1.2, job_type) == 0
