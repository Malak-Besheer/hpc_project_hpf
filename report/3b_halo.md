# 3b. MPI version: halo exchange (M4, Lina)

> Draft for M5 to merge into the report. Section 3a already covers Bcast, padding, Scatter and Gather, so this part is only about the halos.

## 3b.1 Why halos are needed

Each output pixel needs the k x k pixels around it. For the first and last `r = k/2` rows of a block, some of those pixels are in the neighbouring rank's block, and a rank can't read another rank's memory. If a rank just used its own edge row instead, the output would have a wrong horizontal band at every block border. So before filtering, each rank gets a copy of `r` rows from the rank above and `r` rows from the rank below. These copies are the halo rows.

## 3b.2 The exchange

Each rank's buffer looks like this:

```
[ top halo: r rows ][ my real rows: rows ][ bottom halo: r rows ]
```

Scatter already filled the middle part. Two `MPI_Sendrecv` calls fill the halos, each moving `r*W` bytes:

1. Send my first `r` real rows up, and receive my bottom halo from below (tag 0).
2. Send my last `r` real rows down, and receive my top halo from above (tag 1).

Example with 3 ranks and k = 3 (r = 1): rank 1 sends its first row to rank 0 and its last row to rank 2. It gets rank 0's last row in its top halo and rank 2's first row in its bottom halo.

## 3b.3 Why MPI_Sendrecv

If every rank calls a blocking `MPI_Send` first and only then `MPI_Recv`, each send can wait for a matching receive. But every other rank is also sitting in its send, so nobody reaches the receive and the program deadlocks (the Lab 6 example). `MPI_Sendrecv` does the send and the receive in one call, so the neighbours can swap rows without that problem.

## 3b.4 Image borders and MPI_PROC_NULL

Rank 0 has no rank above it and rank p-1 has no rank below it. For those directions we use `MPI_PROC_NULL`: a send or receive with it returns straight away and moves nothing, so all ranks can run the same code.

Rank 0's top halo and rank p-1's bottom halo are then filled by copying the edge row (rank 0's first real row, rank p-1's last real row). That is the same border replication the sequential version uses. We use two separate `if`s here because with `-n 1` one rank owns both borders.

## 3b.5 The guard

A rank can only send `r` rows to its neighbour if it owns at least `r` rows. If `rows < r`, rank 0 prints `ERROR: Too many processes for this image/kernel (rows per process < k/2)` and frees the image, and every rank calls `MPI_Finalize` and exits before the Scatter. Example: height 5, k = 7 and 3 processes give rows = ceil(5/3) = 2, but r = 3, so the program stops with this error.

## 3b.6 Cost

A middle rank sends `r*W` bytes to each of its two neighbours and gets the same back, so `2*r*W` bytes each way. This depends on the width and on k, not on the height. Ranks 0 and p-1 have one neighbour, so they move half of that.

For 8192x8192 with p = 4 and k = 3, each rank gets 2048 x 8192 = 16,777,216 bytes (16 MiB) from Scatter, but sends only 2 x 1 x 8192 = 16,384 bytes (16 KiB) of halo rows. The halo is about 0.1% of what Scatter moves.
