#!/usr/bin/env python3
"""
Downloads real, freely usable photos and builds the benchmark sizes from the HPF plan.
Run on YOUR machine (needs internet):   pip install pillow   then   python fetch_real_photos.py

Sources:
  * Kodak Lossless True Color Image Suite (24 photos, 768x512, released for unrestricted use)
    http://r0k.us/graphics/kodak/kodak/kodimNN.png
  * Picsum Photos (random Unsplash photos, free to use) https://picsum.photos/seed/<seed>/<w>/<h>.jpg
Output: ./real_photos/kodak/*.png, ./real_photos/large/*.jpg, ./real_photos/sizes/*.png
Not tested from the sandbox (no internet there) - if a URL fails, the script prints it and moves on.
"""
import os, sys, urllib.request
from PIL import Image

ROOT = "real_photos"
for d in ("kodak", "large", "sizes"):
    os.makedirs(os.path.join(ROOT, d), exist_ok=True)

def get(url, dst):
    if os.path.exists(dst):
        return True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dst, "wb") as f:
            f.write(r.read())
        print("ok  ", dst)
        return True
    except Exception as e:
        print("FAIL", url, e)
        return False

# 1) Kodak set
for i in range(1, 25):
    get(f"http://r0k.us/graphics/kodak/kodak/kodim{i:02d}.png",
        f"{ROOT}/kodak/kodim{i:02d}.png")

# 2) Large photos (change the seeds for different pictures; 4000x3000 is a safe size)
for seed in ["hpc1", "hpc2", "hpc3", "hpc4", "hpc5", "hpc6"]:
    get(f"https://picsum.photos/seed/{seed}/4000/3000.jpg", f"{ROOT}/large/{seed}_4000x3000.jpg")

# 3) Plan sizes from ONE chosen photo ("same picture resized", as in the plan)
src = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/large/hpc1_4000x3000.jpg"
if os.path.exists(src):
    im = Image.open(src).convert("RGB")
    for s in (512, 1024, 2048, 4096, 8192):
        im.resize((s, s), Image.LANCZOS).save(f"{ROOT}/sizes/photo_{s}x{s}.png")
    im.resize((1920, 1080), Image.LANCZOS).save(f"{ROOT}/sizes/photo_1920x1080.png")
    im.resize((1001, 777), Image.LANCZOS).save(f"{ROOT}/sizes/photo_1001x777_odd.png")
    print("built plan sizes from", src)
else:
    print("source photo missing, skipped plan sizes:", src)
