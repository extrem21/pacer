"""Runs the scheduler on real containers and times how long it takes to find a slow one.

Jobs really run, and real cgroup limits slow one container down. The detector,
placement and quarantine code is exactly what the simulator uses. One second here
stands for one hour in the simulator.
"""

import argparse
import json
import math
import platform
import statistics
import subprocess
import time
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from lemon.baseline import Baseline
from lemon.controller import Controller
from lemon.detector import DetectorConfig, SuspicionDetector
from lemon.model import Job, JobRecord, Machine, Outcome
from lemon.placement import NormalPlacement, SwapConfig, SwapPlacement
from lemon.quarantine import Quarantine, QuarantineConfig
from lemon.sim.config import JOB_TYPES
from real.faults import COMPOSE, Fault, disk_of, heal, inject
from real.fleet import Fleet, Stalls

MACHINES = 8
SLICES_PER_UNIT = 100  # a job of typical length 1.0 does this many slices of work
WAITING = 30  # jobs kept in the queue
SETTLE = 10.0  # healthy seconds before each fault
LIMIT = 120.0  # seconds before a fault counts as missed
URGENT_SHARE = 0.05
# Healthy containers were measured to differ by up to 7%. Looking for a 20% slowdown
# puts the break-even point at about 9.5%, above those harmless differences.
DETECTOR = DetectorConfig(slowdown=0.20)
QUARANTINE = QuarantineConfig(hours=20 / 3600)
RESULTS = Path("results")
EVIDENCE_COLUMNS = "phase,trial_id,job_type,machine_id,started,ended,slowed,x,sigma,score"


@dataclass(frozen=True)
class Trial:
    trial_id: int
    version: str
    fault: str
    machine_id: int
    seconds: float | None  # from fault to flag, None if missed
    jobs: int  # jobs the slow machine finished in that time
    false_alarms: int
    total_seconds: float  # length of the whole trial
    slow_stalls: Stalls  # on the slow machine, while the fault was active
    other_stalls: Stalls  # on all the others together


def make_jobs(seed: int) -> Iterator[tuple[Job, int]]:
    """An endless list of jobs with the amount of work in each.

    Steady types always do the same work, so only the machine changes their runtime.
    The others do a varying amount, as if their input size changed.
    """
    rng = np.random.default_rng(seed)
    shares = [t.share for t in JOB_TYPES]
    job_id = 0
    while True:
        kind = JOB_TYPES[int(rng.choice(len(JOB_TYPES), p=shares))]
        size = 1.0 if kind.sigma < 0.10 else float(np.exp(kind.sigma * rng.standard_normal()))
        urgent = bool(rng.random() < URGENT_SHARE)
        job = Job(job_id, kind.name, submitted_at=0.0, time_limit=float("inf"), urgent=urgent)
        yield job, max(1, round(kind.typical_hours * size * SLICES_PER_UNIT))
        job_id += 1


def warm_up_done(baseline: Baseline) -> bool:
    return all(
        baseline.normal(t.name, "container", excluding=m) is not None
        for t in JOB_TYPES
        for m in range(MACHINES)
    )


