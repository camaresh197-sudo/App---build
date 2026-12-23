"""Turns the renders of scenes.py into 1970s poster paintings and writes godot/hula/art/title/*.webp. Usage: python3 paint_poster.py RENDER_DIR [names]
Also: title.webp (the lettering), stains.webp (creases, wear, cup ring), beat_face.webp + beat_suit.webp (what the night did to him, over hero3d's textures)."""
import cv2, numpy as np, os, sys, math
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(HERE + "/../../godot/hula/art/title"); D = sys.argv[1]; os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(1974)
IMP = '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[deps]\n\nsource_file="res://art/title/%s.webp"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.88\nmipmaps/generate=true\nprocess/fix_alpha_border=true\ndetect_3d/compress_to=0\n'
def save(n, im, q=90): cv2.imwrite(f"{OUT}/{n}.webp", np.clip(im * 255, 0, 255).round().astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, q]); p = f"{OUT}/{n}.webp.import"; os.path.exists(p) or open(p, "w").write(IMP % n)
def fbm(h, w, s, o=5, seed=0):      # 0..1 cloud noise, s = size of the biggest blob in px
    r = np.random.default_rng(seed); y = np.zeros((h, w), np.float32); a = 1.0; t = 0
    for i in range(o): k = max(1.5, s / 2 ** i); y += a * cv2.resize(r.random((int(h / k) + 3, int(w / k) + 3)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC); t += a; a *= .55
    y /= t; return np.clip((y - .5) * 1.7 + .5, 0, 1)
def kuwahara(im, r=5, sectors=8, aniso=1.0):      # generalised, with sectors stretched along the brush direction: paint
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1); b = lambda x: cv2.GaussianBlur(x, (0, 0), r * .9); E, F, G = b(gx * gx), b(gx * gy), b(gy * gy); th = .5 * np.arctan2(2 * F, E - G) + np.pi / 2; an = np.sqrt((E - G) ** 2 + 4 * F * F) / (E + G + 1e-6)
    h, w = g.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); ct, st = np.cos(th), np.sin(th); num = np.zeros_like(im); den = np.zeros((h, w, 1), np.float32); la, sh = 1 + aniso * an, 1 / (1 + .6 * aniso * an)
    for s in range(sectors):
        m = np.zeros_like(im); q = np.zeros_like(im); W = 0
        for rr in (.35, .7, 1.0):
            for da in (-.35, 0, .35):
                a = 2 * np.pi * (s + da) / sectors; ux, uy = rr * r * math.cos(a), rr * r * math.sin(a); dx, dy = ux * la * ct - uy * sh * st, ux * la * st + uy * sh * ct; p = cv2.remap(im, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); k = math.exp(-1.2 * rr * rr); m += p * k; q += p * p * k; W += k
        m += im * 1.0; q += im * im; W += 1; m /= W; v = np.maximum(0, q / W - m * m).sum(2, keepdims=True); k = 1 / (1e-5 + v) ** 3.0 * 1e-12; num += m * k; den += k
    return num / (den + 1e-30)
def grade(im, warm=1.0, sat=1.18):      # cheap offset printing: brown blacks, hot reds, yellowed whites, five inks that do not quite agree
    l = im.mean(2, keepdims=True); im = l + (im - l) * sat; im = np.clip(im, 0, 1); im = im * im * (3 - 2 * im) * .55 + im * .45; lo, hi = np.array([.055, .050, .085]), np.array([.79, .93, .99]); im = lo + im * (hi - lo); im[..., 0] *= 1 - .10 * warm; im[..., 2] = np.minimum(1, im[..., 2] * (1 + .05 * warm)); return np.clip(im, 0, 1)
