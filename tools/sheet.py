#!/usr/bin/env python3
"""Tile many PNG frames into one labelled contact sheet, so a check is one image
read instead of one per frame (fewer tool calls, fewer rounds).

Usage:
    python3 tools/sheet.py OUT.png IN1.png IN2.png ...      # or a folder
    python3 tools/sheet.py OUT.png renders/ --cols 6 --every 2

The sheet is at most 1568 px on its long edge (larger images are scaled down
before the model sees them anyway). Each tile is labelled with its file name.
"""
import argparse
import math
import os

from PIL import Image, ImageDraw

MAX_EDGE = 1568

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("inputs", nargs="+")
ap.add_argument("--cols", type=int, default=0, help="columns (default: near-square grid)")
ap.add_argument("--every", type=int, default=1, help="keep every Nth frame")
a = ap.parse_args()

paths = []
for p in a.inputs:
    if os.path.isdir(p):
        paths += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(".png"))
    else:
        paths.append(p)
paths = paths[::max(1, a.every)]
if not paths:
    raise SystemExit("no PNG inputs")

ims = [Image.open(p).convert("RGB") for p in paths]
tw, th = max(i.width for i in ims), max(i.height for i in ims)
cols = a.cols or math.ceil(math.sqrt(len(ims) * th / tw))
rows = math.ceil(len(ims) / cols)
label = 14
sheet = Image.new("RGB", (cols * tw, rows * (th + label)), (24, 24, 24))
d = ImageDraw.Draw(sheet)
for k, (im, p) in enumerate(zip(ims, paths)):
    x, y = (k % cols) * tw, (k // cols) * (th + label)
    sheet.paste(im, (x, y + label))
    d.text((x + 3, y + 1), os.path.basename(p)[:40], fill=(230, 230, 230))
scale = min(1.0, MAX_EDGE / max(sheet.size))
if scale < 1:
    sheet = sheet.resize((round(sheet.width * scale), round(sheet.height * scale)), Image.LANCZOS)
sheet.save(a.out)
print(f"{a.out}: {len(ims)} tiles, {cols}x{rows}, {sheet.width}x{sheet.height}")
