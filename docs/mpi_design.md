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

### Tests run (2026-12-01)

- With Sendrecv halos (the team plan's design, in a scratch copy) at `-n 1, 2, 3, 4, 8`, the output is byte-identical to `hpf_seq` on 1001x777 (k = 3, 7), 2048x2048 (k = 5), 512x512 RGBA (k = 9) and 100x7 (k = 3; with 8 ranks each one has a single row).
- With the placeholder halos now in the file, `-n 1` is identical. With p > 1 only the two rows on each side of a block border differ, e.g. rows 258/259 and 517/518 for 1001x777 at `-n 3`. That goes away once Part 2 is merged.
- No args, a missing file, k = 4, k = abc, a broken PNG and an unwritable output path each print an error and exit with code 1 on all ranks. Nothing hangs.

## Part 2: halo exchange and guard (M4)

(Lina: replace each TODO with your own text. Instructions are in docs/M4_Lina/TASK.md.)

### What a halo is

TODO: two or three sentences. Why does a block need r = k/2 rows from each neighbour, and what goes wrong without them?

### Who sends what (3 ranks)

TODO: draw it on paper, take a photo, put it in `docs/` and link it here, or fill in the tables.

k = 3 (r = 1), H = 12, so rows = 4 per rank:

| rank | real rows (global) | sends up | sends down | top halo from | bottom halo from |
|------|--------------------|----------|------------|---------------|------------------|
| 0 | 0..3 | TODO | TODO | TODO (border) | TODO |
| 1 | 4..7 | TODO | TODO | TODO | TODO |
| 2 | 8..11 | TODO | TODO | TODO | TODO (border) |

k = 5 (r = 2), same image:

| rank | real rows (global) | sends up | sends down | top halo from | bottom halo from |
|------|--------------------|----------|------------|---------------|------------------|
| 0 | 0..3 | TODO | TODO | TODO | TODO |
| 1 | 4..7 | TODO | TODO | TODO | TODO |
| 2 | 8..11 | TODO | TODO | TODO | TODO |

### The two Sendrecv calls

TODO: what each call sends and receives (start address and count in `local`), and why Sendrecv cannot deadlock where Send-then-Recv can (Lab 6).

### Rank 0 and rank p-1

TODO: what MPI_PROC_NULL does, and how the top halo of rank 0 and the bottom halo of rank p-1 are filled (border replication, same as seq).

### The guard

TODO: when `rows < r` happens (give one example with numbers), what the program does, and why every rank still reaches MPI_Finalize.

### Test results

TODO: paste the last lines of `scripts\check_mpi.ps1` (the PASS/FAIL count).
