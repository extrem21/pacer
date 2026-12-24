"""Hidden faults that make machines slow without breaking them."""

from dataclasses import dataclass
from enum import Enum

import numpy as np

from lemon.sim.config import SimConfig


class FaultKind(Enum):
    SUDDEN = "sudden"  # slow from the start time onwards
    RECOVERING = "recovering"  # slow for a while, then healthy again
    GRADUAL = "gradual"  # worsens steadily up to the full slowdown


@dataclass(frozen=True, slots=True)
class Fault:
    machine_id: int
    kind: FaultKind
    start: float
    slowdown: float  # 0.10 means runtimes are 10% longer
    span: float = 0.0  # hours until recovery, or until the full slowdown

    @property
    def end(self) -> float:
        return self.start + self.span if self.kind is FaultKind.RECOVERING else float("inf")

    def factor_at(self, time: float) -> float:
        """What a runtime is multiplied by for a job starting at this time."""
        if not self.start <= time < self.end:
            return 1.0
        if self.kind is FaultKind.GRADUAL:
            return 1.0 + self.slowdown * min(1.0, (time - self.start) / self.span)
        return 1.0 + self.slowdown


def make_faults(config: SimConfig, rng: np.random.Generator) -> list[Fault]:
    """Put one fault on each of several machines, cycling through the kinds."""
    kinds = list(FaultKind)
    warmup = config.warmup_days * 24
    # Starting by the midpoint leaves time to detect every fault.
    latest = max(warmup, config.hours / 2)
    faults: list[Fault] = []
    for i, machine_id in enumerate(rng.permutation(config.machines)[: config.faulty_machines]):
        start = float(rng.uniform(warmup, latest))
        span = float(rng.uniform(5, 10)) * 24
        kind = kinds[i % len(kinds)]
        faults.append(Fault(int(machine_id), kind, start, config.slowdown, span))
    return faults
