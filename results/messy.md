# Simulated comparison on messy clusters

- Seeds 2000-2029, 30 runs per row. Thresholds were set on seeds 1000-1019, aiming for 10 false alarms per 1,000 machine-months.
- Each run: 200 machines, 30 days, 4 faults. Flagged machines are quarantined.
- Missed faults count as never detected in the median and 90th percentile.
- Speedup is the watch-only median over the placement median, with a 95% range.

## Detection

| Cluster | Slowdown | Version | Median | 90th percentile | Missed | False alarms (per 1,000 machine-months) | Speedup |
|---|---|---|---|---|---|---|---|
| load 98%, 15% predictable, machines differ by 1% | 10% | simple threshold | 202 h | not reached | 34 of 120 | 73 (12.3) |  |
| load 98%, 15% predictable, machines differ by 1% | 10% | watch only | 67 h | 179 h | 0 of 120 | 46 (7.8) |  |
| load 98%, 15% predictable, machines differ by 1% | 10% | with placement | 22 h | 139 h | 0 of 120 | 70 (11.8) | 3.0x (2.5-3.6) |
| load 98%, 15% predictable, machines differ by 2% | 10% | simple threshold | 300 h | not reached | 41 of 120 | 59 (10.0) |  |
| load 98%, 15% predictable, machines differ by 2% | 10% | watch only | 148 h | 414 h | 11 of 120 | 55 (9.3) |  |
| load 98%, 15% predictable, machines differ by 2% | 10% | with placement | 60 h | 209 h | 4 of 120 | 62 (10.5) | 2.5x (2.2-3.1) |
| load 98%, 15% predictable, 8% outliers | 10% | simple threshold | 324 h | not reached | 37 of 120 | 55 (9.3) |  |
| load 98%, 15% predictable, 8% outliers | 10% | watch only | 159 h | 297 h | 7 of 120 | 49 (8.3) |  |
| load 98%, 15% predictable, 8% outliers | 10% | with placement | 50 h | 163 h | 0 of 120 | 63 (10.6) | 3.2x (2.8-3.8) |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | simple threshold | not reached | not reached | 106 of 120 | 57 (9.6) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | watch only | not reached | not reached | 96 of 120 | 69 (11.7) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | with placement | not reached | not reached | 85 of 120 | 81 (13.7) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | simple threshold | not reached | not reached | 66 of 120 | 61 (10.3) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | watch only | 337 h | not reached | 39 of 120 | 66 (11.1) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | with placement | 133 h | 359 h | 8 of 120 | 78 (13.2) | 2.5x (2.1-3.0) |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | simple threshold | 127 h | 248 h | 4 of 120 | 50 (8.4) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | watch only | 126 h | 231 h | 3 of 120 | 74 (12.5) |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | with placement | 56 h | 149 h | 0 of 120 | 68 (11.5) | 2.2x (2.0-2.5) |

## Cost

Waits and hours are averages over the runs.

| Cluster | Slowdown | Version | Mean wait | Median wait | 99th percentile wait | Urgent 99th percentile | Hours out of service | Fleet alerts | Suspects with no predictable job |
|---|---|---|---|---|---|---|---|---|---|
| load 98%, 15% predictable, machines differ by 1% | 10% | simple threshold | 0.171 h | 0.086 h | 0.87 h | 0.025 h | 324 | 0 |  |
| load 98%, 15% predictable, machines differ by 1% | 10% | watch only | 0.280 h | 0.164 h | 1.18 h | 0.026 h | 1101 | 6 |  |
| load 98%, 15% predictable, machines differ by 1% | 10% | with placement | 0.322 h | 0.190 h | 1.30 h | 0.028 h | 1257 | 12 | 12% |
| load 98%, 15% predictable, machines differ by 2% | 10% | simple threshold | 0.163 h | 0.082 h | 0.82 h | 0.025 h | 257 | 1 |  |
| load 98%, 15% predictable, machines differ by 2% | 10% | watch only | 0.225 h | 0.125 h | 1.03 h | 0.026 h | 703 | 3 |  |
| load 98%, 15% predictable, machines differ by 2% | 10% | with placement | 0.241 h | 0.136 h | 1.09 h | 0.028 h | 861 | 4 | 15% |
| load 98%, 15% predictable, 8% outliers | 10% | simple threshold | 0.068 h | 0.004 h | 0.51 h | 0.025 h | 240 | 0 |  |
| load 98%, 15% predictable, 8% outliers | 10% | watch only | 0.085 h | 0.011 h | 0.61 h | 0.025 h | 688 | 5 |  |
| load 98%, 15% predictable, 8% outliers | 10% | with placement | 0.089 h | 0.013 h | 0.64 h | 0.030 h | 938 | 7 | 34% |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | simple threshold | 0.066 h | 0.003 h | 0.51 h | 0.025 h | 118 | 0 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | watch only | 0.067 h | 0.003 h | 0.51 h | 0.025 h | 153 | 0 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 5% | with placement | 0.066 h | 0.003 h | 0.53 h | 0.031 h | 202 | 0 | 40% |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | simple threshold | 0.069 h | 0.004 h | 0.53 h | 0.025 h | 201 | 0 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | watch only | 0.075 h | 0.007 h | 0.55 h | 0.025 h | 375 | 4 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 10% | with placement | 0.077 h | 0.008 h | 0.59 h | 0.031 h | 510 | 0 | 41% |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | simple threshold | 0.077 h | 0.008 h | 0.56 h | 0.025 h | 392 | 0 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | watch only | 0.091 h | 0.016 h | 0.64 h | 0.025 h | 803 | 15 |  |
| load 98%, 15% predictable, machines differ by 2%, 8% outliers | 20% | with placement | 0.093 h | 0.015 h | 0.69 h | 0.033 h | 836 | 5 | 45% |
