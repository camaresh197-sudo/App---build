"""Build godot/hula/art/jp_hybrid.glb — 22yo half-human, half-starfish-humanoid son of Jeff & living Patrick.

Runs headless with pip bpy==5.3.0 (Python 3.13) + Pillow:
    python3 tools/pillar_dancers/build_hybrid.py [--out path/to/jp_hybrid.glb]

50/50 Heritage Blend (NO reused cowboy hat, sunglasses, rainbow cape, mohawk, biker vest, or black boots!):
  - LIVING PATRICK traits: vibrant magenta-purple starfish skin (#C82A9C) with bright yellow raised
    star-spots (#F5D228) on outer face/temples, forearms, hands, shins & tail; sculpted 5-point
    magenta starfish crown ridges framing his head; slightly asymmetrical wide dark-rimmed punk eyes;
    playful subtle buck-tooth smirk + silver lower-lip ring; tapered magenta-purple starfish tail
    with yellow underside suction bumps peeking out the shorts cutout.
  - JEFF traits: warm peachy-tan human skin on center face, chest, waist & upper thighs; arched glam
    eyebrows; sharp human nose; subtle trimmed soul-patch/goatee hint; cocky pop-diva smirk.
  - Ultra-slim flamboyant twink build (narrow soft shoulders, flat smooth waist, zero six-pack,
    glossy coral-pink nails).
  - 100% original glam-camp clubwear: wavy blonde + electric lime-aqua swept hair, pearl/chrome
    choker, off-shoulder sheer iridescent pearl-pink bolero shrug, crisscrossed pearl body chain,
    holographic teal-to-magenta ombre hot-pants w/ fluttering hot-pink/yellow silk hip sash & tail
    cutout, chunky heeled pearl-white/magenta platform boots w/ glowing coral-yellow soles.
"""
import argparse
import math
import os
import tempfile

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "godot", "hula", "art", "jp_hybrid.glb")


# --------------------------------------------------------------------------- colour & material helpers
def srgb_to_lin(h):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin((h >> 16) & 255), lin((h >> 8) & 255), lin(h & 255), 1.0)


