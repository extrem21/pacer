"""Simulates a run once, then tries many detectors on it.

This works only for detectors that watch. One that changes where jobs go also
changes the run itself, so it has to be simulated live.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from lemon.baseline import Baseline, Normal
from lemon.eval.metrics import Alarm, Score, score_alarms
from lemon.model import JobRecord
from lemon.sim.cluster import run_cluster
from lemon.sim.config import SimConfig
from lemon.sim.faults import Fault, make_faults
from lemon.sim.random_streams import make_streams
from lemon.sim.workload import make_machines, make_workload


class Detector(Protocol):
    def observe(self, record: JobRecord) -> bool: ...


class _SavedBaseline(Baseline):
    """Repeats what a real baseline had learned at each point in the run."""

    def __init__(self) -> None:
        super().__init__()
        self.current: Normal | None = None

    def add(self, record: JobRecord) -> None:
        pass

    def normal(self, job_type: str, hardware: str, excluding: int) -> Normal | None:
        return self.current


@dataclass(frozen=True)
class SavedRun:
    config: SimConfig
    faults: list[Fault]
    records: list[tuple[JobRecord, Normal | None]]

    def alarms(self, make_detector: Callable[[Baseline], Detector]) -> list[Alarm]:
        baseline = _SavedBaseline()
        detector = make_detector(baseline)
        alarms: list[Alarm] = []
        for record, normal in self.records:
            baseline.current = normal
            if detector.observe(record):
                alarms.append(Alarm(record.machine_id, record.ended_at))
        return alarms

    def score(self, make_detector: Callable[[Baseline], Detector]) -> Score:
        alarms = self.alarms(make_detector)
        return score_alarms(alarms, self.faults, self.config.machines, self.config.hours)


def save_run(config: SimConfig) -> SavedRun:
    streams = make_streams(config.seed)
    machines = make_machines(config)
    jobs = make_workload(config, machines, streams.workload, streams.noise)
    faults = make_faults(config, streams.faults)
    baseline = Baseline()
    records: list[tuple[JobRecord, Normal | None]] = []

    def on_record(record: JobRecord) -> None:
        normal = baseline.normal(record.job_type, record.hardware, record.machine_id)
        records.append((record, normal))
        baseline.add(record)

    run_cluster(config, machines, jobs, faults, on_record)
    return SavedRun(config, faults, records)
