"""Learns the normal runtime of each job type from past runs."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from lemon.model import JobRecord, Outcome

MIN_SAMPLES = 30


@dataclass(frozen=True, slots=True)
class Normal:
    """The usual log runtime of a job type, and how much it varies between runs."""

    log_runtime: float
    sigma: float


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

    def newest_first(self, excluding: int) -> NDArray[np.float64]:
        """Log durations on every machine but one."""
        size = len(self.machines)
        slots = (self.count - 1 - np.arange(min(self.count, size))) % size
        return self.log_durations[slots[self.machines[slots] != excluding]]


def _median(values: NDArray[np.float64]) -> float:
    """The same answer as np.median, without its overhead on short arrays."""
    middle = len(values) // 2
    if len(values) % 2:
        return float(np.partition(values, middle)[middle])
    ordered = np.partition(values, (middle - 1, middle))
    return float(ordered[middle - 1] + ordered[middle]) / 2


class Baseline:
    def __init__(self, window: int = 500, recent: int = 30) -> None:
        self._size = window  # runs used to learn the spread
        self._recent = recent  # runs used to learn the median, and to notice change
        self._windows: dict[tuple[str, str], _Window] = {}

    def add(self, record: JobRecord) -> None:
        if record.outcome is Outcome.CANCELLED:
            return
        # A timed-out run enters at its time limit. The median only needs to know
        # that it was long, so this is accurate while under half of runs time out.
        key = (record.job_type, record.hardware)
        window = self._windows.setdefault(key, _Window(self._size))
        window.add(math.log(record.duration), record.machine_id)

    def normal(self, job_type: str, hardware: str, excluding: int) -> Normal | None:
        """What is normal on every machine but one, or None with too few samples."""
        window = self._windows.get((job_type, hardware))
        if window is None:
            return None
        others = window.newest_first(excluding)
        if len(others) < MIN_SAMPLES:
            return None
        # The median absolute deviation ignores outliers. The constant scales it to
        # match the standard deviation of a normal distribution.
        sigma = 1.4826 * _median(np.abs(others - _median(others)))
        # A release can slow a job type everywhere, and only a short window catches
        # up before healthy machines are blamed.
        recent = np.sort(others[: self._recent])
        # While old and new runs are mixed, "normal" is uncertain. The middle 80% of
        # recent runs is then unusually wide, so widen the spread to match. For a
        # normal distribution that range spans 2.563 standard deviations.
        tail = len(recent) // 10
        recent_sigma = float(recent[-1 - tail] - recent[tail]) / 2.563
        return Normal(_median(recent), max(sigma, recent_sigma))

    def deviation(self, record: JobRecord) -> float | None:
        """How much slower than normal a run was, on a log scale. Healthy averages 0.

        For a timed-out run this is only a lower bound.
        """
        if record.outcome is Outcome.CANCELLED:
            return None
        normal = self.normal(record.job_type, record.hardware, record.machine_id)
        return None if normal is None else math.log(record.duration) - normal.log_runtime
