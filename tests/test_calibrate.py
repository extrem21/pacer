import pytest

from lemon.eval.calibrate import SETTINGS, threshold_for_rate
from lemon.eval.metrics import Score, pool


def test_threshold_is_interpolated_on_a_log_scale() -> None:
    assert threshold_for_rate([1, 2, 3], [1000, 100, 1], 10) == pytest.approx(2.5)


def test_a_target_outside_the_grid_is_an_error() -> None:
    with pytest.raises(ValueError, match="outside the grid"):
        threshold_for_rate([1, 2], [50, 20], 10)


def test_pooling_adds_runs_together() -> None:
    total = pool([Score([1.0], 2, 1, 100.0), Score([None], 3, 0, 50.0)])
    assert total == Score([1.0, None], 5, 1, 150.0)


def test_settings_keep_a_full_job_mix_with_the_share_asked_for() -> None:
    for setting in SETTINGS:
        kinds = setting.config(seed=1).job_types
        assert sum(t.share for t in kinds) == pytest.approx(1)
        steady = sum(t.share for t in kinds if t.sigma < 0.1)
        assert steady == pytest.approx(setting.predictable)