def make_mat(name, hex_col, roughness=0.50, metallic=0.0, alpha=1.0, emission_hex=None, emission_strength=0.0, img_path=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "HASHED"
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


def lerp_rgb(c0, c1, t):
    t = max(0.0, min(1.0, t))
    return (
        int(c0[0] + (c1[0] - c0[0]) * t),
        int(c0[1] + (c1[1] - c0[1]) * t),
        int(c0[2] + (c1[2] - c0[2]) * t),
    )


# --------------------------------------------------------------------------- procedural UV textures
def generate_textures(tmp_dir):
    paths = {}
    W, H = 1024, 1024
    HUMAN = (234, 182, 148)
    PAT_MAG = (198, 42, 152)     # vibrant LIVING Patrick magenta-purple
    PAT_YEL = (246, 212, 42)     # bright Patrick yellow star spots

    # 1. Face texture: warm Jeff human center blending into vibrant LIVING Patrick magenta temples/edges + glam makeup + goatee hint!
    fimg = Image.new("RGB", (W, H), HUMAN)
    # Paint smooth magenta gradient toward left/right edges (u < 0.36 or u > 0.64) and upper temples
    pix = fimg.load()
    for y in range(H):
        v = y / float(H - 1)  # 0 = top of head, 1 = bottom of chin
        for x in range(W):
            u = x / float(W - 1)  # 0.5 = front center
            du = abs(u - 0.5)
            m_w = max(0.0, min(1.0, (du - 0.115) / 0.115))
            # Soft blush of magenta on forehead edges & temples too
            if v < 0.38:
                m_w = max(m_w, max(0.0, min(1.0, (0.38 - v) / 0.14)))
            # Smooth transition
            m_w = m_w * m_w * (3.0 - 2.0 * m_w)
            pix[x, y] = lerp_rgb(HUMAN, PAT_MAG, m_w)

    fdr = ImageDraw.Draw(fimg)
    # Subtle yellow starfish freckles / dots along the magenta transition zones
    for fx, fy, fr in [
        (365, 425, 10), (345, 470, 12), (382, 515, 8), (358, 560, 9),
        (659, 425, 10), (679, 470, 12), (642, 515, 8), (666, 560, 9),
        (430, 360, 7), (594, 360, 7), (402, 495, 6), (622, 495, 6),
    ]:
        fdr.ellipse([fx - fr, fy - fr, fx + fr, fy + fr], fill=PAT_YEL)

    # Shimmering magenta/lime glam eyeshadow + rosy blush
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odr = ImageDraw.Draw(ov)
    for sgn in (-1, 1):
        ex = 512 + sgn * 64
        odr.ellipse([ex + sgn * 18 - 44, 558 - 24, ex + sgn * 18 + 44, 558 + 24], fill=(224, 72, 168, 95))
        odr.ellipse([ex - 44, 422, ex + 44, 478], fill=(228, 44, 170, 215))
        odr.ellipse([ex - 26, 434, ex + 26, 468], fill=(186, 232, 44, 155))
    ov = ov.filter(ImageFilter.GaussianBlur(radius=9))
    fimg.paste(ov, (0, 0), ov)
    fdr = ImageDraw.Draw(fimg)

    # Bold dark punk winged liner + Jeff's arched glam eyebrows
    for sgn in (-1, 1):
        ex = 512 + sgn * 64
        fdr.line([(ex - sgn * 34, 468), (ex, 452), (ex + sgn * 36, 464), (ex + sgn * 56, 440)], fill=(16, 10, 22), width=9)
        fdr.line([(ex - sgn * 28, 492), (ex + sgn * 28, 488)], fill=(38, 22, 48), width=4)
        # Jeff's signature sharp arched glam brow
        fdr.line([(ex - sgn * 34, 412), (ex + sgn * 10, 388), (ex + sgn * 44, 410)], fill=(54, 24, 42), width=11)

    # Cheeky glossy coral-magenta lips aligned cleanly at py ~= 695 + subtle Patrick buck-tooth hint!
    fdr.ellipse([512 - 44, 678, 512 + 44, 722], fill=(226, 42, 134))
    fdr.ellipse([512 - 30, 672, 512 + 4, 698], fill=(238, 54, 146))
    fdr.ellipse([512 - 4, 672, 512 + 30, 698], fill=(238, 54, 146))
    fdr.line([(512 - 38, 698), (512 + 38, 698)], fill=(96, 12, 48), width=5)
    # Subtle playful Patrick buck-tooth glint!
    fdr.rectangle([512 - 12, 696, 512 - 1, 709], fill=(252, 250, 245))
    fdr.rectangle([512 + 1, 696, 512 + 12, 709], fill=(252, 250, 245))
    # Subtle Jeff soul-patch / goatee hint under lower lip
    fdr.polygon([(512 - 14, 738), (512 + 14, 738), (512 + 7, 772), (512 - 7, 772)], fill=(92, 58, 64))
    p_face = os.path.join(tmp_dir, "hybrid_face.png")
    fimg.save(p_face)
    paths["face"] = p_face

    # 2. Holographic Teal-to-Magenta Ombre Hot-Pants texture (1024x1024)
    simg = Image.new("RGB", (W, H), (190, 42, 152))
    sdr = ImageDraw.Draw(simg)
    for y in range(H):
        t = y / float(H - 1)
        col = lerp_rgb((42, 186, 212), (228, 36, 152), t)
        sdr.line([(0, y), (W, y)], fill=col)
    # Subtle stitched waistband & hem sheen
    sdr.rectangle([0, 0, W, 32], fill=(26, 128, 162))
    sdr.line([(0, 38), (W, 38)], fill=(210, 245, 255), width=4)
    sdr.rectangle([0, H - 56, W, H], fill=(252, 108, 188))
    sdr.line([(0, H - 62), (W, H - 62)], fill=(255, 232, 120), width=4)
    p_shorts = os.path.join(tmp_dir, "hybrid_shorts.png")
    simg.save(p_shorts)
    paths["shorts"] = p_shorts

    # 3. Limb gradient texture: warm human top blending smoothly into vibrant LIVING Patrick magenta-purple + yellow spots!
    limg = Image.new("RGB", (512, 512), HUMAN)
    lpix = limg.load()
    for y in range(512):
        t = y / 511.0  # 0 = distal (wrist/ankle MAGENTA), 1 = proximal (shoulder/thigh HUMAN)
        mw = max(0.0, min(1.0, (0.62 - t) / 0.34))
        mw = mw * mw * (3.0 - 2.0 * mw)
        c = lerp_rgb(HUMAN, PAT_MAG, mw)
        for x in range(512):
            lpix[x, y] = c
    ldr = ImageDraw.Draw(limg)
    for sx, sy, sr in [
        (78, 92, 14), (210, 130, 16), (342, 85, 13), (440, 155, 15),
        (132, 200, 12), (288, 225, 14), (402, 240, 11), (55, 250, 10),
        (185, 62, 12), (370, 50, 10), (265, 165, 12),
    ]:
        ldr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=PAT_YEL)
    p_limb = os.path.join(tmp_dir, "hybrid_limb.png")
    limg.save(p_limb)
    paths["limb"] = p_limb

    # 4. Wavy Blonde + Electric Lime-Aqua Hair texture
    himg = Image.new("RGB", (512, 512), (242, 220, 138))
    hdr = ImageDraw.Draw(himg)
    for y in range(512):
        t = y / 511.0
        for x in range(0, 512, 4):
            u = x / 511.0
            aqua_w = max(0.0, min(1.0, (t - 0.50) / 0.28))
            if math.sin(u * math.tau * 3.0) > 0.55:
                aqua_w = max(aqua_w, 0.80)
            st = 0.92 + 0.12 * math.sin(u * math.tau * 22.0)
            br = (244 * st, 222 * st, 138 * st)
            aq = (46 * st, 224 * st, 188 * st)
            hdr.line([(x, y), (x + 3, y)], fill=(
                int(min(255, br[0] * (1 - aqua_w) + aq[0] * aqua_w)),
                int(min(255, br[1] * (1 - aqua_w) + aq[1] * aqua_w)),
                int(min(255, br[2] * (1 - aqua_w) + aq[2] * aqua_w)),
            ))
    p_hair = os.path.join(tmp_dir, "hybrid_hair.png")
    himg.save(p_hair)
    paths["hair"] = p_hair

    return paths


# --------------------------------------------------------------------------- mesh helpers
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
    n_r = len(rings)
    segs = len(rings[0])
    v_rings = [[bm.verts.new(p) for p in pts] for pts in rings]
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


def add_uv_sphere(bm, center, radii, segs=14, rings=10, rot=None):
    mat_s = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    mat_t = Matrix.Translation(Vector(center))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0, matrix=mat_t @ mat_r @ mat_s)


def add_torus(bm, center, major_r, minor_r, maj_segs=18, min_segs=7, rot=None, rx_mul=1.0, ry_mul=1.0):
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    c = Vector(center)
    rings = []
    for i in range(maj_segs):
        u = math.tau * i / float(maj_segs)
        cu, su = math.cos(u), math.sin(u)
        rc = Vector((cu * major_r * rx_mul, su * major_r * ry_mul, 0.0))
        rad = Vector((cu / max(rx_mul, 0.001), su / max(ry_mul, 0.001), 0.0)).normalized()
        rings.append([bm.verts.new(c + (mat_r @ (rc + (rad * math.cos(math.tau * j / min_segs) + Vector((0, 0, math.sin(math.tau * j / min_segs)))) * minor_r))) for j in range(min_segs)])
    for i in range(maj_segs):
        r0, r1 = rings[i], rings[(i + 1) % maj_segs]
        for j in range(min_segs):
            j1 = (j + 1) % min_segs
            bm.faces.new((r0[j], r1[j], r1[j1], r0[j1]))


def add_cone(bm, center, r_bot, r_top, height, segs=10, rot=None):
    mat_r = rot.to_matrix().to_4x4() if rot is not None else Matrix.Identity(4)
    mat_t = Matrix.Translation(Vector(center))
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=r_bot, radius2=r_top, depth=height, matrix=mat_t @ mat_r)


