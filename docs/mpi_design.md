# MPI design (M3 + M4)

The program is `mpi/hpf_mpi.cpp`. Islam (M3) wrote the data distribution and Lina (M4) writes the halo exchange.

![MPI flow](mpi_flow.png)

The flowchart is made from `mpi_flow.dot` with `dot -Tpng -Gdpi=130 mpi_flow.dot -o mpi_flow.png`.

## Part 1: data distribution (M3)

We split the image by rows. Each rank gets one horizontal block. A row is contiguous in memory (`img[y*W + x]`), so a block of rows is one contiguous piece, and a single `MPI_Scatter` or `MPI_Gather` can move it. Splitting by columns would mean many small strided pieces. The only thing a block needs from its neighbours is `r = k/2` rows above and below it (the halos).

| # | Step | Who | Call |
|---|------|-----|------|
| 1 | Read the args, check k, load the image | rank 0 | `make_kernel(k)`, `load_gray` |
| 2 | Share the sizes | all | `MPI_Bcast(info, 3, MPI_INT, 0, ...)` with `info = {W, H, k}` |
| 3 | Pad H to a multiple of p | rank 0 | `rows = (H+p-1)/p`, `Hpad = rows*p` |
| 4 | Send each rank its rows | all | `MPI_Scatter(padded, rows*W, ..., local + r*W, rows*W, ..., 0, ...)` |
| 5 | Halos | all | `exchange_halos(local, rows, W, r, rank, p)` (M4) |
| 6 | Filter the block | all | `filter_rows(local, W, rows+2r, out, r, r+rows, k, K)` |
| 7 | Collect the output | all | `MPI_Gather(out, rows*W, ..., result, rows*W, ..., 0, ...)` |
| 8 | Collect the compute times | all | `MPI_Gather(&my_compute_ms, 1, MPI_DOUBLE, times, ...)`; rank 0 keeps the max |
| 9 | Save the first H rows, print RESULT | rank 0 | `save_gray(argv[2], result, W, H)` |

Only rank 0 reads and writes files. If every rank loaded the image, the same disk read would happen p times, and if every rank saved, they would overwrite each other. So rank 0 reads once, sends each rank just its own rows, and writes once.

If rank 0 can't load the image, k is invalid or arguments are missing, it prints why and broadcasts `W = 0` (this is in the contract). Every rank checks `info[0] == 0` right after the Bcast and calls `MPI_Finalize`. Without this, the other ranks would sit forever in an `MPI_Scatter` that rank 0 never calls.

### Padding

`MPI_Scatter` sends the same count to every rank. `MPI_Scatterv` can send different counts, but the labs don't cover it, so when `H % p != 0` rank 0 adds rows at the bottom until the height divides evenly.

For H = 10 and p = 3, rows = ceil(10/3) = 4 and Hpad = 12:

```
 padded (rank 0)                  goes to
 rows  0 .. 3                     rank 0
 rows  4 .. 7                     rank 1
 rows  8, 9                       rank 2 (2 real rows)
 rows 10, 11 = copies of row 9    rank 2 (2 padding rows)
```

The padding rows are copies of row H-1, not zeros. Row H-1 needs the row under it, and the sequential version uses row H-1 itself there (border replication). Copying gives the same answer. With zeros, the last row would come out brighter than in seq: a missing -1 x pixel term pushes the sum up.

After the Gather, rank 0 calls `save_gray(..., W, H)` with H instead of Hpad. The rows are contiguous, so this drops the padded rows without any copying. The cost of padding is at most p-1 extra rows in total, which is nothing next to H/p.

### Local buffer

```
local:  [ r halo rows ][ rows real rows ][ r halo rows ]
          0 .. r-1       r .. r+rows-1    r+rows .. rows+2r-1
```

Scatter writes into `local + r*W`, which leaves the halo rows free on both sides. `filter_rows` computes rows `r .. r+rows-1`. Their neighbours are already in the buffer, so it never has to clamp inside a block.

### Timing

`compute_ms` is `MPI_Wtime` around `filter_rows` only. Each rank times itself; rank 0 gathers the times and reports the largest, since the step isn't done until the slowest rank is.

