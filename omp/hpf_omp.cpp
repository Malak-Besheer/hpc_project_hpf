#include "image_io.h"
#include "hpf.h"
#include <iostream>
#include <cstdlib>
#include <cstring>
#include <omp.h>
using namespace std;

int main(int argc, char* argv[]) {
    if (argc < 3 || argc > 6) {
        cout << "Usage: hpf_omp <input> <output> [k=3] [threads=4] [static|dynamic|guided]" << endl;
        return 1;
    }

    int k = 3;
    int threads = 4;
    if (argc >= 4) k = atoi(argv[3]);
    if (argc >= 5) threads = atoi(argv[4]);
    const char* schedule = argc >= 6 ? argv[5] : "static";

    if (threads < 1) {
        cout << "ERROR: threads must be positive" << endl;
        return 1;
    }
    if (strcmp(schedule, "static") != 0 &&
        strcmp(schedule, "dynamic") != 0 &&
        strcmp(schedule, "guided") != 0) {
        cout << "ERROR: schedule must be static, dynamic or guided" << endl;
        return 1;
    }

    int* K = make_kernel(k);
    if (K == NULL) {
        cout << "ERROR: k must be odd and >= 3" << endl;
        return 1;
    }

    int W, H;
    unsigned char* img = load_gray(argv[1], &W, &H);
    if (img == NULL) {
        delete[] K;
        return 1;
    }
    unsigned char* out = new unsigned char[W * H];

    omp_set_num_threads(threads);
    int actual_threads = 0;

    // Time filtering only, including the parallel region overhead.
    double t0 = omp_get_wtime();
    if (strcmp(schedule, "dynamic") == 0) {
        #pragma omp parallel for schedule(dynamic, 16)
        for (int y = 0; y < H; y++) {
            // Only the iteration for row 0 records the team size.
            if (y == 0) actual_threads = omp_get_num_threads();
            filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
        }
    }
    else if (strcmp(schedule, "guided") == 0) {
        #pragma omp parallel for schedule(guided)
        for (int y = 0; y < H; y++) {
            // Only the iteration for row 0 records the team size.
            if (y == 0) actual_threads = omp_get_num_threads();
            filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
        }
    }
    else {
        #pragma omp parallel for schedule(static)
        for (int y = 0; y < H; y++) {
            // Only the iteration for row 0 records the team size.
            if (y == 0) actual_threads = omp_get_num_threads();
            filter_rows(img, W, H, out + y * W, y, y + 1, k, K);
        }
    }
    double t1 = omp_get_wtime();
    double ms = (t1 - t0) * 1000.0;

    if (!save_gray(argv[2], out, W, H)) {
        cout << "ERROR: cannot save '" << argv[2] << "'" << endl;
        delete[] out;
        delete[] K;
        free_image(img);
        return 1;
    }

    cout << "THREADS," << threads << "," << actual_threads << endl;
    cout << "RESULT,omp," << W << "," << H << "," << k << ","
         << threads << "," << ms << "," << ms << endl;

    delete[] out;
    delete[] K;
    free_image(img);
    return 0;
}