def add_subsurf(obj, levels=1):
    mod = obj.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


# --------------------------------------------------------------------------- 1. Ultra-Slim Twink Body
def build_body(mat_skin):
    bm = bmesh.new()
    segs = 28
    zs = [0.78, 0.84, 0.90, 0.96, 1.03, 1.11, 1.20, 1.30, 1.39, 1.47, 1.52, 1.565, 1.605, 1.64]
    rings = []
    for z in zs:
        if z < 0.96:
            t = (z - 0.78) / 0.18
            rx = 0.132 + 0.032 * math.sin(t * math.pi * 0.8)
            ry_f = 0.088 + 0.012 * t
            ry_b = 0.104 + 0.038 * math.sin(t * math.pi * 0.85)
        elif z < 1.26:
            t = (z - 0.96) / 0.30
            rx = 0.156 - 0.018 * math.sin(t * math.pi)  # slender flat twink waist
            ry_f = 0.095
            ry_b = 0.095 - 0.012 * math.sin(t * math.pi)
        elif z < 1.48:
            t = (z - 1.26) / 0.22
            rx = 0.148 + 0.032 * math.sin(t * math.pi * 0.82)  # narrow graceful chest
            ry_f = 0.098
            ry_b = 0.096
        elif z < 1.56:
            t = (z - 1.48) / 0.08
            rx = 0.178 * (1.0 - t) + 0.056 * t  # soft narrow sloped shoulders
            ry_f = 0.096 * (1.0 - t) + 0.052 * t
            ry_b = 0.094 * (1.0 - t) + 0.054 * t
        else:
            t = (z - 1.56) / 0.08
            rx = 0.054 - 0.004 * math.sin(t * math.pi)
            ry_f = 0.052
            ry_b = 0.054
        ring = []
        for si in range(segs):
            ang = math.tau * si / float(segs)
            sx, cy = math.sin(ang), -math.cos(ang)
            ry = ry_f if cy < 0 else ry_b
            ring.append(Vector((sx * rx, cy * ry, z)))
        rings.append(ring)
    add_loft(bm, rings, cap_bot=True, cap_top=True)
    obj = new_obj("Hybrid_Torso", bm, mat_skin)
    add_subsurf(obj, 1)
    return obj


# --------------------------------------------------------------------------- 2. Slim Gradient Limbs (Human -> Living Patrick Magenta + Yellow Spots)
def build_limbs(mat_limb, mat_nails, mat_mag, mat_yel):
    bm_l = bmesh.new()
    uv = bm_l.loops.layers.uv.new("UVMap")
    bm_n = bmesh.new()
    bm_pts = bmesh.new()

    # Arms (slender, graceful, rounded deltoid cap — NO boxy peaks!)
    for side in (-1.0, 1.0):
        sh = Vector((side * 0.168, 0.004, 1.490))
        elb = Vector((side * 0.278, 0.015, 1.245))
        wri = Vector((side * 0.372, 0.000, 1.015))
        dir_u = (elb - sh).normalized()
        dir_f = (wri - elb).normalized()
        pts = [
            (sh + Vector((-side * 0.014, 0.0, -0.018)), 0.050, 0.049),
            (sh.lerp(elb, 0.14), 0.048, 0.047),
            (sh.lerp(elb, 0.42), 0.043, 0.042),
            (sh.lerp(elb, 0.78), 0.038, 0.038),
            (elb, 0.036, 0.036),
            (elb.lerp(wri, 0.35), 0.036, 0.036),
            (elb.lerp(wri, 0.76), 0.028, 0.027),
            (wri, 0.025, 0.024),
        ]
        rings = []
        segs = 12
        for idx, (p, rx, ry) in enumerate(pts):
            ax = dir_u if idx < 4 else (dir_u + dir_f).normalized() if idx == 4 else dir_f
            fwd = Vector((0.0, -1.0, 0.0))
            u_v = ax.cross(fwd).normalized()
            v_v = u_v.cross(ax).normalized()
            rings.append([p + (u_v * math.cos(math.tau * s / segs) * rx + v_v * math.sin(math.tau * s / segs) * ry) for s in range(segs)])
        add_loft(bm_l, rings, uv_layer=uv, uv_mode="grid", cap_bot=True, cap_top=True)

        # Raised Patrick yellow star-spots on outer forearms!
        for t in (0.28, 0.56, 0.78):
            sp = elb.lerp(wri, t) + Vector((side * 0.033, -0.004, 0.0))
            add_uv_sphere(bm_pts, sp, (0.009, 0.010, 0.010), segs=6, rings=4)

        # Slender graceful hands + glossy coral-pink nails (magenta starfish hand transition!)
        palm_c = wri + dir_f * 0.042
        h_rot = dir_f.to_track_quat("-Z", "Y").to_euler()
        add_uv_sphere(bm_l, palm_c, (0.031, 0.013, 0.042), segs=10, rings=7, rot=h_rot)
        for fi in range(4):
            fo = (fi - 1.5) * 0.015
            flen = 0.034 + (0.006 if fi in (1, 2) else 0.0)
            fb = palm_c + dir_f * 0.035 + Vector((0.0, fo * 0.85, 0.0))
            fd = (dir_f + Vector((-side * 0.12, 0.0, 0.0))).normalized()
            fr = fd.to_track_quat("-Z", "Y").to_euler()
            add_uv_sphere(bm_l, fb + fd * (flen * 0.45), (0.007, 0.0075, flen * 0.52), segs=7, rings=4, rot=fr)
            add_uv_sphere(bm_n, fb + fd * (flen + 0.005), (0.005, 0.0038, 0.010), segs=6, rings=4, rot=fr)

    # Legs (slender dancer legs blending human upper thigh -> magenta starfish calves!)
    for side in (-1.0, 1.0):
        hx = side * 0.094
        lpts = [
            (Vector((hx * 0.92, 0.0, 0.90)), 0.088, 0.090),
            (Vector((hx, -0.004, 0.78)), 0.082, 0.084),
            (Vector((hx, -0.002, 0.64)), 0.070, 0.072),
            (Vector((hx, 0.0, 0.51)), 0.056, 0.058),
            (Vector((hx, -0.005, 0.45)), 0.050, 0.052),
            (Vector((hx, 0.006, 0.35)), 0.056, 0.060),
            (Vector((hx, 0.003, 0.24)), 0.042, 0.044),
            (Vector((hx, 0.0, 0.16)), 0.037, 0.039),
        ]
        rings = [[Vector((p.x + math.cos(math.tau * s / 14) * rx, p.y + math.sin(math.tau * s / 14) * ry, p.z)) for s in range(14)] for p, rx, ry in lpts]
        add_loft(bm_l, rings, uv_layer=uv, uv_mode="grid", cap_bot=True, cap_top=True)
        # Raised yellow Patrick spots on outer shins
        for sz in (0.38, 0.31, 0.25):
            add_uv_sphere(bm_pts, (hx + side * 0.048, -0.012, sz), (0.010, 0.011, 0.011), segs=6, rings=4)

    # Set UV v=1 at proximal/top of legs & arms so human blends cleanly into magenta!
    for f in bm_l.faces:
        for l in f.loops:
            co = l.vert.co
            if co.z > 0.92 and abs(co.x) > 0.15:
                l[uv].uv = ((co.z * 2.0) % 1.0, max(0.0, min(1.0, (co.z - 0.98) / 0.50)))
            else:
                l[uv].uv = ((co.x * 4.0) % 1.0, max(0.0, min(1.0, (co.z - 0.16) / 0.72)))

    o_limbs = new_obj("Hybrid_Limbs", bm_l, mat_limb)
    add_subsurf(o_limbs, 1)
    o_nails = new_obj("Hybrid_Nails", bm_n, mat_nails)
    o_spots = new_obj("Hybrid_BodySpots", bm_pts, mat_yel)

    # Sleek tapered magenta-purple starfish tail with bright yellow underside suction bumps!
    bm_tl = bmesh.new()
    bm_tb = bmesh.new()
    tpts = [
        (Vector((0.0, 0.125, 0.895)), 0.068, 0.058),
        (Vector((0.0, 0.185, 0.845)), 0.062, 0.052),
        (Vector((0.0, 0.255, 0.790)), 0.050, 0.042),
        (Vector((0.0, 0.325, 0.748)), 0.036, 0.030),
        (Vector((0.0, 0.382, 0.742)), 0.020, 0.018),
        (Vector((0.0, 0.415, 0.758)), 0.008, 0.008),
    ]
    trings = [[Vector((p.x + math.cos(math.tau * s / 12) * rx, p.y, p.z + math.sin(math.tau * s / 12) * ry)) for s in range(12)] for p, rx, ry in tpts]
    add_loft(bm_tl, trings, cap_bot=True, cap_top=True)
    for idx in (1, 2, 3, 4):
        p, rx, ry = tpts[idx]
        for sx in (-0.016, 0.016):
            add_uv_sphere(bm_tb, (sx, p.y, p.z - ry * 0.85), (0.010, 0.010, 0.008), segs=6, rings=4)
        add_uv_sphere(bm_tb, (0.0, p.y, p.z + ry * 0.88), (0.010, 0.010, 0.009), segs=6, rings=4)
    o_tail = new_obj("Hybrid_Tail", bm_tl, mat_mag)
    o_tail_bumps = new_obj("Hybrid_TailSpots", bm_tb, mat_yel)
    return [o_limbs, o_nails, o_spots, o_tail, o_tail_bumps]