class Experiment:
    def __init__(self, fleet: Fleet) -> None:
        self.fleet = fleet
        self.baseline = Baseline()  # kept across trials, as a real scheduler would
        self.disk = ""
        self.trials: list[Trial] = []
        self.thresholds: dict[str, float] = {}
        self.rows: list[str] = []  # job records, ready for the database
        self.evidence = [EVIDENCE_COLUMNS]  # every job of the session, for later study

    def calibrate(self, version: str, seed: int, seconds: float) -> None:
        """Set a threshold just above anything a healthy machine reaches."""
        self.thresholds[version] = float("inf")  # so that nothing is flagged meanwhile
        self.thresholds[version] = self.run(version, None, 0, seed, seconds)
        print(f"{version}: highest healthy score {self.thresholds[version]:.2f}", flush=True)

    def run(self, version: str, fault: Fault | None, slow: int, seed: int, seconds: float) -> float:
        """One trial, or a healthy run if there is no fault. Returns the highest score seen."""
        fleet = self.fleet
        config = SwapConfig()
        threshold = self.thresholds.get(version, float("inf"))
        detector = SuspicionDetector(self.baseline, replace(DETECTOR, threshold=threshold))
        highest = 0.0
        policy = (
            SwapPlacement(detector.score, self.baseline.sigma, config)
            if version == "with placement"
            else NormalPlacement()
        )
        quarantine = Quarantine(MACHINES, QUARANTINE)
        brain = Controller(self.baseline, detector, policy, quarantine, config)

        jobs = make_jobs(seed)
        machines = [Machine(i, "container") for i in range(MACHINES)]
        idle = OrderedDict((m.id, m) for m in machines)
        urgent: OrderedDict[int, Job] = OrderedDict()
        normal: OrderedDict[int, Job] = OrderedDict()
        slices: dict[int, int] = {}
        running: dict[int, tuple[Job, float]] = {}  # machine id -> job and start time
        returns: list[tuple[float, int]] = []  # when each quarantined machine comes back
        trial_id = len(self.trials)
        first_row = len(self.rows)
        injected_at: float | None = None
        found_after: float | None = None
        jobs_since = 0
        fleet.reset_stalls()
        begin = time.monotonic()

        while True:
            now = time.monotonic() - begin
            if version == "warm up":
                stop = warm_up_done(self.baseline)
            elif fault is None:
                stop = now > seconds
            else:
                if injected_at is None and now > SETTLE:
                    inject(fault, fleet.names[slow], self.disk)
                    fleet.reset_stalls()
                    injected_at = now = time.monotonic() - begin
                stop = found_after is not None or (
                    injected_at is not None and now > injected_at + seconds
                )
            if stop:
                break

            for back_at, machine_id in list(returns):
                if now >= back_at:
                    returns.remove((back_at, machine_id))
                    brain.machine_returned(machine_id)
                    idle[machine_id] = machines[machine_id]
            while len(urgent) + len(normal) < WAITING:
                job, slices[job.id] = next(jobs)
                (urgent if job.urgent else normal)[job.id] = job
            while idle and (placement := brain.choose(idle, urgent, normal)) is not None:
                idle.pop(placement.machine_id)
                queue = urgent if placement.job_id in urgent else normal
                job = queue.pop(placement.job_id)
                running[placement.machine_id] = (job, time.monotonic() - begin)
                fleet.run(placement.machine_id, job.id, slices.pop(job.id))

            for done in fleet.poll(0.05):
                job, started = running.pop(done.machine_id)
                assert job.id == done.job_id
                ended = started + done.seconds
                self.rows.append(
                    f"{trial_id},{job.id},{job.job_type},{done.machine_id},{started},{ended}"
                )
                record = JobRecord(
                    job_id=job.id,
                    job_type=job.job_type,
                    machine_id=done.machine_id,
                    hardware="container",
                    started_at=started / 3600,
                    ended_at=ended / 3600,
                    outcome=Outcome.FINISHED,
                )
                usual = self.baseline.normal(job.job_type, "container", excluding=done.machine_id)
                x = "" if usual is None else math.log(record.duration) - usual.log_runtime
                flags = len(brain.flags)
                hold = brain.job_ended(record)
                slowed = injected_at is not None and done.machine_id == slow
                self.evidence.append(
                    f"{version},{trial_id},{job.job_type},{done.machine_id},{begin + started},"
                    f"{begin + ended},{int(slowed)},{x},{usual.sigma if usual else ''},"
                    f"{detector.score(done.machine_id)}"
                )
                highest = max(highest, detector.score(done.machine_id))
                if injected_at is not None and done.machine_id == slow:
                    jobs_since += 1
                    if len(brain.flags) > flags:
                        found_after = time.monotonic() - begin - injected_at
                        break
                if hold is None:
                    idle[done.machine_id] = machines[done.machine_id]
                else:
                    returns.append((time.monotonic() - begin + hold * 3600, done.machine_id))

        stalls = dict(fleet.stalls)
        total_seconds = time.monotonic() - begin
        if fault is not None:
            heal(fleet.names[slow], self.disk)
        # Let running jobs finish, so the next trial starts with every machine free.
        while running:
            for done in fleet.poll(0.2):
                running.pop(done.machine_id, None)
        if fault is None:
            del self.rows[first_row:]  # keep only the trials
            return highest

        others = [s for i, s in stalls.items() if i != slow]
        total = Stalls(*(sum(v) for v in zip(*(asdict(s).values() for s in others), strict=True)))
        trial = Trial(
            trial_id=trial_id,
            version=version,
            fault=fault.value,
            machine_id=slow,
            seconds=found_after,
            jobs=jobs_since,
            false_alarms=len(brain.flags) - (found_after is not None),
            total_seconds=total_seconds,
            slow_stalls=stalls[slow],
            other_stalls=total,
        )
        self.trials.append(trial)
        shown = "missed" if found_after is None else f"found after {found_after:.1f} s"
        print(
            f"{trial_id:3} {trial.fault:5} {version:15} machine {slow}: {shown}, "
            f"{jobs_since} jobs, {trial.false_alarms} false alarms",
            flush=True,
        )
        return highest


def save_to_database(experiment: Experiment) -> int:
    """Load everything into PostgreSQL. Returns how many job records it then holds."""
    psql = [*COMPOSE, "exec", "-T", "db", "psql", "-qAt", "-U", "pacer", "-v", "ON_ERROR_STOP=1"]
    trials = "\n".join(
        f"{t.trial_id},{t.version},{t.fault},{t.machine_id},{SETTLE},"
        f"{'' if t.seconds is None else SETTLE + t.seconds},{t.false_alarms}"
        for t in experiment.trials
    )
    for table, rows in (("trial", trials), ("job_record", "\n".join(experiment.rows))):
        command = [*psql, "-c", f"COPY {table} FROM STDIN WITH (FORMAT csv)"]
        subprocess.run(command, input=rows + "\n", check=True, text=True)
    count = [*psql, "-c", "SELECT count(*) FROM job_record"]
    return int(subprocess.run(count, check=True, capture_output=True, text=True).stdout)


