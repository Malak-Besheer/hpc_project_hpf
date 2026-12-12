# 1. Problem and sequential implementation

This section covers the problem, the kernel, our design decisions, a hand-worked check, input/output screenshots, and the shared code with the sequential program.

## 1.1 The problem

A high-pass filter keeps fast brightness changes (edges, fine detail) and removes slow ones (flat areas). In the output, a flat area stays a neutral gray. An edge becomes a light or dark line. The filter also amplifies noise, because noise is a fast change too.

- **Input:** any PNG, JPG or BMP, of any width and height. We convert it to grayscale.
- **Output:** a grayscale PNG with the same width and height.

The project text says the filter makes the image "sharper". Its sample picture, however, shows only edges on a gray background. We follow the sample picture.

## 1.2 The kernel

The filter uses a small grid of weights called a kernel. The spec gives this 3x3 kernel:

```
 0  -1   0
-1   4  -1
 0  -1   0
```

For every pixel we place the kernel on top of it, multiply each weight by the pixel under it, and add the results. This is called convolution. For the 3x3 kernel it means: 4 times the pixel, minus its up, down, left and right neighbours. The four corner weights are 0.

The weights add up to 0. So a flat area gives a sum of 0. Example: if all five pixels are 100, the sum is `4*100 - (100+100+100+100) = 0`.

- A pixel brighter than its neighbours gives a positive sum.
- A pixel darker than its neighbours gives a negative sum.

The kernel is symmetric, so we do not need to flip it.

**Bonus (any kernel size).** For odd k >= 5, every weight is -1 and the centre is `k*k - 1`. For k = 5 the centre is 24. These weights also add up to 0. For k = 3 we use the spec kernel above. The program rejects an even k and any k below 3. Section 4 explains the bonus in detail.

## 1.3 Design decisions

**Grayscale only.** Every input is converted to one gray value per pixel (0 = black, 255 = white). The stb library only decodes the file. The conversion is our own code in `load_gray`. For colour images (RGB or RGBA) it uses integer weights close to the standard luminance weights:

```
gray = (77*R + 150*G + 29*B) >> 8
```

The three weights add up to 256, so white (255,255,255) stays 255. The alpha channel is ignored. A gray image with alpha keeps its gray value. All three programs share this function, so they all see the same gray image.

**Border replication.** At the image border, some neighbours do not exist. A pixel outside the image takes the value of the nearest pixel inside. In code we clamp the row index to [0, H-1] and the column index to [0, W-1]. The other allowed option is zero padding, where outside pixels count as 0. With centre weight 4 that makes every border pixel look like a strong edge, and a bright frame appears. Replication avoids this.

**+128, then clamp to 0..255.** The raw sum can be negative or larger than 255, but a pixel must be 0 to 255. If we only cut negatives to 0, most of the picture would be black. We output `clamp(128 + sum, 0, 255)`. Now "no change" is mid-gray (128), and edges are light or dark lines on gray.

**Integer math only.** The kernel, the sums and the offset are all `int`. There are no floats. Integer results do not depend on the order of the additions. So the sequential, OpenMP and MPI programs must write byte-identical files. We use this to test correctness: any difference in even one byte is a bug.

**Separate output buffer.** The filter reads from the input image and writes to a different output array. It never overwrites a pixel it still needs. This also means each output pixel depends only on the input, which is what lets us split the work between threads and processes.

## 1.4 Hand-worked example

We tested the code on a small 5x5 image. The corner pixel is 60, the centre pixel is 50, and all other pixels are 10.

```
60 10 10 10 10
10 10 10 10 10
10 10 50 10 10
10 10 10 10 10
10 10 10 10 10
```

*Table 1. Hand-worked pixel calculations for the 3x3 filter.*

| Pixel | Up, down, left, right | Raw sum | 128 + sum | Output |
|---|---|---|---|---|
| (1,1) flat | 10, 10, 10, 10 | `4*10 - 40 = 0` | 128 | 128 |
| (1,2) edge | 10, 50, 10, 10 | `4*10 - 80 = -40` | 88 | 88 |
| (0,0) corner | 60, 10, 60, 10 | `4*60 - 140 = 100` | 228 | 228 |
| (2,2) bright dot | 10, 10, 10, 10 | `4*50 - 40 = 160` | 288 | 255 (clamped) |

At the corner (0,0) there is no pixel above or to the left. Border replication gives them the value 60, the pixel's own value.

The numbers can also be checked directly: the flat pixel has raw sum 0 and
stays at 128; the edge pixel has raw sum -40 and becomes 88; the corner pixel
uses replicated neighbours and becomes 228; and the bright centre reaches
288 before clamping to 255. The program output in Figure 1 prints these same
values. This text check replaces the handwritten calculation image.

![Figure 1: Program output for the 5x5 image](../docs/HPF_actual_output.jpg)

*Figure 1. Program output for the 5x5 filter test.*

The same test also calls `filter_rows` once for all rows and then once per row. Both give identical output. The OpenMP version calls the function once per row, so this shows that call style is safe.

## 1.5 Input and output screenshots

We ran the sequential program with k = 3 on four images: a photo of Aschaffenburg castle, a photo of two parrots (Kodak kodim23), the lena test image, and a synthetic step edge.

