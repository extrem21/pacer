import math

import pytest

from lemon.baseline import MIN_SAMPLES, Baseline
from lemon.model import JobRecord, Outcome


def run(
    hours: float, machine: int = 0, hardware: str = "gen1", outcome: Outcome = Outcome.FINISHED
) -> JobRecord:
    return JobRecord(0, "etl", machine, hardware, 0.0, hours, outcome)


def test_too_few_samples_gives_no_answer() -> None:
    baseline = Baseline()
    for _ in range(MIN_SAMPLES - 1):
        baseline.add(run(1.0, machine=1))
    assert baseline.deviation(run(1.0)) is None
    baseline.add(run(1.0, machine=1))
    assert baseline.deviation(run(1.1)) == pytest.approx(math.log(1.1))


def test_a_machine_is_not_compared_with_itself() -> None:
    baseline = Baseline()
    for _ in range(MIN_SAMPLES):
        baseline.add(run(1.0, machine=1))
    for _ in range(MIN_SAMPLES * 5):
        baseline.add(run(2.0, machine=0))
    assert baseline.deviation(run(2.0, machine=0)) == pytest.approx(math.log(2))


def test_hardware_is_kept_apart() -> None:
    baseline = Baseline()
    for _ in range(MIN_SAMPLES):
        baseline.add(run(1.0, machine=1, hardware="gen1"))
        baseline.add(run(1.25, machine=2, hardware="gen2"))
    assert baseline.deviation(run(1.25, hardware="gen2")) == pytest.approx(0)


def test_old_runs_are_forgotten() -> None:
    baseline = Baseline(window=40)
    for hours in [1.0] * 40 + [3.0] * 40:
        baseline.add(run(hours, machine=1))
    assert baseline.deviation(run(3.0)) == pytest.approx(0)


def test_cancelled_runs_are_ignored() -> None:
    baseline = Baseline()
    for _ in range(MIN_SAMPLES):
        baseline.add(run(1.0, machine=1, outcome=Outcome.CANCELLED))
    assert baseline.deviation(run(1.0)) is None
