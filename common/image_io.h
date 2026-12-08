#ifndef IMAGE_IO_H
#define IMAGE_IO_H

#ifndef _CRT_SECURE_NO_WARNINGS
#define _CRT_SECURE_NO_WARNINGS
#endif

#include <iostream>
using namespace std;

#define STB_IMAGE_IMPLEMENTATION
#include "stb_image.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "stb_image_write.h"

// Loads any PNG/JPG/BMP and converts it to 1-channel grayscale by hand.
// stb is used only to decode the file, in its own channel count; the
// conversion below is ours. Returns W*H bytes (free with free_image), or NULL on error.
inline unsigned char* load_gray(const char* path, int* W, int* H) {
    int channels = 0;
    unsigned char* raw = stbi_load(path, W, H, &channels, 0);   // 0 = keep the file's channels
    if (raw == NULL) {
        cout << "ERROR: cannot load '" << path << "': " << stbi_failure_reason() << endl;
        return NULL;
    }

    int n = (*W) * (*H);
    unsigned char* gray = new unsigned char[n];
    for (int i = 0; i < n; i++) {
        const unsigned char* p = raw + i * channels;
        if (channels >= 3)   // RGB or RGBA: luminance Y = 0.299R + 0.587G + 0.114B in integer form, alpha ignored
            gray[i] = (unsigned char)((77 * p[0] + 150 * p[1] + 29 * p[2]) >> 8);
        else                 // 1 = gray, 2 = gray + alpha: keep the gray value
            gray[i] = p[0];
    }

    stbi_image_free(raw);
    return gray;
}

// Saves a 1-channel image as PNG. Returns nonzero on success.
inline int save_gray(const char* path, const unsigned char* img, int W, int H) {
    return stbi_write_png(path, W, H, 1, img, W);
}

// Frees an image returned by load_gray.
inline void free_image(unsigned char* img) {
    delete[] img;
}

#endif