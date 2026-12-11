#include "hpf.h"
#include "image_io.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>
#include <sys/wait.h>

namespace {

struct TestImage {
    std::string name;
    int width;
    int height;
    int channels;
    std::vector<unsigned char> pixels;
    std::vector<unsigned char> gray;
};

int failures = 0;

void check(bool condition, const std::string& message) {
    if (!condition) {
        std::cerr << "FAIL: " << message << std::endl;
        ++failures;
    }
}

std::vector<unsigned char> reference_filter(
    const std::vector<unsigned char>& input, int width, int height, int k) {
    std::vector<unsigned char> output(width * height);
    const int radius = k / 2;

    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            int sum = 0;
            for (int ky = -radius; ky <= radius; ++ky) {
                const int yy = (y + ky < 0) ? 0 :
                    ((y + ky >= height) ? height - 1 : y + ky);
                for (int kx = -radius; kx <= radius; ++kx) {
                    const int xx = (x + kx < 0) ? 0 :
                        ((x + kx >= width) ? width - 1 : x + kx);
                    int weight;
                    if (k == 3) {
                        weight = (ky == 0 && kx == 0) ? 4 :
                            ((ky == 0 || kx == 0) ? -1 : 0);
                    } else {
                        weight = (ky == 0 && kx == 0) ? k * k - 1 : -1;
                    }
                    sum += weight * input[yy * width + xx];
                }
            }
            const int value = 128 + sum;
            output[y * width + x] = static_cast<unsigned char>(
                value < 0 ? 0 : (value > 255 ? 255 : value));
        }
    }
    return output;
}

void test_filter_core() {
    const int expected3[9] = { 0, -1, 0, -1, 4, -1, 0, -1, 0 };
    const int invalidK[] = { -3, 0, 1, 2, 4 };

    int* kernel = make_kernel(3);
    check(kernel != NULL, "make_kernel(3) returns a kernel");
    if (kernel != NULL) {
        for (int i = 0; i < 9; ++i)
            check(kernel[i] == expected3[i], "3x3 kernel matches the specification");
        delete[] kernel;
    }

    for (int k = 5; k <= 9; k += 2) {
        kernel = make_kernel(k);
        check(kernel != NULL, "make_kernel accepts odd k=" + std::to_string(k));
        if (kernel == NULL) continue;
        for (int i = 0; i < k * k; ++i) {
            const int expected = (i == (k / 2) * k + k / 2) ? k * k - 1 : -1;
            check(kernel[i] == expected, "bonus kernel weights for k=" + std::to_string(k));
        }
        delete[] kernel;
    }

    for (size_t i = 0; i < sizeof(invalidK) / sizeof(invalidK[0]); ++i) {
        kernel = make_kernel(invalidK[i]);
        check(kernel == NULL, "make_kernel rejects k=" + std::to_string(invalidK[i]));
        delete[] kernel;
    }

    const int dimensions[][2] = { { 1, 1 }, { 2, 3 }, { 5, 5 }, { 7, 11 } };
    const int kernels[] = { 3, 5, 9 };
    for (size_t d = 0; d < sizeof(dimensions) / sizeof(dimensions[0]); ++d) {
        const int width = dimensions[d][0];
        const int height = dimensions[d][1];
        std::vector<unsigned char> input(width * height);
        for (int i = 0; i < width * height; ++i)
            input[i] = static_cast<unsigned char>((i * 73 + 19) % 256);

        for (size_t ki = 0; ki < sizeof(kernels) / sizeof(kernels[0]); ++ki) {
            const int k = kernels[ki];
            const std::vector<unsigned char> expected =
                reference_filter(input, width, height, k);
            kernel = make_kernel(k);
            std::vector<unsigned char> actual(width * height, 0);
            filter_rows(input.data(), width, height, actual.data(), 0, height, k, kernel);
            check(actual == expected, "filter output and replicated borders for " +
                std::to_string(width) + "x" + std::to_string(height) + " k=" +
                std::to_string(k));

            for (int row = 0; row < height; ++row) {
                std::vector<unsigned char> oneRow(width, 0);
                filter_rows(input.data(), width, height, oneRow.data(), row, row + 1, k, kernel);
                check(std::equal(oneRow.begin(), oneRow.end(),
                    expected.begin() + row * width),
                    "single-row filter call for k=" + std::to_string(k));
            }
            delete[] kernel;
        }
    }
}

