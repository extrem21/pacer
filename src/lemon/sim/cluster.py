"""The event loop: jobs arrive, wait in one shared queue, run and end."""

import heapq
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from lemon.model import JobRecord, Machine, Outcome, Placement
from lemon.sim.config import SimConfig
from lemon.sim.faults import Fault
from lemon.sim.workload import SimJob


@dataclass(frozen=True, slots=True)
class RunStats:
    placements: list[Placement]
    waits: list[float]  # hours each started job spent queueing
    had_backlog: float  # share of job ends that found another job waiting


def run_cluster(
    config: SimConfig,
    machines: list[Machine],
    jobs: list[SimJob],
    faults: list[Fault],
    on_record: Callable[[JobRecord], None],
) -> RunStats:
    """Run until the configured time, reporting each run as it ends.

    Jobs still running or waiting at that point are never reported.
    """
    hardware_factor = {h.name: h.factor for h in config.hardware}
    fault_on = {f.machine_id: f for f in faults}
    by_id = {m.id: m for m in machines}

    idle = deque(machines)
    urgent: deque[SimJob] = deque()
    normal: deque[SimJob] = deque()
    placements: list[Placement] = []
    waits: list[float] = []
    ends = ends_with_backlog = 0

    # Each entry is (time, sequence number, event). The unique sequence number
    # settles ties, so equal times are always handled in the same order.
    events: list[tuple[float, int, SimJob | JobRecord]] = [
        (j.job.submitted_at, i, j) for i, j in enumerate(jobs)
    ]
    heapq.heapify(events)
    sequence = len(events)

    while events and events[0][0] <= config.hours:
        now, _, event = heapq.heappop(events)
        if isinstance(event, SimJob):
            (urgent if event.job.urgent else normal).append(event)
        else:
            ends += 1
            ends_with_backlog += bool(urgent or normal)
            idle.append(by_id[event.machine_id])
            on_record(event)

        while idle and (urgent or normal):
            machine = idle.popleft()  # the one that has been idle longest
            sim_job = (urgent or normal).popleft()
            job = sim_job.job
            hours = sim_job.true_hours * hardware_factor[machine.hardware]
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
            placements.append(Placement(job.id, machine.id))
            waits.append(now - job.submitted_at)

    return RunStats(placements, waits, ends_with_backlog / ends if ends else 0.0)
