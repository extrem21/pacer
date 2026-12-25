# Pacer

Pacer is a job scheduler that detects cluster machines running 5-20% slower than their peers while still passing as healthy. It gives suspect machines predictable jobs from the queue, because a slow run of those is easy to recognise.

In simulations of 200 machines, it found machines running 10% slow in a median of 20 hours, against 52 hours for the same detector without the job steering, at the same false-alarm target.

![Median detection time for three versions at three slowdown sizes](results/detection.png)

## How it works

Take one `nightly-report` job. It waits in a shared queue until a machine frees up and takes it. When it finishes, Pacer compares its runtime with the median of the last 30 `nightly-report` runs on other machines with the same hardware. The machine's own runs are left out so that a slow machine can't shift its own baseline.

The result goes into that machine's score, a running total that rises after slow runs, falls after normal ones and never drops below zero. This is called a CUSUM ([`detector.py`](src/lemon/detector.py)). Each run is weighted by how predictable its job type is. In the simulator, `nightly-report` runtimes have a 6% spread and `simulation` jobs have 30%, so one `nightly-report` run carries about 25 times as much evidence.

Once a score passes 1.0, the machine is a suspect. The next time it is free, it gets the most predictable of the 100 oldest waiting jobs instead of the oldest ([`placement.py`](src/lemon/placement.py)). Urgent jobs are only placed on machines that aren't suspects.

If the score passes a second, higher threshold, the machine leaves service for 48 hours, then has to finish at least 10 predictable jobs before it gets normal work. At most 2% of machines can be out at once. Past that limit Pacer raises an alert and leaves the rest in service.

## Results

These are all simulated. Three versions faced the same jobs and faults: a moving average over each machine's last 100 jobs, the score alone, and the score with placement. Thresholds were set on separate seeds, aiming for 10 false alarms per 1,000 machines per month.

Times are medians from fault to detection over 120 faults, and "not reached" means fewer than half were found. The first table is a tidy cluster with identical healthy machines and log-normal runtimes:

| Slowdown | Moving average | Score alone | Score with placement | Placement speedup (95% range) |
|---|---|---|---|---|
| 5% | not reached | 248 h | 138 h | 1.8x (1.3-2.4) |
| 10% | 203 h | 52 h | 20 h | 2.7x (2.1-3.4) |
| 20% | 102 h | 25 h | 11 h | 2.4x (1.8-2.8) |

The second adds lasting speed differences between healthy machines, a long tail on 8% of runs, or both:

| Cluster | Slowdown | Moving average | Score alone | Score with placement | Placement speedup (95% range) |
|---|---|---|---|---|---|
| Machines differ by 1% | 10% | 202 h | 67 h | 22 h | 3.0x (2.5-3.6) |
| Machines differ by 2% | 10% | 300 h | 148 h | 60 h | 2.5x (2.2-3.1) |
| 8% long tail | 10% | 324 h | 159 h | 50 h | 3.2x (2.8-3.8) |
| 2% and long tail | 5% | not reached | not reached | not reached | |
| 2% and long tail | 10% | not reached | 337 h | 133 h | 2.5x (2.1-3.0) |
| 2% and long tail | 20% | 127 h | 126 h | 56 h | 2.2x (2.0-2.5) |

With both, placement misses 8 of 120 faults at a 10% slowdown and 85 at 5%. At 20%, the score alone only ties the moving average.

False alarms on the test seeds ran from 5.9 to 13.8 per 1,000 machines per month. Placement also raised the mean queue wait, from 0.289 to 0.327 hours on the tidy cluster at 10%. Full tables: [`compare.md`](results/compare.md) and [`messy.md`](results/messy.md).

## What didn't work

The container runs were inconclusive. They used the same detector and placement code on eight Docker containers, with one slowed at a time by cgroup limits. Over two runs of 20 faults, placement was faster on 19, slower on 10, and both versions missed the other 11, a split that chance could produce.

Placement barely triggered in run 2 because of a cutoff I set too strictly: a job type counts as predictable only if its runtimes vary by less than 10%. The steady jobs vary by 6% in the simulator. On a laptop short of memory they typically varied by 17-21%, so only 4% of their runs qualified and suspects got almost the same mix of jobs with placement on or off. The cutoff is still in the code. Run 1 may have had the same problem, but I didn't keep its job records. Reports: [run 1](results/real.md), [run 2](results/real-2.md), [run 2's noise](results/real-2_noise.md).

My first baseline used the median of the last 500 runs. When a simulated software release slowed one job type everywhere, it took days to catch up, and healthy machines were flagged 144 times in nine test runs with placement on. Using the last 30 runs cuts that to 7 ([`release.md`](results/release.md)).

## Run it

You need [uv](https://docs.astral.sh/uv/), and Docker for `make real`.

```bash
make sim         # one simulated run, a few seconds
make -j4 test    # lint, types and tests, under a minute
make reproduce   # the tidy table and the chart, about 20 minutes
make messy       # the messy table, about 35 minutes
make release     # the software release test, about 90 seconds
make real ARGS="--name mine"   # the container experiment, about 90 minutes
```

Times are from an Apple M2. The simulated commands are seeded, so results are identical on every run. `make real` is untested on Linux, where `PACER_BIND` must be the Docker bridge address.

## Limits

The 2% and 8% in the messy clusters were measured in container run 2, on one overloaded laptop. Simulated faults slow every job type equally, whereas a failing disk would mostly slow jobs that use the disk.

## Prior work

[IASO](https://www.usenix.org/system/files/atc19-panda_0.pdf) (2019) finds fail-slow machines by comparing peers. [A 2024 study of ML research clusters](https://arxiv.org/pdf/2410.21680) covers "lemon" nodes that repeatedly make jobs fail. [FALCON](https://arxiv.org/pdf/2410.12588) (2024) benchmarks suspect GPUs, and [SuperBench](https://www.usenix.org/conference/atc24/presentation/xiong) (2024) chooses when to run which benchmarks. Pacer uses ordinary queued jobs where FALCON and SuperBench use benchmarks.

Built with [Claude Code](https://claude.com/claude-code).
