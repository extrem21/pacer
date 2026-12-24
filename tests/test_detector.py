import math
import statistics

import numpy as np
import pytest

from lemon.baseline import Baseline
from lemon.detector import DetectorConfig, SuspicionDetector, finished_step, timed_out_step
from lemon.model import JobRecord, Outcome

SIGMA = 0.2
D = math.log(1.1)


def run(x: float, machine: int = 0, outcome: Outcome = Outcome.FINISHED) -> JobRecord:
    """A run whose log runtime is x, on job types that normally take 1 hour."""
    return JobRecord(0, "etl", machine, "gen1", 0.0, math.exp(x), outcome)


def trained(config: DetectorConfig, sigma: float = SIGMA) -> SuspicionDetector:
    """A detector whose baseline has learned a median of 1 hour and the given spread."""
    rng = np.random.default_rng(0)
    baseline = Baseline()
    for x in rng.standard_normal(500):
        baseline.add(run(sigma * float(x), machine=1))
    return SuspicionDetector(baseline, config)


@pytest.mark.parametrize(("true_slowdown", "sign"), [(D, 1), (0.0, -1)])
def test_average_step_matches_theory(true_slowdown: float, sign: int) -> None:
    rng = np.random.default_rng(1)
    xs = true_slowdown + SIGMA * rng.standard_normal(200_000)
    mean = statistics.fmean(finished_step(float(x), D, SIGMA) for x in xs)
    assert mean == pytest.approx(sign * D**2 / (2 * SIGMA**2), rel=0.05)


def test_predictable_jobs_give_more_evidence() -> None:
    # The gain grows with one over sigma squared.
    assert finished_step(D, D, 0.06) / finished_step(D, D, 0.35) == pytest.approx(
        (0.35 / 0.06) ** 2
    )


def test_timeout_step_matches_simulated_frequencies() -> None:
    c = 0.3
    rng = np.random.default_rng(2)
    noise = SIGMA * rng.standard_normal(1_000_000)
    expected = math.log(np.mean(noise + D > c) / np.mean(noise > c))
    assert timed_out_step(c, D, SIGMA) == pytest.approx(expected, abs=0.02)


def test_timeout_step_survives_extreme_deviations() -> None:
    steps = [timed_out_step(c, D, 0.03) for c in (-5.0, 0.0, 0.85, 0.95, 1.05, 5.0, 50.0)]
    assert all(math.isfinite(s) and s >= 0 for s in steps)
    assert steps == sorted(steps)


def test_a_timeout_is_stronger_evidence_than_finishing_at_the_same_moment() -> None:
    assert timed_out_step(0.3, D, SIGMA) > finished_step(0.3, D, SIGMA)


def test_score_stays_at_zero_through_a_healthy_past() -> None:
    detector = trained(DetectorConfig())
    for _ in range(50):
        detector.observe(run(-0.1))
    assert detector.score(0) == 0
    detector.observe(run(0.3))
    assert detector.score(0) > 0


def test_flag_resets_the_score_and_leaves_other_machines_alone() -> None:
    detector = trained(DetectorConfig(threshold=2.0))
    detector.observe(run(0.3, machine=5))
    other = detector.score(5)
    flags = [detector.observe(run(0.5)) for _ in range(3)]
    assert True in flags
    assert flags.index(True) > 0
    assert detector.score(5) == other > 0


def test_one_job_cannot_move_the_score_past_the_cap() -> None:
    config = DetectorConfig(max_step=3.0)
    detector = trained(config)
    detector.observe(run(100.0))
    assert detector.score(0) == 3.0
    detector.observe(run(5.0, outcome=Outcome.TIMED_OUT))
    assert detector.score(0) == 6.0


def test_a_near_constant_job_type_is_held_to_the_minimum_spread() -> None:
    config = DetectorConfig(max_step=1000.0, threshold=1000.0)
    detector = trained(config, sigma=0.0001)
    detector.observe(run(0.1))
    assert detector.score(0) == pytest.approx(finished_step(0.1, D, config.min_sigma), rel=0.01)


def test_cancelled_runs_say_nothing() -> None:
    detector = trained(DetectorConfig())
    detector.observe(run(3.0, outcome=Outcome.CANCELLED))
    assert detector.score(0) == 0
