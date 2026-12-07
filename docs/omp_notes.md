# OpenMP notes (M2 — Rawan)

## Implementation

- `omp/hpf_omp.cpp` uses the shared `image_io.h` and `hpf.h` functions. The row loop passes `out + y * W` so each call writes to its own row.
- `omp_set_num_threads(threads)` requests the team size. The row-0 iteration calls `omp_get_num_threads()` to record the actual team size. `THREADS,requested,actual` prints both counts; RESULT keeps the requested count for compatibility. The original tests did not record actual team size.
- Static uses preassigned rows, dynamic uses chunks of 16, and guided reduces chunk sizes as work runs out.
- The input and kernel are read-only during filtering. Each thread writes different output rows. The implicit join finishes the loop before saving.
- Total filtering work is O(W H k²), with ideal work per thread O(W H k² / p). Input and output storage is O(W H); kernel storage is O(k²).

## Correctness tests

The original Windows tests compared PNG files with `fc.exe /b`. After adding actual thread measurement, the 288-case suite passed again, and all 15 schedule/thread-count combinations (1, 2, 4, 8, 16) reported the requested team size. A named CSV was saved and a repeat attempt was rejected to protect it.

| Suite | Passed | Failed |
|---|---:|---:|
| Six images, four kernels, four thread counts, three schedules | 288 | 0 |
| 59 images, same kernels and thread counts, static | 944 | 0 |

The suites overlap by 96 cases, so there were 1,136 distinct configurations and 1,232 executions. Kernels: 3, 5, 7, 9. Requested threads: 1, 2, 4, 8. Seven manual bad-input checks printed the expected messages; exit codes were not recorded separately.

## Updated benchmark setup

Windows, i5-10300H (4 physical cores, 8 logical processors), MSVC x64, `/O2 /EHsc /openmp`. Input: `images/synthetic/scene/scene_4096x4096.png`. Each configuration has five runs; 18 configurations gave 90 runs. The timer covers filtering and the parallel region, not allocation or image I/O. All 80 OpenMP runs recorded actual team sizes equal to the requested sizes.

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

## What the timings show

Eight threads gave the best static times for both kernels: 63.0 ms (3.67x) for k = 3 and 404.8 ms (3.98x) for k = 9. The laptop has four physical cores and eight logical processors. At 16 threads, more software threads compete for those resources and the median time increases. With one thread the speedup is close to 1; small timing differences do not mean parallel acceleration. The two four-thread static batches are separate measurements. Guided was fastest for k = 3 and static for k = 9. Static stays the default because rows have similar workloads.

## Running the tests

From the repository root in an x64 Visual Studio Developer Command Prompt:

```cmd
build\build_windows.cmd seq
build\build_windows.cmd omp
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -Out tmp_omp_check\correctness_288_new.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -AllImages -Ks "3,5,7,9" -Threads "1,2,4,8" -Schedules "static" -Out tmp_omp_check\correctness_full_new.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\bench_omp.ps1
```

Use `-Out` with a new filename to save each suite separately. The default still overwrites `tmp_omp_check/correctness.csv`. The benchmark records actual threads in new raw runs and stops if the team size differs from the request. The Windows build script and Release x64 solution were tested with v145 for all three versions. The solution outputs to `build/x64/Release/`; the command-line scripts use `build/`. MPI requires MS-MPI runtime and SDK on Windows. Linux builds use `make -C build seq omp`; MPI needs an MPI C++ compiler.

Original evidence: [correctness 288](M2_Rawan/correctness_288.csv), [full dataset](M2_Rawan/correctness_full.csv), [runs](M2_Rawan/runs.csv), [summary](M2_Rawan/summary.csv), [CPU](M2_Rawan/cpu.csv).

Updated evidence: [runs](M2_Rawan/runs_enhanced.csv), [summary](M2_Rawan/summary_enhanced.csv). The original CSVs are kept for comparison.
