"""One seeded run of one version."""

import argparse
from dataclasses import replace

from lemon.eval.live import run_live
from lemon.eval.versions import Version
from lemon.sim.config import SimConfig, with_predictable_share

DEFAULT_THRESHOLD = {Version.SIMPLE: 0.11, Version.WATCH: 9.0, Version.PLACEMENT: 9.0}


def summarise(config: SimConfig, version: Version, threshold: float) -> str:
    r = run_live(config, version, threshold)

    def hours(q: float) -> str:
        value = r.score.detection_quantile(q)
        return "not reached" if value is None else f"{value:.1f} h"

    return "\n".join(
        [
            f"config     {config}",
            f"version    {version.value}, threshold {threshold}",
            f"jobs       {r.jobs} started, backlog at {r.had_backlog:.0%} of job ends",
            f"wait       median {r.median_wait:.2f} h, 99th percentile {r.p99_wait:.2f} h "
            f"(urgent jobs {r.urgent_p99_wait:.2f} h)",
            f"suspects   {r.swaps} given a predictable job, {r.shortfalls} found none waiting",
            f"quarantine {r.hours_out:.0f} machine-hours, {r.fleet_alerts} fleet-wide alerts",
            f"faults     {len(r.score.detection_hours)} injected, {r.score.missed} missed",
            f"detection  median {hours(0.5)}, 90th percentile {hours(0.9)} (missed = never)",
            f"alarms     {r.score.false_alarms} false "
            f"({r.score.false_alarms_per_1000_machine_months:.1f} per 1,000 machine-months), "
            f"{r.score.late_alarms} after recovery",
        ]
    )


def main() -> None:
    default = SimConfig()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=[v.name.lower() for v in Version], default="placement")
    parser.add_argument("--threshold", type=float, help="not calibrated unless you set it")
    parser.add_argument("--seed", type=int, default=default.seed)
    parser.add_argument("--slowdown", type=float, default=default.slowdown)
    parser.add_argument("--load", type=float, default=default.load)
    parser.add_argument("--predictable", type=float, default=0.15, help="share of jobs")
    args = parser.parse_args()
    version = Version[args.version.upper()]
    threshold = DEFAULT_THRESHOLD[version] if args.threshold is None else args.threshold
    config = replace(default, seed=args.seed, slowdown=args.slowdown, load=args.load)
    print(summarise(with_predictable_share(config, args.predictable), version, threshold))


if __name__ == "__main__":
    main()
