# 5. Testing, benchmarks and conclusions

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
in batch 1); MPI uses 16 processes. We keep those worker counts fixed for both
batches rather than selecting a different winner after the rerun. Each entry is the median and the
five-sample minimum–maximum range, in milliseconds.

*Table 9. 8192x8192 medians and five-run ranges across both batches.*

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

*Table 10. Speedup and efficiency changes between benchmark batches.*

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

## 5.4 Comparing the sequential, OpenMP and MPI versions

### Implementation and memory model

All three programs use the same `make_kernel`, grayscale loader and
`filter_rows` routine. That keeps the pixel arithmetic, border replication
and clamping identical; the parallel versions change how rows reach that
routine and where output is stored.

*Table 11. Implementation and memory-model comparison.*

| Version | Work assignment and memory | Synchronization / communication | Main scaling limit |
|---|---|---|---|
| Sequential | One process filters every row in one output buffer. | None between rows. | All pixel work is serial; time grows with image area and k squared. |
| OpenMP | Threads share the input and kernel; the `parallel for` assigns output rows to threads. Each thread writes separate rows. | Implicit barrier at loop end; no row messages or locks. | Shared CPU cores and memory bandwidth; extra threads can contend or oversubscribe. |
| MPI | Separate processes receive contiguous row blocks. Each rank stores its block plus halo rows; rank 0 reads and writes the image. | Broadcast, scatter, two halo exchanges, gather. | Image distribution and collection, halo latency, process startup, and available memory per rank. |

The sequential path is the simplest baseline: one call to `filter_rows`
handles all H rows. OpenMP adds a row-parallel loop without copying the image
between address spaces. MPI is more involved: it pads the height to equal
blocks, distributes those blocks, exchanges boundary rows, and gathers the
result. The MPI compute timer covers filtering only, while its total timer
also includes the data movement and synchronization, so total time is the
better measure for choosing MPI for this application.

### Direct timing, speedup and efficiency from the CSV summaries

The tables below use the same 8192 × 8192 input and fixed worker counts in
both batches: OpenMP uses 8 threads for k = 3 and 16 for k = 5 and 9; MPI
uses 16 ranks. The sequential median is the common baseline. These are
representative CSV rows, not a claim that the selected worker count is best
for every image or machine.

Speedup is `sequential median / parallel median`. Efficiency is
`speedup / workers × 100%`. For MPI, compute-only speedup uses `compute_ms`;
end-to-end speedup uses `total_ms`. The latter includes broadcast, scatter,
halo exchange and gather and is therefore the relevant MPI application
comparison. OpenMP's reported time is the filter-loop time, including its
parallel-region overhead but excluding image I/O.

**Batch 1 — OpenMP**

*Table 12. Batch 1 OpenMP timing and efficiency.*

| k | Sequential (ms) | Threads | OpenMP (ms) | Speedup | Efficiency |
|---:|---:|---:|---:|---:|---:|
| 3 | 1160.770 | 8 | 249.149 | 4.66x | 58.2% |
| 5 | 2743.340 | 16 | 483.550 | 5.67x | 35.5% |
| 9 | 9142.250 | 16 | 1267.700 | 7.21x | 45.1% |

**Batch 1 — MPI**

*Table 13. Batch 1 MPI compute and end-to-end timing.*

| k | MPI measure | Sequential (ms) | MPI (ms) | Speedup | Efficiency |
|---:|---|---:|---:|---:|---:|
| 3 | Compute | 1160.770 | 170.343 | 6.81x | 42.6% |
| 3 | End-to-end | 1160.770 | 337.199 | 3.44x | 21.5% |
| 5 | Compute | 2743.340 | 382.948 | 7.16x | 44.8% |
| 5 | End-to-end | 2743.340 | 526.858 | 5.21x | 32.5% |
| 9 | Compute | 9142.250 | 1141.860 | 8.01x | 50.0% |
| 9 | End-to-end | 9142.250 | 1273.350 | 7.18x | 44.9% |

**Batch 2 — OpenMP**

*Table 14. Batch 2 OpenMP timing and efficiency.*

