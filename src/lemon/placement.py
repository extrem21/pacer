"""Decides which waiting job runs on which free machine.

A policy sees only what is known before a job starts: the job as submitted, the
spread learned for its type, and each machine's current suspicion score. It is
asked again after every placement until it has nothing more to place.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from itertools import islice
from typing import Protocol

from lemon.model import Job, Machine, Placement

# Both waiting queues are keyed by job id and ordered oldest first. Free machines
# are keyed by machine id and ordered longest idle first.
Jobs = Mapping[int, Job]
Machines = Mapping[int, Machine]


class PlacementPolicy(Protocol):
    def choose(self, idle: Machines, urgent: Jobs, normal: Jobs) -> Placement | None: ...


class NormalPlacement:
    """Urgent jobs first, then the oldest, on the machine that has been idle longest."""

    def choose(self, idle: Machines, urgent: Jobs, normal: Jobs) -> Placement | None:
        waiting = urgent or normal
        if not idle or not waiting:
            return None
        return Placement(job_id=next(iter(waiting)), machine_id=next(iter(idle)))


@dataclass(frozen=True)
class SwapConfig:
    suspect_score: float = 1.0  # machines scoring above this are suspects
    predictable_sigma: float = 0.10  # job types learned to vary less than this are predictable
    lookahead: int = 100  # how many of the oldest waiting jobs a suspect may pick from


SigmaOf = Callable[[str, str], float | None]  # (job type, hardware) -> learned spread


def most_predictable(
    jobs: Iterable[Job], hardware: str, sigma_of: SigmaOf, config: SwapConfig
) -> Job | None:
    """The waiting job whose type varies least, or None if none is predictable."""
    best: Job | None = None
    best_sigma = config.predictable_sigma
    for job in islice(jobs, config.lookahead):
        sigma = sigma_of(job.job_type, hardware)
        # Strictly less, so the oldest job wins a tie.
        if sigma is not None and sigma < best_sigma:
            best, best_sigma = job, sigma
    return best


class SwapPlacement:
    """Gives suspects predictable jobs from the queue, and places the rest as normal."""

    def __init__(
        self, score_of: Callable[[int], float], sigma_of: SigmaOf, config: SwapConfig
    ) -> None:
        self._score_of = score_of
        self._sigma_of = sigma_of
        self._config = config
        self.swaps = 0  # suspects given a predictable job
        self.shortfalls = 0  # suspects given an ordinary one because none was waiting

    def choose(self, idle: Machines, urgent: Jobs, normal: Jobs) -> Placement | None:
        if not idle or not (urgent or normal):
            return None
        scores = {m: self._score_of(m) for m in idle}
        suspects = [m for m in idle if scores[m] > self._config.suspect_score]
        for machine_id in sorted(suspects, key=lambda m: -scores[m]):
            hardware = idle[machine_id].hardware
            job = most_predictable(normal.values(), hardware, self._sigma_of, self._config)
            if job is not None:
                self.swaps += 1
                return Placement(job.id, machine_id)

        # No predictable job is waiting, so place normally. Trusted machines go first,
        # which leaves an idle suspect free for the next predictable job.
        trusted = next((m for m in idle if scores[m] <= self._config.suspect_score), None)
        if trusted is not None:
            return Placement(next(iter(urgent or normal)), trusted)
        if normal:
            self.shortfalls += 1
            return Placement(next(iter(normal)), suspects[0])
        return None  # only urgent jobs wait, and they are never given to suspects
