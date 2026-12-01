# MPI design (M3 + M4)

Program: `mpi/hpf_mpi.cpp`. M3 (Islam) wrote the data distribution. M4 (Lina) writes the halo part.

![MPI flow](mpi_flow.png)

(`mpi_flow.png` is generated from `mpi_flow.dot`: `dot -Tpng -Gdpi=130 mpi_flow.dot -o mpi_flow.png`)

## Part 1: Data distribution (M3)

### Decomposition: by rows
The image is split into horizontal blocks of whole rows. Each rank gets one block.
- A row is contiguous in memory (`img[y*W + x]`), so a block of rows is one contiguous piece. That means one `MPI_Scatter` / `MPI_Gather` can move it. A split by columns would need many small pieces.
- Each block only needs `r = k/2` extra rows from the rank above and the rank below (the halos). Blocks next to each other share only those rows.

### Steps
| # | Step | Who | Call |
|---|------|-----|------|
| 1 | Read args, check k, load the image | rank 0 | `make_kernel(k)`, `load_gray` |
| 2 | Share the sizes | all | `MPI_Bcast(info, 3, MPI_INT, 0, ...)` with `info = {W, H, k}` |
| 3 | Pad H to a multiple of p | rank 0 | `rows = (H+p-1)/p`, `Hpad = rows*p` |
| 4 | Send each rank its rows | all | `MPI_Scatter(padded, rows*W, ..., local + r*W, rows*W, ..., 0, ...)` |
| 5 | Halos | all | `exchange_halos(local, rows, W, r, rank, p)` (M4) |
| 6 | Filter the block | all | `filter_rows(local, W, rows+2r, out, r, r+rows, k, K)` |
| 7 | Collect the output | all | `MPI_Gather(out, rows*W, ..., result, rows*W, ..., 0, ...)` |
| 8 | Collect compute times | all | `MPI_Gather(&my_ms, 1, MPI_DOUBLE, times, ...)`, rank 0 takes the max |
| 9 | Save the first H rows and print RESULT | rank 0 | `save_gray(argv[2], result, W, H)` |

### Why only rank 0 touches files
All ranks reading the same file would repeat the same disk work p times. All ranks writing would collide. Rank 0 reads once, sends each rank only its part, and writes once.

### Error handling (contract)
If rank 0 cannot load the image, k is invalid or the arguments are missing, it prints the reason and broadcasts `W = 0`. Every rank checks `info[0] == 0` right after the Bcast and calls `MPI_Finalize`. No rank waits forever in a collective that the others never reach.

### Padding: why and how
`MPI_Scatter` sends **the same count** to every rank. `MPI_Scatterv` (different counts) is not taught in the labs, so when `H % p != 0` rank 0 adds rows at the bottom until the height is a multiple of p.

Example: H = 10, p = 3, so rows = ceil(10/3) = 4 and Hpad = 12.

```
 padded (rank 0)          scattered to
 row  0 .. 3      ->      rank 0 (4 rows)
 row  4 .. 7      ->      rank 1 (4 rows)
 row  8, 9        ->      rank 2 (2 real rows
 row 10, 11 = copies of row 9   + 2 padding rows)
```

The padding rows are **copies of row H-1**, not zeros. Row H-1 needs the row below it, and the sequential version uses row H-1 itself there (border replication). With copies, the MPI program gives the same answer. With zeros, the last row would come out wrong.

After the Gather, rank 0 saves only the first H rows (`save_gray(..., W, H)`). The output rows made from padding are dropped. The rows are contiguous, so the "crop" just means passing H instead of Hpad.

The cost is that the last rank does up to p-1 extra rows. That is at most one row per rank, which is very small next to H/p.

### Local buffer layout
```
local:  [ r halo rows ][ rows real rows ][ r halo rows ]
          0 .. r-1       r .. r+rows-1    r+rows .. rows+2r-1
```
Scatter writes into `local + r*W`, so room is left on both sides. `filter_rows` computes rows `r .. r+rows-1` of this buffer. Their neighbours (the halos) are already in the buffer, so it never clamps inside a block.

### Timing (contract)
- `compute_ms`: `MPI_Wtime` around `filter_rows` only. Each rank measures its own, and rank 0 gathers them and reports the **maximum**, because the job is finished only when the slowest rank is.
- `total_ms`: on rank 0, from just before `MPI_Bcast` to just after the image `MPI_Gather`. It includes Bcast, Scatter, halo exchange, compute and Gather. It does not include loading and saving the file (the seq and omp versions exclude them too).

### Verified (2026-12-01)
- `-n 1, 2, 3, 4, 8` with Sendrecv halos (the plan's design, tested in a scratch copy): byte-identical to `hpf_seq` for 1001x777 (k = 3, 7), 2048x2048 (k = 5), 512x512 RGBA (k = 9), and 100x7 (k = 3, with 8 ranks and only 1 row each).
- With the current placeholder halos: `-n 1` is identical. With p > 1, only the 2 rows at each block border differ (e.g. rows 258/259 and 517/518 for 1001x777 with -n 3). This is expected until Part 2 is merged.
- Error paths (no args, missing file, k = 4, k = abc, broken PNG, bad output path) print an error and exit 1 on all ranks, with no hang.

## Part 2: Halo exchange + guard (M4)

*To be written by Lina: the drawing for 3 ranks with k = 3 and k = 5, the Sendrecv order, MPI_PROC_NULL, border replication on rank 0 / rank p-1, and the `rows < r` guard.*
