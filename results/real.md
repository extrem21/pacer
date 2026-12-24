# Real container run

- 8 containers with half a core each, on arm64 Darwin with Docker. 22458 jobs really ran.
- Each fault makes one container's jobs about 25% longer. 10 faults per row. Both versions faced the same machines and job lists.
- The detector looks for a 20% slowdown. Each threshold is the highest score a healthy machine reached in 300 seconds: watch only 15.33, with placement 40.43.
- A fault not found within 120 seconds counts as missed.

| Fault | Version | Median time | Slowest | Median jobs | Missed | False alarms (per fleet-minute) |
|---|---|---|---|---|---|---|
| cpu | watch only | 38.9 s | 72.7 s | 31 | 0 of 10 | 0 (0.00) |
| cpu | with placement | 42.9 s | missed | 36 | 2 of 10 | 0 (0.00) |
| disk | watch only | 112.4 s | missed | 91 | 5 of 10 | 0 (0.00) |
| disk | with placement | 120.0 s | missed | 94 | 6 of 10 | 0 (0.00) |

## What the agent saw

Share of time in which work was stalled, while the fault was active (medians).

| Fault | Machine | CPU | Memory | Disk |
|---|---|---|---|---|
| cpu | slow | 42.4% | 0.0% | 1.0% |
| cpu | other | 36.8% | 0.0% | 1.4% |
| disk | slow | 27.8% | 0.0% | 13.8% |
| disk | other | 37.1% | 0.0% | 1.5% |
