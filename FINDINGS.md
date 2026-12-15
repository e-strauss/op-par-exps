# LightGBM inter-operator parallelism

**One six-thread fit per L3 cache domain (CCD) gave the highest throughput.** On this 24-core EPYC 7443P, keeping four fits local to their CCDs raised throughput by **16.2%** over unpinned execution. Doubling unpinned concurrency from four to eight fits gained **3.9%**.

Layouts mean **concurrent fits × threads per fit**. Each fit used the same five features and seed for 300 rounds, with 5M input rows unless stated otherwise. Batch time covers training, including dataset construction. CPU time and `perf` counters cover the whole process. Cache experiments report mean timings across the demand and hardware prefetch passes, with each fill type measured separately.

## 1. Smaller teams improved CPU efficiency

In the initial unpinned experiment, all three layouts averaged about 20–21 scheduled logical CPUs. Yet 4×6 finished four fits **1.55× faster** than 1×24 and used **37% fewer CPU-seconds**.

| Layout | End to end | CPU-seconds | Avg. CPUs | Instructions (trillions) | Cycles (trillions) | Instructions per cycle |
|---|---:|---:|---:|---:|---:|---:|
| [1×24](perf-parallel-1.txt) | 30.49 s | 641 | 21.0 | 1.472 | 2.250 | 0.65 |
| [2×12](perf-parallel-2.txt) | 22.70 s | 454 | 20.0 | 1.426 | 1.546 | 0.92 |
| [4×6](perf-parallel-4.txt) | 19.62 s | 405 | 20.7 | 1.407 | 1.376 | 1.02 |

Instructions fell only 4.4% while cycles fell 38.8%. These counters leave open how much time went to synchronization or memory stalls. The separate [20M-row single fit](perf-single.txt) took 31.32 s end to end and used a different workload.

## 2. Concurrent fits traded latency for throughput

[Cache experiment](profile-cache.sh) · [Four-model results](cache-results-20261214-134052/summary.csv)

Holding each team at six threads isolates the cost of running fits together. From 1×6 to 4×6, the average fit took **12% longer**, but the batch finished **3.52× faster**. Demand fills from local memory or I/O doubled.

| Layout | Batch | Mean fit | CPU-seconds | Memory/I/O demand fills (B) | Memory/I/O prefetch fills (B) |
|---|---:|---:|---:|---:|---:|
| 1×6 control | 61.78 s | 15.44 s | 369 | 1.56 | 1.70 |
| 1×24 | 27.86 s | 6.96 s | 647 | 1.66 | 1.31 |
| 2×12 | 19.36 s | 9.57 s | 454 | 2.13 | 2.99 |
| 4×6 | **17.57 s** | 17.27 s | 414 | 3.21 | 4.26 |

## 3. Unpinned throughput flattened beyond four fits

[Scaling experiment](profile-scaling.sh) · [24-model results](cache-results-20261214-141252/summary.csv)

| Layout | Batch | Models/min | Mean fit | Demand fills from memory/I/O (B) |
|---|---:|---:|---:|---:|
| 4×6 | 99.74 s | 14.44 | 16.46 s | 18.83 |
| 6×4 | 99.09 s | 14.53 | 23.78 s | 22.24 |
| 8×3 | 96.03 s | 15.00 | 31.09 s | 24.25 |

Going from four to eight fits gained 3.9% throughput while individual fits took 89% longer and memory/I/O demand fills rose 29%. Only two timings were available per layout. Three fits switched to column-wise histograms in the prefetch pass, so small timing differences deserve caution.

## 4. Sharing an L3 domain slowed two three-thread teams

[CCD experiment](profile-ccd.sh) · [Four-model results](cache-results-20261214-140955/summary.csv)

| 2×3 placement | Batch | CPU-seconds | Same-CCD demand fills (B) | Memory/I/O demand fills (B) |
|---|---:|---:|---:|---:|
| Both teams on one CCD | 46.10 s | 285 | 0.88 | 3.04 |
| One team per CCD | **36.39 s** | 226 | 1.24 | 2.49 |

Moving only the second team to another CCD cut batch time **21%** and memory/I/O demand fills **18%**. Instruction counts changed by less than 0.1%. This supports a role for cache contention, though the teams also stopped sharing other CCD resources.

## 5. On the full socket, team placement mattered more than adding fits

[Topology experiment](profile-topology.sh) · [24-model results](cache-results-20261214-150133/summary.csv)

![CPU assignments and mean batch times for spread 4×6, compact 4×6 and compact 8×3](cache-results-20261214-150133/placement.png)

The two pinned 4×6 layouts used the same physical cores and row-wise histograms. Compact placement cut training time **13.6%** versus spread placement and nearly eliminated demand fills from other CCDs.

| Layout | Models/min | CPU-seconds | Same CCD (B) | Other CCD (B) | Memory/I/O (B) |
|---|---:|---:|---:|---:|---:|
| 4×6 unpinned | 14.40 | 2,323 | 5.33 | 2.923 | 18.87 |
| 4×6 spread | 14.46 | 2,312 | 4.93 | 3.057 | 18.98 |
| **4×6 compact** | **16.74** | **2,039** | **9.78** | **0.0012** | **17.41** |
| 8×3 compact | 16.01 | 2,116 | 6.68 | 0.0014 | 23.02 |

The last three columns count billions of demand fills. Both compact layouts kept cross-CCD fills near zero. Putting two fits on each CCD instead of one raised memory/I/O demand fills **32%** and reduced throughput **4.3%**.

## 6. The advantage narrowed as the dataset grew

[Dataset size experiment](profile-sizes.sh) · [Four-model results](size-results-20261214-152939/summary.csv)

Compact 4×6 won at every size. Even its slowest batch beat the fastest 2×12 batch at the same size. Times below are means ± sample standard deviations across nine batches per cell.

| Rows per fit | 1×24 | 2×12 | 4×6 | 4×6 speedup over 1×24 | CPU time saved |
|---|---:|---:|---:|---:|---:|
| 1M | 9.06 ± 0.06 s | 5.39 ± 0.14 s | 2.72 ± 0.07 s | **3.33×** | 69% |
| 5M | 27.96 ± 0.38 s | 17.90 ± 0.46 s | 15.14 ± 0.06 s | **1.85×** | 44% |
| 10M | 54.80 ± 0.63 s | 38.23 ± 0.28 s | 33.66 ± 0.34 s | **1.63×** | 34% |

![Speedups over sequential fits with individual paired measurements](size-results-20261214-152939/speedup.png)

**Memory demand changed direction between 1M and 5M rows.** Compared with 1×24, 4×6 needed 46% fewer memory/I/O demand fills per retained row at 1M, but 80% more at 5M and 50% more at 10M. Hardware prefetch fills from memory or I/O rose at all three sizes.

![Demand and hardware prefetch fills per million training rows, grouped by source and layout](size-results-20261214-152939/fills.png)

Each fill count averages three measurements. These events identify where fills came from, but do not measure total DRAM traffic. For this workload, the larger inputs reduced the benefit of concurrent fits without reversing the throughput ranking.
