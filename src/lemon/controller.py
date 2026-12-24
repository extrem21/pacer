"""Joins the detector, placement and quarantine into one scheduler brain."""

from typing import Protocol

from lemon.baseline import Baseline
from lemon.model import JobRecord, Placement
from lemon.placement import (
    Jobs,
    Machines,
    PlacementPolicy,
    SwapConfig,
    most_predictable,
)
from lemon.quarantine import Quarantine


class Detector(Protocol):
    def observe(self, record: JobRecord) -> bool: ...

    def score(self, machine_id: int) -> float: ...


class Controller:
    def __init__(
        self,
        baseline: Baseline,
        detector: Detector,
        policy: PlacementPolicy,
        quarantine: Quarantine,
        config: SwapConfig,
    ) -> None:
        self._baseline = baseline
        self._detector = detector
        self._policy = policy
        self._quarantine = quarantine
        self._config = config
        self.flags: list[tuple[int, float]] = []  # (machine id, time)

    def job_ended(self, record: JobRecord) -> float | None:
        """Returns how many hours to keep the machine out of service, if any."""
        machine_id = record.machine_id
        flagged = self._detector.observe(record)
        if flagged:
            self.flags.append((machine_id, record.ended_at))
        return self._quarantine.job_ended(machine_id, self._detector.score(machine_id), flagged)

    def machine_returned(self, machine_id: int) -> None:
        self._quarantine.returned(machine_id)

    def choose(self, idle: Machines, urgent: Jobs, normal: Jobs) -> Placement | None:
        probation = [m for m in idle if self._quarantine.on_probation(m)]
        if not probation:
            return self._policy.choose(idle, urgent, normal)
        in_service = {i: m for i, m in idle.items() if i not in probation}
        placement = self._policy.choose(in_service, urgent, normal)
        if placement is not None:
            return placement
        for machine_id in probation:
            job = most_predictable(
                normal.values(), idle[machine_id].hardware, self._baseline.sigma, self._config
            )
            if job is not None:
                return Placement(job.id, machine_id)
        return None