| k | Sequential (ms) | Threads | OpenMP (ms) | Speedup | Efficiency |
|---:|---:|---:|---:|---:|---:|
| 3 | 723.110 | 8 | 185.274 | 3.90x | 48.8% |
| 5 | 1732.340 | 16 | 413.618 | 4.19x | 26.2% |
| 9 | 5605.140 | 16 | 1022.890 | 5.48x | 34.2% |

**Batch 2 — MPI**

*Table 15. Batch 2 MPI compute and end-to-end timing.*

| k | MPI measure | Sequential (ms) | MPI (ms) | Speedup | Efficiency |
|---:|---|---:|---:|---:|---:|
| 3 | Compute | 723.110 | 227.712 | 3.18x | 19.8% |
| 3 | End-to-end | 723.110 | 407.098 | 1.78x | 11.1% |
| 5 | Compute | 1732.340 | 580.890 | 2.98x | 18.6% |
| 5 | End-to-end | 1732.340 | 751.279 | 2.31x | 14.4% |
| 9 | Compute | 5605.140 | 1489.130 | 3.76x | 23.5% |
| 9 | End-to-end | 5605.140 | 1644.480 | 3.41x | 21.3% |

The MPI tables make the communication cost visible. For k = 3 in batch 1,
filtering on 16 ranks takes 170.343 ms, but the complete MPI phase takes
337.199 ms; its end-to-end speedup is consequently 3.44x rather than the
compute-only 6.81x. OpenMP is faster end-to-end than MPI in that row
(249.149 ms versus 337.199 ms). For k = 5 and 9, the first batch's MPI total
times are 526.858 ms and 1273.350 ms, close to the OpenMP medians of 483.550
ms and 1267.700 ms. In the rerun, OpenMP is faster at all three fixed
worker-count settings. These are two observations on one WSL2 laptop, not a
universal ranking.

### Example CSV records

The following values are copied from `benchmark/m5_wsl_summary.csv`; the
columns are version, image width and height, k, workers, run count, median
compute time, median total time, compute speedup and efficiency, then total
speedup and efficiency. OpenMP's compute and total values are equal because
its measurement contains only the filter loop.

```text
seq,8192,8192,3,1,5,1160.770,1160.770,1.000,100.0,1.000,100.0
omp,8192,8192,3,8,5,249.149,249.149,4.659,58.2,4.659,58.2
mpi,8192,8192,3,16,5,170.343,337.199,6.814,42.6,3.442,21.5
```

### When each version is the right choice

*Table 16. Recommended use cases and trade-offs for each implementation.*

| Version | Prefer it when | Trade-off |
|---|---|---|
| Sequential | The image is small, simplicity matters, or a trusted baseline is needed. It has no parallel setup and works well when worker startup would cost more than the filter. | Large images and larger kernels take substantially longer because all rows use one execution thread. |
| OpenMP | The machine is shared-memory and has several available CPU cores. It is the simplest way to use local cores without distributing image buffers. | Scaling levels off as cores or memory bandwidth saturate. Choose a measured thread count; more threads can make a run slower. |
| MPI | The workload can use multiple processes or, on a suitable deployment, multiple nodes with separate memory, and the image is large enough to amortize distribution costs. | On this single WSL2 machine, communication is visible in the total times and often makes MPI slower than OpenMP. The 16-rank benchmark also oversubscribes the reported CPU slots. |

For this project on one laptop, OpenMP is the practical parallel default;
sequential is useful for small inputs and correctness checks. MPI is valuable
for demonstrating distributed-memory decomposition and is the candidate for
larger, distributed deployments, but a multi-node benefit was not measured
here. The kernel is embarrassingly parallel across output pixels after the
input rows are available, so both parallel versions produce byte-identical
images to the sequential reference.

## 5.5 Conclusion

The generated-image tests establish pixel-for-pixel agreement with the
reference for all three implementations, including odd image dimensions,
grayscale conversion, several odd kernel sizes and MPI halo boundaries. Both
benchmark batches show that OpenMP and MPI can reduce filtering time on large
images, while also showing that measured speedup varies between runs. The
16-worker results are specific to this WSL environment and do not imply that
16 workers are optimal on every machine.
