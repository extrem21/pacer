import math
import statistics
from dataclasses import replace

import pytest

from lemon.baseline import Baseline
from lemon.eval.simulate import summarise
from lemon.eval.versions import Version, build
from lemon.model import Job, JobRecord, Machine, Outcome
from lemon.placement import NormalPlacement
from lemon.sim.cluster import RunStats, run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.faults import Fault, FaultKind, make_faults
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import SimJob, add_outliers, make_machines, make_speeds, make_workload

SMALL = SimConfig(machines=40, days=15, faulty_machines=3)
GEN1 = Machine(0, "gen1")


class Watcher(NormalPlacement):
    """Places normally, removes nothing, and keeps the records."""

    def __init__(self) -> None:
        self.records: list[JobRecord] = []

    def job_ended(self, record: JobRecord) -> float | None:
        self.records.append(record)

    def machine_returned(self, machine_id: int) -> None:
        raise AssertionError("nothing was removed")


def simulate(config: SimConfig) -> tuple[RunStats, list[JobRecord]]:
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = make_workload(config, machines, streams.workload, streams.noise)
    watcher = Watcher()
    stats = run_cluster(config, machines, jobs, make_faults(config, streams.faults), watcher)
    return stats, watcher.records


def job(id: int, at: float, hours: float, urgent: bool = False, limit: float = 100) -> SimJob:
    return SimJob(Job(id, "etl", at, limit, urgent), hours)


def run_by_hand(jobs: list[SimJob], faults: list[Fault] | None = None) -> list[JobRecord]:
    watcher = Watcher()
    run_cluster(SMALL, [GEN1], jobs, faults or [], watcher)
    return watcher.records


def test_same_seed_same_output() -> None:
    assert simulate(SMALL) == simulate(SMALL)
    first, second = (summarise(SMALL, Version.PLACEMENT, 6.0) for _ in range(2))
    assert first == second
    assert simulate(SMALL)[1] != simulate(replace(SMALL, seed=2))[1]


def test_changing_the_faults_leaves_the_workload_alone() -> None:
    machines = make_machines(SMALL)
    first, second = make_streams(1), make_streams(1)
    make_faults(SMALL, first.faults)
    assert make_workload(SMALL, machines, first.workload, first.noise) == make_workload(
        SMALL, machines, second.workload, second.noise
    )


def test_healthy_deviations_average_zero_on_each_hardware() -> None:
    _, records = simulate(replace(SMALL, faulty_machines=0, days=30))
    baseline = Baseline()
    seen: dict[str, list[float]] = {"gen1": [], "gen2": []}
    for record in records:
        x = baseline.deviation(record)
        baseline.add(record)
        if x is not None:
            seen[record.hardware].append(x)
    for deviations in seen.values():
        assert len(deviations) > 5000
        assert statistics.mean(deviations) == pytest.approx(0, abs=0.015)


def test_a_tidy_cluster_has_equal_machines_and_no_outliers() -> None:
    streams = make_streams(1)
    machines = make_machines(SMALL)
    jobs = make_workload(SMALL, machines, streams.workload, streams.noise)
    assert add_outliers(SMALL, jobs, streams.outliers) == jobs
    assert set(make_speeds(SMALL, machines, streams.speeds).values()) == {1.0}


def test_a_messy_cluster_has_the_differences_and_outliers_asked_for() -> None:
    config = SimConfig(machines=2000, days=2, machine_spread=0.02, outlier_share=0.08)
    streams = make_streams(1)
    machines = make_machines(config)
    speeds = make_speeds(config, machines, streams.speeds)
    logs = [math.log(factor) for factor in speeds.values()]
    assert statistics.mean(logs) == pytest.approx(0, abs=0.002)
    assert statistics.stdev(logs) == pytest.approx(0.02, rel=0.1)

    jobs = make_workload(config, machines, streams.workload, streams.noise)
    messy = add_outliers(config, jobs, streams.outliers)
    extra = [math.log(b.true_hours / a.true_hours) for a, b in zip(jobs, messy, strict=True)]
    hit = [e for e in extra if e > 0]
    assert len(hit) / len(jobs) == pytest.approx(0.08, rel=0.1)
    assert statistics.mean(hit) == pytest.approx(config.outlier_scale, rel=0.1)


def test_a_naturally_slow_machine_takes_longer() -> None:
    watcher = Watcher()
    run_cluster(SMALL, [GEN1], [job(0, 0, 2)], [], watcher, speeds={0: 1.5})
    assert watcher.records[0].duration == 3


def test_urgent_jobs_go_first_then_oldest() -> None:
    jobs = [job(0, 0, 5), job(1, 1, 1), job(2, 2, 1), job(3, 3, 1, urgent=True)]
    assert [r.job_id for r in run_by_hand(jobs)] == [0, 3, 1, 2]


def test_a_fault_slows_only_jobs_that_start_during_it() -> None:
    fault = Fault(0, FaultKind.RECOVERING, start=1, slowdown=0.5, span=3)
    records = run_by_hand([job(i, 0, 2) for i in range(4)], [fault])
    # Starts are 0 (healthy), 2 (slow), 5 and 7 (recovered).
    assert [r.duration for r in records] == [2, 3, 2, 2]


def test_a_job_over_its_limit_is_killed() -> None:
    (record,) = run_by_hand([job(0, 0, 10, limit=4)])
    assert record.outcome is Outcome.TIMED_OUT
    assert record.duration == 4


def test_a_machine_runs_one_job_at_a_time_and_no_job_runs_twice() -> None:
    stats, records = simulate(SMALL)
    ids = [p.job_id for p in stats.placements]
    assert len(ids) == len(set(ids))
    free_at: dict[int, float] = {}
    for record in sorted(records, key=lambda r: r.started_at):
        assert record.started_at >= free_at.get(record.machine_id, 0)
        free_at[record.machine_id] = record.ended_at


def test_gradual_fault_ramps_up() -> None:
    fault = Fault(0, FaultKind.GRADUAL, start=10, slowdown=0.2, span=100)
    assert [fault.factor_at(t) for t in (9, 10, 60, 110, 500)] == pytest.approx(
        [1, 1, 1.1, 1.2, 1.2]
    )


def test_every_version_runs_the_same_jobs_once_and_obeys_quarantine() -> None:
    streams = make_streams(1)
    machines = make_machines(SMALL)
    # Work stops arriving halfway, so every version has time to finish all of it.
    jobs = [
        j
        for j in make_workload(SMALL, machines, streams.workload, streams.noise)
        if j.job.submitted_at < SMALL.hours / 2
    ]
    everything = {j.job.id for j in jobs}
    urgent = {j.job.id for j in jobs if j.job.urgent}
    faults = make_faults(SMALL, streams.faults)
    for version, threshold in ((Version.SIMPLE, 0.05), (Version.WATCH, 3), (Version.PLACEMENT, 3)):
        built = build(version, threshold, SMALL.machines)
        stats = run_cluster(SMALL, machines, jobs, faults, built.controller)
        ran = [p.job_id for p in stats.placements]
        assert len(ran) == len(set(ran))
        assert set(ran) == everything
        assert urgent
        assert stats.hours_out > 0
