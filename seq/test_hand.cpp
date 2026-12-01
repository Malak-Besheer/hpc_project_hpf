
#include <iostream>
#include "hpf.h"
using namespace std;

int main() {
    unsigned char img[25] = {
        60, 10, 10, 10, 10,
        10, 10, 10, 10, 10,
        10, 10, 50, 10, 10,
        10, 10, 10, 10, 10,
        10, 10, 10, 10, 10
    };

    unsigned char out[25], out2[25];

    int* K = make_kernel(3);

    if (K == NULL) {
        cout << "Kernel creation failed" << endl;
        return 1;
    }

    // Check the 3x3 kernel
    int expected[9] = {
         0, -1,  0,
        -1,  4, -1,
         0, -1,  0
    };

    int correct = 1;

    for (int i = 0; i < 9; i++) {
        if (K[i] != expected[i])
            correct = 0;
    }

    cout << "3x3 kernel correct: " << (correct ? "YES" : "NO") << endl;

    // Process all rows together
    filter_rows(img, 5, 5, out, 0, 5, 3, K);

    // Process one row at a time
    for (int y = 0; y < 5; y++)
        filter_rows(img, 5, 5, out2 + y * 5, y, y + 1, 3, K);

    // Print the output
    cout << "\nFiltered image:" << endl;

    for (int y = 0; y < 5; y++) {
        for (int x = 0; x < 5; x++)
            cout << (int)out[y * 5 + x] << "\t";
        cout << endl;
    }

    // Compare both results
    int same = 1;

    for (int i = 0; i < 25; i++) {
        if (out[i] != out2[i])
            same = 0;
    }

    cout << "\nPer-row calls identical: " << (same ? "YES" : "NO") << endl;

    // Test invalid kernel size
    int* bad = make_kernel(4);

    cout << "make_kernel(4) is " << (bad == NULL ? "NULL (good)" : "WRONG") << endl;

    delete[] bad;
    delete[] K;

    return 0;
}
