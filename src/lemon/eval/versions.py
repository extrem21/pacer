"""The detector versions being compared, each with one threshold to calibrate."""

import math
from dataclasses import dataclass

from lemon.baseline import Baseline
from lemon.detector import DetectorConfig, SuspicionDetector
from lemon.eval.replay import Detector
from lemon.threshold import ThresholdDetector


@dataclass(frozen=True)
class SimpleThreshold:
    jobs: int  # length of the moving average

    @property
    def name(self) -> str:
        return f"simple threshold, last {self.jobs} jobs"

    @property
    def grid(self) -> list[float]:
        # The noise in an average shrinks with the square root of its length.
        return [round(k * 0.1 / math.sqrt(self.jobs), 5) for k in range(6, 20)]

    def build(self, baseline: Baseline, threshold: float) -> Detector:
        return ThresholdDetector(baseline, self.jobs, threshold)


@dataclass(frozen=True)
class WatchOnly:
    name: str = "suspicion score, watch only"

    @property
    def grid(self) -> list[float]:
        return [k / 2 for k in range(12, 31)]

    def build(self, baseline: Baseline, threshold: float) -> Detector:
        return SuspicionDetector(baseline, DetectorConfig(threshold=threshold))


Version = SimpleThreshold | WatchOnly
# The simple detector is tried at several lengths so that it competes at its best.
SIMPLE = (SimpleThreshold(25), SimpleThreshold(50), SimpleThreshold(100), SimpleThreshold(200))
WATCH = WatchOnly()
