from lemon.quarantine import Quarantine, QuarantineConfig, State


def test_a_machine_goes_out_and_comes_back_in_stages() -> None:
    q = Quarantine(100, QuarantineConfig(probation_jobs=2, hours=48))
    assert q.state(7, score=0.5) is State.HEALTHY
    assert q.state(7, score=1.5) is State.SUSPECT
    assert q.job_ended(7, score=0.0, flagged=True) == 48
    assert q.state(7, score=0.0) is State.QUARANTINED
    q.returned(7)
    assert q.state(7, score=0.0) is State.PROBATION
    assert q.job_ended(7, score=0.0, flagged=False) is None
    assert q.state(7, score=0.0) is State.PROBATION
    q.job_ended(7, score=0.0, flagged=False)
    assert q.state(7, score=0.0) is State.HEALTHY


def test_probation_continues_while_the_score_is_raised() -> None:
    q = Quarantine(100, QuarantineConfig(probation_jobs=1))
    q.job_ended(7, score=0.0, flagged=True)
    q.returned(7)
    q.job_ended(7, score=3.0, flagged=False)
    assert q.on_probation(7)
    assert q.job_ended(7, score=0.0, flagged=True) is not None


def test_past_the_cap_machines_stay_and_an_alert_is_raised() -> None:
    q = Quarantine(100, QuarantineConfig(max_share=0.02))
    held = [q.job_ended(m, score=0.0, flagged=True) is not None for m in range(4)]
    assert held == [True, True, False, False]
    assert q.fleet_alerts == 2
    q.returned(0)
    assert q.job_ended(3, score=0.0, flagged=True) is not None