TestImage make_image(const std::string& name, int width, int height, int channels) {
    TestImage image;
    image.name = name;
    image.width = width;
    image.height = height;
    image.channels = channels;
    image.pixels.resize(width * height * channels);
    image.gray.resize(width * height);

    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const int i = y * width + x;
            const unsigned char red = static_cast<unsigned char>((x * 37 + y * 11) % 256);
            const unsigned char green = static_cast<unsigned char>((x * 13 + y * 53 + 17) % 256);
            const unsigned char blue = static_cast<unsigned char>((x * 71 + y * 7 + 91) % 256);
            image.pixels[i * channels] = red;
            if (channels >= 3) {
                image.pixels[i * channels + 1] = green;
                image.pixels[i * channels + 2] = blue;
                if (channels == 4)
                    image.pixels[i * channels + 3] = static_cast<unsigned char>((i * 29) % 256);
                image.gray[i] = static_cast<unsigned char>(
                    (77 * red + 150 * green + 29 * blue) >> 8);
            } else {
                image.gray[i] = red;
            }
        }
    }
    return image;
}

bool write_image(const TestImage& image, const std::string& path) {
    return stbi_write_png(path.c_str(), image.width, image.height, image.channels,
        image.pixels.data(), image.width * image.channels) != 0;
}

std::string shell_quote(const std::string& value) {
    std::string quoted = "'";
    for (size_t i = 0; i < value.size(); ++i) {
        if (value[i] == '\'') quoted += "'\\''";
        else quoted += value[i];
    }
    return quoted + "'";
}

int run_command(const std::string& command) {
    const int status = std::system((command + " > build/m5_test.log 2>&1").c_str());
    if (status == -1 || !WIFEXITED(status)) return -1;
    return WEXITSTATUS(status);
}

bool log_contains(const std::string& expected) {
    std::ifstream log("build/m5_test.log");
    const std::string contents((std::istreambuf_iterator<char>(log)),
        std::istreambuf_iterator<char>());
    return contents.find(expected) != std::string::npos;
}

bool output_matches(const std::string& path,
    const std::vector<unsigned char>& expected, int width, int height) {
    int actualWidth = 0;
    int actualHeight = 0;
    unsigned char* actual = load_gray(path.c_str(), &actualWidth, &actualHeight);
    if (actual == NULL) return false;
    const bool matches = actualWidth == width && actualHeight == height &&
        std::equal(expected.begin(), expected.end(), actual);
    free_image(actual);
    return matches;
}

