# 3. MPI data distribution

## 3.1 Distributed memory

Each MPI process has its own memory and can't read another process's arrays. Data only moves when someone sends it. So the MPI version has to deal with things the OpenMP version never thinks about: which process has the image, how the others get the part they need, and how the results come back.

We split the image into p horizontal blocks of rows, and each process filters one block. Rows sit next to each other in memory, so a block is one contiguous piece that a single collective call can move. Each output pixel depends only on the k x k pixels around it, so a block needs just r = k/2 extra rows from each neighbour. Those are the halo rows (Section 4).

## 3.2 Program flow

![Figure 8: MPI program flowchart](../docs/mpi_flow.png)

*Figure 8. MPI distribution, halo exchange and gather flowchart.*

1. Rank 0 reads the arguments, checks k and loads the image as grayscale. The other processes never open the file; if they all loaded it, the same work would just be repeated.
2. `MPI_Bcast` sends {W, H, k} to everyone. Until then the other processes don't know how big the image is and can't allocate their buffers. If rank 0 failed (missing file, bad k), it sends W = 0 and every process exits. Otherwise they would wait forever in the next collective.
3. Rank 0 pads the image so its height divides by p (Section 3.3).
4. `MPI_Scatter` cuts the padded image into p equal pieces of rows x W pixels and gives piece i to process i. Each process receives into `local + r*W`, so there are r free rows above and below for the halos.
5. The processes exchange halo rows (Section 4).
6. Each process calls `filter_rows`, the same function the sequential program uses, on rows r to r+rows-1 of its buffer.
7. `MPI_Gather` collects the p output blocks on rank 0 in rank order, which rebuilds the (padded) output image.
8. Rank 0 saves the first H rows and prints the RESULT line.

The central MPI sequence is:

```cpp
MPI_Bcast(info, 3, MPI_INT, 0, MPI_COMM_WORLD);
MPI_Scatter(padded, rows * W, MPI_UNSIGNED_CHAR,
            local + r * W, rows * W, MPI_UNSIGNED_CHAR, 0, MPI_COMM_WORLD);
exchange_halos(local, rows, W, r, rank, p);
filter_rows(local, W, rows + 2 * r, out, r, r + rows, k, K);
MPI_Gather(out, rows * W, MPI_UNSIGNED_CHAR,
           result, rows * W, MPI_UNSIGNED_CHAR, 0, MPI_COMM_WORLD);
```

The broadcast shares dimensions and kernel size. Scatter gives each rank its
real rows, `exchange_halos` fills the neighboring rows it needs, and the same
`filter_rows` kernel used by the other versions computes its output block.
Gather returns the blocks to rank 0 in image order. Argument details are
shortened here; the full setup and error checks are described above.

## 3.3 When H is not divisible by p

`MPI_Scatter` and `MPI_Gather` move the same number of elements for every process. `MPI_Scatterv` allows different counts but isn't part of the course labs, so we pad instead:

    rows = ceil(H / p)        Hpad = rows * p

With H = 10 and p = 3, rows = 4 and Hpad = 12:

```
 rows  0 ..  3   -> rank 0
 rows  4 ..  7   -> rank 1
 rows  8 ..  9   -> rank 2
 rows 10 .. 11   -> rank 2  (padding: copies of row 9)
```

We fill the padding with copies of the last real row, not zeros. The sequential program treats the row below the last row as the last row itself (border replication), and copying it keeps the MPI output byte-identical. After the Gather, saving only H rows drops the padded output. In total this costs at most p-1 extra rows of work.

## 3.4 Timing

compute_ms is `MPI_Wtime` around `filter_rows` and nothing else. Every process times itself, rank 0 gathers the p times and reports the largest, because the parallel step finishes when the slowest process does.

total_ms runs on rank 0 from the `MPI_Bcast` to the end of the result `MPI_Gather`. It adds all the communication (Bcast, Scatter, halos, Gather) to the compute. Loading and saving the file are not counted, the same as in the sequential and OpenMP versions.

total - compute is roughly the communication cost, and it explains why MPI can lose to OpenMP on one machine. OpenMP threads all read the one image in shared memory and copy nothing. MPI processes have to copy the whole image out with Scatter and back with Gather, even when every process is on the same laptop.

The earlier laptop timings are omitted here because they used a different machine and measurement setup. Section 5 reports the two WSL benchmark batches used for the direct comparison. Those results show how communication changes the total time, especially when comparing MPI's filter-only and end-to-end measurements.

## 3.5 Correctness

With the halo exchange from Section 4, the MPI output is byte-identical to the sequential output at `-n 1, 2, 3, 4, 8` for 1001x777 (k = 3 and 7), 2048x2048 (k = 5), 512x512 RGBA (k = 9) and 100x7 (k = 3). These include heights that p doesn't divide and runs where a process owns a single row.
