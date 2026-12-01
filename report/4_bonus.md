# 4. Bonus: any odd kernel size k (M4, Lina)

> Draft for M5 to merge into the report. Lina: replace each TODO.

## 4.1 The kernel

TODO: the formula from `make_kernel` in `common/hpf.h`. k = 3 is the spec kernel (0 -1 0 / -1 4 -1 / 0 -1 0); for odd k >= 5 every weight is -1 and the centre is k*k - 1. Show the 5x5 kernel written out. Explain why the weights must add up to 0 (a flat area must give 128).

## 4.2 Input checking

TODO: even k or k < 3 is rejected with an error in all three programs. Show the error output for k = 4.

## 4.3 Results for different k

TODO: put the outputs for k = 3, 5, 9 side by side (one image, e.g. `benchmark\lena_1024x1024.png`) and describe what changes.

## 4.4 Timing vs k

TODO: run seq, omp and mpi with k = 3, 5, 7, 9 on one size (e.g. 2048x2048) and fill in:

| k | seq ms | omp ms (threads = ?) | mpi compute ms (p = ?) | mpi total ms |
|---|-------:|-------:|-------:|-------:|
| 3 | TODO | TODO | TODO | TODO |
| 5 | TODO | TODO | TODO | TODO |
| 7 | TODO | TODO | TODO | TODO |
| 9 | TODO | TODO | TODO | TODO |

TODO: explain the trend. Work per pixel grows like k*k, but the data MPI moves barely changes (only the halo, r = k/2 rows). So for bigger k, communication is a smaller share of MPI's total time.

## 4.5 Correctness

TODO: paste the summary of `scripts\check_mpi.ps1` (it already tests k = 3, 5, 7, 9).
