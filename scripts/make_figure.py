"""Make a report figure: grayscale input vs high-pass output, plus a zoomed crop of each.

Usage (run from the project root):
    python make_figure.py input.png output.png figure.png x y size [label]

x, y, size : top-left corner and side length of the square crop (same region in both images)
label      : optional text for the output title, default "k=3"
"""
import sys
from PIL import Image, ImageDraw

if len(sys.argv) < 7:
    sys.exit(__doc__)

inp, out, dest = sys.argv[1], sys.argv[2], sys.argv[3]
x, y, size = map(int, sys.argv[4:7])
label = sys.argv[7] if len(sys.argv) > 7 else "k=3"

# Load both as grayscale. convert("L") turns a colour image into gray,
# the same idea as stbi_load(..., 1) in the C++ code.
original = Image.open(inp).convert("L")
filtered = Image.open(out).convert("L")

if original.size != filtered.size:
    sys.exit("ERROR: input and output dimensions do not match.")

W, H = original.size
if x < 0 or y < 0 or size <= 0:
    sys.exit("ERROR: invalid crop coordinates.")
if x + size > W or y + size > H:
    sys.exit(f"ERROR: crop exceeds image boundaries (image is {W}x{H}).")

box = (x, y, x + size, y + size)

PANEL_W, PANEL_H = 800, 500

# Integer zoom so every pixel becomes a clean block, and the crop always fits the panel
zoom = max(1, PANEL_H // size)
original_crop = original.crop(box).resize((size * zoom, size * zoom), Image.NEAREST)
filtered_crop = filtered.crop(box).resize((size * zoom, size * zoom), Image.NEAREST)


def fit_image(img):
    result = img.copy()
    result.thumbnail((PANEL_W, PANEL_H))
    return result


original_full = fit_image(original)
filtered_full = fit_image(filtered)

margin, gap, label_h = 30, 25, 45
row1_h = PANEL_H + label_h
row2_h = size * zoom + label_h
canvas_w = 2 * PANEL_W + 2 * margin + gap
canvas_h = row1_h + row2_h + 3 * margin

canvas = Image.new("RGB", (canvas_w, canvas_h), "white")
draw = ImageDraw.Draw(canvas)


def add_panel(img, title, x_pos, y_pos):
    draw.text((x_pos, y_pos), title, fill="black")
    px = x_pos + (PANEL_W - img.width) // 2
    canvas.paste(img.convert("RGB"), (px, y_pos + label_h))


left_x = margin
right_x = margin + PANEL_W + gap
crop_y = margin + row1_h + margin

add_panel(original_full, "Original (grayscale input)", left_x, margin)
add_panel(filtered_full, f"HPF output ({label})", right_x, margin)
add_panel(original_crop, f"Zoomed input crop ({size}x{size} at x={x}, y={y}, zoom {zoom}x)", left_x, crop_y)
add_panel(filtered_crop, "Zoomed HPF crop (same region)", right_x, crop_y)

canvas.save(dest)
print("Comparison figure saved:", dest)