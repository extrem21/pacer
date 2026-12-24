# Simulated comparison

- Seeds 2000-2029, 30 runs per row. Thresholds were set on seeds 1000-1019, aiming for 10 false alarms per 1,000 machine-months.
- Each run: 200 machines, 30 days, 4 faults. Flagged machines are quarantined.
- Missed faults count as never detected in the median and 90th percentile.
- Speedup is the watch-only median over the placement median, with a 95% range.

## Detection

| Cluster | Slowdown | Version | Median | 90th percentile | Missed | False alarms (per 1,000 machine-months) | Speedup |
|---|---|---|---|---|---|---|---|
| load 98%, 15% predictable | 5% | simple threshold | not reached | not reached | 93 of 120 | 64 (10.8) |  |
| load 98%, 15% predictable | 5% | watch only | 248 h | not reached | 31 of 120 | 35 (5.9) |  |
| load 98%, 15% predictable | 5% | with placement | 138 h | 434 h | 11 of 120 | 52 (8.8) | 1.8x (1.3-2.4) |
| load 98%, 15% predictable | 10% | simple threshold | 203 h | not reached | 25 of 120 | 60 (10.1) |  |
| load 98%, 15% predictable | 10% | watch only | 52 h | 156 h | 0 of 120 | 38 (6.4) |  |
| load 98%, 15% predictable | 10% | with placement | 20 h | 116 h | 0 of 120 | 47 (7.9) | 2.7x (2.1-3.4) |
| load 98%, 15% predictable | 20% | simple threshold | 102 h | 184 h | 1 of 120 | 52 (8.8) |  |
| load 98%, 15% predictable | 20% | watch only | 25 h | 110 h | 0 of 120 | 57 (9.6) |  |
| load 98%, 15% predictable | 20% | with placement | 11 h | 78 h | 0 of 120 | 49 (8.3) | 2.4x (1.8-2.8) |
| load 98%, 5% predictable | 5% | simple threshold | not reached | not reached | 98 of 120 | 52 (8.8) |  |
| load 98%, 5% predictable | 5% | watch only | 379 h | not reached | 49 of 120 | 82 (13.8) |  |
| load 98%, 5% predictable | 5% | with placement | 175 h | not reached | 19 of 120 | 59 (10.0) | 2.2x (1.7-2.9) |
| load 98%, 5% predictable | 10% | simple threshold | 259 h | not reached | 34 of 120 | 55 (9.3) |  |
| load 98%, 5% predictable | 10% | watch only | 92 h | 219 h | 1 of 120 | 70 (11.8) |  |
| load 98%, 5% predictable | 10% | with placement | 36 h | 155 h | 0 of 120 | 65 (11.0) | 2.6x (1.8-3.2) |
| load 98%, 5% predictable | 20% | simple threshold | 101 h | 216 h | 1 of 120 | 43 (7.3) |  |
| load 98%, 5% predictable | 20% | watch only | 44 h | 124 h | 0 of 120 | 73 (12.3) |  |
| load 98%, 5% predictable | 20% | with placement | 17 h | 98 h | 0 of 120 | 62 (10.5) | 2.6x (2.3-3.5) |
| load 95%, 15% predictable | 10% | simple threshold | 190 h | not reached | 24 of 120 | 70 (11.8) |  |
| load 95%, 15% predictable | 10% | watch only | 50 h | 179 h | 0 of 120 | 69 (11.7) |  |
| load 95%, 15% predictable | 10% | with placement | 19 h | 130 h | 0 of 120 | 74 (12.5) | 2.6x (2.1-3.2) |

## Cost

Waits and hours are averages over the runs.

| Cluster | Slowdown | Version | Mean wait | Median wait | 99th percentile wait | Urgent 99th percentile | Hours out of service | Fleet alerts | Suspects with no predictable job |
|---|---|---|---|---|---|---|---|---|---|
| load 98%, 15% predictable | 5% | simple threshold | 0.149 h | 0.069 h | 0.79 h | 0.025 h | 145 | 0 |  |
| load 98%, 15% predictable | 5% | watch only | 0.163 h | 0.080 h | 0.84 h | 0.025 h | 314 | 0 |  |
| load 98%, 15% predictable | 5% | with placement | 0.180 h | 0.089 h | 0.93 h | 0.028 h | 514 | 0 | 15% |
| load 98%, 15% predictable | 10% | simple threshold | 0.169 h | 0.083 h | 0.87 h | 0.025 h | 307 | 0 |  |
| load 98%, 15% predictable | 10% | watch only | 0.289 h | 0.171 h | 1.22 h | 0.026 h | 1159 | 14 |  |
| load 98%, 15% predictable | 10% | with placement | 0.327 h | 0.192 h | 1.31 h | 0.028 h | 1281 | 14 | 12% |
| load 98%, 15% predictable | 20% | simple threshold | 0.186 h | 0.100 h | 0.92 h | 0.025 h | 472 | 0 |  |
| load 98%, 15% predictable | 20% | watch only | 0.380 h | 0.238 h | 1.42 h | 0.026 h | 1418 | 26 |  |
| load 98%, 15% predictable | 20% | with placement | 0.399 h | 0.260 h | 1.48 h | 0.028 h | 1478 | 27 | 11% |
| load 98%, 5% predictable | 5% | simple threshold | 0.152 h | 0.071 h | 0.79 h | 0.026 h | 120 | 0 |  |
| load 98%, 5% predictable | 5% | watch only | 0.167 h | 0.083 h | 0.82 h | 0.026 h | 302 | 0 |  |
| load 98%, 5% predictable | 5% | with placement | 0.177 h | 0.085 h | 0.89 h | 0.030 h | 444 | 1 | 63% |
| load 98%, 5% predictable | 10% | simple threshold | 0.170 h | 0.084 h | 0.86 h | 0.026 h | 263 | 0 |  |
| load 98%, 5% predictable | 10% | watch only | 0.305 h | 0.172 h | 1.26 h | 0.027 h | 1068 | 10 |  |
| load 98%, 5% predictable | 10% | with placement | 0.341 h | 0.202 h | 1.36 h | 0.030 h | 1230 | 16 | 61% |
| load 98%, 5% predictable | 20% | simple threshold | 0.198 h | 0.103 h | 0.98 h | 0.026 h | 432 | 1 |  |
| load 98%, 5% predictable | 20% | watch only | 0.400 h | 0.254 h | 1.49 h | 0.027 h | 1382 | 45 |  |
| load 98%, 5% predictable | 20% | with placement | 0.423 h | 0.272 h | 1.55 h | 0.030 h | 1455 | 20 | 60% |
| load 95%, 15% predictable | 10% | simple threshold | 0.033 h | 0.000 h | 0.31 h | 0.021 h | 331 | 0 |  |
| load 95%, 15% predictable | 10% | watch only | 0.043 h | 0.000 h | 0.38 h | 0.022 h | 1132 | 12 |  |
| load 95%, 15% predictable | 10% | with placement | 0.043 h | 0.000 h | 0.37 h | 0.024 h | 1238 | 9 | 18% |
