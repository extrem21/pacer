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

### Simulated, on messier clusters

The table above assumes identical healthy machines and well-behaved runtimes. This one adds lasting speed differences between healthy machines, runs that take far longer for no lasting reason, or both. The 2% and 8% sizes come from the job records of the second container run below.

| Cluster | Slowdown | Moving average | Score, watching only | Score with placement | Placement speedup (95% range) |
|---|---|---|---|---|---|
| Machines differ by 1% | 10% | 202 h | 67 h | 22 h | 3.0x (2.5-3.6) |
| Machines differ by 2% | 10% | 300 h | 148 h | 60 h | 2.5x (2.2-3.1) |
| 8% outliers | 10% | 324 h | 159 h | 50 h | 3.2x (2.8-3.8) |
| Both 2% and 8% | 5% | not reached | not reached | not reached | |
| Both 2% and 8% | 10% | not reached | 337 h | 133 h | 2.5x (2.1-3.0) |
| Both 2% and 8% | 20% | 127 h | 126 h | 56 h | 2.2x (2.0-2.5) |

Placement keeps its lead, but everything gets slower. With both kinds of mess:

- A 10% slowdown takes placement 133 hours to find, against 20 on the tidy cluster, and it misses 8 of 120 faults. Watching alone misses 39.
- A 5% slowdown is mostly missed by every version.
- At 20%, the score without placement is no faster than a moving average.

False alarms were 7.8 to 13.7 per 1,000 machines per month, against a target of 10. With both kinds of mess at a 10% slowdown, placement's rate was a little higher than watching alone (13.2 against 11.1). [Full tables](results/messy.md).

### On real containers

**This does not yet show whether placement helps.** Eight containers on one laptop ran real CPU and disk work under the same detector and placement code, while cgroup limits slowed one of them by about 25%. The experiment ran twice.

| Fault | Version | Run 1: median time, missed | Run 2: median time, missed |
|---|---|---|---|
| CPU | watching only | 38.9 s, 0 of 10 | 97.6 s, 3 of 10 |
| CPU | with placement | 42.9 s, 2 of 10 | 88.7 s, 3 of 10 |
| Disk | watching only | 112.4 s, 5 of 10 | over 120 s, 9 of 10 |
| Disk | with placement | over 120 s, 6 of 10 | over 120 s, 6 of 10 |

Comparing the faults one by one, placement was faster on 19, slower on 10, and level on 11 where both versions missed. That is within what chance could produce.

**In run 2, placement was effectively switched off.** It treats a job type as predictable only if its learned spread is under 10%. On this busy laptop, even jobs that always do the same work varied more than that, and only 4% of them qualified. Suspects ended up with no more steady jobs than they got without placement. The same may have happened in run 1, where placement won 10 of the first 11 comparisons and none of the last 9, but that run's job records were not kept.

The runs do show the whole system working on real workloads, and the C++ agent's readings do point to disk faults: disk stalls took 12-14% of the time on containers with a disk fault, against 1.5-1.7% on the others. CPU faults barely stand out. Full reports: [run 1](results/real.md), [run 2](results/real-2.md).

## Limits

- The main simulated runtimes are log-normal, which suits the detector. The messier clusters are a harder test, but their noise was measured on one overloaded laptop, not a real cluster.
- Placement only uses job types that vary by less than 10%. On a noisy cluster few qualify, and it does little.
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
make reproduce   # the main simulated results and the chart, about 25 minutes
make messy       # the messier clusters, about 25 minutes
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