# --------------------------------------------------------------------------- 3. Jeff x Living Patrick Head + 5-Point Star Crown Points
def build_head(mat_face, mat_mag, mat_yel, mat_white, mat_iris, mat_dark, mat_silver, mat_hair):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=1.0)
    hc = Vector((0.0, -0.008, 1.730))
    rx, ry, rz = 0.116, 0.122, 0.136

    for v in bm.verts:
        p = v.co.copy()
        x, y, z = p.x * rx, p.y * ry, p.z * rz
        # Subtle star-wide cheek flair (echoing Patrick's star head shape!) tapering to Jeff's sleek chin
        if p.z < 0.0:
            t = -p.z
            x *= 1.0 - 0.32 * (t ** 1.25)
            if p.y < 0.0:
                y *= 1.0 + 0.08 * t
        if p.y < 0.0:
            # Eye sockets
            for sgn in (-1.0, 1.0):
                de2 = ((x - sgn * 0.044) / 0.036) ** 2 + ((z - 0.018) / 0.028) ** 2
                if de2 < 1.0:
                    y += 0.018 * ((1.0 - de2) ** 1.4)
            # Jeff's sharp human nose
            nb2 = (x / 0.013) ** 2 + ((z + 0.004) / 0.034) ** 2
            if nb2 < 1.0:
                y -= 0.022 * ((1.0 - nb2) ** 1.2)
            nt2 = (x / 0.015) ** 2 + ((z + 0.028) / 0.014) ** 2
            if nt2 < 1.0:
                y -= 0.020 * (1.0 - nt2)
            # Sculpted cocky mouth
            ul2 = (x / 0.034) ** 2 + ((z + 0.062) / 0.012) ** 2
            if ul2 < 1.0:
                y -= 0.014 * (1.0 - ul2)
            ll2 = (x / 0.032) ** 2 + ((z + 0.075) / 0.012) ** 2
            if ll2 < 1.0:
                y -= 0.015 * (1.0 - ll2)
        v.co = hc + Vector((x, y, z))

    for f in bm.faces:
        us = []
        for l in f.loops:
            d = l.vert.co - hc
            u = 0.5 + math.atan2(d.x, -d.y) / math.tau
            v_c = 0.5 + math.asin(max(-1.0, min(1.0, d.z / max(d.length, 0.001)))) / math.pi
            us.append((l, u, v_c))
        uvs = [a[1] for a in us]
        if max(uvs) - min(uvs) > 0.5:
            us = [(l, u + 1.0 if u < 0.5 else u, vc) for (l, u, vc) in us]
        for l, u, vc in us:
            l[uv].uv = (u, vc)
    o_head = new_obj("Hybrid_Head", bm, mat_face)

    # UNMISTAKABLE Living-Patrick 5-point MAGENTA starfish crown points & side star-ears! (NOT a mohawk!)
    bm_st = bmesh.new()
    bm_sy = bmesh.new()
    # Wide upper-side star points (iconic Patrick silhouette blended cleanly with hair!)
    for sgn in (-1.0, 1.0):
        # Upper diagonal star horn
        add_cone(bm_st, hc + Vector((sgn * 0.118, 0.008, 0.105)), 0.044, 0.007, 0.135, segs=8, rot=Euler((0.12, -sgn * 0.92, 0.0)))
        add_uv_sphere(bm_sy, hc + Vector((sgn * 0.138, -0.016, 0.115)), (0.012, 0.010, 0.012), segs=6, rings=4)
        # Side pointed star-ear fin
        add_cone(bm_st, hc + Vector((sgn * 0.140, 0.006, 0.008)), 0.036, 0.006, 0.105, segs=8, rot=Euler((0.0, -sgn * 1.48, 0.18 * sgn)))
        add_uv_sphere(bm_sy, hc + Vector((sgn * 0.148, -0.012, 0.014)), (0.010, 0.009, 0.010), segs=6, rings=4)
    # Center-top star crest ridge
    add_cone(bm_st, hc + Vector((0.0, 0.018, 0.158)), 0.048, 0.008, 0.120, segs=8, rot=Euler((0.28, 0.0, 0.0)))
    add_uv_sphere(bm_sy, hc + Vector((0.0, -0.012, 0.152)), (0.013, 0.010, 0.013), segs=6, rings=4)
    o_star_pts = new_obj("Hybrid_StarCrown", bm_st, mat_mag)
    o_star_yel = new_obj("Hybrid_StarSpots", bm_sy, mat_yel)

    # Slightly asymmetrical expressive punk eyes (Patrick charm + Jeff glam!)
    bm_ew = bmesh.new()
    bm_ir = bmesh.new()
    bm_dk = bmesh.new()
    for idx, sgn in enumerate((-1.0, 1.0)):
        r_mul = 1.12 if idx == 1 else 0.96  # subtle playful Patrick asymmetry!
        ec = hc + Vector((sgn * 0.044, -0.098, 0.016))
        add_uv_sphere(bm_ew, ec, (0.023 * r_mul, 0.020, 0.023 * r_mul), segs=12, rings=8)
        add_uv_sphere(bm_ir, ec + Vector((0.0, -0.014, 0.0)), (0.013 * r_mul, 0.008, 0.014 * r_mul), segs=10, rings=6)
        add_uv_sphere(bm_dk, ec + Vector((0.0, -0.019, 0.0)), (0.0068, 0.005, 0.0072), segs=8, rings=5)
        add_uv_sphere(bm_ew, ec + Vector((sgn * 0.005, -0.022, 0.006)), (0.0032, 0.0025, 0.0032), segs=6, rings=4)
        for li in range(3):
            lp = ec + Vector((sgn * (0.016 + 0.006 * li), -0.014, 0.016 + 0.003 * li))
            add_uv_sphere(bm_dk, lp, (0.015, 0.003, 0.003), segs=6, rings=4, rot=Euler((0.0, -(0.2 + 0.25 * li) * sgn, -0.35 * sgn)))
    o_ew = new_obj("Hybrid_EyesWhite", bm_ew, mat_white)
    o_ir = new_obj("Hybrid_Iris", bm_ir, mat_iris)
    o_dk = new_obj("Hybrid_PupilsLashes", bm_dk, mat_dark)

    # Wavy swept blonde + electric lime-aqua hair flowing BETWEEN the magenta star points!
    bm_hr = bmesh.new()
    uv_h = bm_hr.loops.layers.uv.new("UVMap")
    for k in range(9):
        ang = -0.95 + 1.90 * k / 8.0
        pts = [
            hc + Vector((math.sin(ang) * 0.05, -0.06, 0.115)),
            hc + Vector((math.sin(ang) * 0.085, -0.01, 0.148 - 0.015 * abs(ang))),
            hc + Vector((math.sin(ang) * 0.105, 0.085, 0.105 - 0.02 * abs(ang))),
            hc + Vector((math.sin(ang) * 0.092, 0.135, -0.025 - 0.02 * (k % 2))),
        ]
        rings = []
        for i, p in enumerate(pts):
            w = [0.024, 0.036, 0.032, 0.008][i]
            rings.append([p + Vector((math.cos(math.tau * s / 6) * w, math.sin(math.tau * s / 6) * w * 0.55, 0.0)) for s in range(6)])
        add_loft(bm_hr, rings, uv_layer=uv_h, uv_mode="grid", cap_bot=True, cap_top=True)
    o_hair = new_obj("Hybrid_Hair", bm_hr, mat_hair)

    # Piercings: Patrick lower-lip ring + brow stud + dangling chrome star earrings
    bm_sil = bmesh.new()
    add_torus(bm_sil, hc + Vector((0.0, -0.125, -0.076)), 0.009, 0.0024, maj_segs=12, min_segs=5, rot=Euler((0.0, math.pi * 0.5, 0.0)))
    add_uv_sphere(bm_sil, hc + Vector((-0.062, -0.104, 0.054)), (0.0045, 0.0045, 0.0045), segs=6, rings=4)
    # Dangling silver star drop earrings
    for sgn in (-1.0, 1.0):
        add_torus(bm_sil, hc + Vector((sgn * 0.136, -0.004, -0.044)), 0.007, 0.002, maj_segs=8, min_segs=4)
        add_cone(bm_sil, hc + Vector((sgn * 0.136, -0.004, -0.072)), 0.012, 0.002, 0.044, segs=4)
    o_sil = new_obj("Hybrid_FacePiercings", bm_sil, mat_silver)
    return [o_head, o_star_pts, o_star_yel, o_ew, o_ir, o_dk, o_hair, o_sil]


