# 3b. MPI version: halo exchange (M4, Lina)

> Draft for M5 to merge into the report. Lina: replace each TODO. Keep it in your own words. Section 3a (Islam) already explains Bcast, padding, Scatter and Gather, so don't repeat those.

## 3b.1 Why halos are needed

TODO: each output pixel needs the k x k pixels around it. For the first and last r = k/2 rows of a block, some of those pixels are in the neighbour's block. Explain what the output looks like without halos (a wrong line at every block border) and, if you can, add a picture: run `mpiexec -n 4` with the halo code removed and crop around a border.

## 3b.2 The exchange

TODO: the buffer layout picture (top halo / real rows / bottom halo) and the two MPI_Sendrecv steps. One figure with 3 ranks and arrows is enough.

## 3b.3 Why MPI_Sendrecv

TODO: the Lab 6 deadlock with Send-then-Recv, and why Sendrecv avoids it.

## 3b.4 Image borders and MPI_PROC_NULL

TODO: rank 0 has nobody above it and rank p-1 has nobody below. MPI_PROC_NULL makes those calls do nothing; then the halo is filled by copying the edge row, which matches how the sequential version handles the image border.

## 3b.5 The guard

TODO: when rows per process < r the neighbour can't supply r rows, so the program stops with an error. One example with numbers.

## 3b.6 Cost

TODO: each rank sends and receives 2 x r x W bytes per run, no matter how big H is. Compare that with the rows x W bytes it gets from Scatter (use one real example, e.g. 8192x8192, p = 4, k = 3).
