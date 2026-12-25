# A release that slows one job type everywhere

- Simulated: 200 healthy machines. One job type becomes 20% slower on all of them, so every flag is false.
- 9 runs per row: nightly-report, index-build, etl, on seeds 1-3.
- Counts flags in the 72 hours after the release, at the calibrated thresholds. A few may be ordinary false alarms.

| Baseline median from | Version | False flags |
|---|---|---|
| last 500 runs | watch only | 62 |
| last 500 runs | with placement | 144 |
| last 30 runs | watch only | 3 |
| last 30 runs | with placement | 7 |
