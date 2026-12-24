"""Scores a detector's alarms against the faults that were really there."""

from collections.abc import Sequence
from dataclasses import dataclass

from lemon.sim.faults import Fault

HOURS_PER_MONTH = 30 * 24


@dataclass(frozen=True, slots=True)
class Alarm:
    machine_id: int
    time: float


@dataclass(frozen=True)
class Score:
    detection_hours: list[float | None]  # one per fault, None if missed
    false_alarms: int
    late_alarms: int  # raised after a machine had already recovered
    healthy_hours: float  # machine-hours in which an alarm would be false

    @property
    def missed(self) -> int:
        return self.detection_hours.count(None)

    @property
    def false_alarms_per_1000_machine_months(self) -> float:
        return self.false_alarms / self.healthy_hours * HOURS_PER_MONTH * 1000

    def detection_quantile(self, q: float) -> float | None:
        """Hours by which a share q of all faults was detected.

        Missed faults count as taking forever, so missing more never looks faster.
        """
        if not self.detection_hours:
            return None
        ordered = sorted(float("inf") if h is None else h for h in self.detection_hours)
        # The smallest value with at least a share q of faults at or below it.
        index = next(i for i in range(len(ordered)) if (i + 1) / len(ordered) >= q)
        return None if ordered[index] == float("inf") else ordered[index]


def score_alarms(alarms: list[Alarm], faults: list[Fault], machines: int, hours: float) -> Score:
    """Alarms must be in time order, with at most one fault per machine."""
    fault_on = {f.machine_id: f for f in faults}
    detected: dict[int, float] = {}
    false_alarms = late_alarms = 0
    for alarm in alarms:
        fault = fault_on.get(alarm.machine_id)
        if fault is None or alarm.time < fault.start:
            false_alarms += 1
        elif alarm.time >= fault.end:
            late_alarms += 1
        else:
            detected.setdefault(alarm.machine_id, alarm.time - fault.start)
    return Score(
        detection_hours=[detected.get(f.machine_id) for f in faults],
        false_alarms=false_alarms,
        late_alarms=late_alarms,
        healthy_hours=(machines - len(faults)) * hours + sum(f.start for f in faults),
    )


def pool(scores: Sequence[Score]) -> Score:
    """Combine several runs into one score."""
    return Score(
        detection_hours=[h for s in scores for h in s.detection_hours],
        false_alarms=sum(s.false_alarms for s in scores),
        late_alarms=sum(s.late_alarms for s in scores),
        healthy_hours=sum(s.healthy_hours for s in scores),
    )
