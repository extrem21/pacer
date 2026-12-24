"""Plain data shared by the scheduler, the detector and the simulator.

Everything here is observable on a real cluster. Hidden facts, such as which
machines are faulty or how long a job will take, belong to the simulator only.

Times are hours since the start of the run.
"""

from dataclasses import dataclass
from enum import Enum


class Outcome(Enum):
    """How a run ended, which decides what its duration can tell us."""

    FINISHED = "finished"  # the duration is the true runtime
    TIMED_OUT = "timed_out"  # the true runtime is longer than the duration
    CANCELLED = "cancelled"  # stopped by the user; says nothing about the machine


@dataclass(frozen=True, slots=True)
class Machine:
    id: int
    hardware: str


@dataclass(frozen=True, slots=True)
class Job:
    """A queued job, holding only what is known before it starts."""

    id: int
    job_type: str
    submitted_at: float
    time_limit: float  # hours it may run before being killed
    urgent: bool = False


@dataclass(frozen=True, slots=True)
class Placement:
    """A decision to run a job on a machine."""

    job_id: int
    machine_id: int


@dataclass(frozen=True, slots=True)
class JobRecord:
    """What the scheduler saw of one run, written when it ends.

    Hardware is copied from the machine so a record can be compared with its
    peers without a lookup.
    """

    job_id: int
    job_type: str
    machine_id: int
    hardware: str
    started_at: float
    ended_at: float
    outcome: Outcome

    def __post_init__(self) -> None:
        # Durations are compared on a log scale, so zero is as invalid as negative.
        if not self.ended_at > self.started_at:
            raise ValueError(f"job {self.job_id} must end after it starts")

    @property
    def duration(self) -> float:
        return self.ended_at - self.started_at
