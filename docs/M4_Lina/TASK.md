# M4 (Lina): your tasks

Everything you own, in order. Each task says which file to edit and how to know it is done.

| # | Task | File | Done when |
|---|------|------|-----------|
| 1 | Get the code | (git) | you are on your own branch `m4-halo` |
| 2 | `exchange_halos()` | `mpi/hpf_mpi.cpp`, HALO (M4) section only | check script: no "output differs" |
| 3 | Guard | `mpi/hpf_mpi.cpp`, the `GUARD (M4)` comment in `main()` | check script: guard lines say PASS |
| 4 | Review `make_kernel` | `common/hpf.h` (Malak already wrote it; it was your function in the plan) | you can explain it |
| 5 | Design doc part 2 | `docs/mpi_design.md`, section "Part 2" | the TODOs there are filled in |
| 6 | Report 3b (halo) | `report/3b_halo.md` | the TODOs there are filled in |
| 7 | Report 4 (bonus k) | `report/4_bonus.md` | the TODOs there are filled in (needs Rawan's OpenMP for the omp numbers) |

Do not edit anything else. Other files belong to other people; if something in them looks wrong, tell them.

## 1. Get the code

```
git clone https://github.com/Malak-Besheer/hpc_project_hpf.git
cd hpc_project_hpf
git checkout m3-mpi
git checkout -b m4-halo
```

You start from Islam's branch because it has the MPI program. When you are done: `git push -u origin m4-halo` and tell Islam.

Build and test everything with one command (needs Visual Studio 2022 and the MS-MPI SDK):

```
powershell -ExecutionPolicy Bypass -File scripts\check_mpi.ps1
```

It builds `hpf_seq` and `hpf_mpi`, runs MPI with `-n 1, 2, 3, 4, 8` and `k = 3, 5, 7, 9` on 6 images, and compares every MPI output byte by byte with the sequential output. Right now (before your part) about half the lines say FAIL. That is expected. When all lines say PASS (123 of them), tasks 2 and 3 are done. Each run takes a few minutes. For a quick try use `-Procs 1,3 -Ks 3,5`.

## 2. exchange_halos()

### What a halo is
Each rank owns `rows` rows of the image. To filter the pixels in its first and last rows it also needs the `r = k/2` rows just above and just below its block. Those rows belong to the neighbour ranks. The copies are called halo rows. Without them, every block border comes out wrong. That is the bug the check script finds right now.

### The buffer you are filling
`local` holds `rows + 2r` rows of `W` pixels each. Pixel (x, y) of the buffer is `local[y*W + x]`, so row y starts at `local + y*W`.

```
rows 0 .. r-1               top halo      <- you fill this (from rank-1)
rows r .. r+rows-1          my real rows  (MPI_Scatter already put them here)
rows r+rows .. rows+2r-1    bottom halo   <- you fill this (from rank+1)
```

Example: rank 1 of 3, k = 5 (r = 2), rows = 4:

```
local row 0,1   = rank 0's last 2 real rows
local row 2..5  = my 4 real rows
local row 6,7   = rank 2's first 2 real rows
```

### The steps (already written as comments in the file)
1. `up = rank - 1`, or `MPI_PROC_NULL` if `rank == 0`. `down = rank + 1`, or `MPI_PROC_NULL` if `rank == p - 1`. A send or receive with `MPI_PROC_NULL` does nothing and returns at once, so rank 0 and rank p-1 can run the same code as everyone else.
2. `MPI_Sendrecv`: send my first r real rows (start `local + r*W`, count `r*W`) to `up`, and receive my bottom halo (start `local + (r+rows)*W`, count `r*W`) from `down`. Tag 0.
3. `MPI_Sendrecv`: send my last r real rows (start `local + rows*W`, count `r*W`) to `down`, and receive my top halo (start `local`, count `r*W`) from `up`. Tag 1.
4. Image border: on rank 0, copy real row r into each of the r top halo rows. On rank p-1, copy real row `r+rows-1` into each of the r bottom halo rows. Use `memcpy(dest, src, W)`. This is the same border replication as the sequential version, which clamps the row index.

Data type: `MPI_UNSIGNED_CHAR`. Communicator: `MPI_COMM_WORLD`. You need one `MPI_Status status;`.

Why `rows*W` in step 3? My last r real rows are rows `r+rows-r .. r+rows-1` = `rows .. rows+r-1`, so they start at `local + rows*W`.

### Why Sendrecv and not Send then Recv (Lab 6)
If every rank first calls `MPI_Send` to its neighbour and then `MPI_Recv`, each Send can wait until the other side posts a Recv. All ranks sit in Send waiting for each other, which is a deadlock (the Lab 6 example). `MPI_Sendrecv` does the send and the receive together, so it cannot deadlock like that.

## 3. The guard

A neighbour can only send r rows if it has at least r rows. If `rows < r` (for example the 5x5 image with k = 7 and `-n 3`: rows = 2, r = 3), the program must stop cleanly. Replace the `GUARD (M4)` comment in `main()` with:

- if `rows < r`:
  - rank 0 prints exactly `ERROR: Too many processes for this image/kernel (rows per process < k/2)` (the check script looks for "Too many processes")
  - rank 0 calls `free_image(img);`
  - every rank calls `MPI_Finalize();` and `return 1;`

All ranks compute the same `rows` and `r` from the broadcast values, so they all take the same branch. Nothing else is allocated yet at that point, so `img` is the only thing to free.

## 4. make_kernel (common/hpf.h)

Malak wrote it, but it was your function in the plan, so you should be able to explain it:
- k = 3: the spec kernel `0 -1 0 / -1 4 -1 / 0 -1 0`.
- odd k >= 5: every weight is -1 and the centre is `k*k - 1`.
- even k or k < 3: returns NULL and the program prints an error.
- The weights add up to 0 (for k >= 5: `(k*k - 1) - (k*k - 1) = 0`). So a flat area gives sum 0 and output 128. Only changes in brightness, which are edges, move the output away from 128.

## 5-7. Docs and report
The skeletons are in `docs/mpi_design.md` (Part 2), `report/3b_halo.md` and `report/4_bonus.md`. Each TODO says what to write. Keep it in your own words; you will be asked about it in the discussion.

## Questions the TA will probably ask you
- What is a halo row, and why exactly k/2 of them?
- Why Sendrecv and not Send then Recv? (deadlock, Lab 6)
- What does MPI_PROC_NULL do? What happens at rank 0 and rank p-1?
- What happens if there are too many processes for the image? (the guard)
- Why must the kernel weights add up to 0?
- Why does a bigger k make MPI more efficient? (more arithmetic per row sent: the halo is k/2 rows, but the work per pixel grows like k*k)

---

## If you use an AI: paste everything below this line

You are helping with a university HPC project (C++, MS-MPI, Visual Studio 2022 on Windows). Do only what is described here. Do not "improve" anything else.

Context: `mpi/hpf_mpi.cpp` applies a high pass filter to a grayscale image with MPI. Rank 0 loads the image, `MPI_Bcast`s `{W, H, k}`, pads the height to `Hpad = rows*p` (padding rows are copies of the last row), and `MPI_Scatter`s `rows*W` pixels to every rank into `local + r*W`, where `r = k/2`. Each rank then calls `exchange_halos(local, rows, W, r, rank, p)`, then `filter_rows(local, W, rows + 2*r, out, r, r + rows, k, K)`, then `MPI_Gather`. The buffer `local` has `rows + 2*r` rows of `W` bytes (`unsigned char`): rows `0..r-1` are the top halo, rows `r..r+rows-1` are this rank's real rows, rows `r+rows..rows+2r-1` are the bottom halo.

Task A: in the section between `// ===== HALO (M4) =====` and `// ===== end of HALO (M4) =====`, replace the body of `exchange_halos` (the part marked `PLACEHOLDER (delete)`) with:
1. `int up = (rank == 0) ? MPI_PROC_NULL : rank - 1;` and `int down = (rank == p - 1) ? MPI_PROC_NULL : rank + 1;`
2. `MPI_Sendrecv` sending `local + r*W` (`r*W` elements, `MPI_UNSIGNED_CHAR`) to `up` with tag 0, receiving into `local + (r + rows)*W` (`r*W` elements) from `down` with tag 0, `MPI_COMM_WORLD`, `&status`.
3. `MPI_Sendrecv` sending `local + rows*W` (`r*W` elements) to `down` with tag 1, receiving into `local` (`r*W` elements) from `up` with tag 1.
4. If `rank == 0`: for i in 0..r-1, `memcpy(local + i*W, local + r*W, W)`. If `rank == p - 1`: for i in 0..r-1, `memcpy(local + (r + rows + i)*W, local + (r + rows - 1)*W, W)`. These are two separate `if`s, not if/else: with one process, rank 0 is also rank p-1 and needs both.

Task B: in `main()`, replace the comment block starting `// GUARD (M4) TODO` with: if `rows < r` then (on rank 0 only) print `ERROR: Too many processes for this image/kernel (rows per process < k/2)` with `cout` and call `free_image(img);`, then on every rank `MPI_Finalize(); return 1;`.

Rules:
- Keep the function signature exactly: `void exchange_halos(unsigned char* local, int rows, int W, int r, int rank, int p)`.
- Use only `MPI_Sendrecv`, `MPI_PROC_NULL`, `MPI_Status`, `memcpy`. No `MPI_Scatterv`, `MPI_Barrier`, `MPI_Isend`, `MPI_Allgather`, no new `#include`s, no `std::vector`, no classes. Plain C-style code like the rest of the file.
- Do not change anything outside the HALO section and the GUARD comment.
- Keep the step comments short and in plain English.

Check: `powershell -ExecutionPolicy Bypass -File scripts\check_mpi.ps1` must end with `FAIL: 0`.
