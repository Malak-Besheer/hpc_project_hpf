# OpenMP timing contribution for report Section 4.4 (M2 — Rawan)

Measured on 7 December 2026, Intel Core i5-10300H (4 physical cores, 8 logical processors), Windows x64, MSVC 19.51.36260, /O2 /openmp. Input: `images/synthetic/scene/scene_4096x4096.png` (4096 × 4096). Each configuration uses the median of five independent runs; image I/O is excluded. OpenMP thread counts are requested counts.

## Sequential baseline

| Kernel | Median filtering time (ms) |
|---:|---:|
| 3 | 294.9910 |
| 9 | 1691.6700 |

## Scheduling comparison (4 requested threads)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 4 | static | 90.4499 | 3.261 | 81.53 |
| 3 | 4 | dynamic (16 rows) | 84.7868 | 3.479 | 86.98 |
| 3 | 4 | guided | 95.6484 | 3.084 | 77.10 |
| 9 | 4 | static | 620.2600 | 2.727 | 68.18 |
| 9 | 4 | dynamic (16 rows) | 644.3840 | 2.625 | 65.63 |
| 9 | 4 | guided | 632.0370 | 2.677 | 66.91 |

## Scaling comparison (static scheduling)

| Kernel | Threads | Schedule | Median (ms) | Speedup | Efficiency (%) |
|---:|---:|---|---:|---:|---:|
| 3 | 1 | static | 256.3450 | 1.151 | 115.08 |
| 3 | 2 | static | 156.5450 | 1.884 | 94.22 |
| 3 | 4 | static | 99.8577 | 2.954 | 73.85 |
| 3 | 8 | static | 62.5475 | 4.716 | 58.95 |
| 3 | 16 | static | 80.4623 | 3.666 | 22.91 |
| 9 | 1 | static | 1648.0600 | 1.026 | 102.65 |
| 9 | 2 | static | 935.7580 | 1.808 | 90.39 |
| 9 | 4 | static | 615.2140 | 2.750 | 68.74 |
| 9 | 8 | static | 418.6550 | 4.041 | 50.51 |
| 9 | 16 | static | 501.6590 | 3.372 | 21.08 |

## Interpretation and integration notes

- Eight requested threads gave the lowest observed static-schedule median for both kernels: 62.5475 ms (4.716×) for k=3 and 418.655 ms (4.041×) for k=9. Sixteen threads were slower, consistent with oversubscription.
- At four threads, dynamic had the lowest observed median for k=3; static had the lowest for k=9. These small differences do not establish a universal scheduling advantage.
- Speedup = sequential median / OpenMP median for the same kernel; efficiency = 100 × speedup / requested threads. One-thread efficiency above 100% reflects measured baseline differences, not parallel acceleration.
- Four-thread static scheduling and scaling batches are separate measurements; do not pool them.
- These are OpenMP-specific experiments on Rawan’s laptop, not the final team-wide benchmark. Do not combine them with MPI or sequential measurements from another machine or another image. The final cross-version comparison should use the same machine, inputs and timing definitions.
- All 90 raw measurements and 18 summary groups were checked for median, speedup and efficiency consistency.

Evidence: [raw measurements](../docs/M2_Rawan/runs.csv), [summary](../docs/M2_Rawan/summary.csv), [CPU](../docs/M2_Rawan/cpu.csv), [technical notes](../docs/omp_notes.md).
