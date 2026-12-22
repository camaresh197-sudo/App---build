"""Build godot/hula/art/pregnant_mama.glb — sculpted, UV-textured, rigged Pregnant Mama dancer.

Runs headless with pip bpy==5.3.0 (Python 3.13) + Pillow + numpy:
    python3 tools/pillar_dancers/build_pregnant_mama.py [--out path/to/pregnant_mama.glb]

Matches the approved Nano Banana concept turnaround (without bubblegum):
  - Sculpted continuous female hourglass body (Subsurf lofted torso, bare shoulders, bust,
    round pregnant belly, curved lower back, full glutes, slender neck & limbs, sculpted hands
    with hot-pink acrylic nails).
  - Sculpted stylized female head (real eye sockets, eyelids, nose, plump glossy hot-pink lips,
    fanned cat-eye lashes, dual-tone blue eyeshadow, eyebrow/nostril/lip/Monroe/helix piercings).
  - Flowing curved tapered ribbon hair: warm dark brown with bold hot-pink streaks & dip-dyed
    tips, sweeping bangs, pleated neon-green fabric scrunchie, high flared swinging ponytail.
  - High black leather studded choker (+ silver O-ring & heart), 2 linked gold curb chains,
    big gold hoop earrings, 3 stacked gold wrist bangles, double left gold anklet.
  - Green strapless sweetheart bandeau bra with silver nipple piercing barbells & rings.
  - Hot-pink velour cuffed short-shorts with studded plum belt, belt loops, peeking white pocket
    liners, baked high-res UV "Juicy" butt print + "Daddy" butterfly tramp stamp on lower back.
  - Heavily padded chunky quilted pink/white/green lug-sole platform boots + deluxe GPS ankle
    monitor (with emissive red/green LEDs) on the right ankle.
  - 18-bone Armature (compatible with pillar_dancers.gd's universal PAT_MAP/dancer-space sync +
    swinging ponytail_1 / ponytail_2 bones), <= 28k tris for smooth Android performance.
"""
import argparse
import math
import os
import sys
import tempfile

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "godot", "hula", "art", "pregnant_mama.glb")


# --------------------------------------------------------------------------- colour & material helpers
def srgb_to_lin(h):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin((h >> 16) & 255), lin((h >> 8) & 255), lin(h & 255), 1.0)


