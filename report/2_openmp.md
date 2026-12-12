# 2. OpenMP implementation and performance

## 2.1 How the image is divided

The OpenMP version uses the same filter as the sequential program. It loads the grayscale image, creates the kernel and allocates a separate output image. All threads can read the input and kernel. We use `omp_set_num_threads(threads)` to request the number of threads (4 by default).

```cpp
#pragma omp parallel for schedule(static)
for (int y = 0; y < H; y++) {
    if (y == 0) actual_threads = omp_get_num_threads();
    filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
}
```

The row-0 iteration also records the actual team size. Only one iteration writes that value, and we print it after the loop. Each loop iteration filters one row. For example, with 512 rows and four threads, static scheduling can give each thread 128 rows. The pointer `out + y * W` tells the filter where to write row `y`.

There is no need for `critical` or `atomic` because threads never write to the same output row. They can read neighboring input rows without exchanging data. The loop index and the local variables inside the filter belong to each iteration or function call. The implicit join at the end of the loop makes sure all rows are finished before the image is saved.

## 2.2 Program flow

![Figure 7: OpenMP program flowchart](../docs/omp_flow.png)

*Figure 7. OpenMP row-parallel program flowchart.*

## 2.3 Scheduling and timing

Static assigns row blocks in advance. Dynamic assigns chunks of 16 rows when threads are ready for more work. Guided starts with larger chunks and reduces their size. We time the parallel loop using `omp_get_wtime()`, including thread startup and synchronization but not loading or saving the image.

The updated tests used a 4096 x 4096 image, four actual threads, an Intel i5-10300H (4 cores, 8 logical processors), and MSVC with `/O2`. Each time is the median of five runs.

*Table 4. OpenMP schedule timings on the 4096x4096 input.*

| Schedule | k = 3 (ms) | k = 9 (ms) |
|---|---:|---:|
| Static | 77.4 | 509.6 |
| Dynamic (16) | 69.4 | 523.6 |
| Guided | 67.1 | 551.9 |

Guided was fastest for k = 3, while static was fastest for k = 9. Each row has the same number of pixels and kernel operations, so static is enough and we keep it as the default.

## 2.4 Correctness

The original 288 representative tests and 944 full-dataset tests passed. After adding team-size measurement, all 288 representative tests passed again. We tested kernels 3, 5, 7 and 9, including small and non-square images. The representative tests covered all three schedules; the full dataset used static. OpenMP gave exactly the same bytes as the sequential program. The shared filter is also checked with the hand-worked example in Section 1.
