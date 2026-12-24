import math

import numpy as np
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


def test_spread_is_learned_and_ignores_outliers() -> None:
    rng = np.random.default_rng(0)
    baseline = Baseline()
    for i, z in enumerate(rng.standard_normal(500)):
        baseline.add(run(100.0 if i % 25 == 0 else math.exp(0.2 * float(z)), machine=1))
    normal = baseline.normal("etl", "gen1", excluding=0)
    assert normal is not None
    assert normal.sigma == pytest.approx(0.2, rel=0.15)


def test_a_release_moves_the_median_and_widens_the_spread_only_while_mixed() -> None:
    rng = np.random.default_rng(0)
    baseline = Baseline()
    sigmas: dict[int, float] = {}
    for i, z in enumerate(rng.standard_normal(540)):
        shift = 0.2 if i >= 500 else 0.0
        baseline.add(run(math.exp(shift + 0.05 * float(z)), machine=1))
        normal = baseline.normal("etl", "gen1", excluding=0)
        if normal is not None:
            sigmas[i] = normal.sigma
    final = baseline.normal("etl", "gen1", excluding=0)
    assert final is not None
    assert final.log_runtime == pytest.approx(0.2, abs=0.03)
    assert sigmas[499] == pytest.approx(0.05, rel=0.3)
    assert sigmas[515] > 0.07
    assert sigmas[539] == pytest.approx(0.05, rel=0.4)


def test_matches_a_plain_calculation() -> None:
    """The fast version against the definition, on runs from a few machines."""
    rng = np.random.default_rng(3)
    baseline = Baseline(window=60, recent=30)
    runs: list[tuple[int, float]] = []
    for z in rng.standard_normal(300):
        machine, x = int(rng.integers(0, 6)), 0.3 * float(z)
        baseline.add(run(math.exp(x), machine=machine))
        runs.append((machine, x))
        others = [v for m, v in runs[-60:] if m != 0]
        normal = baseline.normal("etl", "gen1", excluding=0)
        if len(others) < MIN_SAMPLES:
            assert normal is None
            continue
        recent = np.sort(others[-30:])
        mad = np.median(np.abs(np.array(others) - np.median(others)))
        assert normal is not None
        assert normal.log_runtime == pytest.approx(float(np.median(recent)))
        assert normal.sigma == pytest.approx(
            max(1.4826 * float(mad), float(recent[-4] - recent[3]) / 2.563)
        )
        assert baseline.sigma("etl", "gen1") == normal.sigma
