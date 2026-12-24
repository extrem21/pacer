"""Takes flagged machines out of service, and lets them back in stages."""

from dataclasses import dataclass
from enum import Enum


class State(Enum):
    HEALTHY = "healthy"
    SUSPECT = "suspect"  # in service, but its score is raised
    QUARANTINED = "quarantined"  # gets no work
    PROBATION = "probation"  # gets only predictable jobs that nobody else took


@dataclass(frozen=True)
class QuarantineConfig:
    max_share: float = 0.02  # of all machines
    hours: float = 48.0
    probation_jobs: int = 10  # runs needed before returning to normal work
    suspect_score: float = 1.0


class Quarantine:
    def __init__(self, machines: int, config: QuarantineConfig) -> None:
        self._config = config
        self._limit = max(1, int(machines * config.max_share))
        self._quarantined: set[int] = set()
        self._probation: dict[int, int] = {}  # machine id -> runs since it returned
        self.fleet_alerts = 0  # flags refused because too many machines were already out

    def state(self, machine_id: int, score: float) -> State:
        if machine_id in self._quarantined:
            return State.QUARANTINED
        if machine_id in self._probation:
            return State.PROBATION
        return State.SUSPECT if score > self._config.suspect_score else State.HEALTHY

    def on_probation(self, machine_id: int) -> bool:
        return machine_id in self._probation

    def job_ended(self, machine_id: int, score: float, flagged: bool) -> float | None:
        """Returns how many hours to keep the machine out of service, if any."""
        if flagged:
            # When many machines look bad at once, the cause is probably not the
            # machines. Removing them all would be worse than any slow one.
            if len(self._quarantined) >= self._limit:
                self.fleet_alerts += 1
                return None
            self._probation.pop(machine_id, None)
            self._quarantined.add(machine_id)
            return self._config.hours
        if machine_id in self._probation:
            self._probation[machine_id] += 1
            enough = self._probation[machine_id] >= self._config.probation_jobs
            if enough and score <= self._config.suspect_score:
                del self._probation[machine_id]
        return None

    def returned(self, machine_id: int) -> None:
        self._quarantined.remove(machine_id)
        self._probation[machine_id] = 0
