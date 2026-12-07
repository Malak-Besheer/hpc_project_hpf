# 2. OpenMP version (M2, Rawan)

## 2.1 Shared-memory parallelization

The OpenMP implementation (`omp/hpf_omp.cpp`) uses multiple threads within one process to apply the high-pass filter. All threads can read the complete grayscale input image and the same convolution kernel. Unlike MPI, this approach does not require scattering the image, exchanging halo rows or gathering the output. A separate output buffer prevents filtering from modifying pixels that other threads still need to read.

The program accepts an input path, output path, optional odd kernel size (default 3), requested thread count (default 4), and scheduling policy (default static). It uses the common `load_gray`, `make_kernel`, `filter_rows` and `save_gray` functions so the filtering rules remain consistent with the sequential implementation.

## 2.2 Program flow

![OpenMP program flowchart](../docs/omp_flow.png)

*Figure: OpenMP fork-join execution and error-handling paths.*

1. Read arguments and validate the thread count, scheduling policy and kernel size.
2. Create the kernel, load the input as grayscale and allocate the output buffer.
3. Disable dynamic team adjustment using `omp_set_dynamic(0)` and request the selected number of threads using `omp_set_num_threads(threads)`.
4. Start the timer and execute the row loop using the selected OpenMP schedule.
5. Each thread processes its assigned rows using the common filter. At the end of the parallel region, all threads have completed their work.
6. Stop the timer, save the output image, print the RESULT line and release allocated memory. Invalid arguments and image I/O failures produce diagnostics or usage instructions.

## 2.3 Row decomposition and synchronization

The default implementation uses the combined parallel-for directive:

```cpp
#pragma omp parallel for schedule(static)
for (int y = 0; y < H; y++) {
    filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
}
```

Each iteration processes one complete row. The input pointer addresses the entire image, allowing a thread to read neighboring rows even when those rows are assigned to another thread. The output pointer is offset by `y * W` because `filter_rows` writes its selected rows relative to the supplied destination pointer. With static scheduling and no explicit chunk size, iterations are divided into approximately equal contiguous blocks. For example, a 512-row image with four threads can be divided into four blocks of 128 rows.

The input image and kernel are shared and read-only during filtering; the output buffer is shared, but each iteration writes to a distinct row. The loop index and local variables inside the filtering function are private to their respective iterations or calls. Consequently, no critical section, atomic update or explicit lock is needed. The implicit synchronization at the end of the parallel region ensures that saving begins only after every output row is ready. Non-divisible heights and thread counts larger than the number of rows are handled by OpenMP's loop distribution without padding.

For an image of width W and height H and a k × k kernel, total convolution work is O(W H k²). Under ideal load balance, the work per thread is approximately O(W H k² / p), where p is the number of threads, excluding runtime overhead. The input and output arrays require O(W H) memory and the kernel requires O(k²) memory.

## 2.4 Timing and scheduling experiment

The filtering interval is measured using `omp_get_wtime()` before and after the scheduled parallel loop and converted to milliseconds. The interval includes parallel-region and scheduling overhead, but excludes image loading, saving and allocation. For OpenMP, `compute_ms` and `total_ms` report the same measured interval. The RESULT line reports the requested thread count; the actual team size was not measured separately.

Three scheduling policies were tested: static (preassigned blocks), dynamic with chunks of 16 rows (threads request additional chunks), and guided (decreasing chunk sizes). The experiments ran on Windows with MSVC 19.51.36260 x64 and `/O2 /EHsc /openmp`, on an Intel Core i5-10300H with four physical cores and eight logical processors. The input was `images/synthetic/scene/scene_4096x4096.png`. Each configuration was run five times, and the median filtering time was recorded.

| Schedule (4 requested threads) | k = 3 median (ms) | k = 9 median (ms) |
|---|---:|---:|
| Static | 90.4499 | 620.260 |
| Dynamic (16) | 84.7868 | 644.384 |
| Guided | 95.6484 | 632.037 |

Dynamic scheduling produced the lowest observed median for k = 3, while static produced the lowest median for k = 9. Static remains the default because the rows have broadly similar computational workloads, and preassignment avoids repeated scheduling decisions. The differences are modest and may also reflect run-to-run system variability; the experiment does not establish their exact causes.

## 2.5 Correctness and scaling

The OpenMP output was compared byte-for-byte against the sequential output. The representative suite passed 288 out of 288 tests across six images, four kernels (3, 5, 7, 9), four requested thread counts (1, 2, 4, 8) and three scheduling policies. The full dataset suite passed 944 out of 944 tests across 59 images using static scheduling and the same kernels and thread counts. The two suites include 96 overlapping configurations, giving 1,232 successful test executions and 1,136 distinct configurations. These tests include odd dimensions, small images, non-square images and RGBA input. Seven manual invalid-input checks also produced the expected diagnostics or usage messages; exit codes were not separately recorded. These results establish agreement with the sequential reference for the tested cases, not independent validation of the shared filter.

In the separate static-schedule scaling experiment, eight requested threads gave the lowest median for both kernels: 62.5475 ms for k = 3 and 418.655 ms for k = 9, corresponding to speedups of 4.716× and 4.041× against the respective sequential medians. Performance declined at 16 requested threads, consistent with oversubscription of the eight logical processors. The detailed timings and efficiency values are provided in the Section 4.4 contribution and `docs/omp_notes.md`.

The raw measurements and correctness logs are preserved in `docs/M2_Rawan/`. These OpenMP-specific experiments are from Rawan's laptop and must not be combined with timings measured on another machine to calculate comparative speedups. The final team-wide benchmark is to be consolidated by M5.
