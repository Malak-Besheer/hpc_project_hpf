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

// Loads any PNG/JPG/BMP as 1-channel grayscale. Returns W*H bytes, or NULL on error.
inline unsigned char* load_gray(const char* path, int* W, int* H) {
    int channels = 0;
    unsigned char* img = stbi_load(path, W, H, &channels, 1);
    if (img == NULL)
        cout << "ERROR: cannot load '" << path << "': " << stbi_failure_reason() << endl;
    return img;
}

// Saves a 1-channel image as PNG. Returns nonzero on success.
inline int save_gray(const char* path, const unsigned char* img, int W, int H) {
    return stbi_write_png(path, W, H, 1, img, W);
}

// Frees an image returned by load_gray.
inline void free_image(unsigned char* img) {
    stbi_image_free(img);
}

#endif