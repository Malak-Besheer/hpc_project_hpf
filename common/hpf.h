#ifndef HPF_H
#define HPF_H

#include <cstddef>   // NULL

// k must be odd and >= 3. Returns new int[k*k], or NULL if k is invalid.
// k = 3 -> the spec kernel. k >= 5 -> all -1, centre k*k-1. Caller frees with delete[].
inline int* make_kernel(int k) {
    if (k < 3 || k % 2 == 0) return NULL;
    int* K = new int[k * k];
    if (k == 3) {
        int spec[9] = { 0, -1,  0,
                       -1,  4, -1,
                        0, -1,  0 };
        for (int i = 0; i < 9; i++) K[i] = spec[i];
    }
    else {
        for (int i = 0; i < k * k; i++) K[i] = -1;
        K[(k / 2) * k + (k / 2)] = k * k - 1;
    }
    return K;
}

// Computes output rows [rowStart, rowEnd) of src.
// dst[(y - rowStart)*W + x] receives output row y.
inline void filter_rows(const unsigned char* src, int W, int srcRows,
    unsigned char* dst, int rowStart, int rowEnd,
    int k, const int* K) {
    int r = k / 2;
    for (int y = rowStart; y < rowEnd; y++) {
        for (int x = 0; x < W; x++) {
            int sum = 0;
            for (int ky = -r; ky <= r; ky++) {
                int yy = y + ky;
                if (yy < 0) yy = 0;
                if (yy > srcRows - 1) yy = srcRows - 1;
                for (int kx = -r; kx <= r; kx++) {
                    int xx = x + kx;
                    if (xx < 0) xx = 0;
                    if (xx > W - 1) xx = W - 1;
                    sum += K[(ky + r) * k + (kx + r)] * src[yy * W + xx];
                }
            }
            int v = 128 + sum;
            if (v < 0) v = 0;
            if (v > 255) v = 255;
            dst[(y - rowStart) * W + x] = (unsigned char)v;
        }
    }
}

#endif