`total_ms` is measured on rank 0 from just before the `MPI_Bcast` to just after the image `MPI_Gather`. It includes Bcast, Scatter, the halo exchange, compute and Gather. Loading and saving the file are left out, as in seq and omp.

### Tests run (2026-12-04)

`scripts\check_mpi.ps1` builds seq and mpi, runs 6 images with k = 3, 5, 7, 9 and `-n 1, 2, 3, 4, 8`, and compares every MPI output byte by byte with seq. With the halo exchange from Part 2 it ends with:

```
PASS: 123   FAIL: 0
```

The big images give the same result outside the script: 2048x2048 (k = 3 at `-n 4`, k = 9 at `-n 3`), 8192x8192 (k = 3 at `-n 4`, k = 7 at `-n 8`) and 1920x1080 (k = 5 at `-n 6`) are all byte-identical to seq.

No args, a missing file, k = 4, k = abc, a broken PNG and an unwritable output path each print an error and exit with code 1 on all ranks. Nothing hangs.

## Part 2: halo exchange and guard (M4)

### What a halo is

To filter one row we need the `r = k/2` rows above it and the `r` rows below it. For the first and last `r` rows of a block, some of those rows belong to the neighbouring rank. The copies we get from the neighbours are the halo rows. Without them a rank would filter its edge rows with the wrong pixels, and the output would have a wrong line at every block border.

### Who sends what (3 ranks)

Row numbers are global image rows. "none" means the neighbour is `MPI_PROC_NULL`.

k = 3 (r = 1), H = 12, so rows = 4 per rank:

| rank | real rows (global) | sends up | sends down | top halo from | bottom halo from |
|------|--------------------|----------|------------|---------------|------------------|
| 0 | 0..3 | none | row 3 | border (copy row 0) | rank 1, row 4 |
| 1 | 4..7 | row 4 | row 7 | rank 0, row 3 | rank 2, row 8 |
| 2 | 8..11 | row 8 | none | rank 1, row 7 | border (copy row 11) |

k = 5 (r = 2), same image:

| rank | real rows (global) | sends up | sends down | top halo from | bottom halo from |
|------|--------------------|----------|------------|---------------|------------------|
| 0 | 0..3 | none | rows 2..3 | border (copy row 0 twice) | rank 1, rows 4..5 |
| 1 | 4..7 | rows 4..5 | rows 6..7 | rank 0, rows 2..3 | rank 2, rows 8..9 |
| 2 | 8..11 | rows 8..9 | none | rank 1, rows 6..7 | border (copy row 11 twice) |

### The two Sendrecv calls

Both calls move `r*W` values of type `MPI_UNSIGNED_CHAR`.

1. Tag 0: send my first `r` real rows (from `local + r*W`) to `up`, and receive my bottom halo (into `local + (r+rows)*W`) from `down`.
2. Tag 1: send my last `r` real rows (from `local + rows*W`) to `down`, and receive my top halo (into `local`) from `up`.

Why not `MPI_Send` and then `MPI_Recv`? If every rank sends first, each send can wait for a receive that nobody has posted yet, because all the ranks are still stuck in their sends. That is the deadlock from Lab 6. `MPI_Sendrecv` does the send and the receive together, so this can't happen.

### Rank 0 and rank p-1

Rank 0 has nobody above it and rank p-1 has nobody below it, so their `up` / `down` is `MPI_PROC_NULL`. A send or receive with `MPI_PROC_NULL` returns at once and moves no data, so every rank can run the same two calls.

That leaves rank 0's top halo and rank p-1's bottom halo empty. We fill them the way seq handles the image border: rank 0 copies its first real row into every top halo row, and rank p-1 copies its last real row into every bottom halo row. These are two separate `if`s, not if/else, because with one process rank 0 is also rank p-1 and needs both.

### The guard

A neighbour can only send `r` rows if it has at least `r` rows. Example: a 5-row image with k = 7 on 3 ranks gives rows = ceil(5/3) = 2 but r = 3. In that case rank 0 prints the error and frees the image, and every rank calls `MPI_Finalize` and returns 1. All ranks compute `rows` and `r` from the same broadcast values, so they all take this branch together and none of them is left waiting in `MPI_Scatter`.