void test_executables() {
    const TestImage images[] = {
        make_image("tiny_gray", 5, 5, 1),
        make_image("odd_rgba_narrow", 7, 19, 4),
        make_image("odd_rgb", 19, 23, 3)
    };
    const int kernels[] = { 3, 5, 9 };
    const int threads[] = { 1, 2, 4, 8 };
    const char* schedules[] = { "static", "dynamic", "guided" };
    const int processes[] = { 1, 2, 3, 4 };
    const std::string inputPath = "build/m5_input.png";
    const std::string outputPath = "build/m5_output.png";

    for (size_t imageIndex = 0; imageIndex < sizeof(images) / sizeof(images[0]); ++imageIndex) {
        const TestImage& image = images[imageIndex];
        check(write_image(image, inputPath), "write test input " + image.name);
        if (failures != 0) continue;

        for (size_t ki = 0; ki < sizeof(kernels) / sizeof(kernels[0]); ++ki) {
            const int k = kernels[ki];
            const std::vector<unsigned char> expected =
                reference_filter(image.gray, image.width, image.height, k);
            const std::string kArg = std::to_string(k);

            std::remove(outputPath.c_str());
            int status = run_command("./build/hpf_seq " + shell_quote(inputPath) + " " +
                shell_quote(outputPath) + " " + kArg);
            check(status == 0 && output_matches(outputPath, expected, image.width, image.height),
                "sequential " + image.name + " k=" + kArg);

            for (size_t ti = 0; ti < sizeof(threads) / sizeof(threads[0]); ++ti) {
                for (size_t si = 0; si < sizeof(schedules) / sizeof(schedules[0]); ++si) {
                    std::remove(outputPath.c_str());
                    status = run_command("OMP_DYNAMIC=FALSE ./build/hpf_omp " +
                        shell_quote(inputPath) + " " + shell_quote(outputPath) + " " +
                        kArg + " " + std::to_string(threads[ti]) + " " + schedules[si]);
                    check(status == 0 &&
                        output_matches(outputPath, expected, image.width, image.height),
                        "OpenMP " + image.name + " k=" + kArg + " threads=" +
                        std::to_string(threads[ti]) + " schedule=" + schedules[si]);
                }
            }

            for (size_t pi = 0; pi < sizeof(processes) / sizeof(processes[0]); ++pi) {
                const int p = processes[pi];
                if ((image.height + p - 1) / p < k / 2) continue;
                std::remove(outputPath.c_str());
                const std::string mpiCommand =
                    "OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 "
                    "OMPI_MCA_rmaps_base_oversubscribe=1 timeout -k 5s 30s "
                    "mpirun --oversubscribe -n " +
                    std::to_string(p) + " ./build/hpf_mpi " + shell_quote(inputPath) +
                    " " + shell_quote(outputPath) + " " + kArg;
                status = run_command(mpiCommand);
                check(status == 0 &&
                    output_matches(outputPath, expected, image.width, image.height),
                    "MPI " + image.name + " k=" + kArg + " processes=" +
                    std::to_string(p));
            }
        }
    }

    TestImage guardImage = make_image("mpi_guard", 5, 5, 1);
    check(write_image(guardImage, inputPath), "write MPI guard input");
    std::remove(outputPath.c_str());
    int status = run_command(
        "OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 "
        "OMPI_MCA_rmaps_base_oversubscribe=1 timeout -k 5s 30s "
        "mpirun --oversubscribe -n 4 "
        "./build/hpf_mpi " + shell_quote(inputPath) + " " +
        shell_quote(outputPath) + " 9");
    check(status != 0 && status != 124 && status != 137 &&
        log_contains("Too many processes") &&
        !std::ifstream(outputPath.c_str()).good(),
        "MPI rejects a block too short for the halo without writing output");

    const std::string versions[] = {
        "./build/hpf_seq", "./build/hpf_omp"
    };
    for (size_t i = 0; i < sizeof(versions) / sizeof(versions[0]); ++i) {
        std::remove(outputPath.c_str());
        status = run_command(versions[i] + " " + shell_quote(inputPath) + " " +
            shell_quote(outputPath) + " 4");
        check(status != 0 && log_contains("k must be odd and >= 3") &&
            !std::ifstream(outputPath.c_str()).good(),
            "invalid even kernel rejected by " + versions[i]);
    }
    std::remove(outputPath.c_str());
    status = run_command(
        "OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1 "
        "OMPI_MCA_rmaps_base_oversubscribe=1 timeout -k 5s 30s "
        "mpirun --oversubscribe -n 2 "
        "./build/hpf_mpi " + shell_quote(inputPath) + " " +
        shell_quote(outputPath) + " 4");
    check(status != 0 && status != 124 && status != 137 &&
        log_contains("k must be odd and >= 3") &&
        !std::ifstream(outputPath.c_str()).good(),
        "invalid even kernel rejected by MPI without writing output");
    std::remove(inputPath.c_str());
    std::remove(outputPath.c_str());
    std::remove("build/m5_test.log");
}

} // namespace

int main() {
    test_filter_core();
    if (failures == 0) test_executables();
    if (failures == 0) {
        std::cout << "PASS: C++ reference, sequential, OpenMP, MPI, borders, "
            "grayscale conversion, kernels 3/5/9, and input guards" << std::endl;
        return 0;
    }
    std::cerr << "FAILURES: " << failures << std::endl;
    return 1;
}
