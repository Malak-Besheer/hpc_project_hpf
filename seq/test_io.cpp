#include "image_io.h"   /
#include <iostream>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) {
        cout << "usage: test_io <in> <out>" << endl;
        return 1;
    }

    int W, H;
    unsigned char* img = load_gray(argv[1], &W, &H);

    if (!img)
        return 1;

    cout << "Loaded " << W << " x " << H << endl;

    if (!save_gray(argv[2], img, W, H)) {
        cout << "save failed" << endl;
        free_image(img);
        return 1;
    }

    free_image(img);

    cout << "saved" << endl;
    return 0;
}