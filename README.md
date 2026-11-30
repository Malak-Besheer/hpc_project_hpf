# hpc_project_hpf

HPC Project #2: Parallel High Pass Filter (3 versions: Sequential, OpenMP, MPI)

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