# --------------------------------------------------------------------------- 4. Original Glam-Camp Outfit
def build_outfit(mat_bolero, mat_shorts, mat_sash, mat_pearl, mat_silver, mat_gold, mat_boot_w, mat_boot_m, mat_glow_y):
    objs = []

    # A) Multi-strand pearl choker + crisscrossed pearl body chain (front & back!)
    bm_p = bmesh.new()
    add_torus(bm_p, (0.0, -0.004, 1.592), 0.060, 0.009, maj_segs=18, min_segs=6)
    add_torus(bm_p, (0.0, -0.004, 1.576), 0.066, 0.007, maj_segs=18, min_segs=6)
    # Front X body chain draping across bare slender chest
    for sgn in (-1.0, 1.0):
        for i in range(14):
            t = i / 13.0
            x = sgn * (0.048 * (1.0 - t) - 0.140 * t)
            z = 1.565 * (1.0 - t) + 1.06 * t
            y = -0.106 - 0.012 * math.sin(t * math.pi)
            add_uv_sphere(bm_p, (x, y, z), (0.0085, 0.0085, 0.0085), segs=6, rings=4)
            # Back X chain too!
            yb = 0.098 + 0.010 * math.sin(t * math.pi)
            add_uv_sphere(bm_p, (x, yb, z), (0.0080, 0.0080, 0.0080), segs=6, rings=4)
    add_torus(bm_p, (0.0, -0.004, 1.075), 0.155, 0.006, maj_segs=22, min_segs=5, rx_mul=1.0, ry_mul=0.68)
    objs.append(new_obj("Hybrid_PearlChain", bm_p, mat_pearl))

    # B) Off-the-shoulder sheer iridescent pearl-pink mesh bolero shrug (draped on narrow upper arms!)
    bm_bl = bmesh.new()
    for side in (-1.0, 1.0):
        sh = Vector((side * 0.168, 0.004, 1.490))
        elb = Vector((side * 0.278, 0.015, 1.245))
        pts = [
            (sh + Vector((-side * 0.012, 0.0, -0.045)), 0.068, 0.068),
            (sh.lerp(elb, 0.35), 0.072, 0.072),
            (sh.lerp(elb, 0.72), 0.066, 0.066),
            (elb + Vector((side * 0.01, 0.0, -0.02)), 0.056, 0.056),
        ]
        rings = [[p + Vector((math.cos(math.tau * s / 12) * rx, math.sin(math.tau * s / 12) * ry, 0.0)) for s in range(12)] for p, rx, ry in pts]
        add_loft(bm_bl, rings, cap_bot=False, cap_top=False)
    # Cropped back wrap connecting the sleeves across upper back
    brings = []
    for z in (1.35, 1.41, 1.46):
        ring = []
        for si in range(15):
            a = -math.pi * 0.12 - math.pi * 0.76 * si / 14.0  # rear arc (+Y)
            ring.append(Vector((math.cos(a) * 0.192, -math.sin(a) * 0.116, z)))
        brings.append(ring)
    add_loft(bm_bl, brings, cap_bot=False, cap_top=False)
    o_bl = new_obj("Hybrid_Bolero", bm_bl, mat_bolero)
    sol = o_bl.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.006
    sol.offset = 1.0
    bpy.context.view_layer.objects.active = o_bl
    bpy.ops.object.modifier_apply(modifier=sol.name)
    objs.append(o_bl)

    # C) Cheeky High-Cut Holographic Teal-to-Magenta Ombre Hot-Pants
    bm_sh = bmesh.new()
    uv_sh = bm_sh.loops.layers.uv.new("UVMap")
    segs = 28
    srings = []
    for z in (0.76, 0.82, 0.89, 0.96, 1.01):
        t = (z - 0.76) / 0.25
        rx = 0.172 + 0.012 * math.sin(t * math.pi)
        ry_f = 0.104 + 0.010 * t
        ry_b = 0.118 + 0.042 * math.sin(t * math.pi * 0.85)
        ring = []
        for si in range(segs):
            ang = math.tau * si / float(segs)
            sx, cy = math.sin(ang), -math.cos(ang)
            ry = ry_f if cy < 0 else ry_b
            ring.append(Vector((sx * rx * 1.04, cy * ry * 1.06, z)))
        srings.append(ring)
    add_loft(bm_sh, srings, uv_layer=uv_sh, uv_mode="cyl", z_min=0.76, z_max=1.01, cap_bot=False, cap_top=False)
    o_sh = new_obj("Hybrid_Shorts", bm_sh, mat_shorts)
    sol2 = o_sh.modifiers.new("Solidify", "SOLIDIFY")
    sol2.thickness = 0.006
    sol2.offset = 1.0
    bpy.context.view_layer.objects.active = o_sh
    bpy.ops.object.modifier_apply(modifier=sol2.name)
    objs.append(o_sh)

    # D) Fluttering Coral-Pink Silk Hip Sash + Chrome Belt Rings & Hip Chains
    bm_sa = bmesh.new()
    add_torus(bm_sa, (0.0, 0.002, 0.985), 0.176, 0.018, maj_segs=24, min_segs=6, rx_mul=1.0, ry_mul=0.68)
    for drop_x, drop_y, ang in [(0.195, -0.02, 0.18), (0.212, 0.03, -0.22)]:
        pts = [
            Vector((drop_x * 0.90, drop_y, 0.98)),
            Vector((drop_x * 1.06, drop_y - 0.01, 0.84)),
            Vector((drop_x * 1.15, drop_y + 0.02, 0.68)),
            Vector((drop_x * 1.02, drop_y + 0.04, 0.56)),
        ]
        rings = [[p + Vector((math.cos(math.tau * s / 6) * w, math.sin(math.tau * s / 6) * 0.010, 0.0)) for s in range(6)] for p, w in zip(pts, [0.028, 0.038, 0.032, 0.006])]
        add_loft(bm_sa, rings, cap_bot=True, cap_top=True)
    objs.append(new_obj("Hybrid_HipSash", bm_sa, mat_sash))

    bm_cr = bmesh.new()
    for sgn in (-1.0, 1.0):
        add_torus(bm_cr, (sgn * 0.165, -0.055, 0.965), 0.020, 0.0045, maj_segs=12, min_segs=4, rot=Euler((0.0, math.pi * 0.5, 0.4 * sgn)))
        for ci in range(7):
            u = ci / 6.0
            add_uv_sphere(bm_cr, (sgn * (0.165 - u * 0.05), -0.068 - 0.055 * math.sin(u * math.pi), 0.955 - 0.058 * math.sin(u * math.pi)), (0.006, 0.006, 0.006), segs=5, rings=4)
    objs.append(new_obj("Hybrid_HipChains", bm_cr, mat_silver))

    # E) Chunky Heeled Pearl-White & Magenta Platform Boots w/ Glowing Yellow-Coral Soles!
    bm_bw = bmesh.new()
    bm_bm = bmesh.new()
    bm_gl = bmesh.new()
    for side in (-1.0, 1.0):
        hx = side * 0.094
        # Thick glowing platform forefoot + chunky stacked heel
        add_uv_sphere(bm_gl, (hx, -0.088, 0.034), (0.056, 0.072, 0.034), segs=12, rings=6)
        add_uv_sphere(bm_gl, (hx, 0.044, 0.054), (0.038, 0.040, 0.054), segs=10, rings=6)
        # Pearl-white sleek boot upper & ankle shaft
        add_uv_sphere(bm_bw, (hx, -0.052, 0.092), (0.054, 0.118, 0.042), segs=12, rings=7)
        b_rings = [[Vector((hx + math.cos(math.tau * s / 12) * r, math.sin(math.tau * s / 12) * r, z)) for s in range(12)] for z, r in [(0.10, 0.052), (0.18, 0.048), (0.25, 0.054)]]
        add_loft(bm_bw, b_rings, cap_bot=False, cap_top=True)
        # Metallic magenta collar & toe accent
        add_torus(bm_bm, (hx, 0.0, 0.245), 0.054, 0.011, maj_segs=14, min_segs=5)
        add_uv_sphere(bm_bm, (hx, -0.145, 0.078), (0.048, 0.038, 0.028), segs=10, rings=5)
    objs.extend([
        new_obj("Hybrid_BootsWhite", bm_bw, mat_boot_w),
        new_obj("Hybrid_BootsMagenta", bm_bm, mat_boot_m),
        new_obj("Hybrid_BootsGlowSole", bm_gl, mat_glow_y),
    ])
    return objs