def paint(im, r=5, seed=0, warm=1.0, det=.62):      # det = how much of the drawing under the brushwork stays: faces, lace and wood grain have to survive
    h, w = im.shape[:2]; im = im.astype(np.float32); wob = [(fbm(h, w, 60, 3, seed + k) - .5) * 2.4 for k in (1, 2)]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); im = cv2.remap(im, xx + wob[0], yy + wob[1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT); im = np.clip(im, 0, 1)      # a hand drew it
    p = kuwahara(im, r, aniso=1.5); d1 = im - cv2.GaussianBlur(im, (0, 0), 1.6); d2 = cv2.GaussianBlur(im, (0, 0), 1.6) - cv2.GaussianBlur(im, (0, 0), 7); g = im.mean(2); e = cv2.GaussianBlur(np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 1.2), cv2.CV_32F)), (0, 0), 5); e = np.clip(e / (np.percentile(e, 93) + 1e-6), 0, 1)[..., None]; k = det * (.45 + .55 * e); p = p * (1 - k) + im * k; p = np.clip(p + .55 * d1 + .22 * d2, 0, 1); p = grade(p, warm, 1.14); g = p.mean(2)      # broad where nothing happens, careful where something does
    br = cv2.GaussianBlur(cv2.filter2D(np.random.default_rng(seed).standard_normal((h, w)).astype(np.float32), -1, np.eye(17, dtype=np.float32) / 6), (0, 0), .7); p *= (1 + .035 * br * (1 - .6 * e[..., 0]))[..., None]      # bristles
    yy, xx = np.mgrid[0:h, 0:w]; dot = (np.sin((xx + yy) * .95) * np.sin((xx - yy) * .95)) * .022 * (1 - np.abs(g * 2 - 1)); return np.clip(p * (1 + dot[..., None]), 0, 1)
def rough_edge(h, w, m, seed, soft=.16):      # alpha: a painted scene that stops where the brush stopped
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); d = np.minimum(np.minimum(xx, w - xx) / m, np.minimum(yy, h - yy) / m); n = fbm(h, w, 90 * w / 640, 6, seed); return np.clip((d - .12 - .85 * (1 - n)) / soft, 0, 1) ** .8
F = lambda n, z: ImageFont.truetype(f"{HERE}/fonts/{n}.ttf", z); ALFA, ANTON, TYPE, PEN = "alfa-slab-one", "anton", "special-elite", "permanent-marker"
def mask(w, h, f): m = Image.new("L", (w, h), 0); f(ImageDraw.Draw(m)); return np.asarray(m).astype(np.float32) / 255
def over(dst, col, a): a = a[..., None]; al = dst[..., 3:]; o = a + al * (1 - a); dst[..., :3] = np.where(o > 1e-4, (np.asarray(col) * a + dst[..., :3] * al * (1 - a)) / np.maximum(o, 1e-4), dst[..., :3]); dst[..., 3:] = o
hexc = lambda c: np.array([int(c[i:i + 2], 16) / 255 for i in (4, 2, 0)], np.float32)
def shift(m, x, y): return cv2.warpAffine(m, np.float32([[1, 0, x], [0, 1, y]]), (m.shape[1], m.shape[0]))
def worn(m, seed, k=.5, s=26): h, w = m.shape; n = fbm(h, w, s, 6, seed) * .6 + np.random.default_rng(seed).random((h, w)) * .4; return m * np.clip((n - .20 * k) * 9 / max(.2, k), 0, 1)      # ink that did not take
def grow(m, r): return cv2.GaussianBlur(cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))), (0, 0), .8)
def drips(m, seed, n, L, wmax=9):      # blood: runs from the lower edge of the letters
    h, w = m.shape; r = np.random.default_rng(seed); o = Image.new("L", (w, h), 0); d = ImageDraw.Draw(o)
    for _ in range(n * 6):
        x = int(r.uniform(20, w - 20)); c = np.where(m[:, x] > .5)[0]
        if len(c) == 0 or n <= 0: continue
        y = c.max(); l = L * r.random() ** 2.2 + 8; q = r.uniform(3, wmax); d.line([(x, y - 8), (x, y + l)], fill=255, width=int(q)); d.ellipse([x - q * .75, y + l - q, x + q * .75, y + l + q], fill=255); n -= 1
    return cv2.GaussianBlur(np.asarray(o).astype(np.float32) / 255, (0, 0), 1.0)
