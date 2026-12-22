"""python3 flyer.py render.png flyer.png : his own face on a home-made flyer (render = front head view on the grey backdrop of a contact sheet)"""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
im = Image.open(sys.argv[1]).convert("RGB"); a = np.asarray(im, float); bg = a[4, 4]; k = np.clip((np.abs(a - bg).sum(2) - 14) / 26, 0, 1)[..., None]
W, H = 400, 482; pg = Image.new("RGB", (W, H), (250, 243, 222)); s = 372 / im.width; f = Image.fromarray(np.uint8(a)).resize((372, int(im.height * s)), Image.LANCZOS); m = Image.fromarray(np.uint8(k[..., 0] * 255)).resize(f.size, Image.LANCZOS); crop = (0, 0, f.width, min(f.height, 372)); pg.paste(f.crop(crop), (14, 16), m.crop(crop))
d = ImageDraw.Draw(pg); F = "/usr/share/fonts/opentype/inter/Inter-Black.otf"; d.rectangle((0, 392, W, H), fill=(255, 36, 146)); d.text((W // 2, 437), "IT'S ME!", font=ImageFont.truetype(F, 74), fill=(255, 255, 255), anchor="mm"); d.rectangle((0, 0, W - 1, H - 1), outline=(200, 190, 165), width=5); pg.save(sys.argv[2])
