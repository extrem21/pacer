from lemon.baseline import MIN_SAMPLES, Baseline
from lemon.model import JobRecord, Outcome
from lemon.threshold import ThresholdDetector


def run(hours: float, machine: int = 0) -> JobRecord:
    return JobRecord(0, "etl", machine, "gen1", 0.0, hours, Outcome.FINISHED)


def trained() -> ThresholdDetector:
    baseline = Baseline()
    for _ in range(MIN_SAMPLES):
        baseline.add(run(1.0, machine=1))
    return ThresholdDetector(baseline, jobs=3, limit=0.1)


def test_flags_once_the_window_is_full_and_slow_then_starts_afresh() -> None:
    detector = trained()
    assert [detector.observe(run(1.2)) for _ in range(6)] == [False, False, True] * 2


def test_normal_runs_raise_nothing() -> None:
    detector = trained()
    assert not any(detector.observe(run(1.0)) for _ in range(20))
