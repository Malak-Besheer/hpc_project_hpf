
#include "image_io.h"   
#include "hpf.h"
#include <iostream>
#include <cstdlib>
#include <omp.h>        
using namespace std;

int main(int argc, char* argv[]) {
    if (argc < 3) {
        cout << "Usage: hpf_seq <input> <output> [k=3]" << endl;
        return 1;
    }

    int k = 3;
    if (argc >= 4)
        k = atoi(argv[3]);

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

    double t0 = omp_get_wtime();

    filter_rows(img, W, H, out, 0, H, k, K);

    double t1 = omp_get_wtime();
    double ms = (t1 - t0) * 1000.0;

    if (!save_gray(argv[2], out, W, H)) {
        cout << "ERROR: cannot save '" << argv[2] << "'" << endl;

        delete[] out;
        delete[] K;
        free_image(img);

        return 1;
    }

    cout << "RESULT,seq,"
        << W << ","
        << H << ","
        << k << ","
        << 1 << ","
        << ms << ","
        << ms << endl;

    delete[] out;
    delete[] K;
    free_image(img);

    return 0;
}
