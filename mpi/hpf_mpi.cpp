// hpf_mpi.cpp - Parallel High Pass Filter, MPI version
//
// Owners: M3 (Islam)  = everything except the HALO section
//         M4 (Lina)   = the HALO (M4) section: exchange_halos() + the guard
//
// Run:    mpiexec -n <P> hpf_mpi <input> <output> [k=3]
//
// Plan (row decomposition):
//   1. rank 0 loads the image and checks k
//   2. MPI_Bcast {W, H, k}            -> every rank knows the sizes
//   3. pad H up to a multiple of p    -> MPI_Scatter needs equal pieces (Scatterv is not taught)
//   4. MPI_Scatter rows*W pixels      -> each rank gets its own block of rows
//   5. exchange_halos (M4)            -> each rank gets r = k/2 extra rows above and below
//   6. filter_rows on the local block -> the same function as the sequential version
//   7. MPI_Gather the output rows     -> rank 0 rebuilds the image, drops the padding, saves it

#include "image_io.h"   // must be first (contract): defines _CRT_SECURE_NO_WARNINGS + stb
#include "hpf.h"
#include <mpi.h>
#include <iostream>
#include <cstdlib>
#include <cstring>
using namespace std;

// ============================== HALO (M4) ==============================
// PLACEHOLDER until Lina delivers the real exchange_halos() and the guard.
// The real version swaps r rows with the neighbours (MPI_Sendrecv) and only
// replicates edge rows on rank 0 (top) and rank p-1 (bottom).
// This placeholder replicates the block's own edge rows on EVERY rank, so the
// program runs and -n 1 is already correct, but with p > 1 the rows next to
// each block border are wrong. That is expected until the real one is merged.
void exchange_halos(unsigned char* local, int rows, int W, int r, int rank, int p) {
    for (int i = 0; i < r; i++) {
        memcpy(local + i * W, local + r * W, W);                         // top halo    <- first real row
        memcpy(local + (r + rows + i) * W, local + (r + rows - 1) * W, W); // bottom halo <- last real row
    }
}
// GUARD (M4) goes in main(), at the place marked "GUARD (M4)".
// ========================== end of HALO (M4) ===========================

int main(int argc, char* argv[]) {
    MPI_Init(&argc, &argv);

    int rank, p;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &p);

    // ---- 1. Only rank 0 reads the arguments and the file ------------------
    // Files are read and written by one process only: all ranks reading the
    // same file would just repeat the work, and writing would collide.
    unsigned char* img = NULL;      // the full image, rank 0 only
    int info[3] = { 0, 0, 0 };      // {W, H, k}. W = 0 means "error, everyone stop".

    if (rank == 0) {
        if (argc < 3) {
            cout << "Usage: mpiexec -n <P> hpf_mpi <input> <output> [k=3]" << endl;
        }
        else {
            int k = 3;
            if (argc >= 4)
                k = atoi(argv[3]);

            int* test = make_kernel(k);         // only used to check that k is valid
            if (test == NULL) {
                cout << "ERROR: k must be odd and >= 3" << endl;
            }
            else {
                delete[] test;
                int W, H;
                img = load_gray(argv[1], &W, &H); // prints its own error message
                if (img != NULL) {
                    info[0] = W;
                    info[1] = H;
                    info[2] = k;
                }
            }
        }
    }

    // ---- 2. Broadcast {W, H, k} -------------------------------------------
    // Total time starts here (contract: mpi total = Bcast .. Gather).
    double total0 = MPI_Wtime();
    MPI_Bcast(info, 3, MPI_INT, 0, MPI_COMM_WORLD);

    if (info[0] == 0) {             // rank 0 already printed why
        MPI_Finalize();
        return 1;
    }

    int W = info[0];
    int H = info[1];
    int k = info[2];
    int r = k / 2;                  // halo rows needed above and below

    // ---- 3. Padding: H -> Hpad, a multiple of p ---------------------------
    // MPI_Scatter gives every rank the SAME number of elements, so H must be
    // divisible by p. If it is not, rank 0 adds extra rows at the bottom.
    int rows = (H + p - 1) / p;     // rows per rank (ceiling of H / p)
    int Hpad = rows * p;            // e.g. H = 10, p = 3 -> rows = 4, Hpad = 12

    // GUARD (M4): if rows < r, rank 0 prints an error, every rank frees,
    //             calls MPI_Finalize and returns.

    int* K = make_kernel(k);        // every rank builds its own copy (it is tiny)

    unsigned char* padded = NULL;   // Hpad rows, rank 0 only
    if (rank == 0) {
        padded = new unsigned char[Hpad * W];
        memcpy(padded, img, H * W);
        // Extra rows are copies of the last real row (row H-1), NOT zeros:
        // then row H-1 sees itself below it = border replication, exactly
        // like the sequential version. Their own output is thrown away later.
        for (int y = H; y < Hpad; y++)
            memcpy(padded + y * W, img + (H - 1) * W, W);
    }

    // ---- 4. Scatter the rows ----------------------------------------------
    // local = r halo rows + rows real rows + r halo rows.
    // The real rows go to local + r*W, leaving room for the halos.
    unsigned char* local = new unsigned char[(rows + 2 * r) * W];
    unsigned char* out = new unsigned char[rows * W];

    MPI_Scatter(padded, rows * W, MPI_UNSIGNED_CHAR,           // send: only used on rank 0
                local + r * W, rows * W, MPI_UNSIGNED_CHAR,    // receive: my real rows
                0, MPI_COMM_WORLD);

    // ---- 5. Halos (M4) ----------------------------------------------------
    exchange_halos(local, rows, W, r, rank, p);

    // ---- 6. Compute -------------------------------------------------------
    // Real rows are local rows r .. r+rows-1. The halos are rows 0..r-1 and
    // r+rows .. rows+2r-1, so filter_rows never has to clamp inside a block.
    double c0 = MPI_Wtime();
    filter_rows(local, W, rows + 2 * r, out, r, r + rows, k, K);
    double my_compute_ms = (MPI_Wtime() - c0) * 1000.0;

    // ---- 7. Gather the results to rank 0 ----------------------------------
    unsigned char* result = NULL;   // Hpad rows, rank 0 only
    if (rank == 0)
        result = new unsigned char[Hpad * W];

    MPI_Gather(out, rows * W, MPI_UNSIGNED_CHAR,
               result, rows * W, MPI_UNSIGNED_CHAR,
               0, MPI_COMM_WORLD);
    double total_ms = (MPI_Wtime() - total0) * 1000.0;

    // Each rank measured only its own compute time. Rank 0 collects all of
    // them and reports the slowest one: the job is done when the last rank is.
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

        // Crop = save only the first H rows; the padded rows are just not written.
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
