# 4. Bonus: any odd kernel size k (M4, Lina)

> Draft for M5 to merge into the report.

## 4.1 The kernel

For k = 3, `make_kernel` returns the kernel from the project spec:

```
 0 -1  0
-1  4 -1
 0 -1  0
```

For odd k >= 5, every weight is -1 except the centre, which is `k*k - 1`. For k = 5:

```
-1 -1 -1 -1 -1
-1 -1 -1 -1 -1
-1 -1 24 -1 -1
-1 -1 -1 -1 -1
-1 -1 -1 -1 -1
```

The weights add up to 0: there are `k*k - 1` weights of -1, and the centre is `k*k - 1`. The k = 3 kernel also adds up to 0 (4 - 4). So on a flat area, where all pixels are the same, the sum is 0 and the output is the middle grey 128. Only places where the brightness changes (edges and fine detail) move the output away from 128.

## 4.2 Input checking

If k is even or less than 3, `make_kernel` returns `NULL` and the program prints an error and exits. For k = 4 the sequential program prints:

```
ERROR: k must be odd and >= 3
```

In the MPI program only rank 0 checks k. If it is wrong, rank 0 broadcasts W = 0 (`info[0] = 0`), so every rank stops right after the Bcast instead of waiting in the Scatter.

## 4.3 Results for different k

The picture shows the sequential output for k = 3, 5 and 9 on the same input, `scene_1024x1024.png`. The k = 3 kernel only compares each pixel with its 4 direct neighbours. k = 5 and k = 9 compare it with every pixel in a bigger square, so they pick up larger structures and give stronger responses. Many sums then go past 0 or 255 and get clipped. The MPI output is byte-identical to this for every k (see 4.5).

![Sequential filter outputs for k = 3, 5, and 9](4_bonus_k_comparison.png)

## 4.4 Timing vs k

`benchmark/lena_2048x2048.png`, OpenMP with 4 threads (static) and MPI with 4 processes on the same laptop. Every number is the median of 5 runs, in ms. comm is `total - compute`, roughly the time MPI spends moving data.

| k | seq | omp (threads = 4) | mpi compute (p = 4) | mpi total (p = 4) | comm | comm share of mpi total |
|---|----:|----:|----:|----:|----:|----:|
| 3 | 59.5 | 17.5 | 14.7 | 18.9 | 4.1 | 22% |
| 5 | 130.7 | 49.3 | 40.0 | 42.9 | 3.0 | 7% |
| 7 | 243.7 | 83.7 | 77.5 | 81.2 | 3.6 | 4% |
| 9 | 370.6 | 115.9 | 106.3 | 109.5 | 3.2 | 3% |

OpenMP is slightly faster than MPI total at k = 3, but MPI total is faster at k = 5, 7 and 9. OpenMP avoids message passing, but its threads still share memory bandwidth and the measured time includes thread startup and synchronization.

The work per pixel grows with the number of kernel weights, k x k (9, 25, 49, 81), and the seq time grows about the same way. The data MPI moves hardly changes with k: Scatter and Gather move the same image, and the halo only grows from 1 to 4 rows. So communication stays around 3-4 ms while compute grows, and its share of the MPI time falls from 22% at k = 3 to 3% at k = 9. A bigger k means more arithmetic for every byte sent, which is the case where MPI pays off most.

## 4.5 Correctness

`scripts/check_mpi.ps1` already tests k = 3, 5, 7 and 9 on 6 images with 1, 2, 3, 4 and 8 processes, plus the guard cases and bad input. It ends with:

```
PASS: 123   FAIL: 0
```