def share(stalls: Stalls, resource: str) -> float:
    return getattr(stalls, resource) / max(1, stalls.interval)


def report(experiment: Experiment, records: int, args: argparse.Namespace) -> str:
    trials = experiment.trials
    versions = tuple(experiment.thresholds)
    lines = [
        "# Real container run",
        "",
        f"- {MACHINES} containers with half a core each, on {platform.machine()} "
        f"{platform.system()} with Docker. {records} jobs really ran.",
        f"- Each fault makes one container's jobs about 25% longer. {args.repeats} faults per row. "
        "Both versions faced the same machines and job lists.",
        f"- The detector looks for a {DETECTOR.slowdown:.0%} slowdown. Each threshold is the "
        f"highest score a healthy machine reached in {args.healthy:.0f} seconds: "
        + ", ".join(f"{v} {t:.2f}" for v, t in experiment.thresholds.items())
        + ".",
        f"- A fault not found within {LIMIT:.0f} seconds counts as missed.",
        "",
        "| Fault | Version | Median time | Slowest | Median jobs | Missed "
        "| False alarms (per fleet-minute) |",
        "|---|---|---|---|---|---|---|",
    ]
    for fault in [f.value for f in Fault]:
        for version in versions:
            rows = [t for t in trials if t.fault == fault and t.version == version]
            times = [LIMIT if t.seconds is None else t.seconds for t in rows]
            alarms = sum(t.false_alarms for t in rows)
            minutes = sum(t.total_seconds for t in rows) / 60
            missed = sum(t.seconds is None for t in rows)
            slowest = "missed" if missed else f"{max(times):.1f} s"
            lines.append(
                f"| {fault} | {version} | {statistics.median(times):.1f} s | {slowest} "
                f"| {statistics.median(t.jobs for t in rows):.0f} | {missed} of {len(rows)} "
                f"| {alarms} ({alarms / minutes:.2f}) |"
            )
    lines += [
        "",
        "## What the agent saw",
        "",
        "Share of time in which work was stalled, while the fault was active (medians).",
        "",
        "| Fault | Machine | CPU | Memory | Disk |",
        "|---|---|---|---|---|",
    ]
    for fault in [f.value for f in Fault]:
        for who in ("slow", "other"):
            seen = [getattr(t, f"{who}_stalls") for t in trials if t.fault == fault]
            cells = [
                f"{statistics.median(share(s, r) for s in seen):.1%}"
                for r in ("cpu", "memory", "io")
            ]
            lines.append(f"| {fault} | {who} | {' | '.join(cells)} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=10, help="faults per kind and version")
    parser.add_argument(
        "--healthy", type=float, default=300, help="calibration seconds per version"
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--name", default="real", help="what to call the result files")
    args = parser.parse_args()
    print(f"config  {args}, {DETECTOR}")

    fleet = Fleet()
    fleet.wait_for_machines(MACHINES)
    experiment = Experiment(fleet)
    experiment.run("warm up", None, 0, seed=args.seed, seconds=0)
    experiment.disk = disk_of(fleet.names[0])
    print("warmed up", flush=True)

    versions = ["watch only", "with placement"]
    for version in versions:
        experiment.calibrate(version, seed=args.seed + 1, seconds=args.healthy)
    order = np.random.default_rng(args.seed).permutation(MACHINES)
    for repeat in range(args.repeats):
        for kind, fault in enumerate(Fault):
            slow = int(order[(repeat + kind) % MACHINES])
            # Taking turns to go first cancels out any drift in the laptop's speed.
            for version in versions if repeat % 2 == 0 else versions[::-1]:
                seed = args.seed + 100 + 10 * repeat + kind
                experiment.run(version, fault, slow, seed=seed, seconds=LIMIT)

    RESULTS.mkdir(exist_ok=True)
    # Saved first and as a file, because the database goes away with the containers.
    (RESULTS / f"{args.name}_evidence.csv").write_text("\n".join(experiment.evidence) + "\n")
    records = save_to_database(experiment)
    text = report(experiment, records, args)
    (RESULTS / f"{args.name}.md").write_text(text)
    saved = {
        "args": vars(args),
        "detector": asdict(DETECTOR),
        "thresholds": experiment.thresholds,
        "trials": [asdict(t) for t in experiment.trials],
    }
    (RESULTS / f"{args.name}.json").write_text(json.dumps(saved, indent=1) + "\n")
    print(text)


if __name__ == "__main__":
    main()
