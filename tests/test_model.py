import pytest

from lemon.model import JobRecord, Outcome


def record(started_at: float, ended_at: float) -> JobRecord:
    return JobRecord(
        job_id=1,
        job_type="nightly",
        machine_id=7,
        hardware="gen1",
        started_at=started_at,
        ended_at=ended_at,
        outcome=Outcome.FINISHED,
    )


def test_duration_is_time_on_the_machine() -> None:
    assert record(started_at=2.0, ended_at=2.75).duration == 0.75


@pytest.mark.parametrize("ended_at", [2.0, 1.0, float("nan")])
def test_a_run_must_take_positive_time(ended_at: float) -> None:
    with pytest.raises(ValueError, match="must end after it starts"):
        record(started_at=2.0, ended_at=ended_at)