def make_mat(name, hex_col, roughness=0.55, metallic=0.0, emission_hex=None, emission_strength=0.0, img_path=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if img_path and os.path.exists(img_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(img_path)
        img.pack()
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = srgb_to_lin(hex_col)
    if emission_hex is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = srgb_to_lin(emission_hex)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSerifBoldItalic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


# --------------------------------------------------------------------------- procedural UV textures (Pillow)
def generate_textures(tmp_dir):
    paths = {}

    # 1. Body skin texture (1024x1024): warm tanned shading + subtle linea nigra + CRISP "Daddy" lower-back tramp stamp!
    # Cylindrical UV: u = (atan2(x, -y) / TAU) % 1.0 -> u=0.0/1.0 is FRONT (-Y), u=0.5 is BACK (+Y)!
    # v = (z - 0.78) / (1.68 - 0.78) -> z=1.07 (lower back) is v ~= 0.322 (image y = (1 - v) * H ~= 694)
    W, H = 1024, 1024
    img = Image.new("RGB", (W, H), (235, 182, 146))
    dr = ImageDraw.Draw(img)
    # Soft vertical skin shading & warm undertones
    for y in range(H):
        v = 1.0 - y / float(H - 1)
        z = 0.78 + v * 0.90
        # Slight warm blush on belly & chest, soft AO under bust & waist
        r, g, b = 236, 182, 146
        if 1.00 < z < 1.24:
            k = math.sin(math.pi * (z - 1.00) / 0.24)
            r = min(255, int(r + 10 * k))
            g = min(255, int(g + 7 * k))
            b = min(255, int(b + 5 * k))
        elif 1.24 <= z < 1.29:
            r, g, b = int(r * 0.93), int(g * 0.92), int(b * 0.92)
        elif z > 1.56:
            r, g, b = int(r * 0.96), int(g * 0.95), int(b * 0.95)
        dr.line([(0, y), (W, y)], fill=(r, g, b))

    # Faint linea nigra down center front of pregnant belly (u near 0 / 1)
    for y in range(int(H * 0.56), int(H * 0.76)):
        dr.rectangle([0, y, 4, y], fill=(208, 152, 118))
        dr.rectangle([W - 5, y, W - 1, y], fill=(208, 152, 118))

    # CRISP "Daddy" lower-back tattoo centered at u = 0.5 (x = 512), z ~= 1.068 -> v = (1.068-0.78)/0.90 = 0.320 -> py = 696
    cx, cy = W // 2, int((1.0 - (1.070 - 0.78) / 0.90) * H)
    ink = (28, 34, 72)
    ink_s = (52, 62, 112)
    # Ornate symmetrical tribal butterfly flourishes flanking "Daddy"
    for sgn in (-1, 1):
        # Upper sweeping wing curve
        pts_top = [
            (cx + sgn * 82, cy - 2),
            (cx + sgn * 118, cy - 22),
            (cx + sgn * 158, cy - 18),
            (cx + sgn * 136, cy - 4),
            (cx + sgn * 102, cy + 2),
        ]
        dr.polygon(pts_top, fill=ink)
        # Lower sweeping curl
        pts_bot = [
            (cx + sgn * 80, cy + 6),
            (cx + sgn * 116, cy + 20),
            (cx + sgn * 144, cy + 12),
            (cx + sgn * 118, cy + 6),
        ]
        dr.polygon(pts_bot, fill=ink_s)
        # Delicate outer curl dot & tendril
        dr.line([(cx + sgn * 146, cy - 15), (cx + sgn * 172, cy - 6), (cx + sgn * 158, cy + 6)], fill=ink, width=4)
        dr.ellipse([cx + sgn * 72 - 5, cy - 24, cx + sgn * 72 + 5, cy - 14], fill=ink_s)
    # Small heart crown above Daddy
    dr.ellipse([cx - 10, cy - 38, cx + 1, cy - 27], fill=ink_s)
    dr.ellipse([cx - 1, cy - 38, cx + 10, cy - 27], fill=ink_s)
    dr.polygon([(cx - 10, cy - 31), (cx + 10, cy - 31), (cx, cy - 20)], fill=ink_s)
    # Crisp bold italic "Daddy"
    f_daddy = load_font(54)
    txt = "Daddy"
    bbox = dr.textbbox((0, 0), txt, font=f_daddy)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    dr.text((cx - tw // 2, cy - th // 2 - 4), txt, fill=ink, font=f_daddy)
    p_skin = os.path.join(tmp_dir, "mama_skin.png")
    img.save(p_skin)
    paths["skin"] = p_skin

    # 2. Pink Velour "Juicy" Shorts texture (1024x1024):
    # Cylindrical UV: u=0.0/1.0 FRONT, u=0.5 BACK; v = (z - 0.68) / (1.03 - 0.68)
    simg = Image.new("RGB", (W, H), (236, 56, 134))
    sdr = ImageDraw.Draw(simg)
    for y in range(H):
        v = 1.0 - y / float(H - 1)
        # Subtle plush velour sheen + darker hem/waist seam shading
        sh = 1.0 + 0.08 * math.sin(v * math.pi)
        r = min(255, int(232 * sh))
        g = min(255, int(52 * sh))
        b = min(255, int(132 * sh))
        sdr.line([(0, y), (W, y)], fill=(r, g, b))
    # Darker stitched seams: waistband top, cuff bottom, front fly, back center seam, back pocket outlines
    stitch = (255, 168, 212)
    seam_d = (165, 24, 86)
    sdr.rectangle([0, 0, W, 28], fill=(190, 34, 102))
    sdr.line([(0, 34), (W, 34)], fill=stitch, width=3)
    sdr.rectangle([0, H - 78, W, H], fill=(248, 92, 162))
    sdr.line([(0, H - 82), (W, H - 82)], fill=stitch, width=4)
    # Front fly placket (u near 0 / 1)
    sdr.line([(8, 40), (8, int(H * 0.52))], fill=seam_d, width=5)
    sdr.line([(W - 9, 40), (W - 9, int(H * 0.52))], fill=seam_d, width=5)
    # Front pocket arcs
    sdr.arc([40, 20, 210, 260], start=20, end=140, fill=stitch, width=4)
    sdr.arc([W - 210, 20, W - 40, 260], start=40, end=160, fill=stitch, width=4)
    # Back center seam + stitched back patch pockets
    sdr.line([(W // 2, 36), (W // 2, H - 86)], fill=seam_d, width=4)
    for sgn in (-1, 1):
        px0 = W // 2 + (22 if sgn > 0 else -162)
        px1 = px0 + 140
        sdr.rounded_rectangle([px0, 250, px1, 560], radius=18, outline=stitch, width=4)
    # CRISP bold gold-outlined cream-white "Juicy" across the butt (centered at u=0.5, y ~= 390)
    f_juicy = load_font(128)
    jtxt = "Juicy"
    jbox = sdr.textbbox((0, 0), jtxt, font=f_juicy)
    jw, jh = jbox[2] - jbox[0], jbox[3] - jbox[1]
    jx, jy = W // 2 - jw // 2, int(H * 0.36) - jh // 2
    # Warm gold outline
    for ox in range(-6, 7, 2):
        for oy in range(-6, 7, 2):
            if ox * ox + oy * oy <= 42:
                sdr.text((jx + ox, jy + oy), jtxt, fill=(182, 128, 28), font=f_juicy)
    sdr.text((jx, jy), jtxt, fill=(255, 246, 220), font=f_juicy)
    p_shorts = os.path.join(tmp_dir, "mama_shorts.png")
    simg.save(p_shorts)
    paths["shorts"] = p_shorts

    # 3. Stylized Face Makeup Texture (1024x1024, spherical UV: u=0.5 FRONT -Y! Let's map u=0.5 at front!)
    fimg = Image.new("RGB", (W, H), (238, 186, 152))
    fdr = ImageDraw.Draw(fimg)
    # Soft rosy cheek blush (blended nicely with GaussianBlur!)
    blush_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bdr = ImageDraw.Draw(blush_layer)
    # Face spherical coords: u = 0.5 + atan2(x, -y)/TAU (front=-Y -> u=0.5); v = 0.5 + asin(dz/r)/PI
    # Eyes at x=+-0.044, z_rel=+0.018 (r~=0.115): u ~= 0.5 +- 0.062 -> px = 512 +- 63, py = 458
    for sgn in (-1, 1):
        ex = 512 + sgn * 64
        # Soft rosy blush below cheeks
        bdr.ellipse([ex + sgn * 18 - 46, 560 - 28, ex + sgn * 18 + 46, 560 + 28], fill=(235, 118, 148, 95))
        # Dramatic sky-blue + turquoise eyeshadow blended above upper lid!
        bdr.ellipse([ex - 42, 426, ex + 42, 476], fill=(42, 186, 255, 225))
        bdr.ellipse([ex - 30, 438, ex + 30, 474], fill=(22, 130, 230, 200))
    blush_layer = blush_layer.filter(ImageFilter.GaussianBlur(radius=10))
    fimg.paste(blush_layer, (0, 0), blush_layer)
    fdr = ImageDraw.Draw(fimg)
    # Crisp winged black cat-eye eyeliner & arched dark-brown eyebrows
    for sgn in (-1, 1):
        ex = 512 + sgn * 64
        fdr.line([(ex - sgn * 32, 468), (ex, 456), (ex + sgn * 34, 464), (ex + sgn * 52, 446)], fill=(14, 12, 18), width=8)
        fdr.line([(ex - sgn * 24, 486), (ex + sgn * 26, 482)], fill=(35, 25, 38), width=3)
        fdr.line([(ex - sgn * 32, 418), (ex + sgn * 8, 400), (ex + sgn * 42, 416)], fill=(78, 42, 24), width=11)
    # Glossy hot-pink painted lips (NO bubblegum!) aligned dead-center at py ~= 695 (sculpted mouth z=-0.068)
    fdr.ellipse([512 - 42, 678, 512 + 42, 722], fill=(236, 36, 126))
    fdr.ellipse([512 - 28, 672, 512 + 4, 698], fill=(242, 42, 132))
    fdr.ellipse([512 - 4, 672, 512 + 28, 698], fill=(242, 42, 132))
    fdr.line([(512 - 36, 697), (512 + 36, 697)], fill=(120, 14, 56), width=4)
    fdr.ellipse([512 - 14, 704, 512 + 16, 714], fill=(255, 190, 224))
    p_face = os.path.join(tmp_dir, "mama_face.png")
    fimg.save(p_face)
    paths["face"] = p_face

    # 4. Brown + Hot-Pink Streaked Hair Texture (512x512, u = strand width, v = root->tip)
    himg = Image.new("RGB", (512, 512), (96, 48, 26))
    hdr = ImageDraw.Draw(himg)
    for y in range(512):
        t = y / 511.0  # 0 = root, 1 = tip (dip-dyed hot pink!)
        for x in range(0, 512, 4):
            u = x / 511.0
            # Rich dark-brown crown/bangs with bold hot-pink streaks & dip-dyed hot-pink tips
            streak = math.sin(u * math.tau * 3.0)
            pink_w = max(0.0, min(1.0, (t - 0.66) / 0.22))
            if streak > 0.58 and t > 0.16:
                pink_w = max(pink_w, 0.90)
            # Fine strand variation
            strand = 0.90 + 0.16 * math.sin(u * math.tau * 28.0)
            br_r, br_g, br_b = 104 * strand, 54 * strand, 30 * strand
            pk_r, pk_g, pk_b = 252 * strand, 44 * strand, 144 * strand
            r = int(min(255, br_r * (1.0 - pink_w) + pk_r * pink_w))
            g = int(min(255, br_g * (1.0 - pink_w) + pk_g * pink_w))
            b = int(min(255, br_b * (1.0 - pink_w) + pk_b * pink_w))
            hdr.line([(x, y), (x + 3, y)], fill=(r, g, b))
    p_hair = os.path.join(tmp_dir, "mama_hair.png")
    himg.save(p_hair)
    paths["hair"] = p_hair

    return paths


# --------------------------------------------------------------------------- geometry builders
def new_obj(name, bm, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def add_loft(bm, rings, uv_layer=None, uv_mode="cyl", z_min=0.0, z_max=1.0, cap_bot=False, cap_top=False):
    """Loft a list of closed vertex rings (each ring = list of Vector) into clean quads + optional UVs."""
    n_r = len(rings)
    segs = len(rings[0])
    v_rings = []
    for ri, pts in enumerate(rings):
        vr = [bm.verts.new(p) for p in pts]
        v_rings.append(vr)
    bm.verts.ensure_lookup_table()
    for ri in range(n_r - 1):
        r0, r1 = v_rings[ri], v_rings[ri + 1]
        for si in range(segs):
            s1 = (si + 1) % segs
            f = bm.faces.new((r0[si], r0[s1], r1[s1], r1[si]))
            if uv_layer is not None:
                for loop in f.loops:
                    co = loop.vert.co
                    if uv_mode == "cyl":
                        ang = math.atan2(co.x, -co.y)
                        u = (ang / math.tau) % 1.0
                        # Prevent wrap seam jump across u=0/1
                        if si == segs - 1 and u < 0.25:
                            u += 1.0
                        elif si == 0 and u > 0.75:
                            u -= 1.0
                        v = max(0.0, min(1.0, (co.z - z_min) / max(z_max - z_min, 0.001)))
                        loop[uv_layer].uv = (u, v)
                    else:
                        u = si / float(segs) if loop.vert in (r0[si], r1[si]) else (si + 1) / float(segs)
                        v = ri / float(max(n_r - 1, 1)) if loop.vert in (r0[si], r0[s1]) else (ri + 1) / float(max(n_r - 1, 1))
                        loop[uv_layer].uv = (u, v)
    if cap_bot:
        bm.faces.new(list(reversed(v_rings[0])))
    if cap_top:
        bm.faces.new(v_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return v_rings


def add_uv_sphere(bm, center, radii, segs=16, rings=12, rot=None):
    mat_s = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    mat_t = Matrix.Translation(Vector(center))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0, matrix=mat_t @ mat_r @ mat_s)


def add_torus(bm, center, major_r, minor_r, maj_segs=20, min_segs=8, rot=None, rx_mul=1.0, ry_mul=1.0):
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    c = Vector(center)
    rings = []
    for i in range(maj_segs):
        u = math.tau * i / float(maj_segs)
        cu, su = math.cos(u), math.sin(u)
        rc = Vector((cu * major_r * rx_mul, su * major_r * ry_mul, 0.0))
        rad = Vector((cu / max(rx_mul, 0.001), su / max(ry_mul, 0.001), 0.0)).normalized()
        ring = []
        for j in range(min_segs):
            v = math.tau * j / float(min_segs)
            p_loc = rc + (rad * math.cos(v) + Vector((0.0, 0.0, math.sin(v)))) * minor_r
            ring.append(bm.verts.new(c + (mat_r @ p_loc)))
        rings.append(ring)
    for i in range(maj_segs):
        r0 = rings[i]
        r1 = rings[(i + 1) % maj_segs]
        for j in range(min_segs):
            j1 = (j + 1) % min_segs
            bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))


def add_box(bm, center, size, rot=None):
    mat_s = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    mat_t = Matrix.Translation(Vector(center))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat_t @ mat_r @ mat_s)


def add_subsurf(obj, levels=1):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


# --------------------------------------------------------------------------- 1. Sculpted Female Torso + Pregnant Belly + Bust + Neck
def build_body(mat_skin):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    segs = 32
    # Vertical profile from pelvis bottom (z=0.78) to upper neck (z=1.63)
    # In Blender: -Y is FRONT, +Y is BACK, +Z is UP
    zs = [0.78, 0.83, 0.88, 0.93, 0.98, 1.03, 1.08, 1.13, 1.18, 1.23, 1.28, 1.33, 1.38, 1.43, 1.47, 1.51, 1.545, 1.575, 1.605, 1.635]
    rings = []
    for z in zs:
        # Base hourglass ellipse rx (width), ry_f (front -Y), ry_b (back +Y)
        if z < 0.96:
            t = (z - 0.78) / 0.18
            rx = 0.145 + 0.055 * math.sin(t * math.pi * 0.78)
            ry_f = 0.095 + 0.025 * t
            ry_b = 0.115 + 0.058 * math.sin(t * math.pi * 0.85)  # full rounded glutes
        elif z < 1.28:
            t = (z - 0.96) / 0.32
            rx = 0.195 - 0.028 * math.sin(t * math.pi)           # tapered waist sides
            ry_f = 0.115 + 0.012 * t
            ry_b = 0.120 - 0.025 * math.sin(t * math.pi)         # pregnant lower-back lordosis curve
        elif z < 1.50:
            t = (z - 1.28) / 0.22
            rx = 0.175 + 0.032 * math.sin(t * math.pi * 0.85)    # ribcage & upper torso
            ry_f = 0.118 + 0.008 * math.sin(t * math.pi)
            ry_b = 0.112 + 0.015 * math.sin(t * math.pi)
        elif z < 1.56:
            t = (z - 1.50) / 0.06
            rx = 0.198 * (1.0 - t) + 0.072 * t                   # smooth feminine shoulder slope!
            ry_f = 0.115 * (1.0 - t) + 0.060 * t
            ry_b = 0.112 * (1.0 - t) + 0.060 * t
        else:
            t = (z - 1.56) / 0.075
            rx = 0.062 - 0.006 * math.sin(t * math.pi)           # slender exposed neck!
            ry_f = 0.058 - 0.004 * math.sin(t * math.pi)
            ry_b = 0.060 - 0.004 * math.sin(t * math.pi)

        ring = []
        for si in range(segs):
            ang = math.tau * si / float(segs)  # 0 = front (-Y), pi/2 = +X, pi = back (+Y)
            sx = math.sin(ang)
            cy = -math.cos(ang)  # -1 at front, +1 at back
            ry = ry_f if cy < 0.0 else ry_b
            x = sx * rx
            y = cy * ry

            # Sculpt smooth round PREGNANT BELLY organically out of front torso (z=0.96..1.29)
            if cy < -0.15 and 0.94 < z < 1.31:
                bz = (z - 1.115) / 0.175
                bx = x / 0.195
                d2 = bz * bz + bx * bx
                if d2 < 1.0:
                    swell = math.pow(1.0 - d2, 0.82) * 0.148 * max(0.0, -cy)
                    y -= swell
                    # Subtle navel dimple right at (x=0, z=1.095)
                    nd2 = (x / 0.018) ** 2 + ((z - 1.095) / 0.020) ** 2
                    if nd2 < 1.0:
                        y += 0.014 * (1.0 - nd2)

            # Sculpt organic FULL BUST out of upper chest (z=1.28..1.47)
            if cy < -0.15 and 1.27 < z < 1.48:
                for side in (-1.0, 1.0):
                    bx = (x - side * 0.078) / 0.088
                    bz = (z - 1.375) / 0.084
                    d2 = bx * bx + bz * bz
                    if d2 < 1.0:
                        y -= math.pow(1.0 - d2, 0.78) * 0.082 * max(0.0, -cy)

            # Sculpt feminine glute cleft & cheek fullness on back (+Y)
            if cy > 0.25 and 0.79 < z < 0.98:
                cleft = math.exp(-((x / 0.022) ** 2)) * math.sin(math.pi * (z - 0.79) / 0.19)
                y -= cleft * 0.024

            # Subtle collarbone ridge
            if cy < -0.25 and 1.505 < z < 1.545:
                cb = math.exp(-(((z - 1.525) / 0.012) ** 2)) * (1.0 - math.exp(-((x / 0.03) ** 2)))
                y -= cb * 0.008

            ring.append(Vector((x, y, z)))
        rings.append(ring)

    add_loft(bm, rings, uv_layer=uv, uv_mode="cyl", z_min=0.78, z_max=1.68, cap_bot=True, cap_top=True)
    obj = new_obj("Mama_Torso", bm, mat_skin)
    add_subsurf(obj, 1)
    return obj


# --------------------------------------------------------------------------- 2. Sculpted Stylized Limbs + Hands + Nails
def build_limbs(mat_skin, mat_nails):
    bm_s = bmesh.new()
    bm_n = bmesh.new()

    # Arms in clean ~26-degree A-pose (matches concept art & deforms smoothly!)
    for side in (-1.0, 1.0):
        sh = Vector((side * 0.190, 0.005, 1.495))
        elb = Vector((side * 0.305, 0.018, 1.245))
        wri = Vector((side * 0.405, 0.000, 1.005))
        dir_u = (elb - sh).normalized()
        dir_f = (wri - elb).normalized()

        # Continuous arm loft from deep inside shoulder -> deltoid -> bicep -> elbow -> forearm -> wrist
        # Smooth rounded deltoid cap sitting cleanly inside the sloped shoulder
        add_uv_sphere(bm_s, sh + Vector((-side * 0.012, 0.0, -0.014)), (0.064, 0.060, 0.062), segs=12, rings=8)
        pts = [
            (sh + Vector((-side * 0.018, 0.0, -0.022)), 0.060, 0.058),
            (sh.lerp(elb, 0.12), 0.058, 0.056),
            (sh.lerp(elb, 0.38), 0.054, 0.053),
            (sh.lerp(elb, 0.72), 0.050, 0.049),
            (elb, 0.046, 0.046),
            (elb.lerp(wri, 0.32), 0.046, 0.046),
            (elb.lerp(wri, 0.72), 0.036, 0.035),
            (wri, 0.032, 0.029),
        ]
        rings = []
        segs = 14
        for idx, (p, rx, ry) in enumerate(pts):
            ax = dir_u if idx < 4 else (dir_u + dir_f).normalized() if idx == 4 else dir_f
            # Orthonormal cross-section basis
            fwd = Vector((0.0, -1.0, 0.0))
            u_v = ax.cross(fwd).normalized()
            v_v = u_v.cross(ax).normalized()
            rings.append([p + (u_v * math.cos(math.tau * s / segs) * rx + v_v * math.sin(math.tau * s / segs) * ry) for s in range(segs)])
        add_loft(bm_s, rings, cap_bot=True, cap_top=True)

        # Sculpted hand palm + thumb + 4 fingers + glossy hot-pink acrylic nails!
        palm_c = wri + dir_f * 0.045
        hand_rot = dir_f.to_track_quat("-Z", "Y").to_euler()
        add_uv_sphere(bm_s, palm_c, (0.036, 0.016, 0.046), segs=12, rings=8, rot=hand_rot)
        # Thumb
        th_dir = (dir_f * 0.72 + Vector((-side * 0.45, -0.52, 0.0))).normalized()
        th_rot = th_dir.to_track_quat("-Z", "Y").to_euler()
        add_uv_sphere(bm_s, wri + dir_f * 0.032 + Vector((-side * 0.028, -0.018, 0.0)), (0.011, 0.011, 0.028), segs=8, rings=6, rot=th_rot)
        add_uv_sphere(bm_n, wri + dir_f * 0.056 + Vector((-side * 0.042, -0.034, 0.0)), (0.006, 0.004, 0.011), segs=6, rings=4, rot=th_rot)
        # 4 sculpted fingers + pink acrylic nail tips
        for fi in range(4):
            fo = (fi - 1.5) * 0.017
            flen = 0.036 + (0.006 if fi in (1, 2) else 0.0)
            f_base = palm_c + dir_f * 0.038 + Vector((0.0, fo * 0.85, 0.0)) + Vector((side * 0.005, -0.006, 0.0))
            f_dir = (dir_f + Vector((-side * 0.14, 0.0, 0.0))).normalized()
            f_rot = f_dir.to_track_quat("-Z", "Y").to_euler()
            add_uv_sphere(bm_s, f_base + f_dir * (flen * 0.45), (0.0085, 0.009, flen * 0.55), segs=8, rings=5, rot=f_rot)
            add_uv_sphere(bm_n, f_base + f_dir * (flen + 0.006), (0.0055, 0.004, 0.011), segs=6, rings=4, rot=f_rot)

    # Legs (feminine upper thighs -> defined knees -> athletic calves -> slender ankles)
    for side in (-1.0, 1.0):
        hx = side * 0.105
        lpts = [
            (Vector((hx * 0.92, 0.000, 0.90)), 0.102, 0.106),
            (Vector((hx, -0.004, 0.78)), 0.098, 0.102),
            (Vector((hx, -0.002, 0.65)), 0.084, 0.088),
            (Vector((hx, 0.000, 0.52)), 0.066, 0.068),
            (Vector((hx, -0.006, 0.46)), 0.058, 0.060),  # defined knee
            (Vector((hx, 0.008, 0.36)), 0.066, 0.072),   # sculpted calf bulge
            (Vector((hx, 0.004, 0.25)), 0.050, 0.052),
            (Vector((hx, 0.000, 0.17)), 0.044, 0.046),   # slender ankle entering padded boot
        ]
        rings = []
        segs = 16
        for p, rx, ry in lpts:
            rings.append([Vector((p.x + math.cos(math.tau * s / segs) * rx, p.y + math.sin(math.tau * s / segs) * ry, p.z)) for s in range(segs)])
        add_loft(bm_s, rings, cap_bot=True, cap_top=True)

    o_limbs = new_obj("Mama_Limbs", bm_s, mat_skin)
    add_subsurf(o_limbs, 1)
    o_nails = new_obj("Mama_Nails", bm_n, mat_nails)
    return o_limbs, o_nails


# --------------------------------------------------------------------------- 3. Sculpted Stylized Female Head + Eyes + Lashes + Piercings
def build_head(mat_face, mat_skin, mat_white, mat_iris, mat_dark, mat_silver, mat_gold):
    # Sculpted quad sphere for the head with real stylized female features!
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    hc = Vector((0.0, -0.008, 1.725))
    rx, ry, rz = 0.114, 0.124, 0.136

    for v in bm.verts:
        p = v.co.copy()  # unit sphere: -Y is front
        # Taper jawline & chin gracefully on lower half
        x = p.x * rx
        y = p.y * ry
        z = p.z * rz
        if p.z < 0.0:
            t = -p.z
            jaw_taper = 1.0 - 0.34 * (t ** 1.35)
            x *= jaw_taper
            if p.y < 0.0:
                y *= 1.0 + 0.08 * t  # delicate forward chin
        # Slight forehead/cranium fullness
        if p.z > 0.25:
            x *= 1.0 + 0.04 * (p.z - 0.25)

        if p.y < 0.0:  # front face sculpting (-Y)
            # Soft eye socket recesses
            for sgn in (-1.0, 1.0):
                de2 = ((x - sgn * 0.044) / 0.034) ** 2 + ((z - 0.016) / 0.026) ** 2
                if de2 < 1.0:
                    y += 0.018 * ((1.0 - de2) ** 1.4)
            # Sculpted feminine nose bridge + button tip + subtle wings
            nb2 = (x / 0.014) ** 2 + ((z + 0.004) / 0.032) ** 2
            if nb2 < 1.0:
                y -= 0.020 * ((1.0 - nb2) ** 1.2)
            nt2 = (x / 0.016) ** 2 + ((z + 0.028) / 0.015) ** 2
            if nt2 < 1.0:
                y -= 0.022 * ((1.0 - nt2) ** 1.1)
            for sgn in (-1.0, 1.0):
                nw2 = ((x - sgn * 0.014) / 0.011) ** 2 + ((z + 0.033) / 0.009) ** 2
                if nw2 < 1.0:
                    y -= 0.010 * (1.0 - nw2)
            # Sculpted plump lips (NO bubblegum!)
            ul2 = (x / 0.034) ** 2 + ((z + 0.062) / 0.011) ** 2
            if ul2 < 1.0:
                cupid = 1.0 - 0.35 * math.exp(-((x / 0.008) ** 2))
                y -= 0.014 * (1.0 - ul2) * cupid
            ll2 = (x / 0.032) ** 2 + ((z + 0.075) / 0.013) ** 2
            if ll2 < 1.0:
                y -= 0.017 * (1.0 - ll2)
            # Soft feminine cheekbones
            for sgn in (-1.0, 1.0):
                ck2 = ((x - sgn * 0.068) / 0.034) ** 2 + ((z + 0.024) / 0.024) ** 2
                if ck2 < 1.0:
                    y -= 0.008 * (1.0 - ck2)

        v.co = hc + Vector((x, y, z))

    # Spherical UV mapped cleanly so u=0.5 is front (-Y), matching mama_face.png!
    for f in bm.faces:
        us = []
        for l in f.loops:
            d = l.vert.co - hc
            u = 0.5 + math.atan2(d.x, -d.y) / math.tau
            v_c = 0.5 + math.asin(max(-1.0, min(1.0, d.z / max(d.length, 0.001)))) / math.pi
            us.append((l, u, v_c))
        u_vals = [x[1] for x in us]
        if max(u_vals) - min(u_vals) > 0.5:
            us = [(l, u + 1.0 if u < 0.5 else u, vc) for (l, u, vc) in us]
        for l, u, vc in us:
            l[uv].uv = (u, vc)

    o_head = new_obj("Mama_Head", bm, mat_face)

    # Ears
    bm_ear = bmesh.new()
    for sgn in (-1.0, 1.0):
        add_uv_sphere(bm_ear, hc + Vector((sgn * 0.112, 0.008, -0.006)), (0.016, 0.022, 0.034), segs=10, rings=7, rot=Euler((0.0, 0.0, -0.18 * sgn)))
    o_ears = new_obj("Mama_Ears", bm_ear, mat_skin)

    # Glossy 3D eyeballs + irises + pupils + fanned cat-eye lashes
    bm_ew = bmesh.new()
    bm_ir = bmesh.new()
    bm_dk = bmesh.new()
    for sgn in (-1.0, 1.0):
        ec = hc + Vector((sgn * 0.044, -0.098, 0.014))
        add_uv_sphere(bm_ew, ec, (0.022, 0.020, 0.022), segs=12, rings=8)
        add_uv_sphere(bm_ir, ec + Vector((0.0, -0.014, 0.0)), (0.013, 0.008, 0.014), segs=10, rings=6)
        add_uv_sphere(bm_dk, ec + Vector((0.0, -0.019, 0.0)), (0.0065, 0.005, 0.007), segs=8, rings=5)
        add_uv_sphere(bm_ew, ec + Vector((sgn * 0.005, -0.022, 0.006)), (0.0032, 0.0025, 0.0032), segs=6, rings=4)
        # Sculpted fanned upper cat-eye eyelashes (4 crisp curved spikes)
        for li in range(4):
            ang = (0.15 + 0.28 * li) * sgn
            lp = ec + Vector((sgn * (0.014 + 0.006 * li), -0.015 + 0.003 * li, 0.015 + 0.003 * li))
            add_uv_sphere(bm_dk, lp, (0.015, 0.003, 0.003), segs=6, rings=4, rot=Euler((0.0, -ang, -0.35 * sgn)))
    o_ew = new_obj("Mama_EyesWhite", bm_ew, mat_white)
    o_ir = new_obj("Mama_Iris", bm_ir, mat_iris)
    o_dk = new_obj("Mama_PupilsLashes", bm_dk, mat_dark)

    # All Face Piercings + Big Gold Hoop Earrings (real metallic geometry!)
    bm_sil = bmesh.new()
    bm_gld = bmesh.new()
    # Eyebrow barbell piercing (viewer-left / right brow)
    eb = hc + Vector((-0.068, -0.104, 0.056))
    add_box(bm_sil, eb, (0.0035, 0.0035, 0.022), rot=Euler((0.0, 0.25, 0.0)))
    add_uv_sphere(bm_sil, eb + Vector((-0.003, -0.001, 0.011)), (0.0045, 0.0045, 0.0045), segs=7, rings=5)
    add_uv_sphere(bm_sil, eb + Vector((0.003, -0.001, -0.011)), (0.0045, 0.0045, 0.0045), segs=7, rings=5)
    # Silver nostril hoop ring (left side of nose) + opposite silver nostril stud
    add_torus(bm_sil, hc + Vector((-0.016, -0.132, -0.032)), 0.0075, 0.0022, maj_segs=12, min_segs=5, rot=Euler((0.0, math.pi * 0.5, 0.2)))
    add_uv_sphere(bm_sil, hc + Vector((0.015, -0.130, -0.030)), (0.0040, 0.0040, 0.0040), segs=6, rings=4)
    # Silver lower-lip ring + Monroe upper-lip stud
    add_torus(bm_sil, hc + Vector((-0.022, -0.125, -0.076)), 0.0085, 0.0024, maj_segs=12, min_segs=5, rot=Euler((0.0, math.pi * 0.5, 0.0)))
    add_uv_sphere(bm_sil, hc + Vector((0.026, -0.118, -0.052)), (0.0042, 0.0042, 0.0042), segs=6, rings=4)
    # Big smooth gold hoop earrings + upper-ear silver helix studs
    for sgn in (-1.0, 1.0):
        add_torus(bm_gld, hc + Vector((sgn * 0.126, 0.004, -0.078)), 0.052, 0.0062, maj_segs=20, min_segs=7, rot=Euler((0.0, math.pi * 0.5, 0.14 * sgn)))
        add_uv_sphere(bm_sil, hc + Vector((sgn * 0.124, 0.006, 0.016)), (0.0048, 0.0048, 0.0048), segs=6, rings=4)

    o_fp_sil = new_obj("Mama_FacePiercings", bm_sil, mat_silver)
    o_fp_gld = new_obj("Mama_Hoops", bm_gld, mat_gold)
    return [o_head, o_ears, o_ew, o_ir, o_dk, o_fp_sil, o_fp_gld]


# --------------------------------------------------------------------------- 4. Flowing Curved Ribbon Hair (Brown + Hot Pink + Pleated Green Scrunchie!)
def make_hair_ribbon(bm, uv, pts, widths, thicks, segs_u=4):
    """Sweep a sleek diamond/lenticular tapered ribbon along 3D curve pts with clean UVs (v=0 root -> v=1 tip)."""
    n = len(pts)
    rings = []
    for i in range(n):
        p = pts[i]
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        side = tang.cross(ref).normalized()
        norm = side.cross(tang).normalized()
        w, th = widths[i], thicks[i]
        ring = []
        for s in range(segs_u):
            a = math.tau * s / float(segs_u)
            ring.append(p + side * (math.cos(a) * w) + norm * (math.sin(a) * th))
        rings.append(ring)
    add_loft(bm, rings, uv_layer=uv, uv_mode="grid", cap_bot=True, cap_top=True)


def build_hair(mat_hair, mat_scrunchie):
    hc = Vector((0.0, -0.008, 1.725))
    bm_h = bmesh.new()
    uv = bm_h.loops.layers.uv.new("UVMap")

    # Fitted sculpted scalp cap
    bmesh.ops.create_uvsphere(bm_h, u_segments=20, v_segments=14, radius=1.0)
    for v in bm_h.verts:
        p = v.co
        # Pulled back neatly above forehead
        z_s = p.z * 0.132 + 0.022
        y_s = p.y * 0.128 + 0.012
        x_s = p.x * 0.122
        if p.y < -0.35 and p.z < 0.25:
            y_s += 0.025 * (-p.y - 0.35)  # tuck behind face!
        v.co = hc + Vector((x_s, y_s, z_s))
    for f in bm_h.faces:
        for l in f.loops:
            d = l.vert.co - hc
            u = (math.atan2(d.x, -d.y) / math.tau) % 1.0
            v_c = max(0.0, min(0.50, 0.50 - (d.z / 0.26)))  # root tones on scalp
            l[uv].uv = (u, v_c)

    # Sweeping layered curtain bangs framing forehead & cheeks (8 flowing curved ribbons!)
    for sgn in (-1.0, 1.0):
        for bi in range(4):
            s0 = 0.012 + bi * 0.018
            pts = [
                hc + Vector((sgn * s0, -0.070 + bi * 0.018, 0.130 - bi * 0.006)),
                hc + Vector((sgn * (0.055 + bi * 0.020), -0.118 + bi * 0.022, 0.100 - bi * 0.012)),
                hc + Vector((sgn * (0.105 + bi * 0.012), -0.088 + bi * 0.028, 0.036 - bi * 0.018)),
                hc + Vector((sgn * (0.118 + bi * 0.006), -0.042 + bi * 0.030, -0.048 - bi * 0.014)),
                hc + Vector((sgn * (0.108 + bi * 0.004), -0.015 + bi * 0.026, -0.105 - bi * 0.012)),
            ]
            make_hair_ribbon(bm_h, uv, pts, [0.026, 0.032, 0.028, 0.018, 0.004], [0.014, 0.016, 0.014, 0.009, 0.003], segs_u=6)

    # Voluminous high flared ponytail: 14 lush curved ribbons bursting out of the scrunchie & cascading down past shoulders!
    scr_c = hc + Vector((0.0, 0.068, 0.132))
    for k in range(14):
        ang = (k / 14.0) * math.tau
        rad_x = math.cos(ang)
        rad_y = math.sin(ang)
        # Fan outward at top, arch gracefully back (+Y) and cascade down with spiky tapered hot-pink tips!
        spread = 0.095 if k % 2 == 0 else 0.068
        drop = 0.42 + (0.06 if k % 3 == 0 else 0.0)
        p0 = scr_c + Vector((rad_x * 0.022, rad_y * 0.018, 0.0))
        p1 = scr_c + Vector((rad_x * spread * 0.45, 0.030 + rad_y * 0.028, 0.068 + 0.018 * (1.0 - abs(rad_x))))
        p2 = scr_c + Vector((rad_x * spread * 0.85, 0.088 + rad_y * 0.040, 0.088 + 0.015 * (1.0 - abs(rad_x))))
        p3 = scr_c + Vector((rad_x * spread * 1.18, 0.142 + rad_y * 0.045, 0.028 - 0.020 * abs(rad_x)))
        p4 = scr_c + Vector((rad_x * spread * 1.20, 0.168 + rad_y * 0.038, -drop * 0.28))
        p5 = scr_c + Vector((rad_x * spread * 1.10, 0.156 + rad_y * 0.032, -drop * 0.65))
        p6 = scr_c + Vector((rad_x * spread * 0.88, 0.122 + rad_y * 0.024, -drop))
        make_hair_ribbon(bm_h, uv, [p0, p1, p2, p3, p4, p5, p6], [0.026, 0.040, 0.048, 0.052, 0.044, 0.028, 0.004], [0.018, 0.026, 0.030, 0.030, 0.024, 0.016, 0.003], segs_u=6)

    o_hair = new_obj("Mama_Hair", bm_h, mat_hair)

    # Pleated fabric neon-green scrunchie
    bm_sc = bmesh.new()
    sc_rot = Euler((-0.55, 0.0, 0.0))
    add_torus(bm_sc, scr_c, 0.048, 0.017, maj_segs=16, min_segs=7, rot=sc_rot)
    for rfi in range(9):
        a = math.tau * rfi / 9.0
        off = sc_rot.to_matrix() @ Vector((math.cos(a) * 0.052, math.sin(a) * 0.052, 0.0))
        add_uv_sphere(bm_sc, scr_c + off, (0.022, 0.022, 0.018), segs=8, rings=6)
    o_scr = new_obj("Mama_Scrunchie", bm_sc, mat_scrunchie)
    return o_hair, o_scr


# --------------------------------------------------------------------------- 5. Clothing, Jewelry, Choker, Padded Boots & GPS Monitor
def build_outfit_and_accessories(mat_bra, mat_bra_trim, mat_shorts, mat_belt, mat_dark, mat_gold, mat_silver, mat_pink_gem, mat_boot_pink, mat_white, mat_sole, mat_green, mat_led_red, mat_led_grn):
    objs = []

    # A) Green Strapless Sweetheart Bandeau Bra (shell hugging sculpted bust cleanly!)
    bm_bra = bmesh.new()
    segs = 32
    bzs = [1.285, 1.325, 1.375, 1.425, 1.468]
    brings = []
    for z in bzs:
        ring = []
        for si in range(segs):
            ang = math.tau * si / float(segs)
            sx, cy = math.sin(ang), -math.cos(ang)
            rx = 0.186 + 0.028 * math.sin((z - 1.28) / 0.22 * math.pi * 0.85)
            ry = 0.125 if cy < 0.0 else 0.122
            x, y = sx * rx, cy * ry
            # Sweetheart top neckline dip right at center front
            z_use = z
            if z > 1.45 and cy < -0.3:
                z_use -= 0.024 * math.exp(-((x / 0.042) ** 2))
            if cy < -0.15:
                for side in (-1.0, 1.0):
                    bx = (x - side * 0.078) / 0.090
                    bz = (z_use - 1.375) / 0.086
                    d2 = bx * bx + bz * bz
                    if d2 < 1.0:
                        y -= math.pow(1.0 - d2, 0.78) * 0.088 * max(0.0, -cy)
            belly_clr = 0.014 if (z < 1.335 and cy < -0.25) else 0.0
            ring.append(Vector((x * 1.035, y * 1.045 - (0.008 + belly_clr if cy < 0 else -0.004), z_use)))
        brings.append(ring)
    add_loft(bm_bra, brings, cap_bot=False, cap_top=False)
    o_bra = new_obj("Mama_Bra", bm_bra, mat_bra)
    sol = o_bra.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.008
    sol.offset = 1.0
    bpy.context.view_layer.objects.active = o_bra
    bpy.ops.object.modifier_apply(modifier=sol.name)
    objs.append(o_bra)

    # Bra top/bottom elastic trim piping
    bm_bt = bmesh.new()
    add_torus(bm_bt, (0.0, 0.0, 1.285), 0.194, 0.007, maj_segs=28, min_segs=6, rx_mul=1.0, ry_mul=0.68)
    objs.append(new_obj("Mama_BraTrim", bm_bt, mat_bra_trim))

    # B) Hot-Pink "Juicy" Velour Short-Shorts (sculpted shell + cuffs + peeking white pocket liners!)
    bm_sh = bmesh.new()
    uv_sh = bm_sh.loops.layers.uv.new("UVMap")
    szs = [0.73, 0.78, 0.84, 0.90, 0.96, 1.015]
    srings = []
    for z in szs:
        t = max(0.0, min(1.0, (z - 0.78) / 0.22))
        rx = 0.205 + 0.015 * math.sin(t * math.pi)
        ry_f = 0.118 + 0.018 * t
        ry_b = 0.130 + 0.056 * math.sin(t * math.pi * 0.85)
        ring = []
        for si in range(segs):
            ang = math.tau * si / float(segs)
            sx, cy = math.sin(ang), -math.cos(ang)
            ry = ry_f if cy < 0.0 else ry_b
            x, y = sx * rx, cy * ry
            # Low-rise dip in front under pregnant belly!
            z_use = z
            if z > 0.97 and cy < -0.2:
                z_use -= 0.032 * max(0.0, -cy)
            if cy > 0.25 and 0.78 < z < 0.98:
                cleft = math.exp(-((x / 0.025) ** 2)) * math.sin(math.pi * (z - 0.78) / 0.20)
                y -= cleft * 0.018
            ring.append(Vector((x * 1.05, y * 1.06, z_use)))
        srings.append(ring)
    add_loft(bm_sh, srings, uv_layer=uv_sh, uv_mode="cyl", z_min=0.68, z_max=1.03, cap_bot=False, cap_top=False)
    # Cuffed leg sleeves of short-shorts
    for side in (-1.0, 1.0):
        hx = side * 0.105
        lrings = []
        for z, r in [(0.70, 0.108), (0.725, 0.114), (0.79, 0.112)]:
            lrings.append([Vector((hx + math.cos(math.tau * s / 16) * r, math.sin(math.tau * s / 16) * r, z)) for s in range(16)])
        add_loft(bm_sh, lrings, uv_layer=uv_sh, uv_mode="cyl", z_min=0.68, z_max=1.03, cap_bot=False, cap_top=False)
    o_sh = new_obj("Mama_Shorts", bm_sh, mat_shorts)
    sol2 = o_sh.modifiers.new("Solidify", "SOLIDIFY")
    sol2.thickness = 0.008
    sol2.offset = 1.0
    bpy.context.view_layer.objects.active = o_sh
    bpy.ops.object.modifier_apply(modifier=sol2.name)
    objs.append(o_sh)

    # Peeking white pocket liners beneath each short-shorts hem
    bm_pl = bmesh.new()
    for side in (-1.0, 1.0):
        add_uv_sphere(bm_pl, (side * 0.155, -0.055, 0.694), (0.034, 0.014, 0.022), segs=8, rings=5, rot=Euler((0.0, 0.25 * side, 0.0)))
    objs.append(new_obj("Mama_PocketLiners", bm_pl, mat_white))

    # C) Dark Plum Studded Belt + 5 Belt Loops + Gold Buckle
    bm_blt = bmesh.new()
    add_torus(bm_blt, (0.0, 0.004, 0.992), 0.214, 0.018, maj_segs=28, min_segs=6, rot=Euler((0.10, 0.0, 0.0)), rx_mul=1.0, ry_mul=0.68)
    for bl_a in [-2.3, -1.1, 0.0, 1.1, 2.3]:
        add_box(bm_blt, (math.sin(bl_a) * 0.218, -math.cos(bl_a) * 0.152, 0.992 - 0.018 * math.cos(bl_a)), (0.020, 0.014, 0.052), rot=Euler((0.0, 0.0, bl_a)))
    objs.append(new_obj("Mama_Belt", bm_blt, mat_belt))

    # D) Black Leather Studded Choker (HIGH & CLEAR on slender exposed neck z=1.595!)
    bm_ch = bmesh.new()
    add_torus(bm_ch, (0.0, -0.004, 1.595), 0.064, 0.013, maj_segs=20, min_segs=7)
    objs.append(new_obj("Mama_Choker", bm_ch, mat_dark))

    # E) Metallic Silver Hardware: Choker studs + O-ring + heart + Symmetrical Nipple Barbells & Rings!
    bm_sil = bmesh.new()
    for si in range(10):
        a = math.tau * si / 10.0
        add_uv_sphere(bm_sil, (math.sin(a) * 0.077, -0.004 - math.cos(a) * 0.077, 1.595), (0.006, 0.010, 0.006), segs=6, rings=4, rot=Euler((0.0, 0.0, a)))
    add_torus(bm_sil, (0.0, -0.082, 1.582), 0.015, 0.004, maj_segs=14, min_segs=5, rot=Euler((math.pi * 0.5, 0.0, 0.0)))
    # Symmetrical silver nipple piercing barbells + captive rings on green bandeau!
    for side in (-1.0, 1.0):
        nc = Vector((side * 0.078, -0.208, 1.375))
        add_box(bm_sil, nc, (0.032, 0.004, 0.004))
        add_uv_sphere(bm_sil, nc + Vector((-0.016, -0.002, 0.0)), (0.006, 0.006, 0.006), segs=7, rings=5)
        add_uv_sphere(bm_sil, nc + Vector((0.016, -0.002, 0.0)), (0.006, 0.006, 0.006), segs=7, rings=5)
        add_torus(bm_sil, nc + Vector((0.0, -0.003, -0.011)), 0.010, 0.0024, maj_segs=12, min_segs=5, rot=Euler((math.pi * 0.5, 0.0, 0.0)))
    objs.append(new_obj("Mama_SilverHardware", bm_sil, mat_silver))

    # F) Shiny Gold Jewelry: 2 Layered Linked Gold Curb Chains (CLEANLY ON TOP OF CHEST!), Belt Buckle & Studs, Navel Barbell, 3x Wrist Bangles, Double Left Anklet!
    bm_gld = bmesh.new()
    # Belt buckle & belt studs
    add_torus(bm_gld, (0.0, -0.156, 0.972), 0.028, 0.008, maj_segs=14, min_segs=5, rot=Euler((math.pi * 0.5, 0.0, 0.0)), rx_mul=1.25, ry_mul=0.85)
    for bsi in range(8):
        ba = -2.5 + 5.0 * bsi / 7.0
        if abs(ba) < 0.35:
            continue
        add_uv_sphere(bm_gld, (math.sin(ba) * 0.222, -math.cos(ba) * 0.154, 0.992 - 0.018 * math.cos(ba)), (0.006, 0.006, 0.006), segs=5, rings=4)
    # 2 chunky linked gold curb chains draping CLEARLY across her collarbones & upper chest (ZERO clipping!)
    for ci, (cz, cr, tilt) in enumerate([(1.548, 0.088, 0.32), (1.522, 0.106, 0.42)]):
        for li in range(22):
            a = math.tau * li / 22.0
            p = Vector((math.sin(a) * cr, -math.cos(a) * cr * 0.92 - 0.018, cz - math.cos(a) * cr * tilt))
            # Push front links slightly forward so they never clip skin
            if math.cos(a) > 0.0:
                p.y -= 0.014 * math.cos(a)
            add_torus(bm_gld, p, 0.011, 0.0045, maj_segs=8, min_segs=4, rot=Euler((0.6 if li % 2 == 0 else -0.6, 0.0, a)))
    # Navel gold barbell + bezel
    add_uv_sphere(bm_gld, (0.0, -0.268, 1.112), (0.006, 0.006, 0.006), segs=6, rings=4)
    add_box(bm_gld, (0.0, -0.267, 1.100), (0.003, 0.003, 0.020))
    add_torus(bm_gld, (0.0, -0.271, 1.088), 0.011, 0.0035, maj_segs=12, min_segs=5, rot=Euler((math.pi * 0.5, 0.0, 0.0)))
    # 3 stacked gold bangles on BOTH wrists (aligned to A-pose forearm axis!)
    for side in (-1.0, 1.0):
        wri = Vector((side * 0.405, 0.000, 1.005))
        elb = Vector((side * 0.305, 0.018, 1.245))
        ax = (wri - elb).normalized()
        qrot = ax.to_track_quat("Z", "Y").to_euler()
        for bi in range(3):
            bp = wri - ax * (0.018 + bi * 0.016)
            add_torus(bm_gld, bp, 0.036 + bi * 0.002, 0.0065, maj_segs=14, min_segs=5, rot=qrot)
    # Double gold anklet on LEFT ankle
    add_torus(bm_gld, (-0.105, 0.0, 0.228), 0.052, 0.0065, maj_segs=16, min_segs=5)
    add_torus(bm_gld, (-0.105, 0.0, 0.240), 0.053, 0.0060, maj_segs=16, min_segs=5, rot=Euler((0.12, 0.0, 0.0)))
    objs.append(new_obj("Mama_GoldJewelry", bm_gld, mat_gold))

    # Pink navel gem
    bm_gem = bmesh.new()
    add_uv_sphere(bm_gem, (0.0, -0.273, 1.088), (0.009, 0.006, 0.011), segs=8, rings=6)
    objs.append(new_obj("Mama_NavelGem", bm_gem, mat_pink_gem))

    # G) Heavily Padded Chunky Quilted Pink/White/Green Platform Boots (NO stilettos!) + GPS Ankle Monitor!
    bm_bp = bmesh.new()
    bm_bw = bmesh.new()
    bm_bs = bmesh.new()
    bm_bg = bmesh.new()
    bm_bgld = bmesh.new()
    bm_gps = bmesh.new()
    bm_lr = bmesh.new()
    bm_lg = bmesh.new()

    for side in (-1.0, 1.0):
        hx = side * 0.105
        # Chunky white lug-tread platform midsole
        add_box(bm_bw, (hx, -0.042, 0.034), (0.124, 0.248, 0.042))
        add_uv_sphere(bm_bw, (hx, -0.152, 0.034), (0.062, 0.042, 0.024), segs=12, rings=6)
        # 5 chunky serrated lug tread teeth underneath
        for ti in range(5):
            add_box(bm_bs, (hx, 0.064 - ti * 0.055, 0.008), (0.126, 0.034, 0.016))
        # Puffy padded pink shoe upper + rounded toe
        add_uv_sphere(bm_bp, (hx, -0.048, 0.078), (0.068, 0.128, 0.046), segs=14, rings=8)
        add_uv_sphere(bm_bp, (hx, -0.145, 0.068), (0.062, 0.054, 0.036), segs=12, rings=6)
        # 3 chunky pillowy quilted pink rolls up the boot shaft + white quilted front tongue panels!
        for qi in range(3):
            qz = 0.118 + qi * 0.038
            add_torus(bm_bp, (hx, 0.0, qz), 0.062, 0.022, maj_segs=16, min_segs=7)
            add_uv_sphere(bm_bw, (hx, -0.064, qz), (0.034, 0.022, 0.019), segs=10, rings=6)
            if qi < 2:
                add_box(bm_bg, (hx, -0.076, qz + 0.018), (0.058, 0.010, 0.008))
        # Lime-green padded forefoot strap + side buckle + rear pink heel pull-tab
        add_torus(bm_bg, (hx, -0.075, 0.098), 0.058, 0.011, maj_segs=14, min_segs=5, rot=Euler((-0.62, 0.0, 0.0)))
        add_box(bm_bgld, (hx + side * 0.060, -0.066, 0.092), (0.014, 0.024, 0.024))
        add_torus(bm_bp, (hx, 0.072, 0.214), 0.016, 0.005, maj_segs=10, min_segs=4, rot=Euler((0.0, math.pi * 0.5, 0.0)))

    # Deluxe GPS Ankle Monitor on RIGHT ankle (x = +0.105)
    rx_a = 0.105
    add_torus(bm_gps, (rx_a, 0.0, 0.252), 0.056, 0.013, maj_segs=16, min_segs=6)
    add_box(bm_gps, (rx_a + 0.064, -0.004, 0.255), (0.044, 0.064, 0.074))
    add_box(bm_gps, (rx_a + 0.086, -0.004, 0.255), (0.010, 0.050, 0.056))
    add_uv_sphere(bm_lr, (rx_a + 0.092, -0.016, 0.272), (0.007, 0.007, 0.007), segs=6, rings=4)
    add_uv_sphere(bm_lg, (rx_a + 0.092, -0.016, 0.258), (0.0045, 0.0045, 0.0045), segs=6, rings=4)

    objs.extend([
        new_obj("Mama_BootsPink", bm_bp, mat_boot_pink),
        new_obj("Mama_BootsWhite", bm_bw, mat_white),
        new_obj("Mama_BootsSole", bm_bs, mat_sole),
        new_obj("Mama_BootsGreen", bm_bg, mat_green),
        new_obj("Mama_BootsGold", bm_bgld, mat_gold),
        new_obj("Mama_GPSMonitor", bm_gps, mat_dark),
        new_obj("Mama_GPSLedRed", bm_lr, mat_led_red),
        new_obj("Mama_GPSLedGrn", bm_lg, mat_led_grn),
    ])
    return objs


# --------------------------------------------------------------------------- 6. Armature & Smooth Analytical Skinning
def build_armature():
    arm_data = bpy.data.armatures.new("MamaRig")
    arm_obj = bpy.data.objects.new("MamaRig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # Exact bone names compatible with pillar_dancers.gd's PAT_MAP universal dancer rig!
    bone_specs = [
        ("hips",       "",           (0.0, 0.0, 0.90),    (0.0, 0.0, 1.06)),
        ("spine",      "hips",       (0.0, 0.0, 1.06),    (0.0, 0.0, 1.26)),
        ("chest",      "spine",      (0.0, 0.0, 1.26),    (0.0, 0.0, 1.50)),
        ("neck",       "chest",      (0.0, 0.0, 1.50),    (0.0, 0.0, 1.62)),
        ("head",       "neck",       (0.0, -0.005, 1.62), (0.0, -0.005, 1.84)),
        ("ponytail_1", "head",       (0.0, 0.068, 1.855), (0.0, 0.180, 1.720)),
        ("ponytail_2", "ponytail_1", (0.0, 0.180, 1.720), (0.0, 0.195, 1.440)),
        ("upperarm.L", "chest",      (-0.190, 0.005, 1.495), (-0.305, 0.018, 1.245)),
        ("forearm.L",  "upperarm.L", (-0.305, 0.018, 1.245), (-0.405, 0.000, 1.005)),
        ("hand.L",     "forearm.L",  (-0.405, 0.000, 1.005), (-0.445, -0.008, 0.910)),
        ("upperarm.R", "chest",      (0.190, 0.005, 1.495),  (0.305, 0.018, 1.245)),
        ("forearm.R",  "upperarm.R", (0.305, 0.018, 1.245),  (0.405, 0.000, 1.005)),
        ("hand.R",     "forearm.R",  (0.405, 0.000, 1.005),  (0.445, -0.008, 0.910)),
        ("thigh.L",    "hips",       (-0.105, 0.0, 0.88),    (-0.105, 0.0, 0.46)),
        ("shin.L",     "thigh.L",    (-0.105, 0.0, 0.46),    (-0.105, 0.0, 0.16)),
        ("foot.L",     "shin.L",     (-0.105, 0.0, 0.16),    (-0.105, -0.14, 0.04)),
        ("thigh.R",    "hips",       (0.105, 0.0, 0.88),     (0.105, 0.0, 0.46)),
        ("shin.R",     "thigh.R",    (0.105, 0.0, 0.46),     (0.105, 0.0, 0.16)),
        ("foot.R",     "shin.R",     (0.105, 0.0, 0.16),     (0.105, -0.14, 0.04)),
    ]
    created = {}
    for nm, par, hd, tl in bone_specs:
        b = eb.new(nm)
        b.head = Vector(hd)
        b.tail = Vector(tl)
        if par:
            b.parent = created[par]
        created[nm] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def weight_mesh(obj, arm_obj):
    """Assign smooth, zero-tearing analytical skin weights (<= 4 bones/vert, normalized)."""
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    vgs = {b.name: obj.vertex_groups.new(name=b.name) for b in arm_obj.data.bones}
    nm = obj.name

    for v in obj.data.vertices:
        p = v.co
        w = {}

        if nm in ("Mama_Head", "Mama_Ears", "Mama_EyesWhite", "Mama_Iris", "Mama_PupilsLashes", "Mama_FacePiercings", "Mama_Hoops", "Mama_Scrunchie"):
            w["head"] = 1.0
        elif nm == "Mama_Hair":
            # Scalp & bangs follow head; flowing ponytail blends smoothly into ponytail_1 & ponytail_2!
            if p.y > 0.115:
                t1 = smoothstep(0.115, 0.175, p.y)
                t2 = smoothstep(1.75, 1.52, p.z)
                w["head"] = max(0.0, 1.0 - t1)
                w["ponytail_1"] = t1 * (1.0 - t2 * 0.7)
                w["ponytail_2"] = t1 * t2 * 0.7
            else:
                w["head"] = 1.0
        elif nm in ("Mama_Choker",):
            w["neck"] = 0.85
            w["chest"] = 0.15
        elif nm in ("Mama_Bra", "Mama_BraTrim"):
            w["chest"] = 0.90
            w["spine"] = 0.10
        elif nm == "Mama_NavelGem":
            w["spine"] = 0.85
            w["hips"] = 0.15
        elif nm in ("Mama_GPSMonitor", "Mama_GPSLedRed", "Mama_GPSLedGrn"):
            w["shin.R"] = 1.0
        elif nm in ("Mama_BootsPink", "Mama_BootsWhite", "Mama_BootsSole", "Mama_BootsGreen", "Mama_BootsGold"):
            sd = "L" if p.x < 0.0 else "R"
            if p.z > 0.165:
                t = smoothstep(0.155, 0.215, p.z)
                w["foot." + sd] = 1.0 - t
                w["shin." + sd] = t
            else:
                w["foot." + sd] = 1.0
        elif nm == "Mama_Nails":
            w["hand.L" if p.x < 0.0 else "hand.R"] = 1.0
        elif nm in ("Mama_PocketLiners",):
            w["thigh.L" if p.x < 0.0 else "thigh.R"] = 0.7
            w["hips"] = 0.3
        elif nm == "Mama_Shorts":
            if p.z < 0.84:
                sd = "L" if p.x < 0.0 else "R"
                t = smoothstep(0.85, 0.73, p.z)
                w["hips"] = 1.0 - t * 0.95
                w["thigh." + sd] = t * 0.95
            else:
                w["hips"] = 0.85
                w["spine"] = 0.15
        elif nm == "Mama_Belt":
            w["hips"] = 0.65
            w["spine"] = 0.35
        elif nm == "Mama_SilverHardware":
            if p.z > 1.52:
                w["neck"] = 0.85; w["chest"] = 0.15
            else:
                w["chest"] = 1.0
        elif nm == "Mama_GoldJewelry":
            if p.z > 1.40:
                w["chest"] = 0.85; w["neck"] = 0.15
            elif abs(p.x) > 0.28 and 0.90 < p.z < 1.15:
                w["forearm.L" if p.x < 0.0 else "forearm.R"] = 1.0
            elif p.z < 0.35:
                w["shin.L" if p.x < 0.0 else "foot.R"] = 1.0
            elif p.z > 1.03:
                w["spine"] = 0.85; w["hips"] = 0.15
            else:
                w["hips"] = 0.7; w["spine"] = 0.3
        elif nm == "Mama_Torso":
            if p.z < 1.06:
                t = smoothstep(0.94, 1.08, p.z)
                w["hips"] = 1.0 - t
                w["spine"] = t
            elif p.z < 1.28:
                t = smoothstep(1.16, 1.30, p.z)
                w["spine"] = 1.0 - t
                w["chest"] = t
            elif p.z < 1.53:
                w["chest"] = 1.0
            else:
                t = smoothstep(1.52, 1.60, p.z)
                w["chest"] = 1.0 - t
                w["neck"] = t
        elif nm == "Mama_Limbs":
            sd = "L" if p.x < 0.0 else "R"
            if p.z > 0.88 and abs(p.x) > 0.155:
                # Arm: distance along arm chain
                sh = Vector(((-0.190 if sd == "L" else 0.190), 0.005, 1.495))
                elb = Vector(((-0.305 if sd == "L" else 0.305), 0.018, 1.245))
                wri = Vector(((-0.405 if sd == "L" else 0.405), 0.000, 1.005))
                if p.z > 1.38 and abs(p.x) < 0.24:
                    t = smoothstep(0.165, 0.225, abs(p.x))
                    w["chest"] = 1.0 - t
                    w["upperarm." + sd] = t
                elif (p - sh).dot((elb - sh).normalized()) < (elb - sh).length - 0.04:
                    w["upperarm." + sd] = 1.0
                elif (p - elb).length < 0.065:
                    t = smoothstep(1.29, 1.20, p.z)
                    w["upperarm." + sd] = 1.0 - t
                    w["forearm." + sd] = t
                elif p.z > 1.01:
                    w["forearm." + sd] = 1.0
                else:
                    t = smoothstep(1.03, 0.98, p.z)
                    w["forearm." + sd] = 1.0 - t
                    w["hand." + sd] = t
            else:
                # Leg
                if p.z > 0.82:
                    t = smoothstep(0.90, 0.80, p.z)
                    w["hips"] = 1.0 - t
                    w["thigh." + sd] = t
                elif p.z > 0.49:
                    w["thigh." + sd] = 1.0
                elif p.z > 0.42:
                    t = smoothstep(0.49, 0.42, p.z)
                    w["thigh." + sd] = 1.0 - t
                    w["shin." + sd] = t
                elif p.z > 0.18:
                    w["shin." + sd] = 1.0
                else:
                    t = smoothstep(0.19, 0.15, p.z)
                    w["shin." + sd] = 1.0 - t
                    w["foot." + sd] = t
        else:
            w["hips"] = 1.0

        # Normalize & keep top 4
        items = sorted([(k, val) for k, val in w.items() if val > 1e-4], key=lambda kv: -kv[1])[:4]
        tot = sum(val for _, val in items)
        if tot <= 0.0:
            vgs["hips"].add([v.index], 1.0, "REPLACE")
        else:
            for k, val in items:
                vgs[k].add([v.index], val / tot, "REPLACE")


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    args, _ = ap.parse_known_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)

    with tempfile.TemporaryDirectory() as tmp:
        tex = generate_textures(tmp)

        mat_skin = make_mat("Skin", 0xEBB692, roughness=0.52, img_path=tex["skin"])
        mat_skin_plain = make_mat("SkinPlain", 0xEBB692, roughness=0.52)
        mat_face = make_mat("Face", 0xEEBA98, roughness=0.46, img_path=tex["face"])
        mat_hair = make_mat("Hair", 0x6B3822, roughness=0.42, img_path=tex["hair"])
        mat_scr = make_mat("Scrunchie", 0x47EB55, roughness=0.72)
        mat_bra = make_mat("GreenBra", 0x5CC628, roughness=0.55)
        mat_bra_trim = make_mat("GreenBraTrim", 0x2F7414, roughness=0.65)
        mat_shorts = make_mat("JuicyShorts", 0xEC3886, roughness=0.82, img_path=tex["shorts"])
        mat_belt = make_mat("PlumBelt", 0x4C1830, roughness=0.45)
        mat_dark = make_mat("DarkLeather", 0x181820, roughness=0.38)
        mat_gold = make_mat("Gold", 0xF5BE2E, roughness=0.22, metallic=0.92)
        mat_silver = make_mat("Silver", 0xD8E0EA, roughness=0.18, metallic=0.95)
        mat_pink_gem = make_mat("PinkGem", 0xFF2D9A, roughness=0.12, metallic=0.2, emission_hex=0xFF2D9A, emission_strength=0.35)
        mat_nails = make_mat("AcrylicNails", 0xFF2490, roughness=0.14)
        mat_white = make_mat("WhiteEyePad", 0xF6F4FA, roughness=0.28)
        mat_iris = make_mat("IrisBlue", 0x2A78D8, roughness=0.15)
        mat_boot_pink = make_mat("BootPink", 0xF23C90, roughness=0.48)
        mat_sole = make_mat("SoleGrey", 0xC6C0D2, roughness=0.72)
        mat_green = make_mat("BootGreen", 0x5CC628, roughness=0.48)
        mat_led_red = make_mat("GPSLedRed", 0xFF2020, roughness=0.2, emission_hex=0xFF2020, emission_strength=2.2)
        mat_led_grn = make_mat("GPSLedGrn", 0x39FF6A, roughness=0.2, emission_hex=0x39FF6A, emission_strength=1.8)

        meshes = []
        meshes.append(build_body(mat_skin))
        meshes.extend(build_limbs(mat_skin_plain, mat_nails))
        meshes.extend(build_head(mat_face, mat_skin_plain, mat_white, mat_iris, mat_dark, mat_silver, mat_gold))
        meshes.extend(build_hair(mat_hair, mat_scr))
        meshes.extend(build_outfit_and_accessories(
            mat_bra, mat_bra_trim, mat_shorts, mat_belt, mat_dark,
            mat_gold, mat_silver, mat_pink_gem, mat_boot_pink, mat_white,
            mat_sole, mat_green, mat_led_red, mat_led_grn,
        ))

        arm_obj = build_armature()
        total_tris = 0
        for obj in meshes:
            weight_mesh(obj, arm_obj)
            # Triangulate count check
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)

        print(f"PREGNANT MAMA BUILT: {len(meshes)} meshes, {len(arm_obj.data.bones)} bones, {total_tris} tris")

        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(
            filepath=args.out,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_skins=True,
            export_animations=False,
            export_materials="EXPORT",
            export_image_format="AUTO",
        )
        print(f"EXPORTED: {args.out} ({os.path.getsize(args.out)} bytes)")


if __name__ == "__main__":
    main()
