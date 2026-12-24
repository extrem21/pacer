"""Generates the machines and every job before the run starts.

Fixing each job's luck in advance means it is equally lucky on any machine, so
two schedulers given the same seed face exactly the same work.
"""

import math
from dataclasses import dataclass

import numpy as np

from lemon.model import Job, Machine
from lemon.sim.config import SimConfig


@dataclass(frozen=True, slots=True)
class SimJob:
    job: Job
    true_hours: float  # hidden: runtime on a healthy reference machine


def make_machines(config: SimConfig) -> list[Machine]:
    """Split the fleet by hardware share, giving any rounding remainder to the last kind."""
    names: list[str] = []
    for hardware in config.hardware[:-1]:
        names += [hardware.name] * round(hardware.share * config.machines)
    names += [config.hardware[-1].name] * (config.machines - len(names))
    return [Machine(i, name) for i, name in enumerate(names)]


def make_speeds(
    config: SimConfig, machines: list[Machine], speeds: np.random.Generator
) -> dict[int, float]:
    """Runtime on each healthy machine, relative to others with the same hardware."""
    luck = speeds.standard_normal(len(machines))
    return {
        m.id: math.exp(config.machine_spread * float(z))
        for m, z in zip(machines, luck, strict=True)
    }


def add_outliers(
    config: SimConfig, jobs: list[SimJob], outliers: np.random.Generator
) -> list[SimJob]:
    """Make a random share of runs much longer, whichever machine they land on."""
    chosen = outliers.random(len(jobs)) < config.outlier_share
    extra = outliers.exponential(config.outlier_scale, len(jobs))
    return [
        SimJob(j.job, j.true_hours * math.exp(float(e))) if hit else j
        for j, hit, e in zip(jobs, chosen, extra, strict=True)
    ]


def arrivals_per_hour(config: SimConfig, machines: list[Machine]) -> float:
    factor = {h.name: h.factor for h in config.hardware}
    capacity = sum(1 / factor[m.hardware] for m in machines)  # reference hours of work per hour
    # The mean of a log-normal is its median times exp(sigma^2 / 2).
    mean_hours = sum(t.share * t.typical_hours * math.exp(t.sigma**2 / 2) for t in config.job_types)
    # An exponential extra log runtime with mean s multiplies the average runtime by 1 / (1 - s).
    # Ignoring the time limit here makes the true load slightly lower than asked for.
    mean_hours *= 1 + config.outlier_share * (1 / (1 - config.outlier_scale) - 1)
    return config.load * capacity / mean_hours


def make_workload(
    config: SimConfig,
    machines: list[Machine],
    workload: np.random.Generator,
    noise: np.random.Generator,
) -> list[SimJob]:
    # Given their number, the arrival times of a Poisson process are uniform.
    count = int(workload.poisson(arrivals_per_hour(config, machines) * config.hours))
    times = np.sort(workload.uniform(0, config.hours, count))
    kinds = workload.choice(len(config.job_types), count, p=[t.share for t in config.job_types])
    urgent = workload.random(count) < config.urgent_share
    luck = noise.standard_normal(count)

    jobs: list[SimJob] = []
    for i in range(count):
        kind = config.job_types[int(kinds[i])]
        job = Job(
            id=i,
            job_type=kind.name,
            submitted_at=float(times[i]),
            time_limit=kind.typical_hours * config.time_limit_factor,
            urgent=bool(urgent[i]),
        )
        jobs.append(SimJob(job, kind.typical_hours * math.exp(kind.sigma * float(luck[i]))))
    return jobs
