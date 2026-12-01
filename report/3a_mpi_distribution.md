# 3a. MPI version: data distribution (M3, Islam El Sheikh)

> Draft for M5 to merge into the report. Figures: `docs/mpi_flow.png` (flowchart). The padding figure is the diagram in 3a.3 (redraw it as a picture if you like).

## 3a.1 Distributed memory
In MPI each process has its **own memory**. A process cannot read another process's array; data moves only by sending messages. So the MPI version has to answer three questions the OpenMP version never asks: who has the image, how each process gets the part it needs, and how the results come back.

We use a **row decomposition**. The image is cut into p horizontal blocks and each process filters one block. Rows are contiguous in memory, so each block is one contiguous piece that a single collective call can move. The high pass filter is local (each output pixel depends only on a k x k neighbourhood), so a block needs only r = k/2 extra rows from each neighbour. Those rows are the halos (section 3b).

## 3a.2 Program flow
![MPI flowchart](../docs/mpi_flow.png)

1. **Load (rank 0 only).** Rank 0 reads the arguments, checks k and loads the image as grayscale. Only one process touches the disk; every process reading the same file would just repeat the work.
2. **MPI_Bcast {W, H, k}.** The other processes do not know the image size yet, so they cannot allocate buffers. One broadcast of three integers fixes that. If rank 0 failed (missing file, invalid k), it broadcasts W = 0 and every process exits cleanly, so no process is left waiting in a collective.
3. **Padding.** See 3a.3.
4. **MPI_Scatter.** Rank 0's padded image is cut into p equal pieces of rows x W pixels, and process i receives piece i. Each process receives into `local + r*W`, leaving r empty rows above and below for the halos.
5. **Halo exchange (3b).**
6. **Compute.** Every process calls the **same** `filter_rows` function as the sequential program, on rows r .. r+rows-1 of its local buffer.
7. **MPI_Gather.** The p output blocks are collected in rank order on rank 0, which gives the full (padded) output image.
8. **Save.** Rank 0 writes only the first H rows and prints the RESULT line.

## 3a.3 When H is not divisible by p
`MPI_Scatter` and `MPI_Gather` send the same number of elements to every process. (`MPI_Scatterv` allows different counts, but it is not part of the course labs.) So we pad:

    rows = ceil(H / p)        Hpad = rows * p

Example with H = 10 and p = 3: rows = 4, Hpad = 12.

```
 row  0 ..  3   -> rank 0
 row  4 ..  7   -> rank 1
 row  8 ..  9   -> rank 2
 row 10 .. 11   -> rank 2  (padding = copies of row 9)
```

The padding rows are copies of the last real row, not zeros. The sequential program treats the row below the last row as the last row itself (border replication). Copying it keeps the MPI output byte-identical. After the Gather, the padded output rows are dropped by saving only H rows. The extra work is at most p-1 rows in total.

## 3a.4 Timing
- **compute_ms** is `MPI_Wtime` around `filter_rows` only. Each process times itself; rank 0 gathers the p times and reports the largest, because the parallel step ends when the slowest process finishes.
- **total_ms** runs from the `MPI_Bcast` to the end of the result `MPI_Gather` on rank 0, so it adds all communication (Bcast, Scatter, halos, Gather) to the compute. File loading and saving are excluded, as in the sequential and OpenMP versions.

The difference total - compute is the **communication cost**. It is why MPI on one machine can lose to OpenMP. OpenMP threads read the same image in shared memory and copy nothing; MPI processes must copy the whole image out (Scatter) and back (Gather) even when they all run on the same laptop.

Preliminary numbers (one laptop, 8192x8192, k = 3, with halo exchange, median of 3 runs; final numbers come from M5's benchmark):

| p | compute_ms | total_ms | communication (total - compute) |
|---|-----------:|---------:|------:|
| 1 | 942.2 | 981.3 | 39.1 |
| 4 | 310.6 | 351.7 | 41.1 |
| 8 | 227.3 | 271.9 | 44.6 |

Compute goes down as p grows. Communication stays about the same, because the same image has to be moved whatever p is, so it becomes a bigger share of the total. A larger k does more arithmetic per pixel sent, which makes MPI more efficient (see section 4).

## 3a.5 Correctness
With the halo exchange of section 3b in place, for `-n 1, 2, 3, 4, 8` the MPI output is byte-identical to the sequential output (1001x777 with k = 3 and 7, 2048x2048 with k = 5, 512x512 RGBA with k = 9, 100x7 with k = 3). These cases cover H not divisible by p and processes that own only one row.
