"""The versions being compared, each with one threshold to calibrate."""

from dataclasses import dataclass
from enum import Enum

from lemon.baseline import Baseline
from lemon.controller import Controller
from lemon.detector import DetectorConfig, SuspicionDetector
from lemon.placement import NormalPlacement, SwapConfig, SwapPlacement
from lemon.quarantine import Quarantine, QuarantineConfig
from lemon.threshold import ThresholdDetector

# Averages over 25, 50, 100 and 200 jobs were tried on calibration seeds, and 100
# detected faults soonest at an equal false-alarm rate.
SIMPLE_JOBS = 100


class Version(Enum):
    SIMPLE = "simple threshold"
    WATCH = "watch only"
    PLACEMENT = "with placement"


@dataclass(frozen=True)
class Built:
    controller: Controller
    quarantine: Quarantine
    swap: SwapPlacement | None


def build(
    version: Version, threshold: float, machines: int, baseline: Baseline | None = None
) -> Built:
    """Everything but the detector and the placement policy is the same for all."""
    baseline = baseline or Baseline()
    config = SwapConfig()
    if version is Version.SIMPLE:
        detector = ThresholdDetector(baseline, SIMPLE_JOBS, threshold)
    else:
        detector = SuspicionDetector(baseline, DetectorConfig(threshold=threshold))
    swap = None
    if version is Version.PLACEMENT:
        swap = SwapPlacement(detector.score, baseline.sigma, config)
    quarantine = Quarantine(machines, QuarantineConfig())
    controller = Controller(baseline, detector, swap or NormalPlacement(), quarantine, config)
    return Built(controller, quarantine, swap)