def title():
    w, h = 1680, 420; f = F(ALFA, 188); im = np.zeros((h, w, 4), np.float32); x = 60; T = "HULA VAQUERO"; tot = sum(f.getlength(c) * (.45 if c == " " else .985) for c in T); x = (w - tot) / 2; m = np.zeros((h, w), np.float32); r = np.random.default_rng(5)
    for c in T:
        a = f.getlength(c); u = (x + a / 2) / w * 2 - 1
        if c != " ": L = Image.new("L", (400, 420), 0); ImageDraw.Draw(L).text((200, 190), c, font=f, fill=255, anchor="mm"); L = L.resize((400, int(420 * (1.0 + .20 * u * u)))).rotate(r.uniform(-2.2, 2.2), Image.BICUBIC); q = np.asarray(L).astype(np.float32) / 255; y0 = int(190 - q.shape[0] * 190 / 420 - 10 + r.uniform(-4, 4)); X = int(x + a / 2 - 200); t = np.zeros_like(m); ys, xs = max(0, y0), max(0, X); q = q[ys - y0:, xs - X:]; q = q[:h - ys, :w - xs]; t[ys:ys + q.shape[0], xs:xs + q.shape[1]] = q; m = np.maximum(m, t)
        x += a * (.45 if c == " " else .985)
    blood = drips(m, 8, 26, 120); ink = hexc("120a0c"); ext = np.zeros_like(m)
    for k in range(0, 23, 2): ext = np.maximum(ext, shift(grow(m, 9), -k * .55, k))
    over(im, ink, ext); over(im, hexc("4a0d10"), np.maximum.reduce([shift(m, -k * .55, k) for k in range(2, 17, 2)])); over(im, hexc("f1ddb0"), grow(m, 6)); over(im, ink, grow(m, 2))      # extrusion, cream line, ink line
    yy = np.mgrid[0:h, 0:w][0] / h; g = np.clip((yy - .16) / .55, 0, 1)[..., None]; fill = (hexc("e8101a") * (1 - g) + hexc("6e0208") * g) * (.80 + .4 * fbm(h, w, 60, 5, 3))[..., None]; hot = np.clip((.30 - g) * 3, 0, 1) * hexc("ff7a4a"); fill = np.clip(fill + hot * .22, 0, 1)
    over(im, hexc("8a0410"), np.maximum(blood - m, 0)); wm = worn(m, 9, .42); over(im, hexc("e8cfa0"), m * .0 + np.clip(m - wm, 0, 1) * .55); a = wm[..., None]; im[..., :3] = im[..., :3] * (1 - a) + fill * a; hi = np.clip(m - shift(m, 3, 5), 0, 1) * wm; im[..., :3] += hi[..., None] * hexc("ffe9b0") * .35
    for x, y in ((384, 196), (1290, 214), (872, 208)):      # shot up
        yy_, xx_ = np.mgrid[0:h, 0:w]; d = np.hypot(xx_ - x, yy_ - y) * (1 + .25 * np.sin(np.arctan2(yy_ - y, xx_ - x) * 7)); over(im, hexc("cfc7b8"), np.clip((19 - d) / 2, 0, 1)); over(im, hexc("0b0608"), np.clip((12 - d) / 2, 0, 1))
    save("title", np.clip(im, 0, 1), 92)
def card(n, w, h, big, small, bg, fg, seed, bigf=ALFA, bz=100, sz=30, stub=True):      # a cinema ticket: torn, inked, thumbed
    im = np.zeros((h, w, 4), np.float32); e = fbm(h, w, 26, 5, seed); yy, xx = np.mgrid[0:h, 0:w]; d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) - 9 - 7 * e
    for q in range(14): y = (q + .5) * h / 14; d = np.minimum(d, np.hypot(xx - 10, yy - y) - h / 48); d = np.minimum(d, np.hypot(xx - (w - 11), yy - y) - h / 48)
    a = np.clip(d / 1.6, 0, 1); over(im, hexc("0c0708"), shift(np.clip((d + 7) / 5, 0, 1), -4, 7) * .75); over(im, hexc("0c0708"), np.clip((d + 5) / 1.5, 0, 1)); over(im, hexc(bg), a); pap = (.80 + .34 * fbm(h, w, 90, 6, seed + 1))[..., None]; im[..., :3] = np.where(a[..., None] > 0, np.clip(im[..., :3] * pap, 0, 1), im[..., :3])
    b = mask(w, h, lambda g: (g.rectangle([30, 24, w - 31, h - 27], outline=255, width=4), g.rectangle([38, 32, w - 39, h - 35], outline=255, width=1))); t = mask(w, h, lambda g: (g.text((w / 2, h * (.44 if small else .5)), big, font=F(bigf, bz), fill=255, anchor="mm"), small and g.text((w / 2, h * .80), small, font=F(TYPE, sz), fill=255, anchor="mm"))); over(im, hexc(fg), worn(np.maximum(b, t), seed + 2, .45) * a)
    cr = np.exp(-np.abs(xx - w * .71 + 9 * np.sin(yy * .05)) / 1.6) * a; over(im, hexc("f3e6c8"), cr * .55); save(n, np.clip(im, 0, 1), 92)
