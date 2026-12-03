# 3b. MPI version: halo exchange (M4, Lina)

> M4 contribution for M5 to merge into the report. Section 3a (Islam) already explains Bcast, padding, Scatter and Gather, so this section focuses on halo exchange.

## 3b.1 Why halos are needed

The kernel reads a `k x k` neighbourhood for every output pixel. The first and last `r = k/2` rows in a rank's block need source rows that belong to the adjacent rank. Without halos, the filter sees that rank's own edge row instead of the true neighbouring rows, creating incorrect horizontal bands at block boundaries.

## 3b.2 The exchange

Each rank's buffer is laid out as `[top halo: r rows][real rows: rows rows][bottom halo: r rows]`. The first `MPI_Sendrecv` sends the first `r` real rows upward and receives the bottom halo from below. The second sends the last `r` real rows downward and receives the top halo from above. Each message contains `r*W` bytes; tag 0 identifies the first exchange and tag 1 the second.

For example, with three ranks and `k = 3`, rank 1 sends its first real row to rank 0 and its last real row to rank 2. At the same time, it receives rank 0's last row into its top halo and rank 2's first row into its bottom halo.

## 3b.3 Why MPI_Sendrecv

If ranks all make blocking sends first and only receive afterward, each send may wait for a matching receive while every peer is also waiting in a send. No rank gets to the receive, so the exchange can deadlock. `MPI_Sendrecv` combines the send and receive into one call, so ranks can exchange with their neighbours without this send-first cycle.

## 3b.4 Image borders and MPI_PROC_NULL

Rank 0 has no process above it, and rank `p-1` has no process below it. `MPI_PROC_NULL` represents that missing peer: the corresponding send or receive completes without transferring data. The program then fills the boundary halo explicitly by copying rank 0's first real row upward and rank `p-1`'s last real row downward, matching the sequential version's border replication. Separate `if` statements also handle `p = 1`, where one rank owns both image borders.

## 3b.5 The guard

Every rank must own at least `r` real rows so it can provide a full halo to its neighbour. If `rows < r`, rank 0 prints `ERROR: Too many processes for this image/kernel (rows per process < k/2)` and frees the image; all ranks call `MPI_Finalize` and exit before Scatter. For example, height 5, `k = 7`, and 3 processes give `rows = ceil(5/3) = 2`, while `r = 3`, so the guard stops the run cleanly.

## 3b.6 Cost

An interior rank sends `r*W` bytes to each neighbour and receives the same amount from each: `2*r*W` bytes sent and `2*r*W` received in total. The amount depends on width and kernel radius, not image height. For an `8192 x 8192` image split across 4 ranks with `k = 3`, each rank gets `2048*8192 = 16,777,216` bytes (16 MiB) from Scatter. It sends `2*1*8192 = 16,384` bytes (16 KiB) in halo data and receives 16 KiB. The send payload is about 0.1% of its Scatter payload. The border ranks communicate with only one neighbour, so their halo totals are half those of an interior rank.
