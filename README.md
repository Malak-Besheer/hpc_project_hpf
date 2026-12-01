# hpc_project_hpf

HPC Project #2: Parallel High Pass Filter (3 versions: Sequential, OpenMP, MPI)

## Project Overview
This project implements a High Pass Filter (HPF) for grayscale images using three different approaches:

Sequential C++: Single-core execution.
OpenMP: Parallel execution using multiple threads and shared memory.
MPI: Parallel execution using multiple processes and distributed memory.

A high pass filter highlights edges and fine details by detecting rapid changes in pixel intensity.
The main objective is to implement the same filtering algorithm using all three approaches, verify their correctness, and compare their execution performance.

## Building and Running
Windows — Visual Studio 2022 (x64)
Open x64 Native Tools Command Prompt for VS 2022 and navigate to the repository root directory.

Sequential Version
Compile:
cl /EHsc /O2 /openmp /I common /I third_party seq\hpf_seq.cpp /Fe:hpf_seq.exe

Run:
hpf_seq.exe <input_image> <output_image> [k]

Example:
hpf_seq.exe images\scene_512x512.png output.png 3

The kernel size defaults to 3 if omitted.

OpenMP Version
Build and run instructions: To be added by M2.

MPI Version
Needs MS-MPI (runtime + SDK); the SDK sets MSMPI_INC and MSMPI_LIB64.
Compile:
cl /EHsc /O2 /I common /I third_party /I "%MSMPI_INC%." mpi\hpf_mpi.cpp /Fe:hpf_mpi.exe /link /LIBPATH:"%MSMPI_LIB64%." msmpi.lib

Run:
mpiexec -n <P> hpf_mpi.exe <input_image> <output_image> [k]

Example:
mpiexec -n 4 hpf_mpi.exe benchmark\lena_1001x777_odd.png output.png 3

Design notes: docs/mpi_design.md


## Program Output
Each implementation prints a result line using the following CSV format:

RESULT,<version>,<W>,<H>,<k>,<p>,<compute_ms>,<total_ms>

Field	Description

version	Implementation: seq, omp, or mpi
W	Image width
H	Image height
k	Kernel size
p	Number of threads or processes
compute_ms	Filtering computation time in milliseconds
total_ms	Total execution time in milliseconds


## Test images (M5)

Synthetic, deterministic images made for the Project #2 test plan. No copyright issues; safe to commit.
Run `python fetch_real_photos.py` on a machine with internet to add real photos (Kodak 24 + large Unsplash photos).

## scene/  (same picture rendered at each size: sky, sun, mountains, tiles, hatching, a thin pole)
scene_512x512.png, scene_1024x1024.png (+ .bmp), scene_2048x2048.png, scene_4096x4096.png,
scene_8192x8192.png (~48 MB: share via Drive, do not commit), scene_1920x1080_fullhd.png (+ .jpg),
scene_1001x777_odd.png

## patterns/  (1024x1024 gray, each tests something specific)
flat128 / black / white -> HPF output must be flat 128 everywhere (sanity check)
gradient_h / gradient_v -> constant raw sum 0 inside, only borders may differ
checker_32, stripes_v_8, stripes_h_8, diagonal_lines, siemens_star, circles, text -> strong edges, all directions
noise_uniform, salt_pepper -> worst case for clamping (0 and 255)
dots_sparse, impulse_center -> single bright pixel: expected raw = 4*255 (k=3), clamps to 255; neighbours = 128-255 -> 0
step_edge -> one clean vertical edge in the middle, rows identical (good for spotting wrong halo rows)

## edge_cases/
tiny_5x5.png (the hand example), wide_100x7.png and tall_7x100.png (very few rows: test the
"too many processes" guard, e.g. mpiexec -n 8), scene_512x512_RGBA.png (4 channels, alpha ramp: stb must convert to gray)

## Still to do yourself
- missing file path, and k = 4 (even) must be rejected: these need no image
- Test the formats: .png, .jpg, .bmp all appear above
