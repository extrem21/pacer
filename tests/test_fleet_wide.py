"""A release that slows a job type on every machine is no machine's fault."""

from dataclasses import replace

import pytest

from lemon.eval.versions import Version, build
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload


def count_flags(release_factor: float, job_type: str, version: Version) -> int:
    """Flags on a fault-free fleet soon after a release slows one job type everywhere.

    The baseline needs hours to catch up with a release. Three days covers that with
    room to spare, and leaves out later flags, which are ordinary bad luck.
    """
    config = SimConfig(faulty_machines=0, days=14)
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = [
        replace(j, true_hours=j.true_hours * release_factor)
        if j.job.job_type == job_type and j.job.submitted_at > config.hours / 2
        else j
        for j in make_workload(config, machines, streams.workload, streams.noise)
    ]
    # Higher than a calibrated threshold, so that ordinary false alarms are rare and
    # any flag points at the release.
    built = build(version, 12.0, config.machines)
    run_cluster(config, machines, jobs, [], built.controller)
    release = config.hours / 2
    return sum(release < time < release + 72 for _, time in built.controller.flags)


@pytest.mark.parametrize("version", [Version.WATCH, Version.PLACEMENT])
@pytest.mark.parametrize("job_type", ["nightly-report", "index-build", "etl"])
def test_a_fleet_wide_slowdown_blames_no_machine(job_type: str, version: Version) -> None:
    assert count_flags(1.2, job_type, version) == 0
