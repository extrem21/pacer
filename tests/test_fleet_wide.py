"""A release that slows a job type on every machine is no machine's fault."""

import pytest

from lemon.eval.release import count_flags
from lemon.eval.versions import Version


@pytest.mark.parametrize("version", [Version.WATCH, Version.PLACEMENT])
@pytest.mark.parametrize("job_type", ["nightly-report", "index-build", "etl"])
def test_a_fleet_wide_slowdown_blames_no_machine(job_type: str, version: Version) -> None:
    # Higher than a calibrated threshold, so that ordinary false alarms are rare and
    # any flag points at the release.
    assert count_flags(job_type, version, threshold=12.0) == 0
