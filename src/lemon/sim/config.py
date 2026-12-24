"""Settings for one simulated run."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class JobType:
    name: str
    typical_hours: float  # median runtime on the reference hardware
    sigma: float  # true spread of the log runtime
    share: float  # share of all jobs


@dataclass(frozen=True)
class Hardware:
    name: str
    factor: float  # runtime relative to the reference hardware
    share: float  # share of all machines


JOB_TYPES = (
    JobType("nightly-report", 0.7, 0.06, 0.10),
    JobType("index-build", 1.2, 0.06, 0.05),
    JobType("etl", 0.5, 0.20, 0.25),
    JobType("simulation", 1.0, 0.30, 0.25),
    JobType("training", 2.0, 0.35, 0.20),
    JobType("adhoc", 0.8, 0.50, 0.15),
)
HARDWARE = (Hardware("gen1", 1.0, 0.7), Hardware("gen2", 1.25, 0.3))


@dataclass(frozen=True)
class SimConfig:
    seed: int = 1
    machines: int = 200
    days: float = 30
    load: float = 0.98  # work arriving, as a share of what healthy machines can do
    urgent_share: float = 0.05
    time_limit_factor: float = 4.0  # killed after this many typical runtimes
    faulty_machines: int = 4
    slowdown: float = 0.10
    warmup_days: float = 5  # no fault starts before this
    # How messy the cluster is. Zero means tidy.
    machine_spread: float = 0.0  # lasting speed differences between healthy machines
    outlier_share: float = 0.0  # runs that take far longer for no lasting reason
    outlier_scale: float = 0.46  # average extra log runtime of those runs
    job_types: tuple[JobType, ...] = JOB_TYPES
    hardware: tuple[Hardware, ...] = HARDWARE

    @property
    def hours(self) -> float:
        return self.days * 24


def with_predictable_share(config: SimConfig, share: float) -> SimConfig:
    """Make steady job types this share of all jobs, keeping the mix within each group."""
    steady = sum(t.share for t in config.job_types if t.sigma < 0.10)
    return replace(
        config,
        job_types=tuple(
            replace(
                t,
                share=t.share * (share / steady if t.sigma < 0.10 else (1 - share) / (1 - steady)),
            )
            for t in config.job_types
        ),
    )
