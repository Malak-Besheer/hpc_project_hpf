# 5. Testing, benchmarks and conclusions (M5 — Youssef Mounir)

## 5.1 Correctness testing

The C++ test program, `tests/hpf_tests.cpp`, uses a reference filter that is
separate from `filter_rows`. It checks the specified 3x3 kernel, the bonus
kernels, border replication, clamping, very small images, and filtering whole
images versus one row at a time. It then generates grayscale, RGB and RGBA PNG
inputs with odd and non-square dimensions and compares every output pixel
against the reference for the sequential, OpenMP and MPI executables.

The end-to-end suite covered k = 3, 5 and 9; OpenMP with 1, 2, 4 and 8 threads
under static, dynamic and guided scheduling; and MPI with 1, 2, 3 and 4
processes wherever each rank received enough rows for its halo. In total, 150
valid implementation/configuration outputs were checked, in addition to the
core reference checks. The suite also checked that all versions reject even
k = 4, and that MPI rejects a case with too few rows per process without
writing an output. All comparisons passed.

Run the same build and checks in WSL Ubuntu from the repository root:

```bash
sudo apt update
sudo apt install build-essential openmpi-bin libopenmpi-dev python3
make -C build test
```

The test target builds all three implementations and the C++ test executable.
The MPI checks use `timeout` to detect a stalled run; the full matrix passed
without a timeout.

## 5.2 Benchmark method

The benchmark used the supplied Lena images at 512x512, 1024x1024, 2048x2048,
4096x4096 and 8192x8192. For each size, it measured k = 3, 5 and 9, with five
independent runs per configuration. OpenMP used static scheduling and 1, 2, 4,
8 and 16 threads; MPI used 1, 2, 4, 8 and 16 processes. This produced 165
configurations and 825 timed runs. The reported values are medians. The
programs time filtering separately from image input/output; MPI `total_ms`
also includes broadcast, scatter, halo exchange and gather.

Measurements were collected in WSL2 Ubuntu on an Intel Core i7-1260P system
(WSL reported 8 cores and 16 logical CPUs, with 7.6 GiB memory), using GCC
15.2.0 and Open MPI 5.0.10. MPI was allowed to oversubscribe the available CPU
slots for the 16-process runs. The first and second batches were run
separately on this same environment. Run either batch with:

```bash
bash scripts/bench_m5.sh
bash scripts/bench_m5.sh benchmark/m5_wsl_rerun_raw.csv benchmark/m5_wsl_rerun_summary.csv
```

The first batch is in `benchmark/m5_wsl_raw.csv` and
`benchmark/m5_wsl_summary.csv`; the rerun is in
`benchmark/m5_wsl_rerun_raw.csv` and
`benchmark/m5_wsl_rerun_summary.csv`. Each summary reports compute-only and
end-to-end speedup and efficiency. Speedup is the sequential median divided by
the parallel median; efficiency is speedup divided by the worker count. For
MPI, end-to-end metrics use `total_ms`, including communication.

## 5.3 Comparing the two benchmark batches

The comparison below uses the same 8192x8192 settings in both batches. OpenMP
uses 8 threads for k = 3 and 16 threads for k = 5 and 9 (the fastest settings
in batch 1); MPI uses 16 processes. Each entry is the median and the
five-sample minimum–maximum range, in milliseconds.

| k | Implementation (workers) | Batch 1 median [min-max] ms | Batch 2 median [min-max] ms | Median change |
|---:|---|---:|---:|---:|
| 3 | Sequential | 1160.8 [1043.9-1404.9] | 723.1 [717.0-857.9] | -37.7% |
| 3 | OpenMP (8 threads) | 249.1 [195.8-377.6] | 185.3 [171.4-193.9] | -25.6% |
| 3 | MPI total (16 processes) | 337.2 [289.6-432.8] | 407.1 [252.2-467.7] | +20.7% |
| 5 | Sequential | 2743.3 [2693.7-2887.4] | 1732.3 [1704.1-1852.4] | -36.8% |
| 5 | OpenMP (16 threads) | 483.6 [423.8-526.2] | 413.6 [349.7-494.5] | -14.5% |
| 5 | MPI total (16 processes) | 526.9 [430.9-709.0] | 751.3 [423.8-866.7] | +42.6% |
| 9 | Sequential | 9142.2 [8843.4-9499.5] | 5605.1 [5400.8-5768.1] | -38.7% |
| 9 | OpenMP (16 threads) | 1267.7 [1176.2-1632.6] | 1022.9 [986.4-1943.1] | -19.3% |
| 9 | MPI total (16 processes) | 1273.3 [1134.9-1440.5] | 1644.5 [963.3-1865.3] | +29.1% |

| k | OpenMP speedup, batch 1 → 2 | OpenMP efficiency, batch 1 → 2 | MPI total speedup, batch 1 → 2 | MPI total efficiency, batch 1 → 2 |
|---:|---:|---:|---:|---:|
| 3 | 4.66x → 3.90x | 58.2% → 48.8% | 3.44x → 1.78x | 21.5% → 11.1% |
| 5 | 5.67x → 4.19x | 35.5% → 26.2% | 5.21x → 2.31x | 32.5% → 14.4% |
| 9 | 7.21x → 5.48x | 45.1% → 34.2% | 7.18x → 3.41x | 44.9% → 21.3% |

Sequential medians were 37–39% lower in batch 2, and OpenMP medians were
14–26% lower at the selected settings. MPI total medians, by contrast, were
21–43% higher. Consequently, speedup and efficiency changed even where the
parallel median itself improved: the sequential baseline also changed. The
five-run ranges overlap between batches for several settings, particularly
MPI, and some ranges are wide. These differences are evidence of measurement
variation between sessions, not a change in the implementation. CPU frequency,
thermal state and host/WSL scheduling are possible influences; they were not
independently measured. The five-run min-max range is descriptive and sensitive
to outliers, so the medians are the more robust summary.

Increasing k increases the work per pixel, giving parallel execution more
computation over which to amortize overhead. MPI's end-to-end time includes
communication and synchronization: in batch 1 at 8192x8192 with 16 processes,
the MPI compute medians were 170.3 ms for k = 3 and 1141.9 ms for k = 9, while
the corresponding total medians were 337.2 ms and 1273.4 ms. The 512x512
measurements show that more workers are not automatically faster because
startup and scheduling overhead can dominate short filtering times.

## 5.4 Conclusion

The generated-image tests establish pixel-for-pixel agreement with the
reference for all three implementations, including odd image dimensions,
grayscale conversion, several odd kernel sizes and MPI halo boundaries. Both benchmark batches show that OpenMP and MPI can reduce filtering time on
large images, while also showing that measured speedup varies between runs.
The 16-worker results are specific to this WSL environment and do not imply
that 16 workers are optimal on every machine. The supplied cover page should
be used when the team assembles the reviewed sections into its final report;
this file is only the M5 contribution.
