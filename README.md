# hpc_project_hpf

HPC Project #2: Parallel High Pass Filter, written three times: sequential, OpenMP and MPI.

The filter runs on grayscale images. It brings out edges and fine detail, the places where the brightness changes quickly. All three versions use the same filter code, so we can check that they give the same output and then compare their speed.

- Sequential: plain C++ on one core.
- OpenMP: threads sharing one copy of the image.
- MPI: separate processes, each with its own memory, exchanging data by messages.

## Building and running

Windows: Visual Studio with the C++ build tools (x64). Open the "x64 Native Tools Command Prompt" for your installed version and `cd` to the repo root. The shared Visual Studio solution was verified with Visual Studio 2026 (v145).

### Sequential

```
cl /EHsc /O2 /openmp /I common /I third_party seq\hpf_seq.cpp /Fe:hpf_seq.exe
hpf_seq.exe <input_image> <output_image> [k]
hpf_seq.exe images\synthetic\scene\scene_512x512.png output.png 3
```

k is 3 if you leave it out. (`/openmp` is only there for the `omp_get_wtime` timer.)

### OpenMP

The OpenMP version distributes image rows among threads using shared memory and the same filter as the sequential version. Each thread writes to independent output rows.

```cmd
build\build_windows.cmd omp
build\hpf_omp.exe <input_image> <output_image> [k] [threads] [schedule]
build\hpf_omp.exe images\synthetic\scene\scene_512x512.png build\output_omp.png 3 4 static
```

Defaults: `k=3`, `threads=4`, `schedule=static`. Kernel sizes must be odd and at least 3; thread counts must be positive. Supported schedules are `static`, `dynamic` (16 rows per chunk) and `guided`.

#### OpenMP correctness and performance tests (Windows)

Build both executables before running the scripts:

```cmd
build\build_windows.cmd seq
build\build_windows.cmd omp
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1
copy tmp_omp_check\correctness.csv tmp_omp_check\correctness_288.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -AllImages -Ks "3,5,7,9" -Threads "1,2,4,8" -Schedules "static"
copy tmp_omp_check\correctness.csv tmp_omp_check\correctness_full.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\bench_omp.ps1
```

The correctness script compares output PNG files byte-for-byte with sequential output. The benchmark script records five runs per configuration and calculates median filtering times, speedup and efficiency. Results are written to `tmp_omp_check/` and `tmp_omp_bench/`.

| OpenMP test / measurement | Result |
|---|---:|
| Representative correctness tests | 288/288 |
| Full dataset tests (59 images, static) | 944/944 |
| Manual invalid-input checks | 7/7 |
| Benchmark measurements | 90 |
| Best tested thread count (static) | 8 |
| Best observed speedup, k=3 | 4.72x |
| Best observed speedup, k=9 | 4.04x |

The performance experiments used a 4096x4096 synthetic scene on an Intel Core i5-10300H (4 cores, 8 logical processors). Timings exclude image loading and saving. See [OpenMP notes](docs/omp_notes.md) for the complete methodology, results and limitations.

### MPI

You need MS-MPI, both the runtime and the SDK. The SDK installer normally sets `MSMPI_INC` and `MSMPI_LIB64`. If they are missing, configure them to point to the installed SDK Include and Lib/x64 folders, and add the MPI runtime Bin folder to PATH. Use paths appropriate to your machine.

```
cl /EHsc /O2 /I common /I third_party /I "%MSMPI_INC%." mpi\hpf_mpi.cpp /Fe:hpf_mpi.exe /link /LIBPATH:"%MSMPI_LIB64%." msmpi.lib
mpiexec -n <P> hpf_mpi.exe <input_image> <output_image> [k]
mpiexec -n 4 hpf_mpi.exe benchmark\lena_1001x777_odd.png output.png 3
```

How the image is split between processes: [docs/mpi_design.md](docs/mpi_design.md).

### Shared build configuration

The Windows build script supports `seq`, `omp`, `mpi` and `all`. From the repository root in the x64 Developer Command Prompt:

```cmd
build\build_windows.cmd all
```

MS-MPI runtime and SDK are required for MPI. The script places executables in `build/`.

For Visual Studio, open `build/visual_studio/HPF.sln`, select Release | x64 and build the solution. Retarget the projects to your installed C++ toolset if necessary. All three projects were rebuilt successfully with Visual Studio 2026 on Windows. Visual Studio executables are under `build/x64/Release/`.

On Linux with GCC, OpenMP and an MPI C++ compiler installed:

```bash
make -C build seq
make -C build omp
make -C build mpi
# Or build all three:
make -C build all
```

Linux MPI compilation and portability to other machines remain unverified.

## What the programs print

At the end, each program prints one CSV line:

```
RESULT,<version>,<W>,<H>,<k>,<p>,<compute_ms>,<total_ms>
```

| Field | Meaning |
|---|---|
| version | seq, omp or mpi |
| W, H | image width and height |
| k | kernel size |
| p | requested threads (omp) or processes (mpi); 1 for seq |
| compute_ms | time spent filtering, in ms |
| total_ms | filtering plus communication, in ms (same as compute_ms for seq and omp) |

## Test images (M5)

The synthetic images are generated by our scripts, so there are no copyright problems with committing them. `scripts/fetch_real_photos.py` downloads the real photos in `images/real/` (the 24 Kodak images and a few large Unsplash photos). It needs internet.

`benchmark/` has the same lena picture at every size we time: 512, 1024, 2048, 4096 and 8192 square, 1920x1080, and an odd 1001x777.

### images/synthetic/scene/
The same picture (sky, sun, mountains, tiles, hatching, a thin pole) at 512x512, 1024x1024 (also .bmp), 2048x2048, 4096x4096, 1920x1080 (also .jpg) and an odd 1001x777. The 8192x8192 version is about 48 MB, so it is shared on Drive and not committed.

### images/synthetic/patterns/
All 1024x1024 gray. Each one checks something specific:
- flat128, black, white: the output must be 128 everywhere.
- gradient_h, gradient_v: the raw sum is 0 inside, so only the borders can differ from 128.
- checker_32, stripes_v_8, stripes_h_8, diagonal_lines, siemens_star, circles, text: strong edges in every direction.
- noise_uniform, salt_pepper: worst case for clamping to 0 and 255.
- dots_sparse, impulse_center: one bright pixel. With k=3 its raw value is 4*255, which clamps to 255. Its neighbours get 128-255, which clamps to 0.
- step_edge: one vertical edge in the middle, every row the same. Good for the edge itself, but it can't catch a wrong halo row (every row is identical). stripes_h_8 can.

### images/synthetic/edge_cases/
- tiny_5x5.png: the hand example.
- wide_100x7.png, tall_7x100.png: very few rows, for the "too many processes" guard (e.g. `mpiexec -n 8`).
- scene_512x512_RGBA.png: 4 channels with an alpha ramp; stb has to convert it to gray.

### Input validation and formats
- OpenMP: missing file, even kernel, kernel smaller than 3, zero/negative threads, unknown schedule and missing arguments were manually checked; all produced the expected messages. Exit codes were not separately recorded.
- Sequential and MPI invalid-input coverage should be documented by their respective owners.
- Formats: .png, .jpg and .bmp all appear above.