# --------------------------------------------------------------------------- 5. Armature & Analytical Skinning
def build_armature():
    arm_data = bpy.data.armatures.new("HybridRig")
    arm_obj = bpy.data.objects.new("HybridRig", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    bone_specs = [
        ("hips",       "",           (0.0, 0.0, 0.90),    (0.0, 0.0, 1.06)),
        ("spine",      "hips",       (0.0, 0.0, 1.06),    (0.0, 0.0, 1.26)),
        ("chest",      "spine",      (0.0, 0.0, 1.26),    (0.0, 0.0, 1.50)),
        ("neck",       "chest",      (0.0, 0.0, 1.50),    (0.0, 0.0, 1.62)),
        ("head",       "neck",       (0.0, -0.005, 1.62), (0.0, -0.005, 1.84)),
        ("tail_1",     "hips",       (0.0, 0.125, 0.895), (0.0, 0.275, 0.785)),
        ("tail_2",     "tail_1",     (0.0, 0.275, 0.785), (0.0, 0.415, 0.758)),
        ("upperarm.L", "chest",      (-0.168, 0.004, 1.490), (-0.278, 0.015, 1.245)),
        ("forearm.L",  "upperarm.L", (-0.278, 0.015, 1.245), (-0.372, 0.000, 1.015)),
        ("hand.L",     "forearm.L",  (-0.372, 0.000, 1.015), (-0.415, -0.006, 0.915)),
        ("upperarm.R", "chest",      (0.168, 0.004, 1.490),  (0.278, 0.015, 1.245)),
        ("forearm.R",  "upperarm.R", (0.278, 0.015, 1.245),  (0.372, 0.000, 1.015)),
        ("hand.R",     "forearm.R",  (0.372, 0.000, 1.015),  (0.415, -0.006, 0.915)),
        ("thigh.L",    "hips",       (-0.094, 0.0, 0.88),    (-0.094, 0.0, 0.45)),
        ("shin.L",     "thigh.L",    (-0.094, 0.0, 0.45),    (-0.094, 0.0, 0.16)),
        ("foot.L",     "shin.L",     (-0.094, 0.0, 0.16),    (-0.094, -0.14, 0.04)),
        ("thigh.R",    "hips",       (0.094, 0.0, 0.88),     (0.094, 0.0, 0.45)),
        ("shin.R",     "thigh.R",    (0.094, 0.0, 0.45),     (0.094, 0.0, 0.16)),
        ("foot.R",     "shin.R",     (0.094, 0.0, 0.16),     (0.094, -0.14, 0.04)),
    ]
    created = {}
    for nm, par, hd, tl in bone_specs:
        b = eb.new(nm)
        b.head, b.tail = Vector(hd), Vector(tl)
        if par:
            b.parent = created[par]
        created[nm] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def weight_mesh(obj, arm_obj):
    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    vgs = {b.name: obj.vertex_groups.new(name=b.name) for b in arm_obj.data.bones}
    nm = obj.name
    for v in obj.data.vertices:
        p = v.co
        w = {}
        if nm in ("Hybrid_Head", "Hybrid_StarCrown", "Hybrid_StarSpots", "Hybrid_EyesWhite", "Hybrid_Iris", "Hybrid_PupilsLashes", "Hybrid_Hair", "Hybrid_FacePiercings"):
            w["head"] = 1.0
        elif nm in ("Hybrid_Tail", "Hybrid_TailSpots"):
            t = smoothstep(0.18, 0.34, p.y)
            w["tail_1"] = 1.0 - t
            w["tail_2"] = t
        elif nm in ("Hybrid_BootsWhite", "Hybrid_BootsMagenta", "Hybrid_BootsGlowSole"):
            sd = "L" if p.x < 0 else "R"
            w["foot." + sd] = 1.0 if p.z < 0.18 else 0.3
            if p.z >= 0.18:
                w["shin." + sd] = 0.7
        elif nm == "Hybrid_Nails":
            w["hand.L" if p.x < 0 else "hand.R"] = 1.0
        elif nm in ("Hybrid_Shorts", "Hybrid_HipSash", "Hybrid_HipChains"):
            if p.z < 0.84:
                sd = "L" if p.x < 0 else "R"
                t = smoothstep(0.85, 0.75, p.z)
                w["hips"] = 1.0 - t * 0.90
                w["thigh." + sd] = t * 0.90
            else:
                w["hips"] = 0.9
                w["spine"] = 0.1
        elif nm == "Hybrid_PearlChain":
            if p.z > 1.54: w["neck"] = 0.8; w["chest"] = 0.2
            elif p.z > 1.24: w["chest"] = 1.0
            else: w["spine"] = 0.7; w["hips"] = 0.3
        elif nm == "Hybrid_Bolero":
            if abs(p.x) > 0.17:
                sd = "L" if p.x < 0 else "R"
                w["upperarm." + sd] = 0.85
                w["chest"] = 0.15
            else:
                w["chest"] = 1.0
        elif nm == "Hybrid_Torso":
            if p.z < 1.06:
                t = smoothstep(0.95, 1.08, p.z)
                w["hips"] = 1.0 - t; w["spine"] = t
            elif p.z < 1.28:
                t = smoothstep(1.16, 1.30, p.z)
                w["spine"] = 1.0 - t; w["chest"] = t
            elif p.z < 1.53:
                w["chest"] = 1.0
            else:
                t = smoothstep(1.52, 1.60, p.z)
                w["chest"] = 1.0 - t; w["neck"] = t
        elif nm in ("Hybrid_Limbs", "Hybrid_BodySpots"):
            sd = "L" if p.x < 0 else "R"
            if p.z > 0.90 and abs(p.x) > 0.14:
                if p.z > 1.36:
                    w["upperarm." + sd] = 1.0
                elif p.z > 1.22:
                    t = smoothstep(1.29, 1.20, p.z)
                    w["upperarm." + sd] = 1.0 - t; w["forearm." + sd] = t
                elif p.z > 1.02:
                    w["forearm." + sd] = 1.0
                else:
                    w["hand." + sd] = 1.0
            else:
                if p.z > 0.48: w["thigh." + sd] = 1.0
                elif p.z > 0.18: w["shin." + sd] = 1.0
                else: w["foot." + sd] = 1.0
        else:
            w["hips"] = 1.0
        items = sorted([(k, val) for k, val in w.items() if val > 1e-4], key=lambda kv: -kv[1])[:4]
        tot = sum(val for _, val in items)
        if tot <= 0.0:
            vgs["hips"].add([v.index], 1.0, "REPLACE")
        else:
            for k, val in items:
                vgs[k].add([v.index], val / tot, "REPLACE")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    args, _ = ap.parse_known_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    with tempfile.TemporaryDirectory() as tmp:
        tex = generate_textures(tmp)
        mat_human = make_mat("HumanSkin", 0xEAB694, roughness=0.50)
        mat_limb = make_mat("HybridLimb", 0xEAB694, roughness=0.48, img_path=tex["limb"])
        mat_face = make_mat("HybridFace", 0xEAB694, roughness=0.44, img_path=tex["face"])
        mat_mag = make_mat("PatrickMagenta", 0xC62A98, roughness=0.46)
        mat_yel = make_mat("PatrickYellow", 0xF6D42A, roughness=0.42)
        mat_hair = make_mat("HybridHair", 0xF2DC8A, roughness=0.40, img_path=tex["hair"])
        mat_nails = make_mat("CoralNails", 0xFF3E8E, roughness=0.14)
        mat_white = make_mat("WhiteEye", 0xF6F4FA, roughness=0.25)
        mat_iris = make_mat("AcidIris", 0xC8F024, roughness=0.14, emission_hex=0xC8F024, emission_strength=0.25)
        mat_dark = make_mat("DarkLiner", 0x160E1E, roughness=0.35)
        mat_silver = make_mat("ChromeSilver", 0xDCE4EE, roughness=0.16, metallic=0.96)
        mat_gold = make_mat("Gold", 0xF5BE2E, roughness=0.22, metallic=0.92)
        mat_pearl = make_mat("Pearl", 0xFAF4F8, roughness=0.18, metallic=0.25)
        mat_bolero = make_mat("SheerBolero", 0xF6B6E8, roughness=0.28, alpha=0.58)
        mat_shorts = make_mat("HoloShorts", 0xC62A98, roughness=0.26, metallic=0.35, img_path=tex["shorts"])
        mat_sash = make_mat("SilkSash", 0xFF3D8E, roughness=0.36)
        mat_boot_w = make_mat("BootPearl", 0xF4F2FA, roughness=0.26, metallic=0.15)
        mat_boot_m = make_mat("BootMagenta", 0xD82AA8, roughness=0.24, metallic=0.45)
        mat_glow_y = make_mat("GlowSole", 0xFF94C8, roughness=0.18, emission_hex=0xFF5EAA, emission_strength=0.85)

        meshes = [build_body(mat_human)]
        meshes.extend(build_limbs(mat_limb, mat_nails, mat_mag, mat_yel))
        meshes.extend(build_head(mat_face, mat_mag, mat_yel, mat_white, mat_iris, mat_dark, mat_silver, mat_hair))
        meshes.extend(build_outfit(mat_bolero, mat_shorts, mat_sash, mat_pearl, mat_silver, mat_gold, mat_boot_w, mat_boot_m, mat_glow_y))

        arm_obj = build_armature()
        total_tris = 0
        for obj in meshes:
            weight_mesh(obj, arm_obj)
            obj.data.calc_loop_triangles()
            total_tris += len(obj.data.loop_triangles)

        print(f"JP HYBRID BUILT: {len(meshes)} meshes, {len(arm_obj.data.bones)} bones, {total_tris} tris")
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
