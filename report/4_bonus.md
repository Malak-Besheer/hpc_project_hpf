# 4. Bonus: any odd kernel size k (M4, Lina)

> M4 contribution for M5 to merge into the report.

## 4.1 The kernel

For `k = 3`, `make_kernel` returns the required cross-shaped kernel:

```
 0 -1  0
-1  4 -1
 0 -1  0
```

For odd `k >= 5`, every entry is `-1` except the centre, which is `k*k - 1`. For `k = 5`, that gives:

```
-1 -1 -1 -1 -1
-1 -1 -1 -1 -1
-1 -1 24 -1 -1
-1 -1 -1 -1 -1
-1 -1 -1 -1 -1
```

The centre cancels the other `k*k - 1` entries, so the weights sum to zero. A flat neighbourhood therefore has filter sum zero and produces the neutral output value 128 after the program adds its offset. The `k = 3` kernel also sums to zero.

## 4.2 Input checking

`make_kernel` rejects even `k` and values below 3 by returning `NULL`; the caller reports an error and exits. For `k = 4`, the sequential program prints:

```
ERROR: k must be odd and >= 3
```

The MPI program validates `k` on rank 0 and shares the failure through `info[0] = 0`, so all ranks exit instead of entering the scatter.

## 4.3 Results for different k

Using the same Lena input for each kernel keeps the comparison fair. At `k = 3`, the cross kernel responds to horizontal and vertical neighbours. At `k = 5` and `k = 9`, the neighbourhood is wider and all non-centre positions contribute, so larger-scale brightness changes influence the output as well as nearby edges. Strong sums are clipped to 0 or 255, so increasing `k` can make more regions saturate. The MPI checker confirms byte-for-byte agreement with the sequential output for each tested kernel size.

## 4.4 Timing vs k

One run on `benchmark/lena_2048x2048.png` produced the following timings. Sequential and MPI binaries were built by `scripts/check_mpi.ps1`; MPI used 4 processes. Times are milliseconds and are one-run measurements, not averages.

| k | seq ms | omp ms (threads = ?) | mpi compute ms (p = 4) | mpi total ms |
|---|-------:|---------------------:|-----------------------:|-------------:|
| 3 | 51.1725 | unavailable | 20.9365 | 24.8022 |
| 5 | 123.549 | unavailable | 49.3094 | 53.2862 |
| 7 | 315.448 | unavailable | 93.6582 | 97.2258 |
| 9 | 375.231 | unavailable | 194.251 | 198.336 |

There is no OpenMP implementation in this checkout, so its measurements are not available here. The timings are one run and can vary with system load. In general, work per pixel grows with the kernel area (approximately `k*k`), while halo data grows only with `r = k/2` rows; the Scatter/Gather payload is unchanged. Thus communication tends to be a smaller share of MPI time for larger kernels, although these measurements alone are not averaged enough to establish a scaling trend.

## 4.5 Correctness

The full `scripts/check_mpi.ps1` run tested the configured images, process counts and `k = 3, 5, 7, 9`, including clean guard and invalid-input cases. It ended with:

```
PASS: 123   FAIL: 0
```