Each figure has four panels. Top left is the grayscale input. Top right is the filter output. The bottom row shows the same small region of both, enlarged so single pixels are visible. The crop position and the zoom factor are written above each panel and repeated in the caption.

What the outputs show:

- Flat areas (sky, plain background) become one uniform mid-gray.
- Edges (castle walls and towers, beaks, eye outlines, the hat brim) become thin light and dark lines.
- Fine texture (leaves, feathers, hair) gives many small bright and dark marks. This is also why the filter amplifies noise.
- In the full-size castle view the lines are faint. Most pixels are close to 128, and the picture is shrunk to fit the page. The zoomed crop shows the edges clearly.
- The step edge is one vertical edge in the middle. The output is gray everywhere except two pixel columns at the edge: a black one on the dark side and a white one on the bright side. The jump in brightness is large, so both results are clamped to 0 and 255. At full size this line is barely visible.

![Figure 2: castle photo, input and output](figs/fig1_castle.png)

*Figure 2. Aschaffenburg castle photo, 4351x2764. Top: grayscale input (left) and output (right). Bottom: 2x zoomed crop of the same 200x200 region at x = 2250, y = 900.*

![Figure 3: kodim23, input and output](figs/fig2_kodak.png)

*Figure 3. kodim23 (two parrots), 768x512. Top: grayscale input (left) and output (right). Bottom: 3x zoomed crop of the same 150x150 region at x = 430, y = 130.*

![Figure 4: synthetic step edge, input and output](figs/fig3_step.png)

*Figure 4. Synthetic step edge, 1024x1024. Top: grayscale input (left) and output (right). Bottom: 12x zoomed crop of the same 40x40 region at x = 492, y = 492. One vertical edge gives one black and one white pixel column on a gray background.*

![Figure 5: lena, input and output](figs/fig4_lena.png)

*Figure 5. lena 512x512. Top: grayscale input (left) and output (right). Bottom: 3x zoomed crop of the same 150x150 region at x = 220, y = 220.*

## 1.6 Shared code and the sequential program

All three programs include the same two header files. Only the way the work is split differs.

*Table 2. Shared image and filter helper files.*

| File | Contents |
|---|---|
| `third_party/stb_image.h`, `stb_image_write.h` | Library to decode image files and save PNG files. The TA approved it for reading and saving only. |
| `common/image_io.h` | `load_gray`, `save_gray`, `free_image` |
| `common/hpf.h` | `make_kernel`, `filter_rows` |

**image_io.h.**

- `load_gray(path, &W, &H)` loads the file, converts it to gray (see 1.3) and returns `W*H` bytes. The pixel in row y and column x is at index `y*W + x`. It returns NULL and prints an error if the file cannot be read.
- `save_gray(path, img, W, H)` saves a one-channel PNG.
- `free_image(img)` frees the array that `load_gray` returned.

**hpf.h.**

- `make_kernel(k)` returns a new `int[k*k]` array, or NULL if k is even or below 3.
- `filter_rows` computes a range of output rows:

```cpp
void filter_rows(const unsigned char* src, int W, int srcRows,
                 unsigned char* dst, int rowStart, int rowEnd,
                 int k, const int* K);
```

`src` is a block of `srcRows` rows with W pixels each. The function writes output rows `rowStart` to `rowEnd - 1`, and output row `y` goes to `dst[(y - rowStart)*W + x]`. Indexes that fall outside the block are clamped into it. That is the border replication from 1.3.

Every version uses this one function, so the filter maths exists only once. The versions differ in the call:

*Table 3. How each version calls the shared row filter.*

| Version | Call | Meaning |
|---|---|---|
| Sequential | `filter_rows(img, W, H, out, 0, H, k, K)` | all rows in one call |
| OpenMP | `filter_rows(img, W, H, out + y*W, y, y+1, k, K)` inside the parallel loop | each thread handles its own rows |
| MPI | `filter_rows(local, W, rows + 2*r, out, r, r + rows, k, K)` | a block of rows plus halo rows from the neighbours |

**Sequential program (`seq/hpf_seq.cpp`).** The steps, in order:

1. Read the input path, output path and optional k (default 3).
2. Build the kernel with `make_kernel`. Stop with an error if k is invalid.
3. Load the image with `load_gray`. Stop with an error if loading fails.
4. Allocate the output array.
5. Start the timer (`omp_get_wtime`).
6. Call `filter_rows` once for all rows.
7. Stop the timer.
8. Save the output with `save_gray`.
9. Print the result line.

![Figure 6: Flow chart of the sequential program](../docs/sequential_flow.png)

*Figure 6. Sequential program flowchart.*

Only the call to `filter_rows` is timed. Loading and saving the file are not included, because they are the same serial work in every version. The program prints one line:

```
RESULT,seq,<W>,<H>,<k>,1,<compute_ms>,<total_ms>
```

For the sequential program, `compute_ms` and `total_ms` are equal. Its time is called T_seq. It is the baseline for every speedup in Section 5.

**Cost.** For each pixel the program does `k*k` multiply-adds. For an image of W x H pixels the work is `O(W x H x k^2)`. The largest benchmark image is 8192x8192 = 67,108,864 pixels. With k = 3 that is 67,108,864 x 9 = about 604 million multiply-adds. With k = 9 it is 67,108,864 x 81 = about 5.4 billion. Each output pixel depends only on the input image, so rows can be computed independently. That is why this problem suits OpenMP and MPI.
