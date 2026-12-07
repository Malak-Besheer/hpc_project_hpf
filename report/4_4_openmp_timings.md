# OpenMP timing contribution for report Section 4.4 (M2 — Rawan)

Measured on 7 December 2026, Intel Core i5-10300H (4 physical cores, 8 logical processors), Windows x64, MSVC 19.51.36260, /O2 /openmp. Input: `images/synthetic/scene/scene_4096x4096.png` (4096 × 4096). Each configuration uses the median of five independent runs; image I/O is excluded. OpenMP thread counts are requested counts.

## Sequential baseline

| Kernel | Median filtering time (ms) |
|---:|---:|
| 3 | 295.0 |
| 9 | 1691.7 |

## Scheduling comparison (4 requested threads)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 4 | static | 90.4 | 3.26 | 81.5 |
| 3 | 4 | dynamic (16 rows) | 84.8 | 3.48 | 87.0 |
| 3 | 4 | guided | 95.6 | 3.08 | 77.1 |
| 9 | 4 | static | 620.3 | 2.73 | 68.2 |
| 9 | 4 | dynamic (16 rows) | 644.4 | 2.62 | 65.6 |
| 9 | 4 | guided | 632.0 | 2.68 | 66.9 |

## Scaling comparison (static scheduling)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 1 | static | 256.3 | 1.15 | 115.1 |
| 3 | 2 | static | 156.5 | 1.88 | 94.2 |
| 3 | 4 | static | 99.9 | 2.95 | 73.8 |
| 3 | 8 | static | 62.5 | 4.72 | 59.0 |
| 3 | 16 | static | 80.5 | 3.67 | 22.9 |
| 9 | 1 | static | 1648.1 | 1.03 | 102.7 |
| 9 | 2 | static | 935.8 | 1.81 | 90.4 |
| 9 | 4 | static | 615.2 | 2.75 | 68.7 |
| 9 | 8 | static | 418.7 | 4.04 | 50.5 |
| 9 | 16 | static | 501.7 | 3.37 | 21.1 |

## Results

Eight requested threads gave the best static times: 62.5 ms (4.72x) for k = 3 and 418.7 ms (4.04x) for k = 9. The laptop has four physical cores and eight logical processors. Hyper-threads share core resources, and running 16 threads adds competition for those resources.

Speedup is the sequential median divided by the OpenMP median. Efficiency is speedup divided by the requested thread count, multiplied by 100. The one-thread speedups above 1 come from differences between the two measured runs or builds, not from parallel work. The four-thread static results in the two tables are from separate batches.

These are the original OpenMP experiments from 7 December, before the thread-setting cleanup. The CSV files retain their original precision.

[Raw measurements](../docs/M2_Rawan/runs.csv) | [Summary](../docs/M2_Rawan/summary.csv) | [CPU](../docs/M2_Rawan/cpu.csv)
