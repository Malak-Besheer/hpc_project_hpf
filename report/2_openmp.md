# 2. OpenMP version (M2, Rawan)

## 2.1 How the image is divided

The OpenMP version uses the same filter as the sequential program. It loads the grayscale image, creates the kernel and allocates a separate output image. All threads can read the input and kernel. We use `omp_set_num_threads(threads)` to request the number of threads (4 by default).

```cpp
#pragma omp parallel for schedule(static)
for (int y = 0; y < H; y++) {
    filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
}
```

Each loop iteration filters one row. For example, with 512 rows and four threads, static scheduling can give each thread 128 rows. The pointer `out + y * W` tells the filter where to write row `y`.

There is no need for `critical` or `atomic` because threads never write to the same output row. They can read neighboring input rows without exchanging data. The loop index and the local variables inside the filter belong to each iteration or function call. The implicit join at the end of the loop makes sure all rows are finished before the image is saved.

## 2.2 Program flow

![OpenMP program flowchart](../docs/omp_flow.png)

## 2.3 Scheduling and timing

Static assigns row blocks in advance. Dynamic assigns chunks of 16 rows when threads are ready for more work. Guided starts with larger chunks and reduces their size. We time the parallel loop using `omp_get_wtime()`, including thread startup and synchronization but not loading or saving the image.

The following original tests used a 4096 x 4096 image, four requested threads, an Intel i5-10300H (4 cores, 8 logical processors), and MSVC with `/O2`. Each time is the median of five runs.

| Schedule | k = 3 (ms) | k = 9 (ms) |
|---|---:|---:|
| Static | 90.4 | 620.3 |
| Dynamic (16) | 84.8 | 644.4 |
| Guided | 95.6 | 632.0 |

Dynamic was fastest for k = 3, while static was fastest for k = 9. Each row has the same number of pixels and kernel operations, so static is enough and we keep it as the default.

## 2.4 Correctness

All 288 representative tests and 944 full-dataset tests passed. We tested kernels 3, 5, 7 and 9, including small and non-square images. The representative tests covered all three schedules; the full dataset used static. OpenMP gave exactly the same bytes as the sequential program. The filter itself is checked by Malak's hand example.
