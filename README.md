# Pacer

A job scheduler that finds slow machines sooner by choosing which jobs to send them.

Some machines in a cluster don't crash. They just run 5-20% slow, and every job that lands on them pays for it. They are hard to spot, because most jobs vary a lot between runs anyway. But some jobs are very predictable, and a slow run of a predictable job is strong evidence.

Pacer does two things with that:

1. It keeps a **suspicion score** for each machine, in which predictable jobs count for more.
2. When a machine looks suspicious, it gives that machine **predictable jobs that were already waiting in the queue**. No extra test jobs are created.

![Median detection time for three versions at three slowdown sizes](results/detection.png)

## Results

### Simulated

At a 10% slowdown, placement found slow machines in a median of 20 hours, against 52 hours for the same detector without it: 2.7 times faster (95% range 2.1-3.4).

| Slowdown | Moving average | Score, watching only | Score with placement | Placement speedup (95% range) |
|---|---|---|---|---|
| 5% | not reached | 248 h | 138 h | 1.8x (1.3-2.4) |
| 10% | 203 h | 52 h | 20 h | 2.7x (2.1-3.4) |
| 20% | 102 h | 25 h | 11 h | 2.4x (1.8-2.8) |

Each cell is a median over 120 faults: 30 seeded runs of 200 machines for 30 days, at 98% load with 15% predictable jobs. "Not reached" means fewer than half the faults were found. Thresholds were set on separate seeds, aiming for 10 false alarms per 1,000 machines per month. The rates measured here were 5.9 to 10.8.

At a 10% slowdown, placement raised the average queueing time from 0.289 to 0.327 hours. [Full tables](results/compare.md), including costs, false alarms, missed faults, 90th percentiles, lower load and fewer predictable jobs.

### On real containers

**Placement showed no clear advantage here.** Eight containers on one laptop ran real CPU and disk work under the same detector and placement code, while cgroup limits slowed one of them by about 25%.

| Fault | Version | Median time to detection | Missed |
|---|---|---|---|
| CPU | watching only | 38.9 s | 0 of 10 |
| CPU | with placement | 42.9 s | 2 of 10 |
| Disk | watching only | 112.4 s | 5 of 10 |
| Disk | with placement | over 120 s | 6 of 10 |

Comparing the 20 faults one by one, placement was faster on 10, slower on 6, and both versions missed 4. Neither version raised a false alarm during the trials.

Two things to know when reading this:

- **Detection got worse for both versions as the run went on.** Placement was faster in 10 of the first 11 comparisons and none of the last 9. The cause is not known yet.
- **Placement had a much higher threshold**, 40.4 against 15.3. Each was set to the highest score a healthy container reached in five minutes. Healthy containers differed by several percent, and placement gathers evidence about harmless differences faster too.

The run does show the whole system working on real workloads, and the C++ agent's readings do point to the cause: disk stalls took 13.8% of the time on containers with a disk fault, against 1.5% on the others. [Full report](results/real.md).

## Limits

- The simulated runtimes are log-normal, which suits the detector. Real ones have more extreme outliers.
- A simulated fault slows every job type equally. A failing disk would not.
- Comparing machines with each other fails if many slow down at once. A cap on quarantine limits the damage and raises an alert.
- Gradual faults and very small slowdowns are the hardest to find.
- The real run is small, on one laptop. A fault that limited memory was tried and left out, because it made jobs about 27 times slower. Network faults were not tried.

## How it works

```
  Job queue ----------> Scheduler ----------> Machines
                        ^      ^                 |
          in or out     |      | suspicion       | finished jobs
                        |      | scores          v
  Quarantine -----------+      |              Job records
      ^                        |                 |
      +-------- flags ------ Detector <----------+
```

- **Baseline:** learns the normal runtime and spread of each job type from recent runs on *other* machines.
- **Detector:** a CUSUM, or running sum of evidence. Each job adds `d * (x - d/2) / sigma^2`, where `x` is how slow the run was on a log scale, `d` is the slowdown to catch and `sigma` is how much that job type varies.
- **Placement:** when a suspect frees up, it takes the most predictable of the 100 oldest waiting jobs. Urgent jobs never go to suspects.
- **Quarantine:** flagged machines leave service, then return on probation. At most 2% can be out at once.

The detector and placement never see the simulator's hidden truth, and a test enforces it.

## Run it

You need [uv](https://docs.astral.sh/uv/). It installs the right Python and packages.

```bash
make reproduce   # every simulated number and the chart above, about 25 minutes
make sim         # one simulated run, a few seconds
make test        # style, types and tests
make real        # the container run: needs Docker, takes about an hour
```

The simulated results are identical on every run. The real ones are not. They were measured on an Apple M2 with Docker Desktop, so run it on an otherwise idle machine. On Linux, set `PACER_BIND` to the address of the Docker bridge. That setup is untested.

## Prior work

Finding slow machines, and testing them actively, are both established ideas.

- [IASO](https://www.usenix.org/system/files/atc19-panda_0.pdf) (2019) finds fail-slow machines by comparing peers, using timeouts.
- [Revisiting Reliability in Large-Scale Machine Learning Research Clusters](https://arxiv.org/pdf/2410.21680) (2024) studies "lemon" nodes that repeatedly make jobs fail.
- [FALCON](https://arxiv.org/pdf/2410.12588) (2024) detects slow training jobs, then benchmarks the suspect GPUs.
- [SuperBench](https://www.usenix.org/conference/atc24/presentation/xiong) (2024) chooses when to run which benchmarks.

Pacer looks at one narrower question: how far ordinary queued jobs, chosen for their predictability, can stand in for a benchmark.
