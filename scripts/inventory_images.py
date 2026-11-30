#!/usr/bin/env python3
"""
Usage:  python inventory_images.py <folder>
Needs:  pip install pillow
Output: prints a table, writes inventory.csv and contact_sheet.jpg (in the current folder)
Nothing is modified or uploaded; it only reads your images.
"""
import csv, os, sys
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None  # allow huge images (e.g. 19382x11838)
EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
THUMB, COLS, LABEL_H = 220, 6, 34

folder = sys.argv[1] if len(sys.argv) > 1 else "."
rows, thumbs = [], []

for dirpath, _, files in os.walk(folder):
    for name in sorted(files):
        if os.path.splitext(name)[1].lower() not in EXT:
            continue
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, folder)
        try:
            im = Image.open(path)
            w, h = im.size
            mode = im.mode
            if im.format == "JPEG":
                im.draft("RGB", (THUMB * 2, THUMB * 2))  # fast decode for big JPEGs
            t = im.convert("RGB")
            t.thumbnail((THUMB, THUMB))
            thumbs.append((rel, w, h, t))
            rows.append([rel, w, h, mode, round(os.path.getsize(path) / 1e6, 2), min(w, h)])
        except Exception as e:
            print("SKIP", rel, e)

rows.sort(key=lambda r: r[0].lower())
print(f"{'file':50} {'WxH':>13} {'mode':>5} {'MB':>7} {'max square':>10}")
for r in rows:
    print(f"{r[0][:50]:50} {str(r[1]) + 'x' + str(r[2]):>13} {r[3]:>5} {r[4]:>7} {r[5]:>10}")
print(f"\n{len(rows)} images")

with open("inventory.csv", "w", newline="") as f:
    wr = csv.writer(f)
    wr.writerow(["file", "width", "height", "mode", "size_MB", "max_square_crop"])
    wr.writerows(rows)

# contact sheet (first 60 images keeps the file small enough to upload)
thumbs.sort(key=lambda t: t[0].lower())
thumbs = thumbs[:60]
n_rows = (len(thumbs) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * THUMB, n_rows * (THUMB + LABEL_H)), (30, 30, 30))
d = ImageDraw.Draw(sheet)
for i, (rel, w, h, t) in enumerate(thumbs):
    x, y = (i % COLS) * THUMB, (i // COLS) * (THUMB + LABEL_H)
    sheet.paste(t, (x + (THUMB - t.width) // 2, y + (THUMB - t.height) // 2))
    d.text((x + 4, y + THUMB + 2), os.path.basename(rel)[:34], fill=(255, 255, 255))
    d.text((x + 4, y + THUMB + 16), f"{w}x{h}", fill=(180, 220, 255))
sheet.save("contact_sheet.jpg", quality=80)
print("wrote inventory.csv and contact_sheet.jpg")
