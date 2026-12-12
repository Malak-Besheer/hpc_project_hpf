# hpc_project_hpf

HPC Project #2: Parallel High Pass Filter, written three times: sequential, OpenMP and MPI.

The filter runs on grayscale images. It brings out edges and fine detail, the places where the brightness changes quickly. All three versions use the same filter code, so we can check that they give the same output and then compare their speed.

- Sequential: plain C++ on one core.
- OpenMP: threads sharing one copy of the image.
- MPI: separate processes, each with its own memory, exchanging data by messages.

## Team

| Role | Name | Student ID |
|------|------|-----------|
| M1 Lead / Core / Sequential | Malak Besheer | 23P0336 |
| M2 OpenMP + Build | Rawan Hany | 23P0393 |
| M3 MPI distribution | Islam El Sheikh | 23P0434 |
| M4 MPI halo + Bonus | Lina Tamer | 23P0234 |
| M5 Tests / Benchmarks / Report | Youssef Mounir | 23P0194 |

## Building and running

Windows: Visual Studio with the C++ build tools (x64). Open the "x64 Native Tools Command Prompt" for your installed version and `cd` to the repo root. The shared Visual Studio solution was verified with Visual Studio 2026 (v145).

### Sequential

```
cl /EHsc /O2 /openmp /I common /I third_party seq\hpf_seq.cpp /Fe:hpf_seq.exe
hpf_seq.exe <input_image> <output_image> [k]
hpf_seq.exe images\synthetic\scene\scene_512x512.png tmp_output.png 3
```

k is 3 if you leave it out. (`/openmp` is only there for the `omp_get_wtime` timer.)


Hand check of the filter on a 5x5 image:

```
cl /EHsc /O2 /I common seq\test_hand.cpp /Fe:test_hand.exe
test_hand.exe
```

It prints the filtered 5x5 values. The hand calculation is in `docs/HPF_manual_verification.jpeg` and the program output in `docs/HPF_actual_output.jpg`.

### OpenMP

Threads filter different rows of the same image. They read the shared input and write to separate output rows, so no locks are needed.

```cmd
build\build_windows.cmd omp
build\hpf_omp.exe <input_image> <output_image> [k] [threads] [schedule]
build\hpf_omp.exe images\synthetic\scene\scene_512x512.png build\output_omp.png 3 4 static
```

Defaults: k = 3, threads = 4, static schedule. k must be odd and at least 3, and threads must be positive. The other schedules are dynamic (16 rows per chunk) and guided.

Build the sequential version too before running the tests:

```cmd
build\build_windows.cmd seq
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -Out tmp_omp_check\correctness_288_new.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\check_omp.ps1 -AllImages -Ks "3,5,7,9" -Threads "1,2,4,8" -Schedules "static" -Out tmp_omp_check\correctness_full_new.csv
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\bench_omp.ps1
```

The `THREADS,requested,actual` line shows the measured team size; `RESULT` keeps its original format. The benchmark records actual threads and stops if they differ from the request. Named `-Out` CSV files cannot overwrite existing files; omitting it keeps the old default.

The original tests passed 288/288 and 944/944 byte comparisons. The benchmark uses the median of five filtering times per configuration. After adding team-size measurement, the 288 representative tests passed again. In the updated benchmark, all 80 OpenMP runs used the requested team size. On the i5-10300H, eight actual threads gave the best static speedups: 3.67x for k = 3 and 3.98x for k = 9. See [OpenMP notes](docs/omp_notes.md) for the test setup and results.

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
# Build the three programs and run the C++ correctness suite:
make -C build test
```

The Linux/OpenMPI build and test matrix were run under WSL2 Ubuntu. Portability
to other MPI implementations and Linux hosts remains unverified.

The C++ test suite checks the filter against an independent reference, then
executes all three programs on generated grayscale, RGB and RGBA images with
odd/non-square dimensions and k = 3, 5 and 9. It checks OpenMP thread counts
and schedules, MPI rank counts and halos, and rejects invalid kernels and an
MPI block that is too short for the halo. On WSL Ubuntu, install the compiler
toolchain if needed with `sudo apt install build-essential openmpi-bin
libopenmpi-dev python3`, then run `make -C build test` from the repository
root. The MPI test uses `timeout`, included in the standard Ubuntu coreutils.

The complete M5 benchmark matrix uses the five square input sizes in
`benchmark/`, k = 3, 5, 9, 1/2/4/8/16 OpenMP threads and MPI processes, and five
runs per setting. Run it from WSL after building with:

```bash
make -C build all
bash scripts/bench_m5.sh
```

It records every run in `benchmark/m5_wsl_raw.csv` and per-setting medians,
compute and end-to-end speedups, and efficiencies in
`benchmark/m5_wsl_summary.csv`. It refuses to overwrite existing output files;
pass two alternate CSV paths to save another run:

```bash
bash scripts/bench_m5.sh benchmark/m5_wsl_rerun_raw.csv benchmark/m5_wsl_rerun_summary.csv
```

## What the programs print

At the end, each program prints a RESULT CSV line (OpenMP also prints THREADS):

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
- tiny_5x5.png: a tiny 5x5 test image (smaller than most kernels need rows for).
- wide_100x7.png, tall_7x100.png: very few rows, for the "too many processes" guard (e.g. `mpiexec -n 8`).
- scene_512x512_RGBA.png: 4 channels with an alpha ramp; our load_gray converts it to gray by hand (alpha ignored).

### Input validation and formats
- OpenMP: missing file, even kernel, kernel smaller than 3, zero/negative threads, unknown schedule and missing arguments were manually checked; all produced the expected messages. Exit codes were not separately recorded.
- Sequential: missing file, even kernel (k = 4) and kernel smaller than 3 (k = 1) were manually checked on the final build; each prints an error message.
- MPI invalid-input coverage should be documented by their respective owners.
- Formats: .png, .jpg and .bmp all appear above.

## Final report

The final Word report and PDF are generated from the ordered Markdown
contributions in `report/`. The supplied cover is recreated with editable,
centered text, a cover-only frame, and a larger logo; only the logo remains an
image. The report exporter renders the pages first, then adds a table of
contents and page-numbered lists of figures and tables. Install the Python
packages and run this Windows
command from the repository root:

```powershell
python -m pip install python-docx Markdown
python scripts\export_final_report_pdf.py --overwrite
```

The export uses Microsoft Edge and Poppler's `pdftotext`. Both files are
written to `report\Final Report\`.
