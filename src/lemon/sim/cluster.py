"""The event loop: jobs arrive, wait in one shared queue, run and end."""

import heapq
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from lemon.model import Job, JobRecord, Machine, Outcome, Placement
from lemon.placement import Jobs, Machines
from lemon.sim.config import SimConfig
from lemon.sim.faults import Fault
from lemon.sim.workload import SimJob


class Brain(Protocol):
    """What makes the decisions. It is never shown a true runtime or a fault."""

    def job_ended(self, record: JobRecord) -> float | None:
        """Returns how many hours to keep the machine out of service, if any."""
        ...

    def machine_returned(self, machine_id: int) -> None: ...

    def choose(self, idle: Machines, urgent: Jobs, normal: Jobs) -> Placement | None: ...


@dataclass(frozen=True, slots=True)
class RunStats:
    placements: list[Placement]
    waits: list[float]  # hours each started job spent queueing
    urgent_waits: list[float]  # the same, for urgent jobs only
    had_backlog: float  # share of job ends that found another job waiting
    hours_out: float  # machine-hours spent out of service


def run_cluster(
    config: SimConfig,
    machines: list[Machine],
    jobs: list[SimJob],
    faults: list[Fault],
    brain: Brain,
    speeds: Mapping[int, float] | None = None,
) -> RunStats:
    """Run until the configured time, reporting each run as it ends.

    `speeds` holds hidden runtime factors for individual machines, 1 if left out.

    Jobs still running or waiting at that point are never reported.
    """
    hardware_factor = {h.name: h.factor for h in config.hardware}
    fault_on = {f.machine_id: f for f in faults}
    by_id = {m.id: m for m in machines}
    true_hours = {j.job.id: j.true_hours for j in jobs}

    idle: OrderedDict[int, Machine] = OrderedDict((m.id, m) for m in machines)
    urgent: OrderedDict[int, Job] = OrderedDict()
    normal: OrderedDict[int, Job] = OrderedDict()
    placements: list[Placement] = []
    waits: list[float] = []
    urgent_waits: list[float] = []
    ends = ends_with_backlog = 0
    hours_out = 0.0

    # Each entry is (time, sequence number, event): a job arrives, a run ends, or a
    # machine returns to service. The unique sequence number settles ties, so equal
    # times are always handled in the same order.
    events: list[tuple[float, int, Job | JobRecord | Machine]] = [
        (j.job.submitted_at, i, j.job) for i, j in enumerate(jobs)
    ]
    heapq.heapify(events)
    sequence = len(events)

    while events and events[0][0] <= config.hours:
        now, _, event = heapq.heappop(events)
        if isinstance(event, Job):
            (urgent if event.urgent else normal)[event.id] = event
        elif isinstance(event, Machine):
            brain.machine_returned(event.id)
            idle[event.id] = event
        else:
            ends += 1
            ends_with_backlog += bool(urgent or normal)
            machine = by_id[event.machine_id]
            hold = brain.job_ended(event)
            if hold is None:
                idle[machine.id] = machine
            else:
                hours_out += min(hold, config.hours - now)
                heapq.heappush(events, (now + hold, sequence, machine))
                sequence += 1

        while idle and (urgent or normal):
            placement = brain.choose(idle, urgent, normal)
            if placement is None:
                break
            machine = idle.pop(placement.machine_id)
            job = (urgent if placement.job_id in urgent else normal).pop(placement.job_id)
            hours = true_hours[job.id] * hardware_factor[machine.hardware]
            if speeds is not None:
                hours *= speeds[machine.id]
            if machine.id in fault_on:
                # Fixed at the start, so a fault that begins mid-job affects the next one.
                hours *= fault_on[machine.id].factor_at(now)
            timed_out = hours > job.time_limit
            record = JobRecord(
                job_id=job.id,
                job_type=job.job_type,
                machine_id=machine.id,
                hardware=machine.hardware,
                started_at=now,
                ended_at=now + min(hours, job.time_limit),
                outcome=Outcome.TIMED_OUT if timed_out else Outcome.FINISHED,
            )
            heapq.heappush(events, (record.ended_at, sequence, record))
            sequence += 1
            placements.append(placement)
            waits.append(now - job.submitted_at)
            if job.urgent:
                urgent_waits.append(now - job.submitted_at)

    backlog = ends_with_backlog / ends if ends else 0.0
    return RunStats(placements, waits, urgent_waits, backlog, hours_out)
