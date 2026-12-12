## 2.5 Additional OpenMP timings on a separate Windows system

These supplementary measurements used an Intel Core i5-10300H (4 physical cores, 8 logical processors), Windows x64, MSVC, `/O2 /openmp`, and a 4096 × 4096 input. Each configuration uses the median of five runs; image I/O is excluded. All 80 runs had matching requested and actual thread counts. Because this is a different machine and operating system from the WSL2 benchmark in Section 5, use these numbers to compare OpenMP configurations only; do not compare their absolute times with the WSL2 results.

### 2.5.1 Sequential baseline

*Table 5. Sequential baseline for the supplementary Windows benchmark.*

| Kernel | Median filtering time (ms) |
|---:|---:|
| 3 | 231.1 |
| 9 | 1613.0 |

### 2.5.2 Scheduling comparison (4 actual threads)

*Table 6. OpenMP schedule comparison with four threads.*

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 4 | static | 77.4 | 2.99 | 74.7 |
| 3 | 4 | dynamic (16 rows) | 69.4 | 3.33 | 83.2 |
| 3 | 4 | guided | 67.1 | 3.44 | 86.1 |
| 9 | 4 | static | 509.6 | 3.17 | 79.1 |
| 9 | 4 | dynamic (16 rows) | 523.6 | 3.08 | 77.0 |
| 9 | 4 | guided | 551.9 | 2.92 | 73.1 |

### 2.5.3 Scaling comparison (static scheduling)

*Table 7. OpenMP scaling with static scheduling.*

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

### 2.5.4 Results

Eight threads gave the best static times for both kernels: 63.0 ms (3.67x) for k = 3 and 404.8 ms (3.98x) for k = 9. The laptop has four physical cores and eight logical processors. At 16 threads, more software threads compete for those resources and the median time increases. With one thread the speedup is close to 1; small timing differences do not mean parallel acceleration. The two four-thread static batches are separate measurements. Guided was fastest for k = 3 and static for k = 9. Static stays the default because rows have similar workloads.

Speedup is the sequential median divided by the OpenMP median. Efficiency is speedup divided by actual thread count, multiplied by 100.

The underlying raw and summary CSV files are retained with the project's
supplementary OpenMP benchmark data.
