"""Independent random generators, so drawing from one never shifts another."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Streams:
    workload: np.random.Generator
    noise: np.random.Generator
    faults: np.random.Generator


def make_streams(seed: int) -> Streams:
    workload, noise, faults = np.random.SeedSequence(seed).spawn(3)
    return Streams(
        np.random.default_rng(workload),
        np.random.default_rng(noise),
        np.random.default_rng(faults),
    )
