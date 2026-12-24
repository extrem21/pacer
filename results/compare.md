# Simulated comparison

- Seeds 2000-2019, 20 runs per row. Thresholds were set on seeds 1000-1019, aiming for 10 false alarms per 1,000 machine-months.
- Each run: 200 machines, 30 days, 12 faults, load 0.95.
- Missed faults count as never detected in the median and 90th percentile.

| Slowdown | Version | Median | 90th percentile | Missed | False alarms | Per 1,000 machine-months |
|---|---|---|---|---|---|---|
| 5% | simple threshold, last 100 jobs | not reached | not reached | 170 of 240 | 55 | 14.3 |
| 5% | suspicion score, watch only | 269 h | not reached | 67 of 240 | 37 | 9.6 |
| 10% | simple threshold, last 100 jobs | 224 h | not reached | 47 of 240 | 33 | 8.6 |
| 10% | suspicion score, watch only | 65 h | 186 h | 0 of 240 | 37 | 9.6 |
| 20% | simple threshold, last 100 jobs | 99 h | 188 h | 0 of 240 | 41 | 10.7 |
| 20% | suspicion score, watch only | 28 h | 111 h | 0 of 240 | 25 | 6.5 |
