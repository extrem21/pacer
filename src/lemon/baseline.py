"""Learns the normal runtime of each job type from past runs."""

import math

import numpy as np

from lemon.model import JobRecord, Outcome

MIN_SAMPLES = 30


class _Window:
    """The most recent runs of one job type on one kind of hardware."""

    def __init__(self, size: int) -> None:
        self.log_durations = np.zeros(size)
        self.machines = np.full(size, -1)
        self.count = 0

    def add(self, log_duration: float, machine_id: int) -> None:
        slot = self.count % len(self.machines)
        self.log_durations[slot] = log_duration
        self.machines[slot] = machine_id
        self.count += 1


class Baseline:
    def __init__(self, window: int = 500) -> None:
        self._size = window
        self._windows: dict[tuple[str, str], _Window] = {}

    def add(self, record: JobRecord) -> None:
        if record.outcome is Outcome.CANCELLED:
            return
        # A timed-out run enters at its time limit. The median only needs to know
        # that it was long, so this is accurate while under half of runs time out.
        key = (record.job_type, record.hardware)
        window = self._windows.setdefault(key, _Window(self._size))
        window.add(math.log(record.duration), record.machine_id)

    def normal_log_runtime(self, job_type: str, hardware: str, excluding: int) -> float | None:
        """Median log runtime on every machine but one, or None with too few samples."""
        window = self._windows.get((job_type, hardware))
        if window is None:
            return None
        filled = min(window.count, self._size)
        others = window.log_durations[:filled][window.machines[:filled] != excluding]
        if len(others) < MIN_SAMPLES:
            return None
        return float(np.median(others))

    def deviation(self, record: JobRecord) -> float | None:
        """How much slower than normal a run was, on a log scale. Healthy averages 0.

        For a timed-out run this is only a lower bound.
        """
        if record.outcome is Outcome.CANCELLED:
            return None
        normal = self.normal_log_runtime(record.job_type, record.hardware, record.machine_id)
        return None if normal is None else math.log(record.duration) - normal