def rating():
    w, h = 900, 190; im = np.zeros((h, w, 4), np.float32); over(im, hexc("0b0709"), mask(w, h, lambda g: g.rectangle([6, 6, w - 7, h - 7], fill=255)) * .93); ink = mask(w, h, lambda g: (g.rectangle([14, 14, w - 15, h - 15], outline=255, width=5), g.rectangle([14, 14, 196, h - 15], outline=255, width=5), g.text((105, 91), "X", font=F(ALFA, 158), fill=255, anchor="mm"), g.text((546, 52), "RATED X FOR", font=F(ANTON, 50), fill=255, anchor="mm"), g.text((546, 122), "EXTREMELY FUCKING STUPID", font=F(ANTON, 62), fill=255, anchor="mm"))); over(im, hexc("f1ddb0"), worn(ink, 40, .35)); save("rating", np.clip(im, 0, 1), 92)
def stamp():
    w, h = 760, 470; im = np.zeros((h, w, 4), np.float32); L = Image.new("L", (w, h), 0); g = ImageDraw.Draw(L); g.text((360, 95), "PIECE", font=F(PEN, 168), fill=255, anchor="mm"); g.text((360, 235), "OF SHIT", font=F(PEN, 168), fill=255, anchor="mm"); P = [(250, 330), (330, 372), (430, 398), (560, 402), (655, 392)]
    for i in range(len(P) - 1): g.line([P[i], P[i + 1]], fill=255, width=24, joint="curve")
    [g.ellipse([p[0] - 12, p[1] - 12, p[0] + 12, p[1] + 12], fill=255) for p in P]; g.line([(590, 335), (668, 392), (588, 446)], fill=255, width=26, joint="curve"); m = np.asarray(L.rotate(5, Image.BICUBIC)).astype(np.float32) / 255; over(im, hexc("0c0708"), grow(m, 11)); over(im, hexc("ffe27a"), worn(m, 51, .30, 40)); save("stamp", np.clip(im, 0, 1), 92)
