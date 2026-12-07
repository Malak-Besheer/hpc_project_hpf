# OpenMP notes (M2 — Rawan)

## Implementation

- `omp/hpf_omp.cpp` uses the shared `image_io.h` and `hpf.h` functions. The row loop passes `out + y * W` so each call writes to its own row.
- `omp_set_num_threads(threads)` requests the team size. The RESULT line keeps the requested count; the original tests did not record the actual team size.
- Static uses preassigned rows, dynamic uses chunks of 16, and guided reduces chunk sizes as work runs out.
- The input and kernel are read-only during filtering. Each thread writes different output rows. The implicit join finishes the loop before saving.
- Total filtering work is O(W H k²), with ideal work per thread O(W H k² / p). Input and output storage is O(W H); kernel storage is O(k²).

## Correctness tests

The original Windows tests compared PNG files with `fc.exe /b`.

| Suite | Passed | Failed |
|---|---:|---:|
| Six images, four kernels, four thread counts, three schedules | 288 | 0 |
| 59 images, same kernels and thread counts, static | 944 | 0 |

The suites overlap by 96 cases, so there were 1,136 distinct configurations and 1,232 executions. Kernels: 3, 5, 7, 9. Requested threads: 1, 2, 4, 8. Seven manual bad-input checks printed the expected messages; exit codes were not recorded separately.

## Original benchmark setup

Windows, i5-10300H (4 physical cores, 8 logical processors), MSVC 19.51.36260 x64, `/O2 /EHsc /openmp`. Input: `images/synthetic/scene/scene_4096x4096.png`. Each configuration has five runs; 18 configurations gave 90 runs. The timer covers filtering and the parallel region, not allocation or image I/O. These measurements predate the thread-setting cleanup; the raw CSV files remain unchanged.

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

## What the timings show

Static is the default because the rows have equal-sized workloads. Dynamic was faster for k = 3, but not for k = 9. Eight requested threads were best in both static batches. Hyper-threads share physical core resources; at 16 threads the extra competition slows the program down. The one-thread speedup above 1 is a difference between measured runs or builds, not parallel acceleration. The two four-thread static batches are separate measurements.

## Running the tests

From the repository root in an x64 Visual Studio Developer Command Prompt:

```cmd
build\build_windows.cmd seq
build\build_windows.cmd omp
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1
copy tmp_omp_check\correctness.csv tmp_omp_check\correctness_288.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -AllImages -Ks "3,5,7,9" -Threads "1,2,4,8" -Schedules "static"
copy tmp_omp_check\correctness.csv tmp_omp_check\correctness_full.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\bench_omp.ps1
```

The correctness script overwrites its CSV each time, so copy it before running another suite. The Windows build script and Release x64 solution were tested with v145 for all three versions. The solution outputs to `build/x64/Release/`; the command-line scripts use `build/`. MPI requires MS-MPI runtime and SDK on Windows. Linux builds use `make -C build seq omp`; MPI needs an MPI C++ compiler.

Original evidence: [correctness 288](M2_Rawan/correctness_288.csv), [full dataset](M2_Rawan/correctness_full.csv), [runs](M2_Rawan/runs.csv), [summary](M2_Rawan/summary.csv), [CPU](M2_Rawan/cpu.csv).
