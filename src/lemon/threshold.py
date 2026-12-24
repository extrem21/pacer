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

    def observe(self, record: JobRecord) -> bool:
        """Take in one finished run. True means its machine has just been flagged."""
        x = self._baseline.deviation(record)
        self._baseline.add(record)
        if x is None:
            return False
        recent = self._recent.setdefault(record.machine_id, deque(maxlen=self._jobs))
        recent.append(x)
        if len(recent) < self._jobs or sum(recent) / self._jobs <= self._limit:
            return False
        # Start afresh, so one slow spell is not reported again on every job.
        recent.clear()
        return True