def stains():      # what fifty years in a glovebox did: folds, scuffs, a cup, corners
    w, h = 1536, 720; im = np.zeros((h, w, 4), np.float32); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); n = fbm(h, w, 60, 6, 71); fine = np.random.default_rng(72).random((h, w)).astype(np.float32); cr = np.zeros((h, w), np.float32); sh = np.zeros((h, w), np.float32)
    for v, axis in ((w * .335, 0), (w * .668, 0), (h * .49, 1)):
        c = (xx if axis == 0 else yy) - v + 5 * (fbm(h, w, 200, 3, int(v)) - .5); br = np.clip((n - .42) * 4, 0, 1); cr = np.maximum(cr, np.exp(-np.abs(c) / (1.1 + 3.0 * br)) * (.25 + .75 * br)); sh = np.maximum(sh, np.exp(-np.abs(c - 5) / 9) * .32)
    d = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)); ed = np.clip((26 * n ** 2 + 3 - d) / 5, 0, 1); cn = np.minimum.reduce([np.hypot(xx - a, yy - b) for a in (0, w) for b in (0, h)]); ed = np.maximum(ed, np.clip((70 * n - cn) / 6, 0, 1))
    over(im, hexc("1a0d08"), np.clip(1 - d / 150, 0, 1) ** 2 * .55); over(im, hexc("1a0d08"), sh); ring = np.hypot(xx - 300, (yy - 560) * 1.02); an = np.arctan2(yy - 560, xx - 300); rm = (np.exp(-((ring - 104 - 2 * np.sin(an * 3)) / 4.2) ** 2) * (.45 + .55 * np.sin(an * 1.0 + 1.2) ** 2) + .16 * (ring < 104) + .3 * np.exp(-((ring - 97) / 9) ** 2)); over(im, hexc("4a260c"), np.clip(rm * (.6 + .7 * n), 0, 1) * .62)
    over(im, hexc("5a2d0e"), np.clip((fbm(h, w, 340, 5, 77) - .62) * 3, 0, 1) * .22); over(im, hexc("ead9b4"), np.clip(cr * 1.0, 0, 1) * .72); over(im, hexc("ead9b4"), ((fine > .9975) | ((n > .80) & (fine > .90))).astype(np.float32) * .55); over(im, hexc("e4d2aa"), ed * .92); r = np.random.default_rng(79); L = Image.new("L", (w, h), 0); g = ImageDraw.Draw(L)
    for _ in range(26): x, y, a, l = r.uniform(0, w), r.uniform(0, h), r.uniform(0, 3.2), r.uniform(20, 150); g.line([(x, y), (x + l * math.cos(a), y + l * math.sin(a))], fill=int(r.uniform(60, 170)), width=1)
    over(im, hexc("ead9b4"), np.asarray(L).astype(np.float32) / 255 * .6); save("stains", np.clip(im, 0, 1), 86)
