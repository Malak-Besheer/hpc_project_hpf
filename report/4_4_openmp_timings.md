# OpenMP timing contribution (M2 — Rawan)

Updated benchmark with actual team-size measurement, on Intel Core i5-10300H (4 physical cores, 8 logical processors), Windows x64, MSVC, /O2 /openmp. Input: `images/synthetic/scene/scene_4096x4096.png` (4096 × 4096). Each configuration uses the median of five runs; image I/O is excluded. All 80 OpenMP runs had matching requested and actual thread counts.

## Sequential baseline

| Kernel | Median filtering time (ms) |
|---:|---:|
| 3 | 231.1 |
| 9 | 1613.0 |

## Scheduling comparison (4 actual threads)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 4 | static | 77.4 | 2.99 | 74.7 |
| 3 | 4 | dynamic (16 rows) | 69.4 | 3.33 | 83.2 |
| 3 | 4 | guided | 67.1 | 3.44 | 86.1 |
| 9 | 4 | static | 509.6 | 3.17 | 79.1 |
| 9 | 4 | dynamic (16 rows) | 523.6 | 3.08 | 77.0 |
| 9 | 4 | guided | 551.9 | 2.92 | 73.1 |

## Scaling comparison (static scheduling)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 1 | static | 232.7 | 0.99 | 99.3 |
| 3 | 2 | static | 122.5 | 1.89 | 94.3 |
| 3 | 4 | static | 78.5 | 2.94 | 73.6 |
| 3 | 8 | static | 63.0 | 3.67 | 45.9 |
| 3 | 16 | static | 79.8 | 2.89 | 18.1 |
| 9 | 1 | static | 1596.9 | 1.01 | 101.0 |
| 9 | 2 | static | 821.7 | 1.96 | 98.1 |
| 9 | 4 | static | 509.4 | 3.17 | 79.2 |
| 9 | 8 | static | 404.8 | 3.98 | 49.8 |
| 9 | 16 | static | 465.3 | 3.47 | 21.7 |

## Results

Eight threads gave the best static times for both kernels: 63.0 ms (3.67x) for k = 3 and 404.8 ms (3.98x) for k = 9. The laptop has four physical cores and eight logical processors. At 16 threads, more software threads compete for those resources and the median time increases. With one thread the speedup is close to 1; small timing differences do not mean parallel acceleration. The two four-thread static batches are separate measurements. Guided was fastest for k = 3 and static for k = 9. Static stays the default because rows have similar workloads.

Speedup is the sequential median divided by the OpenMP median. Efficiency is speedup divided by actual thread count, multiplied by 100.

[Updated raw measurements](../docs/M2_Rawan/runs_enhanced.csv) | [Updated summary](../docs/M2_Rawan/summary_enhanced.csv) | [Original raw measurements](../docs/M2_Rawan/runs.csv) | [Original summary](../docs/M2_Rawan/summary.csv) | [CPU](../docs/M2_Rawan/cpu.csv)
