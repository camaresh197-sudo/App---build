"""Picture beside model: full.png (both views), and face.png (upper face, close).   python3 compare.py PICTURE WORKDIR"""
import sys, os
from PIL import Image
PHOTO, D = sys.argv[1:3]; k = 1100 / 620; p = Image.open(PHOTO).convert("RGB")
FRONT, SIDE = (1085, 40, 1490, 660), (150, 40, 680, 660)
r = [Image.open(os.path.join(D, "look_" + v + ".png")).convert("RGB") for v in ("front", "side")]
rows = [[p.crop(b).resize(r_.size, Image.LANCZOS), r_] for b, r_ in zip((FRONT, SIDE), r)]
W = max(a.width + b.width + 8 for a, b in rows)
def band(a, b):
    o = Image.new("RGB", (a.width + b.width + 8, a.height)); o.paste(a, (0, 0)); o.paste(b, (a.width + 8, 0)); return o.resize((W, round(o.height * W / o.width)), Image.LANCZOS)
bands = [band(a, b) for a, b in rows]; full = Image.new("RGB", (W, sum(o.height for o in bands) + 8)); full.paste(bands[0], (0, 0)); full.paste(bands[1], (0, bands[0].height + 8))
full.save(os.path.join(D, "full.png"))
box = (1180, 230, 1395, 540); size = (645, 930)
a = p.crop(box).resize(size, Image.BICUBIC); b = r[0].crop(tuple(round((v - c) * k) for v, c in zip(box, FRONT[:2] * 2))).resize(size, Image.BICUBIC)
face = Image.new("RGB", (size[0] * 2 + 10, size[1])); face.paste(a, (0, 0)); face.paste(b, (size[0] + 10, 0)); face.save(os.path.join(D, "face.png"))
