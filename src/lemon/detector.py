"""The suspicion score: evidence that a machine is slow, added up over its jobs.

Each finished job is judged by a log-likelihood ratio: how much better "this
machine is slow" explains its runtime than "this machine is healthy" does. Slow
runs add to the score and normal runs subtract. The score never drops below
zero, so a long healthy past cannot hide a new fault. This is a CUSUM
(cumulative sum) test.

A job type that varies little gives strong evidence. One that varies a lot gives
almost none, because the ratio divides by the square of the spread.
"""

import math
from dataclasses import dataclass

from lemon.baseline import Baseline
from lemon.model import JobRecord, Outcome


@dataclass(frozen=True)
class DetectorConfig:
    slowdown: float = 0.10  # the slowdown to catch: 0.10 means 10% longer runtimes
    threshold: float = 12.0  # flag a machine when its score passes this
    min_sigma: float = 0.03  # stops a near-constant job type from dominating
    max_step: float = 5.0  # the most one job may move the score, either way


def finished_step(x: float, d: float, sigma: float) -> float:
    """Evidence from a run that finished with deviation x."""
    return d * (x - d / 2) / sigma**2


def timed_out_step(c: float, d: float, sigma: float) -> float:
    """Evidence from a run killed at deviation c, whose true deviation is above c.

    Compares the chance of running past c on a slow machine and on a healthy one.
    """
    return _log_upper_tail((c - d) / sigma) - _log_upper_tail(c / sigma)


def _log_upper_tail(z: float) -> float:
    """Log of the chance that a standard normal exceeds z."""
    if z < 30:
        return math.log(0.5 * math.erfc(z / math.sqrt(2)))
    # The probability itself underflows to zero out here, but its log is simple.
    return -z * z / 2 - math.log(z * math.sqrt(2 * math.pi))


class SuspicionDetector:
    def __init__(self, baseline: Baseline, config: DetectorConfig) -> None:
        self._baseline = baseline
        self._config = config
        self._d = math.log(1 + config.slowdown)
        self._scores: dict[int, float] = {}

    def score(self, machine_id: int) -> float:
        return self._scores.get(machine_id, 0.0)

    def observe(self, record: JobRecord) -> bool:
        """Take in one ended run. True means its machine has just been flagged."""
        step = self._step(record)
        self._baseline.add(record)
        if step is None:
            return False
        score = max(0.0, self.score(record.machine_id) + step)
        flagged = score > self._config.threshold
        # Start afresh after a flag, so one fault is not reported again on every job.
        self._scores[record.machine_id] = 0.0 if flagged else score
        return flagged

    def _step(self, record: JobRecord) -> float | None:
        if record.outcome is Outcome.CANCELLED:
            return None
        normal = self._baseline.normal(record.job_type, record.hardware, record.machine_id)
        if normal is None:
            return None
        x = math.log(record.duration) - normal.log_runtime
        sigma = max(normal.sigma, self._config.min_sigma)
        evidence = timed_out_step if record.outcome is Outcome.TIMED_OUT else finished_step
        limit = self._config.max_step
        return max(-limit, min(limit, evidence(x, self._d, sigma)))
