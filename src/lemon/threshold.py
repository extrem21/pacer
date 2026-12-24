"""The simple detector: flag a machine whose recent jobs were slow on average."""

from collections import deque

from lemon.baseline import Baseline
from lemon.model import JobRecord


class ThresholdDetector:
    def __init__(self, baseline: Baseline, jobs: int, limit: float) -> None:
        self._baseline = baseline
        self._jobs = jobs
        self._limit = limit
        self._recent: dict[int, deque[float]] = {}
        self._totals: dict[int, float] = {}  # running sums, so long averages stay cheap

    def score(self, machine_id: int) -> float:
        """This detector only flags, so no machine is ever partly suspicious."""
        return 0.0

    def observe(self, record: JobRecord) -> bool:
        """Take in one finished run. True means its machine has just been flagged."""
        x = self._baseline.deviation(record)
        self._baseline.add(record)
        if x is None:
            return False
        machine = record.machine_id
        recent = self._recent.setdefault(machine, deque())
        total = self._totals.get(machine, 0.0) + x
        recent.append(x)
        if len(recent) > self._jobs:
            total -= recent.popleft()
        self._totals[machine] = total
        if len(recent) < self._jobs or total / self._jobs <= self._limit:
            return False
        # Start afresh, so one slow spell is not reported again on every job.
        recent.clear()
        self._totals[machine] = 0.0
        return True
