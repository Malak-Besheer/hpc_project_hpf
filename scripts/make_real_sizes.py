#!/usr/bin/env python3
"""
Builds the benchmark sizes from ONE big real photo, by CROPPING (never stretching).
Usage:  python make_real_sizes.py "Project Images\\Renoir,_Pierre-Auguste_-_The_Two_Sisters,_On_the_Terrace.jpg"
        python make_real_sizes.py <photo> <outdir>        (outdir defaults to ./real_sizes)
Square sizes  : largest centered square of the photo, resized to 512/1024/2048/4096/8192
1920x1080     : largest centered 16:9 region, resized
1001x777      : largest centered region with that aspect ratio, resized (odd size test)
If the photo is smaller than a target size the script warns that it is upscaling.
The 8192 PNG is large (tens of MB): keep it out of Git, share via Drive.
"""
import os, sys
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

def center_crop_aspect(im, aw, ah):
    W, H = im.size
    if W * ah >= H * aw:            # image is wider than the target aspect
        h = H; w = round(H * aw / ah)
    else:
        w = W; h = round(W * ah / aw)
    x0, y0 = (W - w) // 2, (H - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h))

def make(im, tw, th, name, outdir):
    c = center_crop_aspect(im, tw, th)
    if c.width < tw or c.height < th:
        print(f"  WARNING: {name} upscales {c.width}x{c.height} -> {tw}x{th}")
    c.resize((tw, th), Image.LANCZOS).save(os.path.join(outdir, name), compress_level=3)
    print("wrote", name)

src = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "real_sizes"
os.makedirs(out, exist_ok=True)
base = os.path.splitext(os.path.basename(src))[0][:20].replace(",", "").replace(" ", "_")
im = Image.open(src).convert("RGB")
print("source:", im.size)
for s in (512, 1024, 2048, 4096, 8192):
    make(im, s, s, f"{base}_{s}x{s}.png", out)
make(im, 1920, 1080, f"{base}_1920x1080.png", out)
make(im, 1001, 777, f"{base}_1001x777_odd.png", out)
