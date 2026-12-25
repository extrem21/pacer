"""Measures how noisy a container run was, from its saved job records."""

import csv
import gzip
import math
from pathlib import Path
from statistics import fmean, median, pstdev

from lemon.placement import SwapConfig
from lemon.sim.config import JOB_TYPES

RECORDS = Path("results/real-2_evidence.csv.gz")
REPORT = Path("results/real-2_noise.md")
STEADY = {t.name for t in JOB_TYPES if t.sigma < 0.10}  # always do the same work


def main() -> None:
    with gzip.open(RECORDS, "rt", newline="") as file:
        rows = [r for r in csv.DictReader(file) if r["x"]]
    steady = [r for r in rows if r["job_type"] in STEADY]
    cutoff = SwapConfig().predictable_sigma
    qualified = fmean(float(r["sigma"]) < cutoff for r in steady)

    healthy = [r for r in rows if r["slowed"] == "0"]
    means: list[float] = []
    for machine in sorted({r["machine_id"] for r in healthy}):
        mine = [r for r in healthy if r["machine_id"] == machine]
        # Weigh each job by how much it tells us, as the detector does.
        weights = [1 / max(float(r["sigma"]), 0.03) ** 2 for r in mine]
        total = sum(w * float(r["x"]) for w, r in zip(weights, mine, strict=True))
        means.append(total / sum(weights))

    # An exponential tail: the share above x is share * exp(-x / scale).
    deviations = [float(r["x"]) for r in healthy if r["job_type"] in STEADY]
    above_half = fmean(x > 0.5 for x in deviations)
    above_one = fmean(x > 1.0 for x in deviations)
    scale = 0.5 / math.log(above_half / above_one)
    share = above_half * math.exp(0.5 / scale)

    lines = ["# Noise in container run 2", "", "| Measurement | Value |", "|---|---|"]
    for name in sorted(STEADY):
        spread = median(float(r["sigma"]) for r in steady if r["job_type"] == name)
        lines.append(f"| Median learned spread of `{name}` | {spread:.0%} |")
    lines.append(f"| Steady jobs whose type passed the {cutoff:.0%} cutoff | {qualified:.0%} |")
    for version in ("watch only", "with placement"):
        suspects = [r for r in rows if r["phase"] == version and float(r["score"]) > 1]
        mix = fmean(r["job_type"] in STEADY for r in suspects)
        lines.append(f"| Steady share of jobs ending on suspects, {version} | {mix:.1%} |")
    lines += [
        f"| Speed differences between healthy containers (std dev) | {pstdev(means):.1%} |",
        f"| Runs in the long tail (exponential fit to healthy steady jobs) | {share:.0%} |",
        f"| Mean extra log runtime in the tail | {scale:.2f} |",
    ]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    REPORT.write_text(text)


if __name__ == "__main__":
    main()
