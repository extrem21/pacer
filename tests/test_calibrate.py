import pytest

from lemon.eval.calibrate import SETTINGS, next_threshold, threshold_for_rate
from lemon.eval.metrics import Score, pool


def test_threshold_is_interpolated_on_a_log_scale() -> None:
    assert threshold_for_rate({1: 1000, 2: 100, 3: 1}, 10) == pytest.approx(2.5)


def test_an_unsurrounded_target_is_an_error() -> None:
    with pytest.raises(ValueError, match="not surrounded"):
        threshold_for_rate({1: 50, 2: 20}, 10)


def test_pooling_adds_runs_together() -> None:
    total = pool([Score([1.0], 2, 1, 100.0), Score([None], 3, 0, 50.0)])
    assert total == Score([1.0, None], 5, 1, 150.0)


def test_settings_keep_a_full_job_mix_with_the_share_asked_for() -> None:
    for setting in SETTINGS:
        kinds = setting.config(seed=1).job_types
        assert sum(t.share for t in kinds) == pytest.approx(1)
        steady = sum(t.share for t in kinds if t.sigma < 0.1)
        assert steady == pytest.approx(setting.predictable)


def test_the_search_steps_towards_the_target_until_it_is_surrounded() -> None:
    assert next_threshold({8: 9.0, 9: 3.0}, 10) == 7
    assert next_threshold({8: 90.0, 9: 30.0}, 10) == 10
    assert next_threshold({8: 20.0, 9: 5.0}, 10) is None
