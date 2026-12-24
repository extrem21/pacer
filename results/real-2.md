# Real container run

- 8 containers with half a core each, on arm64 Darwin with Docker. 27207 jobs really ran.
- Each fault makes one container's jobs about 25% longer. 10 faults per row. Both versions faced the same machines and job lists.
- The detector looks for a 20% slowdown. Each threshold is the highest score a healthy machine reached in 300 seconds: watch only 21.73, with placement 16.46.
- A fault not found within 120 seconds counts as missed.

| Fault | Version | Median time | Slowest | Median jobs | Missed | False alarms (per fleet-minute) |
|---|---|---|---|---|---|---|
| cpu | watch only | 97.6 s | missed | 44 | 3 of 10 | 0 (0.00) |
| cpu | with placement | 88.7 s | missed | 56 | 3 of 10 | 0 (0.00) |
| disk | watch only | 120.0 s | missed | 84 | 9 of 10 | 4 (0.19) |
| disk | with placement | 120.0 s | missed | 80 | 6 of 10 | 1 (0.05) |

## What the agent saw

Share of time in which work was stalled, while the fault was active (medians).

| Fault | Machine | CPU | Memory | Disk |
|---|---|---|---|---|
| cpu | slow | 42.5% | 0.0% | 1.4% |
| cpu | other | 35.8% | 0.0% | 1.7% |
| disk | slow | 27.2% | 0.0% | 12.2% |
| disk | other | 36.3% | 0.0% | 1.7% |
