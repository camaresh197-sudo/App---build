"""Assemble rendered tiles from render_check.py into per-clip contact sheets (run with `py`, which has PIL).
  py tools/pillar_anims/make_sheets.py <outdir> [--prefix check_] [--out <dir>] [--maxcols 7]
One PNG per clip: rows = yaws (wrapped to maxcols tiles per row), labelled with clip, time (s), yaw.
"""
import json, os, sys, math
from PIL import Image, ImageDraw

outdir = sys.argv[1]
prefix = sys.argv[sys.argv.index("--prefix") + 1] if "--prefix" in sys.argv else "check_"
out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else outdir
maxcols = int(sys.argv[sys.argv.index("--maxcols") + 1]) if "--maxcols" in sys.argv else 7
os.makedirs(out, exist_ok=True)
meta = json.load(open(os.path.join(outdir, "_meta_%s.json" % prefix.strip("_"))))
fps, fracs, yaws = meta["fps"], meta["fracs"], meta["yaws"]
tdir = os.path.join(outdir, "_tiles")
for clip in meta["clips"]:
    rows = []
    for yaw in yaws:
        tiles = []
        for i in range(len(fracs)):
            p = os.path.join(tdir, "%s%s__y%+04d__%02d.png" % (prefix, clip, int(round(yaw)), i))
            if not os.path.exists(p):
                continue
            tiles.append(Image.open(p).convert("RGB"))
        for k in range(0, len(tiles), maxcols):
            rows.append((yaw, k, tiles[k:k + maxcols]))
    if not rows:
        continue
    W, H = rows[0][2][0].size
    cols = max(len(r[2]) for r in rows)
    sheet = Image.new("RGB", (W * cols, H * len(rows)), (20, 16, 26))
    d = ImageDraw.Draw(sheet)
    dur = meta.get("dur", {}).get(clip)
    for r, (yaw, k0, tiles) in enumerate(rows):
        for c, im in enumerate(tiles):
            sheet.paste(im, (c * W, r * H))
            if meta.get("times"):
                t = float(meta["times"].split(",")[k0 + c])
            else:
                t = fracs[k0 + c] * dur if dur else fracs[k0 + c]
            d.text((c * W + 4, r * H + 3), "%s  t=%.2fs  yaw %+d" % (clip, t, yaw), fill=(255, 255, 255))
    op = os.path.join(out, prefix + clip + ".png")
    sheet.save(op)
    print("sheet", op, sheet.size)
