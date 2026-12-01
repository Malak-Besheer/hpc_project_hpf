// hpf_mpi.cpp - High Pass Filter, MPI version
// M3 (Islam): everything except the HALO section. M4 (Lina): HALO section.
//
// mpiexec -n <P> hpf_mpi <input> <output> [k=3]
//
// Rank 0 loads the image, sends {W, H, k} to everyone, pads the height to a
// multiple of p, scatters the rows, every rank filters its block, and rank 0
// gathers the blocks back and saves. Details in docs/mpi_design.md.

#include "image_io.h"   // has to be first (contract)
#include "hpf.h"
#include <mpi.h>
#include <iostream>
#include <cstdlib>
#include <cstring>
using namespace std;

// ============================== HALO (M4) ==============================
// Lina: full instructions in docs/M4_Lina/TASK.md. Test: scripts\check_mpi.ps1
//
// local has rows + 2r rows, each W pixels:
//   rows 0 .. r-1               top halo     (fill from the rank above)
//   rows r .. r+rows-1          my real rows (already there from MPI_Scatter)
//   rows r+rows .. rows+2r-1    bottom halo  (fill from the rank below)
//
// TODO (M4) steps:
//   1. up   = rank - 1, or MPI_PROC_NULL if rank == 0
//      down = rank + 1, or MPI_PROC_NULL if rank == p - 1
//   2. MPI_Sendrecv: send my FIRST r real rows to up,
//                    receive my BOTTOM halo (r rows) from down.   (tag 0)
//   3. MPI_Sendrecv: send my LAST r real rows to down,
//                    receive my TOP halo (r rows) from up.        (tag 1)
//   4. rank 0 only:     copy real row r into each top halo row
//      rank p-1 only:   copy real row r+rows-1 into each bottom halo row
//      (the image border: same border replication as the sequential version)
//
// Everything below the line "PLACEHOLDER" is temporary. Delete it when you
// write steps 1-4. It only copies each block's own edge rows, so -n 1 is right
// but with p > 1 the rows next to every block border come out wrong.
void exchange_halos(unsigned char* local, int rows, int W, int r, int rank, int p) {
    // PLACEHOLDER (delete)
    for (int i = 0; i < r; i++) {
        memcpy(local + i * W, local + r * W, W);                           // top halo
        memcpy(local + (r + rows + i) * W, local + (r + rows - 1) * W, W); // bottom halo
    }
}
// The guard goes in main() where it says GUARD (M4).
// ========================== end of HALO (M4) ===========================

int main(int argc, char* argv[]) {
    MPI_Init(&argc, &argv);

    int rank, p;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &p);

    unsigned char* img = NULL;      // whole image, only on rank 0
    int info[3] = { 0, 0, 0 };      // W, H, k   (W = 0 means error)

    // only rank 0 reads the args and the file
    if (rank == 0) {
        if (argc < 3) {
            cout << "Usage: mpiexec -n <P> hpf_mpi <input> <output> [k=3]" << endl;
        }
        else {
            int k = 3;
            if (argc >= 4)
                k = atoi(argv[3]);

            int* test = make_kernel(k);         // just to check k
            if (test == NULL) {
                cout << "ERROR: k must be odd and >= 3" << endl;
            }
            else {
                delete[] test;
                int W, H;
                img = load_gray(argv[1], &W, &H); // prints its own error
                if (img != NULL) {
                    info[0] = W;
                    info[1] = H;
                    info[2] = k;
                }
            }
        }
    }

    double total0 = MPI_Wtime();    // total time = Bcast .. Gather
    MPI_Bcast(info, 3, MPI_INT, 0, MPI_COMM_WORLD);

    if (info[0] == 0) {             // rank 0 failed, everyone stops
        MPI_Finalize();
        return 1;
    }

    int W = info[0];
    int H = info[1];
    int k = info[2];
    int r = k / 2;                  // halo rows on each side

    // Scatter needs equal pieces, so round H up to a multiple of p
    int rows = (H + p - 1) / p;     // rows per rank
    int Hpad = rows * p;            // e.g. H = 10, p = 3 -> rows = 4, Hpad = 12

    // GUARD (M4) TODO: a neighbour can only send r rows if it HAS r rows.
    // if (rows < r):
    //     rank 0 prints "ERROR: Too many processes for this image/kernel (rows per process < k/2)"
    //     rank 0 frees img (free_image)
    //     EVERY rank calls MPI_Finalize() and returns 1
    // Every rank computes the same rows and r, so all of them take the same
    // branch and nobody is left waiting in MPI_Scatter.

    int* K = make_kernel(k);        // each rank makes its own kernel

    unsigned char* padded = NULL;   // Hpad rows, only on rank 0
    if (rank == 0) {
        padded = new unsigned char[Hpad * W];
        memcpy(padded, img, H * W);
        // extra rows = copies of the last row (not zeros), so the last real
        // row is filtered the same way as in seq
        for (int y = H; y < Hpad; y++)
            memcpy(padded + y * W, img + (H - 1) * W, W);
    }

    // local = r halo rows + my rows + r halo rows
    unsigned char* local = new unsigned char[(rows + 2 * r) * W];
    unsigned char* out = new unsigned char[rows * W];

    // my rows go after the top halo, at local + r*W
    MPI_Scatter(padded, rows * W, MPI_UNSIGNED_CHAR,
                local + r * W, rows * W, MPI_UNSIGNED_CHAR,
                0, MPI_COMM_WORLD);

    exchange_halos(local, rows, W, r, rank, p);

    // filter only my real rows (r .. r+rows-1); the halos are their neighbours
    double c0 = MPI_Wtime();
    filter_rows(local, W, rows + 2 * r, out, r, r + rows, k, K);
    double my_compute_ms = (MPI_Wtime() - c0) * 1000.0;

    unsigned char* result = NULL;   // Hpad rows, only on rank 0
    if (rank == 0)
        result = new unsigned char[Hpad * W];

    MPI_Gather(out, rows * W, MPI_UNSIGNED_CHAR,
               result, rows * W, MPI_UNSIGNED_CHAR,
               0, MPI_COMM_WORLD);
    double total_ms = (MPI_Wtime() - total0) * 1000.0;

    // compute time = the slowest rank's time
    double* times = NULL;
    if (rank == 0)
        times = new double[p];
    MPI_Gather(&my_compute_ms, 1, MPI_DOUBLE, times, 1, MPI_DOUBLE, 0, MPI_COMM_WORLD);

    int exit_code = 0;
    if (rank == 0) {
        double compute_ms = times[0];
        for (int i = 1; i < p; i++)
            if (times[i] > compute_ms)
                compute_ms = times[i];

        // save only the first H rows, the padding rows are dropped
        if (!save_gray(argv[2], result, W, H)) {
            cout << "ERROR: cannot save '" << argv[2] << "'" << endl;
            exit_code = 1;
        }
        else {
            cout << "RESULT,mpi," << W << "," << H << "," << k << "," << p << ","
                 << compute_ms << "," << total_ms << endl;
        }

        delete[] times;
        delete[] result;
        delete[] padded;
        free_image(img);
    }

    delete[] out;
    delete[] local;
    delete[] K;

    MPI_Finalize();
    return exit_code;
}
