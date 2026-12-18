"""Composite rendered tiles into turnaround.png / parts.png / poses.png.

Run with normal Python (needs Pillow + numpy):
  python tools/pillar_suit/composite_previews.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "preview", "pillar_suit")
WORK = os.path.join(OUT, "_work")
STATS = json.load(open(os.path.join(HERE, "build_stats.json"), encoding="utf-8"))

FONT_DIR = r"C:\Windows\Fonts"
def font(name, size):
    for fn in (name, "segoeui.ttf", "arial.ttf"):
        p = os.path.join(FONT_DIR, fn)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

F_BOLD = lambda s: font("segoeuib.ttf", s)
F_SEMI = lambda s: font("seguisb.ttf", s)
F_REG = lambda s: font("segoeui.ttf", s)
F_MONO = lambda s: font("consolab.ttf", s)

BG = (9, 15, 27)
PANEL = (14, 23, 40)
TEXT = (238, 243, 252)
MUTED = (150, 168, 194)
DIM = (104, 124, 154)
RED = (208, 20, 31)
BLUE = (23, 72, 198)
GOLD = (246, 181, 30)
CYAN = (60, 220, 250)

MAT_COLORS = {
    "Suit_Red": "#A3121C", "Suit_Felt": "#EFE3C3", "Suit_Gold": "#E7B84A",
    "Suit_Leather": "#8A5A2B", "Suit_Skin": "#A9714B", "Suit_Dark": "#120C09",
    "Suit_Steel": "#D8DDE6", "Suit_HoopDark": "#1E8449", "Suit_HoopLight": "#58D68D",
    "Suit_Visor": "#58DDF4", "Suit_Core": "#FFB43A", "Suit_Thruster": "#FF5A0C",
}
N_TRIS = STATS["triangles"]
HEIGHT_M = STATS["height_m"]
N_MATS = len(STATS["materials"])


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
    return m


def vgradient(w, h, top, bottom):
    arr = np.zeros((h, w, 3), dtype=np.float32)
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    for i in range(3):
        arr[:, :, i] = top[i] * (1 - t) + bottom[i] * t
    return Image.fromarray(np.uint8(np.clip(arr, 0, 255)))


def add_bloom(img, radius=9, strength=0.30):
    rgb = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    sat = mx - mn
    mask = np.clip((mx - 0.78) / 0.22, 0, 1) * np.clip((sat - 0.28) / 0.35, 0, 1)
    bright = Image.fromarray(np.uint8(np.clip(rgb * mask[..., None] * 255.0, 0, 255)))
    blur = np.asarray(bright.filter(ImageFilter.GaussianBlur(radius))).astype(np.float32) / 255.0
    out = 1.0 - (1.0 - rgb) * (1.0 - np.clip(blur * strength, 0, 1))
    return Image.fromarray(np.uint8(np.clip(out * 255.0, 0, 255)))


def draw_pill(draw, xy, title, subtitle=None, accent=None):
    x, y = xy
    ft = F_BOLD(18)
    fs = F_REG(13)
    tw = draw.textlength(title, font=ft)
    sw = draw.textlength(subtitle, font=fs) if subtitle else 0
    w = int(max(tw, sw) + 34 + (14 if accent else 0))
    h = 42 if subtitle else 32
    draw.rounded_rectangle((x, y, x + w, y + h), 12, fill=(8, 13, 24, 205), outline=(90, 112, 146, 170), width=1)
    tx = x + 14
    if accent:
        draw.ellipse((x + 12, y + 12, x + 24, y + 24), fill=accent)
        tx += 17
    draw.text((tx, y + (6 if subtitle else 6)), title, font=ft, fill=(250, 252, 255, 255))
    if subtitle:
        draw.text((tx, y + 25), subtitle, font=fs, fill=(180, 196, 218, 255))
    return w, h


def paste_rgba_rounded(canvas, img, xy, radius):
    mask = rounded_mask(img.size, radius)
    canvas.paste(img, xy, mask)


def composite_tile(canvas, tile_path, xy, radius, bloom=True):
    img = Image.open(tile_path).convert("RGB")
    if bloom:
        img = add_bloom(img)
    paste_rgba_rounded(canvas, img, xy, radius)
    return img.size


def header(canvas, title, subtitle, margin, y=30):
    d = ImageDraw.Draw(canvas)
    d.text((margin, y), title, font=F_BOLD(44), fill=TEXT)
    tw = d.textlength(title, font=F_BOLD(44))
    d.text((margin + tw + 22, y + 16), subtitle, font=F_REG(19), fill=MUTED)
    # tricolour accent bars under the title
    bx = margin
    by = y + 58
    for i, c in enumerate((RED, BLUE, GOLD, CYAN)):
        d.rounded_rectangle((bx + i * 46, by, bx + i * 46 + 38, by + 6), 3, fill=c)


# ----------------------------------------------------------------------------
def make_turnaround():
    labels = {
        "front": ("FRONT", "Hula Vaquero hero mech  •  A-pose 20°"),
        "side": ("LEFT SIDE", "camera at +X (character's left)"),
        "three_quarter": ("3/4 FRONT", "hero view  •  sombrero, mustache, charro jacket"),
        "back": ("BACK", "leather saddle-pack, serape roll + twin thrusters"),
    }
    order = ["front", "side", "three_quarter", "back"]
    margin, gap, header_h, footer_h = 34, 18, 112, 54
    tw, th = 800, 1000
    W = margin * 2 + tw * 2 + gap
    H = header_h + th * 2 + gap + footer_h
    canvas = Image.new("RGB", (W, H), BG)
    header(canvas, "STEEL SUIT", "Hula Vaquero hero mech  •  turnaround  •  %.2f m  •  %s tris  •  %d materials" % (
        HEIGHT_M, format(N_TRIS, ","), N_MATS), margin)
    for i, key in enumerate(order):
        col, row = i % 2, i // 2
        x = margin + col * (tw + gap)
        y = header_h + row * (th + gap)
        composite_tile(canvas, os.path.join(WORK, "turn_%s.png" % key), (x, y), 18, bloom=True)
        d = ImageDraw.Draw(canvas, "RGBA")
        title, sub = labels[key]
        draw_pill(d, (x + 18, y + 18), title, sub)
    d = ImageDraw.Draw(canvas)
    d.text((margin, H - 38),
           "Rest pose baked in meshes: arms 20° out from vertical, legs straight  •  Godot coords: +X = character's own left, -Z = raw front, +Y = up, origin between the feet  •  facing unchanged from the previous GLB (level rotates PI to face the +Z camera)",
           font=F_REG(15), fill=DIM)
    out = os.path.join(OUT, "turnaround.png")
    canvas.save(out)
    print("wrote", out, canvas.size)


# ----------------------------------------------------------------------------
def card_base(w, h, accent=None, radius=16):
    top = (25, 40, 64)
    bot = (14, 23, 39)
    img = vgradient(w, h, top, bot).convert("RGBA")
    # soft centre glow
    glow = Image.new("L", (w, h), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((w * 0.10, -h * 0.20, w * 0.90, h * 0.85), fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(46))
    light = Image.new("RGBA", (w, h), (86, 128, 184, 0))
    light.putalpha(glow)
    img = Image.alpha_composite(img, light)
    d = ImageDraw.Draw(img, "RGBA")
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius, outline=(64, 92, 132, 255), width=2)
    if accent:
        d.rounded_rectangle((14, 1, 14 + 58, 5), 2, fill=accent + (255,))
    return img


def accent_for(name):
    if name in ("torso", "pelvis", "thigh_L", "thigh_R", "shin_L", "shin_R",
                "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "fist_L", "fist_R"):
        return (190, 34, 44)
    if name == "visor":
        return CYAN
    if name in ("chest_core", "thruster_L", "thruster_R", "thruster_foot_L", "thruster_foot_R"):
        return (255, 122, 20)
    if name in ("crest_V", "shoulder_L", "shoulder_R", "beads"):
        return (225, 208, 168)
    if name in ("ear_L", "ear_R"):
        return GOLD
    if name == "head":
        return (169, 113, 75)
    if name in ("backpack", "foot_L", "foot_R"):
        return (160, 106, 54)
    return GOLD


def parent_map():
    return {n["name"]: n["parent"] for n in STATS["nodes"]}


def tri_map():
    return {n["name"]: n["tris"] for n in STATS["nodes"]}


def make_parts():
    mesh_names = [n["name"] for n in STATS["nodes"]]
    pm, tm = parent_map(), tri_map()
    cols = 6
    rows = 5
    margin, gap, header_h, footer_h = 28, 14, 114, 44
    cw, ch = 380, 352
    img_h = 290
    label_h = ch - img_h
    W = margin * 2 + cols * cw + (cols - 1) * gap
    H = header_h + rows * ch + (rows - 1) * gap + footer_h
    canvas = Image.new("RGB", (W, H), BG)
    header(canvas, "STEEL SUIT", "Hero-mech part breakdown  •  29 rigid mesh nodes  •  mesh origin = joint pivot  •  rest-pose node rotation = identity", margin)
    draw = ImageDraw.Draw(canvas, "RGBA")

    for idx, name in enumerate(mesh_names):
        col, row = idx % cols, idx // cols
        x = margin + col * (cw + gap)
        y = header_h + row * (ch + gap)
        accent = accent_for(name)
        card = card_base(cw, ch, accent)
        tile_path = os.path.join(WORK, "part_%02d_%s.png" % (idx, name))
        tile = Image.open(tile_path).convert("RGBA").resize((cw, img_h), Image.Resampling.LANCZOS)
        # paste tile with alpha, clipped inside card rounded corners
        cd = ImageDraw.Draw(card, "RGBA")
        cd.line((18, img_h, cw - 18, img_h), fill=(70, 96, 136, 140), width=1)
        card.alpha_composite(tile, (0, 0))
        # corner clip
        card.putalpha(rounded_mask((cw, ch), 16))
        cd = ImageDraw.Draw(card, "RGBA")
        cd.text((16, img_h + 8), name, font=F_SEMI(19), fill=TEXT + (255,))
        cd.text((16, img_h + 34), "parent: %s   •   %d tris" % (pm[name], tm[name]), font=F_REG(13), fill=MUTED + (255,))
        cd.text((cw - 16, img_h + 9), "#%02d" % (idx + 1), font=F_MONO(14), fill=(236, 184, 72, 235), anchor="ra")
        canvas.paste(card.convert("RGB"), (x, y), card.split()[3])
        # crisp border over the pasted card
        draw.rounded_rectangle((x + 1, y + 1, x + cw - 2, y + ch - 2), 16, outline=(64, 92, 132, 255), width=2)
        draw.rounded_rectangle((x + 14, y + 2, x + 14 + 58, y + 6), 2, fill=accent + (255,))

    # summary / material legend card (30th cell)
    idx = len(mesh_names)
    col, row = idx % cols, idx // cols
    x = margin + col * (cw + gap)
    y = header_h + row * (ch + gap)
    card = card_base(cw, ch, None)
    cd = ImageDraw.Draw(card, "RGBA")
    cd.text((22, 20), "SUIT  (root)", font=F_BOLD(23), fill=TEXT + (255,))
    cd.text((22, 52), "Empty node at origin (0, 0, 0)", font=F_REG(14), fill=MUTED + (255,))
    cd.text((22, 84), "29 mesh nodes  •  %s tris" % format(N_TRIS, ","), font=F_SEMI(17), fill=(250, 250, 250, 255))
    cd.text((22, 108), "Height %.2f m  •  bounds %.2f × %.2f × %.2f m" % (
        HEIGHT_M, STATS["size_godot"][0], STATS["size_godot"][1], STATS["size_godot"][2]),
        font=F_REG(13), fill=MUTED + (255,))
    cd.line((22, 136, cw - 22, 136), fill=(70, 96, 136, 160), width=1)
    cd.text((22, 144), "MATERIALS (%d)" % N_MATS, font=F_SEMI(13), fill=(236, 184, 72, 255))
    for i, mname in enumerate(STATS["materials"]):
        mc = i % 3
        mr = i // 3
        sx = 22 + mc * 116
        sy = 166 + mr * 36
        rgb = hexrgb(MAT_COLORS[mname])
        cd.rounded_rectangle((sx, sy, sx + 20, sy + 20), 5, fill=rgb + (255,), outline=(255, 255, 255, 50), width=1)
        cd.text((sx + 26, sy + 2), mname.replace("Suit_", ""), font=F_SEMI(12), fill=TEXT + (255,))
    cd.text((22, 320), "Hero palette  •  flat-shaded low-poly  •  Principled BSDF", font=F_REG(12), fill=DIM + (255,))
    card.putalpha(rounded_mask((cw, ch), 16))
    canvas.paste(card.convert("RGB"), (x, y), card.split()[3])
    draw.rounded_rectangle((x + 1, y + 1, x + cw - 2, y + ch - 2), 16, outline=(64, 92, 132, 255), width=2)

    draw = ImageDraw.Draw(canvas)
    draw.text((margin, H - 32),
              "L = character's own left (+X)   •   R = character's own right (-X)   •   every node mesh is local to its pivot; see docs/PILLAR_ROBOT_SUIT.md for pivots and pose angles",
              font=F_REG(15), fill=DIM)
    out = os.path.join(OUT, "parts.png")
    canvas.save(out)
    print("wrote", out, canvas.size)


# ----------------------------------------------------------------------------
def make_poses():
    poses = [
        ("punch", "PUNCH", "shoulder_R.x = +90°  •  forearm_L.x = +100°  •  shoulder_L.x = +42°  •  torso.y = +14°"),
        ("victory", "VICTORY", "shoulder_L/R = (150°, 0, +25° / −25°)  •  forearm_L/R.x = +12°  •  head.x = +8°  •  torso.x = -5°"),
        ("sitting", "SITTING", "thigh_L/R.x = +90°  •  shin_L/R.x = -90°  •  pelvis local Y = -0.55 m  •  arms relaxed forward"),
    ]
    margin, gap, header_h, footer_h = 30, 18, 112, 72
    tw, th = 760, 960
    W = margin * 2 + tw * 3 + gap * 2
    H = header_h + th + footer_h
    canvas = Image.new("RGB", (W, H), BG)
    header(canvas, "STEEL SUIT", "Pose tests  •  same node-local rotations from the A-pose rest (no rig, hierarchical rigid nodes, pivots unchanged)", margin)
    for i, (key, title, sub) in enumerate(poses):
        x = margin + i * (tw + gap)
        y = header_h
        composite_tile(canvas, os.path.join(WORK, "pose_%s.png" % key), (x, y), 18, bloom=True)
        d = ImageDraw.Draw(canvas, "RGBA")
        draw_pill(d, (x + 18, y + 18), title, sub, accent=(60, 220, 250) if key == "victory" else ((255, 110, 30) if key == "punch" else (236, 184, 72)))
    d = ImageDraw.Draw(canvas)
    d.text((margin, H - 56),
           "Axes: +X rotation swings a hanging limb FORWARD (-Z); elbow +X bends the forearm forward/up; knee -X bends the shin backward (sitting).",
           font=F_REG(17), fill=MUTED)
    d.text((margin, H - 32),
           "Y rotation on a hanging limb ≈ longitudinal twist (yaw at torso/head); Z rotation raises a left arm outward (+Z) or right arm outward (-Z). Full angle table in docs/PILLAR_ROBOT_SUIT.md.",
           font=F_REG(16), fill=DIM)
    out = os.path.join(OUT, "poses.png")
    canvas.save(out)
    print("wrote", out, canvas.size)


def main():
    make_turnaround()
    make_parts()
    make_poses()


if __name__ == "__main__":
    main()