def runs(h, w, pts, seed, wd=5.0):      # blood that ran: a wandering line that thins, with a bead at the end. pts = [(x, y, length)] in px
    r = np.random.default_rng(seed); L = Image.new("L", (w * 2, h * 2), 0); d = ImageDraw.Draw(L)
    for x, y, l in pts:
        v = 0.0; x0 = x; k = int(l / 3); q = wd * r.uniform(.7, 1.2)
        for i in range(k): v = v * .9 + r.normal(0, .16); x += v; e = q * (1 - .55 * i / k); d.ellipse([2 * (x - e / 2), 2 * (y + i * 3 - e / 2), 2 * (x + e / 2), 2 * (y + i * 3 + e)], fill=255)
        d.ellipse([2 * (x - q * .55), 2 * (y + l - q * .5), 2 * (x + q * .55), 2 * (y + l + q)], fill=255)
    return np.asarray(L.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
def spatter(h, w, x, y, n, R, seed, big=7.0, dirn=None):      # drops thrown from a point: each one a bead with a thin tail back toward it
    r = np.random.default_rng(seed); L = Image.new("L", (w * 2, h * 2), 0); d = ImageDraw.Draw(L)
    for _ in range(n):
        a = r.uniform(0, 6.28) if dirn is None else r.normal(dirn, .5); q = R * r.random() ** .7; e = big * .75 * r.random() ** 3.5 + .7; X, Y = x + q * math.cos(a), y + q * math.sin(a); tl = e * (1 + 5 * q / R * r.random())
        for k in range(9): f = k / 8; z = e * (1 - f) ** 1.3; px, py = X - math.cos(a) * tl * f, Y - math.sin(a) * tl * f; d.ellipse([2 * (px - z), 2 * (py - z), 2 * (px + z), 2 * (py + z)], fill=255)
    return np.asarray(L.resize((w, h), Image.LANCZOS)).astype(np.float32) / 255
def beat_face():      # over hero_face_albedo.png's own UVs: mouth (.244, .585), nose tip (.25, .515), eyes about (.17 / .32, .42)
    n = 1024; im = np.zeros((n, n, 4), np.float32); yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n; f = fbm(n, n, 60, 6, 201); face = np.clip((.50 - xx) * 30, 0, 1) * np.clip((yy - .24) * 20, 0, 1)
    E = lambda x, y, a, b: np.hypot((xx - x) / a, (yy - y) / b); over(im, hexc("3a2412"), np.clip((fbm(n, n, 200, 6, 202) - .50) * 2.4, 0, 1) * .42 * face)      # road
    d = E(.322, .432, .072, .062) + (f - .5) * .55; over(im, hexc("8a7a2a"), np.clip(1.45 - d, 0, 1) * .35); over(im, hexc("7a1430"), np.clip((1.22 - d) * 1.6, 0, 1) * .62); over(im, hexc("2a0a34"), np.clip((1.0 - d) * 2.0, 0, 1) * .85)      # the eye
    d = E(.118, .505, .05, .045) + (f - .5) * .8; over(im, hexc("8c1c28"), np.clip((1.1 - d) * 1.4, 0, 1) * .55); r = np.random.default_rng(9); L = Image.new("L", (n, n), 0); g = ImageDraw.Draw(L)
    for _ in range(16): x, y = r.normal(.115, .02) * n, r.normal(.505, .02) * n; l = r.uniform(12, 40); g.line([(x, y), (x + l * .8, y + l * .5)], fill=int(r.uniform(120, 255)), width=2)      # road rash
    over(im, hexc("6a0a10"), np.asarray(L).astype(np.float32) / 255 * .8); B, Bd = hexc("a80812"), hexc("5a0408")
    cut = mask(n, n, lambda g: g.polygon([(.146 * n, .350 * n), (.160 * n, .3545 * n), (.176 * n, .357 * n), (.201 * n, .354 * n), (.178 * n, .3645 * n), (.158 * n, .361 * n)], fill=255)); b = np.maximum(runs(n, n, [(.158 * n, .36 * n, 90), (.170 * n, .362 * n, 290), (.186 * n, .36 * n, 170)], 31, 15), grow(cut, 2)); nose = runs(n, n, [(.232 * n, .530 * n, 84), (.240 * n, .532 * n, 50), (.264 * n, .530 * n, 150), (.271 * n, .535 * n, 70)], 33, 16)
    smear = np.clip(1 - np.abs(yy - .562 - .35 * (xx - .26)) / .016, 0, 1) * np.clip((xx - .245) * 40, 0, 1) * np.clip((.375 - xx) * 14, 0, 1) * np.clip((f - .32) * 3, 0, 1); lipc = np.clip((1 - E(.285, .587, .016, .014)) * 3, 0, 1); lipr = runs(n, n, [(.288 * n, .592 * n, 130), (.278 * n, .592 * n, 60)], 35, 13); allb = np.maximum.reduce([b, nose, lipr, lipc, smear * .75, spatter(n, n, .27 * n, .60 * n, 46, 110, 36, 4.0), spatter(n, n, .17 * n, .38 * n, 22, 70, 37, 3.0)])
    over(im, B, allb * .92); over(im, Bd, np.clip(allb - shift(allb, -2, -2), 0, 1) * .7 + cut * .9); save("beat_face", np.clip(im, 0, 1), 92)
def beat_suit():      # over hero_outfit_albedo.png's UVs: hands u .32-.62 v .39-.65 (knuckles low), shirt u .62-.78 v .39-.62
    n = 1024; im = np.zeros((n, n, 4), np.float32); yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n; f = fbm(n, n, 90, 6, 211); hand = (xx > .322) & (xx < .618) & (yy > .39) & (yy < .647); shirt = (xx > .622) & (xx < .782) & (yy > .39) & (yy < .625); suit = yy < .39
    over(im, hexc("2a1a10"), np.clip((fbm(n, n, 170, 6, 212) - .50) * 3, 0, 1) * (.62 * suit + .5 * shirt + .35 * hand)); over(im, hexc("8a7452"), np.clip((fbm(n, n, 120, 6, 213) - .60) * 3, 0, 1) * .5 * suit)      # soot, then dust
    b = np.zeros((n, n), np.float32)
    for i, (x, y, R, k) in enumerate(((.12, .12, 90, 60), (.40, .10, 120, 70), (.52, .25, 90, 50), (.70, .18, 110, 70), (.20, .30, 80, 40), (.86, .5, 70, 30))): b = np.maximum(b, spatter(n, n, x * n, y * n, k, R, 220 + i, 7))
    over(im, hexc("30040a"), b * .85); d = np.abs(xx - .70) / .030 + np.clip(yy - .435, 0, 1) * 16 + (f - .5) * 1.8; bib = np.clip((1.0 - d) * 2.2, 0, 1) * shirt; bib = np.maximum(bib, np.maximum(runs(n, n, [(.68 * n, .44 * n, 120), (.70 * n, .45 * n, 160), (.715 * n, .44 * n, 95), (.735 * n, .42 * n, 60)], 41, 8), spatter(n, n, .70 * n, .47 * n, 80, 95, 42, 7)) * shirt); over(im, hexc("8e0a10"), bib * .92); over(im, hexc("4a0408"), np.clip((bib - .5) * 2, 0, 1) * np.clip((f - .5) * 4, 0, 1) * .8)
    kn = np.clip((yy - .475) * 11, 0, 1) * np.clip((f - .16) * 5, 0, 1) * hand; kn = np.maximum(kn, np.maximum(spatter(n, n, .39 * n, .53 * n, 90, 90, 43, 6), spatter(n, n, .54 * n, .53 * n, 90, 90, 44, 6)) * hand); over(im, hexc("b8060f"), kn * .94); over(im, hexc("3a0306"), np.clip((kn - .4) * 2, 0, 1) * np.clip((fbm(n, n, 24, 5, 45) - .5) * 5, 0, 1) * .8); save("beat_suit", np.clip(im, 0, 1), 92)
def puke():      # what comes out in the break, thrown at the glass
    w, h = 1024, 640; im = np.zeros((h, w, 4), np.float32); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); f = fbm(h, w, 130, 6, 301); d = np.hypot((xx - w * .5) / (w * .40), (yy - h * .40) / (h * .36)); r = np.random.default_rng(300); an = np.arctan2((yy - h * .4) / .36, (xx - w * .5) / .64); fing = sum(np.exp(-((((an - a + np.pi) % (2 * np.pi)) - np.pi) / q) ** 2) * g for a, q, g in zip(r.uniform(-3.14, 3.14, 26), r.uniform(.03, .09, 26), r.uniform(.15, .75, 26))); b = np.clip((.62 + np.minimum(fing, .9) - d + (f - .5) * .5) * 14, 0, 1); b = np.maximum(b, spatter(h, w, w * .5, h * .4, 150, 430, 302, 24)); r = np.random.default_rng(303); b = np.maximum(b, runs(h, w, [(r.uniform(.2, .8) * w, r.uniform(.45, .6) * h, r.uniform(60, 230)) for _ in range(15)], 304, 20)); b = np.maximum(b, 0)
    b = cv2.GaussianBlur(b, (0, 0), 1.2); H_ = cv2.GaussianBlur(b, (0, 0), 8) * 2.6 + .9 * fbm(h, w, 90, 2, 305) + .10 * fbm(h, w, 22, 3, 309); C = np.zeros((h, w), np.float32); col = np.stack([hexc("a8923a")] * 1)[0] * (.72 + .5 * fbm(h, w, 60, 5, 306))[..., None]
    for _ in range(120):
        x, y = r.normal(.5, .17) * w, r.normal(.42, .15) * h; e = 3 + 10 * r.random() ** 2.5; L = Image.new("L", (w, h), 0); ImageDraw.Draw(L).ellipse([x - e * r.uniform(1, 1.7), y - e, x + e * r.uniform(1, 1.7), y + e], fill=255); a = np.asarray(L).astype(np.float32) / 255 * (b > .5); c = hexc(("c8551c", "7d8c24", "e0cc86", "8a2f14", "d8a040")[r.integers(5)]); col = col * (1 - a[..., None]) + c * a[..., None]; H_ += cv2.GaussianBlur(a, (0, 0), 2.2) * .55
    H_ = H_.astype(np.float32); b = b.astype(np.float32); gx, gy = cv2.Sobel(H_, cv2.CV_32F, 1, 0), cv2.Sobel(H_, cv2.CV_32F, 0, 1); n = np.dstack([-gx, -gy, np.full_like(gx, .20)]); n /= np.linalg.norm(n, axis=2, keepdims=True); l = np.array([-.45, -.65, .62]); dif = np.clip((n * l).sum(2), 0, 1); hv = l + np.array([0, 0, 1]); hv /= np.linalg.norm(hv); sp = np.clip((n * hv).sum(2), 0, 1) ** 90; im[..., :3] = np.clip(col * (.38 + .85 * dif)[..., None] * np.array([.86, 1, 1]) + sp[..., None] * .9, 0, 1); im[..., 3] = b; save("puke", im, 90)
