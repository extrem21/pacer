"""Independent random generators, so drawing from one never shifts another."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Streams:
    workload: np.random.Generator
    noise: np.random.Generator
    faults: np.random.Generator
    speeds: np.random.Generator
    outliers: np.random.Generator


def make_streams(seed: int) -> Streams:
    # Add new streams at the end: each one depends only on its position.
    return Streams(*(np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(5)))
