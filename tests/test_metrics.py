import pytest

from lemon.eval.metrics import Alarm, Score, score_alarms
from lemon.sim.faults import Fault, FaultKind


def test_alarms_are_sorted_into_detected_false_late_and_missed() -> None:
    faults = [
        Fault(0, FaultKind.SUDDEN, start=100, slowdown=0.2),
        Fault(1, FaultKind.RECOVERING, start=100, slowdown=0.2, span=50),
    ]
    alarms = [
        Alarm(0, 90),  # before its fault: false
        Alarm(5, 95),  # healthy machine: false
        Alarm(0, 130),  # detected after 30 h
        Alarm(0, 140),  # already detected
        Alarm(1, 160),  # after recovery: late, and the fault is missed
    ]
    score = score_alarms(alarms, faults, machines=10, hours=720)
    assert score.detection_hours == [30, None]
    assert (score.false_alarms, score.late_alarms, score.missed) == (2, 1, 1)
    assert score.healthy_hours == 8 * 720 + 200


def test_missed_faults_count_as_never_detected() -> None:
    score = Score([10.0, None, 20.0, None], 0, 0, 1.0)
    assert score.detection_quantile(0.5) == 20.0
    assert score.detection_quantile(0.9) is None


def test_false_alarm_rate_units() -> None:
    # One alarm in 1,000 machines over one month.
    score = Score([], 1, 0, 1000 * 720)
    assert score.false_alarms_per_1000_machine_months == pytest.approx(1.0)