def hole():
    n = 128; im = np.zeros((n, n, 4), np.float32); yy, xx = np.mgrid[0:n, 0:n].astype(np.float32); a = np.arctan2(yy - 64, xx - 64); f = fbm(n, n, 22, 4, 311); d = np.hypot(xx - 64, yy - 64) * (1 + .16 * np.sin(a * 5 + 1) + .11 * np.sin(a * 11)) + (f - .5) * 12; over(im, hexc("140a08"), np.clip((44 - d) / 16, 0, 1) * .55); over(im, hexc("e9dcc0"), np.clip((31 - d) / 2, 0, 1)); over(im, hexc("8d7a5c"), np.clip((25 - d) / 5, 0, 1) * .8); over(im, hexc("060304"), np.clip((20 - d) / 2, 0, 1)); save("hole", np.clip(im, 0, 1), 92)
if __name__ == "__main__":
    PICS = ("grandma", "chuck", "truck", "xmas", "xmas2", "cake", "judge", "pool", "dog", "mamahome", "teeth", "grave", "church", "saloon", "jail"); want = sys.argv[2].split(",") if len(sys.argv) > 2 else ["town", *PICS, "title", "stains", "beat_face", "beat_suit", "puke", "hole"]
    for i, n in enumerate(("town", *PICS)):
        if n not in want: continue
        im = cv2.imread(f"{D}/{n}.png").astype(np.float32) / 255; h, w = im.shape[:2]; lo, hi = np.percentile(im.mean(2), (1, 99.3)); im = np.clip((im - lo * .8) / max(.35, hi - lo * .8) * .97, 0, 1) if n != "town" else im      # every painting uses the whole range
        if n == "town": p = paint(im, 5, 5); yy, xx = np.mgrid[0:h, 0:w]; r, g = p[..., 2], p[..., 1]; p *= (1 - .45 * np.clip((((xx / w - .5) / .62) ** 2 + ((yy / h - .52) / .72) ** 2) - .55, 0, 1))[..., None]; 
        if n == "town":      # the flames on their own, on black, so the game can move them and leave the houses alone: OUT/noflame/town.png is the same render without them (NOFLAME=1)
            vig = (1 - .45 * np.clip((((xx / w - .5) / .62) ** 2 + ((yy / h - .52) / .72) ** 2) - .55, 0, 1))[..., None]; q = paint(cv2.imread(f"{D}/noflame/town.png").astype(np.float32) / 255, 5, 5) * vig; fire = np.clip(cv2.GaussianBlur(p - q, (0, 0), .8) - .012, 0, 1); save("town", q, 88); save("town_fire", cv2.resize(fire, (1600, 857), interpolation=cv2.INTER_AREA), 86); continue
        p = paint(im, 5.0 * w / 1280, 20 + i, .9); a = rough_edge(h, w, 34 * w / 640, 60 + i); rim = np.clip(a * 1.0, 0, 1)[..., None]; dark = np.array([.05, .05, .09]); p = p * np.clip(.35 + rim, 0, 1) + dark * (1 - np.clip(.35 + rim, 0, 1)); save(n, np.dstack([p, a]), 88)
    card("ride", 560, 230, "RIDE", "ONE DRUNK, ONE HORSE", "d9b25a", "7a0a10", 81, bz=140, sz=30) if "title" in want else None
    card("options", 400, 200, "OPTIONS", "HATS + SKILLS", "b9543a", "f3e3bd", 95, bz=60, sz=28) if "title" in want else None
    for n, f in (("title", title), ("title", rating), ("title", stamp), ("stains", stains), ("beat_face", beat_face), ("beat_suit", beat_suit), ("puke", puke), ("hole", hole)): f() if n in want else None
