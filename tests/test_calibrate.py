from functools import partial

import pytest

from lemon.baseline import Baseline
from lemon.eval.calibrate import threshold_for_rate
from lemon.eval.metrics import Alarm, Score, pool
from lemon.eval.replay import save_run
from lemon.eval.versions import WATCH, SimpleThreshold, Version
from lemon.model import JobRecord
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.faults import make_faults
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload


@pytest.mark.parametrize(("version", "threshold"), [(WATCH, 4.0), (SimpleThreshold(25), 0.12)])
def test_replaying_a_saved_run_matches_running_live(version: Version, threshold: float) -> None:
    config = SimConfig(machines=40, days=15, faulty_machines=3)
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = make_workload(config, machines, streams.workload, streams.noise)
    detector = version.build(Baseline(), threshold)
    live: list[Alarm] = []

    def on_record(record: JobRecord) -> None:
        if detector.observe(record):
            live.append(Alarm(record.machine_id, record.ended_at))

    run_cluster(config, machines, jobs, make_faults(config, streams.faults), on_record)
    assert live
    assert save_run(config).alarms(partial(version.build, threshold=threshold)) == live


def test_threshold_is_interpolated_on_a_log_scale() -> None:
    assert threshold_for_rate([1, 2, 3], [1000, 100, 1], 10) == pytest.approx(2.5)


def test_a_target_outside_the_grid_is_an_error() -> None:
    with pytest.raises(ValueError, match="outside the grid"):
        threshold_for_rate([1, 2], [50, 20], 10)


def test_pooling_adds_runs_together() -> None:
    total = pool([Score([1.0], 2, 1, 100.0), Score([None], 3, 0, 50.0)])
    assert total == Score([1.0, None], 5, 1, 150.0)
