#!/usr/bin/env python3
"""Build high-definition sculpted 3D Techno Rave Disco Jungle environment & obstacle kit.

Outputs:
    godot/hula/art/jake_jungle_kit.glb

Every asset has sculpted organic/architectural geometry plus generated PBR textures
(albedo, normal, ORM roughness/metallic, and emission) packed cleanly into the GLB
for MultiMesh batching in Godot 4.6 GL Compatibility (OpenGL3).

Run with:
    /home/antigravity/.venv_bpy313/bin/python tools/jake_level/build_jungle_kit.py
"""
import math
import os
import random
import sys
import tempfile

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_GLB = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "godot", "hula", "art", "jake_jungle_kit.glb")
)
TEX_DIR = tempfile.mkdtemp(prefix="jake_kit_tex_")


# ----------------------------------------------------------------------------
# Procedural High-Res PBR Texture Generators (NumPy + Pillow)
# ----------------------------------------------------------------------------
def _fbm(w, h, scales=(4, 8, 16, 32, 64), seed=42):
    """Tileable multi-octave value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    yy = np.linspace(0, 1, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0, 1, w, endpoint=False, dtype=np.float32)
    for sc in scales:
        gh = max(2, sc)
        gw = max(2, sc)
        grid = rng.random((gh, gw), dtype=np.float32)
        fy = yy * gh
        fx = xx * gw
        y0 = np.floor(fy).astype(np.int32) % gh
        x0 = np.floor(fx).astype(np.int32) % gw
        y1 = (y0 + 1) % gh
        x1 = (x0 + 1) % gw
        ty = (fy - np.floor(fy))[:, None]
        tx = (fx - np.floor(fx))[None, :]
        # Smoothstep interpolation
        ty = ty * ty * (3.0 - 2.0 * ty)
        tx = tx * tx * (3.0 - 2.0 * tx)
        v00 = grid[y0[:, None], x0[None, :]]
        v10 = grid[y0[:, None], x1[None, :]]
        v01 = grid[y1[:, None], x0[None, :]]
        v11 = grid[y1[:, None], x1[None, :]]
        v0 = v00 * (1.0 - tx) + v10 * tx
        v1 = v01 * (1.0 - tx) + v11 * tx
        acc += (v0 * (1.0 - ty) + v1 * ty) * amp
        norm += amp
        amp *= 0.52
    return np.clip(acc / norm, 0.0, 1.0)


def _height_to_normal(height, strength=3.5):
    """Convert tileable heightmap [0,1] -> tangent-space RGB normal map uint8."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    r = np.clip((nx * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((ny * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((nz * inv * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def _save_rgb(arr, name, quality=92):
    p = os.path.join(TEX_DIR, name)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    if name.endswith(".jpg"):
        img.save(p, quality=quality, subsampling=0)
    else:
        img.save(p, optimize=True)
    return p


def gen_bark_textures():
    """512x512 fibrous ringed tropical palm bark with moss flecks."""
    w = h = 512
    n1 = _fbm(w, h, (4, 8, 16, 32, 64), seed=11)
    n2 = _fbm(w, h, (8, 24, 64), seed=23)
    y = np.linspace(0, 1, h, endpoint=False)[:, None]
    x = np.linspace(0, 1, w, endpoint=False)[None, :]
    rings = 0.5 + 0.5 * np.sin((y * 18.0 + n1 * 0.65) * math.tau)
    rings = np.power(rings, 0.6)
    fibers = 0.5 + 0.5 * np.sin((x * 48.0 + n2 * 1.4) * math.tau)
    height = np.clip(0.55 * rings + 0.25 * fibers + 0.20 * n1, 0.0, 1.0)

    # Rich dark warm tropical bark + emerald moss patches in crevices
    moss = np.clip((n2 - 0.56) * 3.8 * (1.0 - rings * 0.7), 0.0, 1.0)
    r = (48 + 56 * height) * (1.0 - moss) + 22 * moss
    g = (32 + 38 * height) * (1.0 - moss) + 92 * moss
    b = (24 + 26 * height) * (1.0 - moss) + 46 * moss
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=4.2)
    rough = np.clip((0.78 - 0.18 * height + 0.12 * moss) * 255.0, 0, 255)
    orm = np.stack([np.full((h, w), 220), rough, np.zeros((h, w))], axis=-1)
    return (
        _save_rgb(albedo, "bark_albedo.jpg"),
        _save_rgb(normal, "bark_normal.png"),
        _save_rgb(orm, "bark_orm.jpg"),
    )


def gen_leaf_textures():
    """512x512 lush tropical veined leaf with subtle bioluminescent midrib/vein glow."""
    w = h = 512
    y = np.linspace(0, 1, h, endpoint=False)[:, None]  # along leaf length
    x = np.linspace(-1, 1, w, endpoint=False)[None, :]  # across leaf width
    n = _fbm(w, h, (4, 12, 32), seed=37)

    # Midrib + herringbone parallel lateral veins
    midrib = np.exp(-((x / 0.055) ** 2))
    vein_phase = (y * 18.0 - np.abs(x) * 4.5 + n * 0.25) * math.tau
    veins = np.power(0.5 + 0.5 * np.cos(vein_phase), 10.0) * (1.0 - 0.35 * np.abs(x))
    micro = np.power(0.5 + 0.5 * np.cos((y * 72.0 - np.abs(x) * 14.0) * math.tau), 4.0) * 0.22
    height = np.clip(0.35 + 0.45 * midrib + 0.28 * veins + 0.14 * n + micro, 0.0, 1.0)

    # Deep emerald-teal tropical foliage with bright lime-cyan veins
    tip_grad = np.clip(y * 0.7 + 0.3, 0.0, 1.0)
    r = 12 + 34 * veins + 42 * midrib + 18 * tip_grad * n
    g = 76 + 96 * tip_grad + 62 * veins + 58 * midrib + 26 * n
    b = 46 + 44 * (1.0 - tip_grad) + 52 * veins + 75 * midrib + 18 * n
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=3.4)
    # Waxy jungle sheen
    rough = np.clip((0.36 - 0.14 * veins + 0.12 * n) * 255.0, 0, 255)
    orm = np.stack([np.full((h, w), 235), rough, np.full((h, w), 14)], axis=-1)
    # Subtle bioluminescent emission along midrib & vein tips
    em_k = np.clip(midrib * 0.65 + veins * 0.55 + np.power(tip_grad, 3.0) * 0.25, 0.0, 1.0)
    emit = np.stack([em_k * 24.0, em_k * 235.0, em_k * 165.0], axis=-1)
    return (
        _save_rgb(albedo, "leaf_albedo.jpg"),
        _save_rgb(normal, "leaf_normal.png"),
        _save_rgb(orm, "leaf_orm.jpg"),
        _save_rgb(emit, "leaf_emit.jpg"),
    )


def gen_mayan_stone_textures():
    """512x512 carved mossy obsidian-basalt Mayan temple stonework with step-fret glyphs."""
    w = h = 512
    n = _fbm(w, h, (4, 8, 16, 32, 64), seed=53)
    n_moss = _fbm(w, h, (4, 10, 24), seed=61)

    img_h = Image.new("L", (w, h), 145)
    dr = ImageDraw.Draw(img_h)
    # Stone ashlar courses + beveled joints
    for row in range(4):
        y0 = row * 128
        dr.rectangle([0, y0, w - 1, y0 + 5], fill=42)
        dr.rectangle([0, y0 + 6, w - 1, y0 + 10], fill=195)
        off = (row % 2) * 128
        for col in range(3):
            x0 = (col * 256 + off) % w
            dr.rectangle([x0, y0, min(w - 1, x0 + 5), y0 + 127], fill=42)
            # Carved Mayan step-fret border motif inside each stone block
            bx = (x0 + 22) % w
            by = y0 + 22
            if bx + 200 < w:
                dr.rectangle([bx, by, bx + 200, by + 84], outline=75, width=4)
                dr.rectangle([bx + 14, by + 14, bx + 186, by + 70], outline=185, width=3)
                # Geometric diamond & step glyphs
                for gx in range(bx + 32, bx + 170, 44):
                    dr.polygon([(gx + 14, by + 22), (gx + 28, by + 42), (gx + 14, by + 62), (gx, by + 42)], outline=68, fill=120)
                    dr.rectangle([gx + 10, by + 38, gx + 18, by + 46], fill=215)
    img_h = img_h.filter(ImageFilter.GaussianBlur(radius=1.0))
    relief = np.asarray(img_h, dtype=np.float32) / 255.0
    height = np.clip(relief * 0.72 + n * 0.28, 0.0, 1.0)

    # Dark volcanic purple-slate stone with mossy crevices
    crevice = np.clip((0.55 - relief) * 2.4, 0.0, 1.0)
    moss = np.clip((n_moss - 0.50) * 2.8 * (0.45 + 0.85 * crevice), 0.0, 1.0)
    r = (32 + 46 * height) * (1.0 - moss) + 18 * moss
    g = (28 + 42 * height) * (1.0 - moss) + 88 * moss
    b = (48 + 56 * height) * (1.0 - moss) + 54 * moss
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=4.8)
    rough = np.clip((0.68 - 0.20 * relief + 0.18 * moss) * 255.0, 0, 255)
    metal = np.clip((0.18 * relief * (1.0 - moss)) * 255.0, 0, 255)
    orm = np.stack([np.clip((180 + 75 * relief), 0, 255), rough, metal], axis=-1)
    return (
        _save_rgb(albedo, "mayan_albedo.jpg"),
        _save_rgb(normal, "mayan_normal.png"),
        _save_rgb(orm, "mayan_orm.jpg"),
    )


def gen_mushroom_textures(hue_rgb, tag):
    """512x512 spotted bioluminescent mushroom cap with radial gills near rim."""
    w = h = 512
    n = _fbm(w, h, (4, 12, 32), seed=71 if tag == "a" else 79)
    y = np.linspace(0, 1, h, endpoint=False)[:, None]  # v=0 center/top, v=1 outer/underside
    x = np.linspace(0, 1, w, endpoint=False)[None, :]

    # Radial ridge ripples + bioluminescent spots
    gills = 0.5 + 0.5 * np.sin(x * 42.0 * math.tau)
    spots_img = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(spots_img)
    rng = random.Random(101 if tag == "a" else 202)
    for _ in range(58):
        sx = rng.randint(12, w - 12)
        sy = rng.randint(18, int(h * 0.72))
        sr = rng.randint(6, 20)
        dr.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=rng.randint(180, 255))
    spots_img = spots_img.filter(ImageFilter.GaussianBlur(radius=2.5))
    spots = np.asarray(spots_img, dtype=np.float32) / 255.0

    height = np.clip(0.35 + 0.38 * spots + 0.18 * gills * y + 0.14 * n, 0.0, 1.0)
    cr, cg, cb = hue_rgb
    # Deep velvet base cap color with bright glowing spots and luminous rim
    rim_glow = np.power(np.clip(y, 0.0, 1.0), 2.2) * (0.5 + 0.5 * gills)
    base_k = 0.35 + 0.45 * (1.0 - y * 0.5) + 0.20 * n
    r = np.clip(cr * base_k + spots * (255 - cr * 0.4) + rim_glow * cr * 0.6, 0, 255)
    g = np.clip(cg * base_k + spots * (255 - cg * 0.4) + rim_glow * cg * 0.6, 0, 255)
    b = np.clip(cb * base_k + spots * (255 - cb * 0.4) + rim_glow * cb * 0.6, 0, 255)
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=3.2)
    rough = np.clip((0.32 - 0.12 * spots + 0.18 * n) * 255.0, 0, 255)
    orm = np.stack([np.full((h, w), 230), rough, np.full((h, w), 10)], axis=-1)
    em_mask = np.clip(spots * 0.95 + rim_glow * 0.70 + 0.15, 0.0, 1.0)
    emit = np.stack([
        np.clip(em_mask * (cr * 0.85 + 45.0), 0, 255),
        np.clip(em_mask * (cg * 0.85 + 45.0), 0, 255),
        np.clip(em_mask * (cb * 0.85 + 45.0), 0, 255),
    ], axis=-1)
    return (
        _save_rgb(albedo, f"mush_{tag}_albedo.jpg"),
        _save_rgb(normal, f"mush_{tag}_normal.png"),
        _save_rgb(orm, f"mush_{tag}_orm.jpg"),
        _save_rgb(emit, f"mush_{tag}_emit.jpg"),
    )


def gen_disco_ball_textures():
    """1024x512 razor-sharp faceted disco mirror ball PBR (albedo, tilted-facet normal, ORM, sparkle emit)."""
    w, h = 1024, 512
    tile = 16  # 64 x 32 mirror tiles!
    gx = np.arange(w)[None, :] % tile
    gy = np.arange(h)[:, None] % tile
    tx = np.arange(w)[None, :] // tile
    ty = np.arange(h)[:, None] // tile

    grout = (gx <= 1) | (gy <= 1)
    bevel = (gx == 2) | (gx == tile - 1) | (gy == 2) | (gy == tile - 1)

    rng = np.random.default_rng(88)
    tile_tint = rng.random((h // tile, w // tile))
    tile_tilt_x = rng.uniform(-0.32, 0.32, size=(h // tile, w // tile))
    tile_tilt_y = rng.uniform(-0.32, 0.32, size=(h // tile, w // tile))

    # Map per-tile values to pixels
    tint = tile_tint[ty, tx]
    nx = tile_tilt_x[ty, tx].copy()
    ny = tile_tilt_y[ty, tx].copy()
    # Slight bevel normals at tile borders
    nx = np.where(gx == 2, -0.55, np.where(gx == tile - 1, 0.55, nx))
    ny = np.where(gy == 2, -0.55, np.where(gy == tile - 1, 0.55, ny))
    nx = np.where(grout, 0.0, nx)
    ny = np.where(grout, 0.0, ny)
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.1, 1.0))
    normal = np.stack([
        np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)

    # Iridescent silver-chrome mirror tiles with dark seams
    r = np.where(tint > 0.85, 255, np.where(tint > 0.62, 175, np.where(tint > 0.42, 245, 200)))
    g = np.where(tint > 0.85, 250, np.where(tint > 0.62, 245, np.where(tint > 0.42, 165, 215)))
    b = np.where(tint > 0.85, 255, np.where(tint > 0.62, 255, np.where(tint > 0.42, 252, 238)))
    # Subtle sheen gradient inside each tile
    in_grad = 0.82 + 0.22 * ((gx + gy) / float(2 * tile))
    r = np.where(grout, 16, np.clip(r * in_grad, 0, 255))
    g = np.where(grout, 18, np.clip(g * in_grad, 0, 255))
    b = np.where(grout, 28, np.clip(b * in_grad, 0, 255))
    albedo = np.stack([r, g, b], axis=-1)

    rough = np.where(grout, 210, np.where(bevel, 90, 22))
    metal = np.where(grout, 25, 245)
    orm = np.stack([np.where(grout, 90, 255), rough, metal], axis=-1)

    # Only ~18% of tiles sparkle brightly so it reads as gleaming glass mirrors
    sparkle = (~grout) & (tint > 0.80)
    emit = np.stack([
        np.where(sparkle, r, np.where(~grout, r * 0.10, 0)),
        np.where(sparkle, g, np.where(~grout, g * 0.10, 0)),
        np.where(sparkle, b, np.where(~grout, b * 0.10, 0)),
    ], axis=-1)
    return (
        _save_rgb(albedo, "disco_albedo.jpg"),
        _save_rgb(normal, "disco_normal.png"),
        _save_rgb(orm, "disco_orm.jpg"),
        _save_rgb(emit, "disco_emit.jpg"),
    )


def gen_speaker_grill_textures():
    """512x512 dark obsidian-carbon speaker cabinet with acoustic hex grill & metallic rivets."""
    w = h = 512
    n = _fbm(w, h, (8, 24, 64), seed=91)
    y = np.arange(h)[:, None]
    x = np.arange(w)[None, :]
    # Woven acoustic mesh pattern
    cell = ((x % 8) >= 2) & ((x % 8) <= 6) & ((y % 8) >= 2) & ((y % 8) <= 6)
    height = np.where(cell, 0.25, 0.78) * 0.7 + n * 0.3
    r = np.where(cell, 16, 44) + n * 18
    g = np.where(cell, 14, 36) + n * 16
    b = np.where(cell, 26, 62) + n * 24
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=3.5)
    rough = np.where(cell, 210, 88)
    metal = np.where(cell, 40, 195)
    orm = np.stack([np.where(cell, 120, 245), rough, metal], axis=-1)
    return (
        _save_rgb(albedo, "spk_albedo.jpg"),
        _save_rgb(normal, "spk_normal.png"),
        _save_rgb(orm, "spk_orm.jpg"),
    )


# ----------------------------------------------------------------------------
# Blender Material Builder
# ----------------------------------------------------------------------------
def _load_img(path, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def make_pbr_mat(name, base_col=(1, 1, 1, 1), rough=0.5, metal=0.0,
                 albedo_p=None, normal_p=None, orm_p=None, emit_p=None,
                 emit_col=(0, 0, 0), emit_str=0.0, normal_str=1.0, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if albedo_p:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(albedo_p, "sRGB")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    if orm_p:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(orm_p, "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if normal_p:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(normal_p, "Non-Color")
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_str
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if emit_p:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = _load_img(emit_p, "sRGB")
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit_str
    elif emit_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emit_col, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_str

    return mat


# ----------------------------------------------------------------------------
# Sculpted Geometry Builders (BMesh, UV-mapped, Smooth Normals)
# ----------------------------------------------------------------------------
def _finish_mesh(name, bm, mats, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def _add_tube(bm, uv_layer, pts, radii, segs=12, mat_idx=0, v_scale=1.0, cap_ends=False, ring_bulge=0.0):
    """Loft a smooth curved tube along 3D centerline pts with per-point radius & clean UVs."""
    rings = []
    n = len(pts)
    prev_t = None
    prev_n = None
    for i in range(n):
        p = pts[i]
        if i == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((1, 0, 0)) if abs(tang.x) < 0.8 else Vector((0, 0, 1))
            norm = tang.cross(ref).normalized()
        else:
            # Parallel transport frame (twist-free!)
            q = prev_t.rotation_difference(tang)
            norm = (q @ prev_n).normalized()
            norm = (norm - tang * norm.dot(tang)).normalized()
        binorm = tang.cross(norm).normalized()
        prev_t, prev_n = tang, norm

        rad = radii[i]
        if ring_bulge != 0.0 and 0 < i < n - 1:
            rad *= 1.0 + ring_bulge * (1.0 if i % 2 == 1 else -0.45)
        ring = []
        for s in range(segs):
            a = s * math.tau / segs
            v = bm.verts.new(p + (norm * math.cos(a) + binorm * math.sin(a)) * rad)
            ring.append(v)
        rings.append(ring)

    for i in range(n - 1):
        v0 = (i / float(n - 1)) * v_scale
        v1 = ((i + 1) / float(n - 1)) * v_scale
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            u0 = s / float(segs)
            u1 = (s + 1) / float(segs)
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.loops[0][uv_layer].uv = (u0, v0)
                f.loops[1][uv_layer].uv = (u1, v0)
                f.loops[2][uv_layer].uv = (u1, v1)
                f.loops[3][uv_layer].uv = (u0, v1)
            except ValueError:
                pass

    if cap_ends:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            verts = list(reversed(ring)) if rev else list(ring)
            try:
                f = bm.faces.new(verts)
                f.material_index = mat_idx
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)
            except ValueError:
                pass


def _add_box_uv(bm, uv_layer, size, center=(0, 0, 0), rot=(0, 0, 0), mat_idx=0, bevel_w=0.0, uv_scale=1.0):
    """Create a cleanly UV-mapped (and optionally beveled) box."""
    sx, sy, sz = size
    m = Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = res["verts"]
    vset = set(verts)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    if bevel_w > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
        vset.update(bev.get("verts", []))
        faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    # Box-project UVs cleanly in local coordinates
    inv_m = (Matrix.Translation(Vector(center)) @ Euler(rot, "XYZ").to_matrix().to_4x4()).inverted()
    for f in faces:
        f.material_index = mat_idx
        n_loc = (inv_m.to_3x3() @ f.normal).normalized()
        ax, ay, az = abs(n_loc.x), abs(n_loc.y), abs(n_loc.z)
        for lp in f.loops:
            p = inv_m @ lp.vert.co
            if az >= ax and az >= ay:
                u, v = p.x * uv_scale, p.y * uv_scale
            elif ax >= ay:
                u, v = p.y * uv_scale, p.z * uv_scale
            else:
                u, v = p.x * uv_scale, p.z * uv_scale
            lp[uv_layer].uv = (u * 0.5 + 0.5, v * 0.5 + 0.5)


def build_palm_tree(mat_bark, mat_leaf, mat_neon_c, mat_neon_m):
    """High-def curved ringed coconut palm with root flare, spiraling neon vine, and 12 sculpted pinnate fronds."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Organic S-curved ringed trunk (18 steps, flared root buttresses at bottom)
    pts, rads = [], []
    steps = 18
    height = 5.0
    for i in range(steps):
        t = i / float(steps - 1)
        z = t * height
        x = math.sin(t * math.pi * 0.92) * 0.65 + (t * t) * 0.28
        y = math.sin(t * math.pi * 1.15) * 0.20
        flare = 0.20 * math.exp(-t * 9.5)
        r = 0.24 * (1.0 - 0.36 * t) + flare
        pts.append(Vector((x, y, z)))
        rads.append(r)
    _add_tube(bm, uv, pts, rads, segs=14, mat_idx=0, v_scale=4.2, cap_ends=True, ring_bulge=0.075)

    # 2. Spiraling fiber-optic neon vine wrapping the trunk
    vpts, vrads = [], []
    vsteps = 44
    for i in range(vsteps):
        t = 0.05 + (i / float(vsteps - 1)) * 0.88
        fi = t * (steps - 1)
        i0 = min(steps - 2, int(fi))
        frac = fi - i0
        cp = pts[i0].lerp(pts[i0 + 1], frac)
        cr = rads[i0] * (1.0 - frac) + rads[i0 + 1] * frac + 0.028
        ang = t * math.tau * 3.0
        vpts.append(cp + Vector((math.cos(ang) * cr, math.sin(ang) * cr, 0.0)))
        vrads.append(0.028)
    _add_tube(bm, uv, vpts, vrads, segs=6, mat_idx=2, v_scale=8.0)

    # 3. 12 Sculpted arching pinnate palm fronds (2 tiers: 6 upper, 6 lower drooping)
    crown = pts[-1] + Vector((0.0, 0.0, 0.05))
    for tier in range(2):
        count = 6
        for fi in range(count):
            yaw = (fi / float(count)) * math.tau + tier * (math.tau / 12.0) + 0.18 * tier
            lift = 0.42 if tier == 0 else 0.08
            droop = 1.25 if tier == 0 else 1.72
            flen = 2.95 if tier == 0 else 3.15
            dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
            side_xy = Vector((-math.sin(yaw), math.cos(yaw), 0.0))

            # Build arched frond spine + paired serrated drooping leaflets!
            n_seg = 9
            spine_pts = []
            for k in range(n_seg):
                s = k / float(n_seg - 1)
                dist = s * flen
                dz = lift * s * flen - droop * (s * s) * 1.15
                spine_pts.append(crown + dir_xy * dist + Vector((0.0, 0.0, dz)))
            _add_tube(bm, uv, spine_pts, [0.052 * (1.0 - 0.72 * k / float(n_seg - 1)) for k in range(n_seg)],
                      segs=5, mat_idx=1, v_scale=2.0)

            # Sculpted V-shaped curved leaflets radiating along both sides of the spine
            for k in range(1, n_seg):
                s = k / float(n_seg - 1)
                p0 = spine_pts[k - 1]
                p1 = spine_pts[k]
                pm = (p0 + p1) * 0.5
                w_env = math.sin(s * math.pi * 0.94)
                l_span = 0.62 * (0.35 + 0.75 * w_env)
                for sgn in (-1.0, 1.0):
                    # Outward + forward + drooping curved leaflet blade (2 quads = folded V + tip droop)
                    tang = (p1 - p0).normalized()
                    out_dir = (side_xy * sgn * 0.84 + tang * 0.38 + Vector((0, 0, 0.14))).normalized()
                    mid_p = pm + out_dir * (l_span * 0.56) + Vector((0, 0, -0.04))
                    tip_p = pm + out_dir * l_span + Vector((0, 0, -0.26 - 0.14 * s))
                    b0 = p0 + tang * 0.02
                    b1 = p1 - tang * 0.02
                    m0 = mid_p - tang * 0.075
                    m1 = mid_p + tang * 0.075
                    v_b0 = bm.verts.new(b0)
                    v_b1 = bm.verts.new(b1)
                    v_m0 = bm.verts.new(m0)
                    v_m1 = bm.verts.new(m1)
                    v_tip = bm.verts.new(tip_p)
                    for tri_vs, uvs in (
                        ((v_b0, v_b1, v_m1, v_m0), ((0.5, 0.0), (0.5, 0.12), (0.95, 0.55), (0.05, 0.55))),
                        ((v_m0, v_m1, v_tip), ((0.05, 0.55), (0.95, 0.55), (0.5, 1.0))),
                    ):
                        verts = tri_vs if sgn > 0 else tuple(reversed(tri_vs))
                        uv_use = uvs if sgn > 0 else tuple(reversed(uvs))
                        try:
                            f = bm.faces.new(verts)
                            f.material_index = 1
                            for lp, uvp in zip(f.loops, uv_use):
                                lp[uv].uv = uvp
                        except ValueError:
                            pass

    # Add 3 coconuts clustered under the crown!
    for ci in range(3):
        ca = ci * math.tau / 3.0 + 0.4
        cp = crown + Vector((math.cos(ca) * 0.22, math.sin(ca) * 0.22, -0.18))
        res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=0.14,
                                        matrix=Matrix.Translation(cp) @ Matrix.Diagonal((1.0, 1.0, 1.18, 1.0)))
        vset = set(res["verts"])
        for f in bm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = 0
                for lp in f.loops:
                    lp[uv].uv = (0.5, 0.5)

    return _finish_mesh("PalmTree", bm, [mat_bark, mat_leaf, mat_neon_c, mat_neon_m], smooth=True)


def build_tropical_bush(mat_leaf, mat_bark):
    """High-def tropical monstera/fern undergrowth cluster with curved veined leaves on a mossy mound."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Mossy organic root mound
    res = bmesh.ops.create_uvsphere(
        bm, u_segments=12, v_segments=6, radius=0.55,
        matrix=Matrix.Translation((0, 0, 0.08)) @ Matrix.Diagonal((1.2, 1.1, 0.36, 1.0))
    )
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = 1
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x * 0.5 + 0.5, lp.vert.co.y * 0.5 + 0.5)

    # 9 sculpted arched tropical leaves with 3D camber, midrib fold & pointed tips
    for li in range(9):
        yaw = li * (math.tau / 9.0) + (li % 2) * 0.22
        pitch_lift = 0.58 if li % 2 == 0 else 0.92
        llen = 1.25 if li % 2 == 0 else 1.05
        max_w = 0.38 if li % 2 == 0 else 0.30
        dir_xy = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        side_xy = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
        base = Vector((math.cos(yaw) * 0.14, math.sin(yaw) * 0.14, 0.12))

        rows = []
        n_len = 6
        for k in range(n_len):
            s = k / float(n_len - 1)
            # Heart/monstera blade width curve
            w = max_w * math.sin(math.pow(s, 0.65) * math.pi)
            if k == n_len - 1:
                w = 0.008
            dist = s * llen
            z = pitch_lift * s * llen - 0.58 * (s * s) * llen
            center = base + dir_xy * dist + Vector((0, 0, z))
            # V-fold camber so leaves catch specular highlights dramatically!
            v_l = bm.verts.new(center - side_xy * w + Vector((0, 0, w * 0.22)))
            v_m = bm.verts.new(center)
            v_r = bm.verts.new(center + side_xy * w + Vector((0, 0, w * 0.22)))
            rows.append((v_l, v_m, v_r, s))

        for k in range(n_len - 1):
            l0, m0, r0, s0 = rows[k]
            l1, m1, r1, s1 = rows[k + 1]
            for quad, uvs in (
                ((l0, m0, m1, l1), ((0.0, s0), (0.5, s0), (0.5, s1), (0.0, s1))),
                ((m0, r0, r1, m1), ((0.5, s0), (1.0, s0), (1.0, s1), (0.5, s1))),
            ):
                try:
                    f = bm.faces.new(quad)
                    f.material_index = 0
                    for lp, uvp in zip(f.loops, uvs):
                        lp[uv].uv = uvp
                except ValueError:
                    pass

    return _finish_mesh("TropicalBush", bm, [mat_leaf, mat_bark], smooth=True)


def build_glow_mushroom(name, mat_cap, mat_stem):
    """High-def sculpted bioluminescent jungle mushroom cluster (1 main + 2 smaller) with radial gills."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    specs = [
        (Vector((0.0, 0.0, 0.0)), 1.0, 0.0, 0.0),
        (Vector((0.52, 0.26, 0.0)), 0.58, 0.22, 0.4),
        (Vector((-0.44, 0.28, 0.0)), 0.44, -0.25, 1.8),
    ]
    for base, sc, lean_x, yaw in specs:
        # Curved organic stalk
        spts, srads = [], []
        h = 1.05 * sc
        for i in range(8):
            t = i / 7.0
            p = base + Vector((lean_x * t * t * sc, math.sin(t * 2.2 + yaw) * 0.06 * sc, t * h))
            r = (0.19 - 0.07 * t + 0.05 * math.exp(-t * 6.0)) * sc
            spts.append(p)
            srads.append(r)
        _add_tube(bm, uv, spts, srads, segs=12, mat_idx=1, v_scale=1.5, cap_ends=True)

        # Sculpted umbrella cap (revolved profile with outer wavy rim + underside gill dome)
        top = spts[-1]
        u_segs = 24
        # (radius, z_offset, v_coord)
        prof = [
            (0.004, 0.46, 0.02),
            (0.24, 0.42, 0.18),
            (0.52, 0.30, 0.36),
            (0.76, 0.12, 0.56),
            (0.84, -0.02, 0.72),
            (0.78, -0.08, 0.82),
            (0.45, -0.03, 0.92),
            (0.13, -0.06, 0.99),
        ]
        rings = []
        for pi, (pr, pz, pv) in enumerate(prof):
            ring = []
            for s in range(u_segs):
                a = s * math.tau / u_segs
                wave = 0.028 * math.sin(a * 6.0 + yaw) * (1.0 if pi in (3, 4, 5) else 0.0)
                gill_z = -0.022 * abs(math.sin(a * 12.0)) if pi == 6 else 0.0
                p = top + Vector((math.cos(a) * (pr + wave) * sc, math.sin(a) * (pr + wave) * sc, (pz + gill_z) * sc))
                ring.append(bm.verts.new(p))
            rings.append((ring, pv))

        for i in range(len(rings) - 1):
            r0, v0 = rings[i]
            r1, v1 = rings[i + 1]
            for s in range(u_segs):
                sn = (s + 1) % u_segs
                u0, u1 = s / float(u_segs), (s + 1) / float(u_segs)
                try:
                    f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = 0
                    f.loops[0][uv].uv = (u0, v0)
                    f.loops[1][uv].uv = (u1, v0)
                    f.loops[2][uv].uv = (u1, v1)
                    f.loops[3][uv].uv = (u0, v1)
                except ValueError:
                    pass

    return _finish_mesh(name, bm, [mat_cap, mat_stem], smooth=True)


def build_mayan_arch(mat_stone, mat_gold, mat_neon_c, mat_neon_m, mat_leaf):
    """High-def stepped carved Mayan-Techno temple archway spanning Z=-4.6..+4.6 with beveled blocks, gold capitals & neon glyph strips."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Two stepped temple columns: Blender +Y = Godot -Z (far, fuller), Blender -Y = Godot +Z (near/camera, slimmer)
    for cz, s_xy in ((4.55, 1.0), (-4.65, 0.72)):
        # Stepped plinth base
        _add_box_uv(bm, uv, (1.35 * s_xy, 1.35 * s_xy, 0.45), (0, cz, 0.225), mat_idx=0, bevel_w=0.05, uv_scale=0.6)
        _add_box_uv(bm, uv, (1.12 * s_xy, 1.12 * s_xy, 0.40), (0, cz, 0.64), mat_idx=0, bevel_w=0.04, uv_scale=0.6)
        # Main carved column shaft
        _add_box_uv(bm, uv, (0.94 * s_xy, 0.94 * s_xy, 4.15), (0, cz, 2.90), mat_idx=0, bevel_w=0.05, uv_scale=0.55)
        # Glowing cyan vertical energy channels inlaid on front/back faces
        for sx in (-0.48 * s_xy, 0.48 * s_xy):
            _add_box_uv(bm, uv, (0.06, 0.14 * s_xy, 3.80), (sx, cz, 2.90), mat_idx=2, bevel_w=0.01)
        # Stepped gold temple capital
        _add_box_uv(bm, uv, (1.18 * s_xy, 1.18 * s_xy, 0.22), (0, cz, 5.05), mat_idx=1, bevel_w=0.03, uv_scale=0.8)
        _add_box_uv(bm, uv, (1.36 * s_xy, 1.36 * s_xy, 0.28), (0, cz, 5.30), mat_idx=0, bevel_w=0.04, uv_scale=0.6)

    # Overhead stepped Mayan lintel spanning the entire track
    _add_box_uv(bm, uv, (0.92, 10.2, 0.56), (0, 0.05, 5.70), mat_idx=0, bevel_w=0.06, uv_scale=0.42)
    _add_box_uv(bm, uv, (1.16, 10.6, 0.24), (0, 0.05, 6.08), mat_idx=1, bevel_w=0.03, uv_scale=0.6)
    # Central stepped Mayan crown crest over the center of the arch
    _add_box_uv(bm, uv, (0.84, 3.2, 0.48), (0, 0.0, 6.42), mat_idx=0, bevel_w=0.05, uv_scale=0.5)
    _add_box_uv(bm, uv, (0.64, 1.8, 0.42), (0, 0.0, 6.84), mat_idx=1, bevel_w=0.04, uv_scale=0.7)
    # Glowing magenta neon strip along underside of lintel
    _add_box_uv(bm, uv, (0.24, 9.2, 0.10), (0, 0.05, 5.38), mat_idx=3, bevel_w=0.02)

    # Hanging sculpted organic jungle vines draped off the arch
    for vz, vlen in ((-3.5, 1.65), (-2.3, 1.15), (2.2, 1.30), (3.4, 1.55)):
        vpts, vrads = [], []
        for i in range(9):
            t = i / 8.0
            vpts.append(Vector((math.sin(t * 4.0 + vz) * 0.14, vz + math.cos(t * 3.0) * 0.09, 5.42 - t * vlen)))
            vrads.append(0.042 * (1.0 - 0.45 * t))
        _add_tube(bm, uv, vpts, vrads, segs=6, mat_idx=4, v_scale=2.5)

    return _finish_mesh("MayanArch", bm, [mat_stone, mat_gold, mat_neon_c, mat_neon_m, mat_leaf], smooth=False)


def build_disco_ball(mat_disco, mat_gold):
    """High-def 32x20 mirror disco ball with gold rigging collar and hanging rod."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    u_segs, v_segs = 32, 20
    rad = 0.88
    rings = []
    for vi in range(v_segs + 1):
        v = vi / float(v_segs)
        theta = v * math.pi
        z = math.cos(theta) * rad
        r = max(0.004, math.sin(theta) * rad)
        ring = []
        for ui in range(u_segs + 1):
            u = ui / float(u_segs)
            phi = u * math.tau
            ring.append(bm.verts.new(Vector((math.cos(phi) * r, math.sin(phi) * r, z))))
        rings.append((ring, v))

    for vi in range(v_segs):
        r0, v0 = rings[vi]
        r1, v1 = rings[vi + 1]
        for ui in range(u_segs):
            u0 = ui / float(u_segs)
            u1 = (ui + 1) / float(u_segs)
            try:
                f = bm.faces.new((r0[ui], r1[ui], r1[ui + 1], r0[ui + 1]))
                f.material_index = 0
                f.loops[0][uv].uv = (u0, v0)
                f.loops[1][uv].uv = (u0, v1)
                f.loops[2][uv].uv = (u1, v1)
                f.loops[3][uv].uv = (u1, v0)
            except ValueError:
                pass

    # Gold mounting ring & rigging collar on top
    _add_tube(bm, uv, [Vector((0, 0, rad - 0.04)), Vector((0, 0, rad + 0.14)), Vector((0, 0, rad + 2.1))],
              [0.22, 0.08, 0.035], segs=12, mat_idx=1, v_scale=2.0, cap_ends=True)

    return _finish_mesh("DiscoBall", bm, [mat_disco, mat_gold], smooth=True)


def build_obs_low(mat_bark, mat_gold, mat_amber):
    """High-def jump hurdle: sculpted fallen jungle bass-drum log with iron hoops & glowing amber EQ coils."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Gnarled fallen log lying along Z (-0.86..+0.86) at center height 0.44
    pts, rads = [], []
    for i in range(12):
        t = i / 11.0
        z = -0.86 + t * 1.72
        r = 0.34 + 0.035 * math.sin(t * 10.0) + 0.02 * math.cos(t * 17.0)
        pts.append(Vector((math.sin(t * math.pi) * 0.05, z, 0.40)))
        rads.append(r)
    _add_tube(bm, uv, pts, rads, segs=16, mat_idx=0, v_scale=2.5, cap_ends=True)

    # Hammered gold/iron end bands + 3 glowing amber bass-coil rings
    for gz, gr, mi in ((-0.78, 0.39, 1), (0.78, 0.39, 1), (-0.42, 0.40, 2), (0.0, 0.41, 2), (0.42, 0.40, 2)):
        _add_tube(bm, uv, [Vector((0, gz - 0.055, 0.40)), Vector((0, gz + 0.055, 0.40))],
                  [gr, gr], segs=18, mat_idx=mi, v_scale=1.0, cap_ends=True)

    return _finish_mesh("ObsLow", bm, [mat_bark, mat_gold, mat_amber], smooth=True)


def build_obs_high(mat_stone, mat_gold, mat_neon_m, mat_leaf):
    """High-def slide gate: carved Mayan stone side totems, thorny jungle crossbar & glowing emitter lenses."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Twin carved stone side totems at Z = -0.94 and +0.94
    for sz in (-0.94, 0.94):
        _add_box_uv(bm, uv, (0.34, 0.30, 0.24), (0, sz, 0.12), mat_idx=0, bevel_w=0.03, uv_scale=1.2)
        _add_box_uv(bm, uv, (0.24, 0.22, 2.55), (0, sz, 1.48), mat_idx=0, bevel_w=0.025, uv_scale=0.9)
        _add_box_uv(bm, uv, (0.32, 0.28, 0.22), (0, sz, 2.82), mat_idx=1, bevel_w=0.02, uv_scale=1.0)
        # Laser emitter lenses facing inward at height 1.55 and 2.15
        for ez in (1.42, 1.98):
            _add_box_uv(bm, uv, (0.14, 0.14, 0.18), (0, sz - math.copysign(0.12, sz), ez), mat_idx=2, bevel_w=0.02)

    # Heavy carved stone overhead header + neon warning bar + draped vine
    _add_box_uv(bm, uv, (0.34, 2.16, 0.34), (0, 0, 2.52), mat_idx=0, bevel_w=0.03, uv_scale=0.8)
    _add_box_uv(bm, uv, (0.18, 1.88, 0.12), (0, 0, 2.30), mat_idx=2, bevel_w=0.02)
    # Glowing double laser beams across slide zone (height 1.42 and 1.98; clear space below 1.25 for Hero slide!)
    _add_tube(bm, uv, [Vector((0, -0.84, 1.42)), Vector((0, 0.84, 1.42))], [0.065, 0.065], segs=10, mat_idx=2)
    _add_tube(bm, uv, [Vector((0, -0.84, 1.98)), Vector((0, 0.84, 1.98))], [0.055, 0.055], segs=10, mat_idx=2)

    # Organic thorny vine spiraling across top header
    vpts = [Vector((math.sin(i * 0.9) * 0.20, -0.95 + i * 0.19, 2.52 + math.cos(i * 0.9) * 0.18)) for i in range(11)]
    _add_tube(bm, uv, vpts, [0.045] * 11, segs=6, mat_idx=3)

    return _finish_mesh("ObsHigh", bm, [mat_stone, mat_gold, mat_neon_m, mat_leaf], smooth=False)


def build_obs_full(mat_spk, mat_stone, mat_neon_c, mat_neon_m, mat_gold):
    """High-def full-lane blocker: carved Mayan-Rave Bass Monolith Speaker Tower with recessed dual subwoofers."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Stepped Mayan-obsidian speaker monolith cabinet
    _add_box_uv(bm, uv, (1.42, 1.72, 0.24), (0, 0, 0.12), mat_idx=1, bevel_w=0.04, uv_scale=0.7)
    _add_box_uv(bm, uv, (1.22, 1.54, 2.48), (0, 0, 1.46), mat_idx=0, bevel_w=0.06, uv_scale=0.75)
    _add_box_uv(bm, uv, (1.36, 1.66, 0.24), (0, 0, 2.76), mat_idx=1, bevel_w=0.04, uv_scale=0.7)
    # Gold corner brackets + top magenta danger crown
    _add_box_uv(bm, uv, (1.26, 1.58, 0.14), (0, 0, 2.94), mat_idx=3, bevel_w=0.02)
    _add_box_uv(bm, uv, (1.30, 1.60, 0.08), (0, 0, 0.28), mat_idx=4, bevel_w=0.015)

    # Dual recessed dished subwoofer cones on BOTH front (-X facing hero) and camera-facing (+Z) faces!
    def add_woofer(center, axis_dir, rad):
        """Sculpted circular bezel + neon LED ring + concave cone + glossy dust cap."""
        u_segs = 18
        ax = Vector(axis_dir).normalized()
        up = Vector((0, 0, 1)) if abs(ax.z) < 0.8 else Vector((1, 0, 0))
        right = ax.cross(up).normalized()
        up = right.cross(ax).normalized()
        # Profile: (r_frac, depth_offset, mat_idx)
        prof = [
            (1.06, 0.03, 2),  # glowing cyan LED outer ring
            (0.96, 0.05, 2),
            (0.90, 0.02, 4),  # metallic bezel surround
            (0.76, -0.06, 0), # dished woofer cone
            (0.32, -0.14, 0),
            (0.28, -0.08, 4), # center dust cap dome
            (0.02, -0.05, 4),
        ]
        rings = []
        for rf, dep, mi in prof:
            ring = []
            for s in range(u_segs):
                a = s * math.tau / u_segs
                p = Vector(center) + (right * math.cos(a) + up * math.sin(a)) * (rad * rf) + ax * dep
                ring.append(bm.verts.new(p))
            rings.append((ring, mi))
        for i in range(len(rings) - 1):
            r0, mi = rings[i]
            r1, _ = rings[i + 1]
            for s in range(u_segs):
                sn = (s + 1) % u_segs
                try:
                    f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                    f.material_index = mi
                    for lp in f.loops:
                        lp[uv].uv = (0.5, 0.5)
                except ValueError:
                    pass

    # Front (-X facing hero) & camera side (+Y in Blender Z-up -> +Z in Godot!)
    # Note: Blender (X, Y, Z) -> glTF/Godot (X, Z, -Y)! So Blender -Y = Godot +Z (camera side)!
    for wz, wr in ((0.95, 0.46), (2.02, 0.42)):
        add_woofer((-0.61, 0.0, wz), (-1, 0, 0), wr)
        add_woofer((0.0, -0.77, wz), (0, -1, 0), wr * 0.88)

    # Vertical glowing warning strips on front corners
    for sy in (-0.70, 0.70):
        _add_box_uv(bm, uv, (0.08, 0.08, 2.38), (-0.61, sy, 1.46), mat_idx=3, bevel_w=0.015)

    return _finish_mesh("ObsFull", bm, [mat_spk, mat_stone, mat_neon_c, mat_neon_m, mat_gold], smooth=True)


def build_obs_boost(mat_amber, mat_neon_c, mat_gold):
    """High-def turbo booster: faceted golden energy crystal inside twin gyroscopic neon turbo rings."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Faceted double-pyramid crystal core
    top = bm.verts.new(Vector((0, 0, 0.52)))
    bot = bm.verts.new(Vector((0, 0, -0.52)))
    mid = []
    for i in range(8):
        a = i * math.tau / 8.0
        r = 0.34 if i % 2 == 0 else 0.22
        mid.append(bm.verts.new(Vector((math.cos(a) * r, math.sin(a) * r, 0.0))))
    for i in range(8):
        inext = (i + 1) % 8
        for tri in ((top, mid[i], mid[inext]), (bot, mid[inext], mid[i])):
            f = bm.faces.new(tri)
            f.material_index = 0
            for lp in f.loops:
                lp[uv].uv = (0.5, 0.5)

    # Twin tilted glowing turbo rings
    for tilt, rad, mi in ((0.45, 0.54, 1), (-0.45, 0.62, 2)):
        pts = []
        n = 25
        rot = Euler((tilt, tilt * 0.6, 0.0), "XYZ").to_matrix()
        for i in range(n):
            a = (i % (n - 1)) * math.tau / (n - 1)
            pts.append(rot @ Vector((math.cos(a) * rad, math.sin(a) * rad, 0.0)))
        _add_tube(bm, uv, pts, [0.042] * n, segs=8, mat_idx=mi)

    return _finish_mesh("ObsBoost", bm, [mat_amber, mat_neon_c, mat_gold], smooth=False)


def build_track_curb(mat_stone, mat_neon_c, mat_gold):
    """High-def beveled Mayan stone track curb segment (length 16m along X) with inlaid neon rail."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    _add_box_uv(bm, uv, (16.0, 0.38, 0.24), (0, 0, 0.06), mat_idx=0, bevel_w=0.04, uv_scale=0.5)
    _add_box_uv(bm, uv, (16.0, 0.12, 0.08), (0, 0, 0.20), mat_idx=1, bevel_w=0.015)
    # Periodic gold temple studs along the curb
    for i in range(8):
        x = -7.0 + i * 2.0
        _add_box_uv(bm, uv, (0.28, 0.44, 0.28), (x, 0, 0.08), mat_idx=2, bevel_w=0.03)
    return _finish_mesh("TrackCurb", bm, [mat_stone, mat_neon_c, mat_gold], smooth=False)


def build_bg_temple_ridge(mat_stone, mat_neon_c, mat_neon_m, mat_cliff):
    """Distant smooth misty jungle mountain ridge + stepped Mayan pyramid silhouette with glowing neon beacon."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Smooth organic high-subdivision misty jungle ridge (27 x 9 grid)
    nx, ny = 27, 9
    grid = []
    for iy in range(ny):
        row = []
        ty = iy / float(ny - 1)
        for ix in range(nx):
            tx = ix / float(nx - 1)
            x = (tx - 0.5) * 44.0
            y = (ty - 0.5) * 12.0
            edge_x = math.sin(tx * math.pi)
            edge_y = math.sin(ty * math.pi)
            peaks = (
                4.8
                + 3.6 * math.sin(tx * math.tau * 1.5 + 0.5)
                + 1.9 * math.cos(tx * math.tau * 3.0 - 0.8)
                + 0.9 * math.sin(tx * math.tau * 5.0 + ty * 4.0)
            )
            h = max(0.0, peaks * math.pow(edge_x, 0.75) * (0.25 + 0.75 * edge_y))
            row.append(bm.verts.new(Vector((x, y, h))))
        grid.append(row)
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = 3
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x * 0.12, lp.vert.co.z * 0.12)

    # Stepped Mayan Pyramid rising from the ridge
    for tier in range(5):
        sz = 8.4 - tier * 1.35
        h = 1.45
        z = 2.0 + tier * 1.38
        _add_box_uv(bm, uv, (sz, sz * 0.85, h), (0.0, 0.5, z), mat_idx=0, bevel_w=0.06, uv_scale=0.25)
        if tier in (1, 3):
            _add_box_uv(bm, uv, (sz + 0.10, sz * 0.85 + 0.10, 0.14), (0.0, 0.5, z + h * 0.42), mat_idx=1)
    # Glowing temple summit sanctuary
    _add_box_uv(bm, uv, (2.2, 2.0, 1.4), (0.0, 0.5, 9.5), mat_idx=0, bevel_w=0.05, uv_scale=0.4)
    _add_box_uv(bm, uv, (1.1, 2.1, 0.85), (0.0, 0.5, 9.4), mat_idx=2)

    return _finish_mesh("BgTempleRidge", bm, [mat_stone, mat_neon_c, mat_neon_m, mat_cliff], smooth=True)


def build_eq_bar(mat_stone, mat_gold):
    """Sculpted beveled LED equalizer bar casing (1.0m unit height, scaled dynamically per beat)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Recessed dark metal side rails + glowing inner core column
    _add_box_uv(bm, uv, (0.48, 0.30, 0.96), (0.0, 0.0, 0.0), mat_idx=0, bevel_w=0.035, uv_scale=1.0)
    # Top & bottom metallic caps
    _add_box_uv(bm, uv, (0.52, 0.34, 0.08), (0.0, 0.0, 0.48), mat_idx=1, bevel_w=0.015)
    return _finish_mesh("EqBar", bm, [mat_stone, mat_gold], smooth=False)


def build_guts_meshes(mat_sausage, mat_chili, mat_mustard, mat_bun):
    """Sculpted glossy organic explosion pieces: curved sausage link, chili meat chunk, coiled gut, bun half."""
    objs = []

    # 1. Curved plump chili-dog sausage link
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    pts, rads = [], []
    for i in range(11):
        t = i / 10.0
        a = (t - 0.5) * 1.15
        pts.append(Vector((math.sin(a) * 0.34, math.cos(a) * 0.34 - 0.32, 0.0)))
        r = 0.095 * math.sin(math.pow(max(0.02, min(0.98, t)), 0.7) * math.pi)
        rads.append(max(0.022, r))
    _add_tube(bm, uv, pts, rads, segs=12, mat_idx=0, cap_ends=True)
    objs.append(_finish_mesh("GutsSausage", bm, [mat_sausage], smooth=True))

    # 2. Twisted glossy intestine coil
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    pts, rads = [], []
    for i in range(18):
        t = i / 17.0
        ang = t * math.tau * 1.4
        pts.append(Vector((math.cos(ang) * 0.22, math.sin(ang) * 0.18, (t - 0.5) * 0.26)))
        rads.append(0.058 + 0.015 * math.sin(t * 14.0))
    _add_tube(bm, uv, pts, rads, segs=10, mat_idx=0, cap_ends=True)
    objs.append(_finish_mesh("GutsCoil", bm, [mat_chili], smooth=True))

    # 3. Lumpy wet spiced chili chunk
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.16)
    rng = random.Random(55)
    for v in res["verts"]:
        v.co *= rng.uniform(0.76, 1.28)
    for f in bm.faces:
        f.material_index = 0
        for lp in f.loops:
            lp[uv].uv = (0.5, 0.5)
    objs.append(_finish_mesh("GutsChunk", bm, [mat_chili], smooth=True))

    # 4. Hot-dog bun half
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    pts = [Vector(((i / 8.0 - 0.5) * 0.52, 0.0, 0.0)) for i in range(9)]
    rads = [max(0.04, 0.14 * math.sin(math.pow(max(0.03, min(0.97, i / 8.0)), 0.55) * math.pi)) for i in range(9)]
    _add_tube(bm, uv, pts, rads, segs=12, mat_idx=0, cap_ends=True)
    objs.append(_finish_mesh("GutsBun", bm, [mat_bun], smooth=True))

    return objs


def gen_disco_tile_textures(base_rgb, rim_rgb, tag):
    """512x512 razor-sharp beveled obsidian club-glass disco tile with geometric LED circuit matrix."""
    w = h = 512
    y = np.arange(h)[:, None]
    x = np.arange(w)[None, :]
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    fx = (x + 0.5 - w * 0.5) / (w * 0.5)
    fy = (y + 0.5 - h * 0.5) / (h * 0.5)
    rad = np.sqrt(fx * fx + fy * fy)
    manh = np.abs(fx) + np.abs(fy)
    n = _fbm(w, h, (8, 24, 64), seed=131 if tag == "a" else 137)

    # Heightmap for crisp outer brushed-metal bevel, glass lip, recessed LED grid & diamond circuit channels
    gx = x % 32
    gy = y % 32
    grid = (gx <= 1) | (gy <= 1)
    led_dot = (gx >= 13) & (gx <= 18) & (gy >= 13) & (gy <= 18)
    diamond_outer = np.abs(manh - 0.78) < 0.022
    diamond_inner = np.abs(manh - 0.42) < 0.018
    circ_ring = np.abs(rad - 0.24) < 0.016

    frame = edge < 12
    neon_rim = (edge >= 12) & (edge < 26)
    inner = edge >= 26

    height = np.where(frame, 0.85, np.where(neon_rim, 0.52, 0.35))
    height = np.where(inner & grid, 0.22, height)
    height = np.where(inner & (diamond_outer | diamond_inner | circ_ring), 0.48, height)
    height = np.clip(height + (n - 0.5) * 0.06, 0.0, 1.0)

    br, bg, bb = base_rgb
    rr, rg, rb = rim_rgb
    vig = np.clip(1.0 - rad * 0.52, 0.28, 1.0)
    rim_k = 1.0 - np.abs(edge - 19.0) / 8.0
    rim_k = np.clip(rim_k, 0.0, 1.0)

    # Dark smoky obsidian glass center so reflections & shadows pop, vivid neon circuit channels & rim
    r = np.where(frame, 16 + n * 14, br * vig * 0.52 + n * 8)
    g = np.where(frame, 16 + n * 14, bg * vig * 0.52 + n * 8)
    b = np.where(frame, 24 + n * 18, bb * vig * 0.58 + n * 10)

    r = np.where(neon_rim, br * 0.35 + rr * (0.45 + 0.55 * rim_k), r)
    g = np.where(neon_rim, bg * 0.35 + rg * (0.45 + 0.55 * rim_k), g)
    b = np.where(neon_rim, bb * 0.35 + rb * (0.45 + 0.55 * rim_k), b)

    circuit = inner & (diamond_outer | diamond_inner | circ_ring)
    r = np.where(circuit, rr * 0.88, np.where(inner & led_dot, rr * 0.55, np.where(inner & grid, r * 1.45, r)))
    g = np.where(circuit, rg * 0.88, np.where(inner & led_dot, rg * 0.55, np.where(inner & grid, g * 1.45, g)))
    b = np.where(circuit, rb * 0.88, np.where(inner & led_dot, rb * 0.55, np.where(inner & grid, b * 1.45, b)))

    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=5.0)

    rough = np.where(frame, 95, np.where(neon_rim, 40, np.where(grid, 110, 26 + n * 18)))
    metal = np.where(frame, 220, np.where(grid, 140, 110))
    orm = np.stack([np.where(grid, 150, 250), rough, metal], axis=-1)

    em_k = np.where(neon_rim, 0.45 + 0.55 * rim_k,
                    np.where(circuit, 0.72,
                             np.where(inner & led_dot, 0.42,
                                      np.where(inner & grid, 0.14, 0.08 * vig))))
    emit = np.stack([em_k * rr, em_k * rg, em_k * rb], axis=-1)
    return (
        _save_rgb(albedo, f"tile_{tag}_albedo.jpg"),
        _save_rgb(normal, f"tile_{tag}_normal.png"),
        _save_rgb(orm, f"tile_{tag}_orm.jpg"),
        _save_rgb(emit, f"tile_{tag}_emit.jpg"),
    )


def gen_jungle_ground_textures():
    """1024x1024 seamless mossy tropical forest floor with fallen leaves, wet humus, roots & pebbles."""
    w = h = 1024
    n1 = _fbm(w, h, (4, 8, 16, 32, 64), seed=151)
    n2 = _fbm(w, h, (8, 24, 64, 128), seed=163)
    n3 = _fbm(w, h, (16, 48, 128), seed=179)

    # Scatter fallen tropical leaf silhouettes + small mossy stones
    leaves_img = Image.new("L", (w, h), 0)
    dr = ImageDraw.Draw(leaves_img)
    rng = random.Random(404)
    for _ in range(360):
        lx = rng.randint(0, w - 1)
        ly = rng.randint(0, h - 1)
        rx = rng.randint(7, 22)
        ry = rng.randint(3, 10)
        val = rng.randint(140, 255)
        dr.ellipse([lx - rx, ly - ry, lx + rx, ly + ry], fill=val)
    leaves_img = leaves_img.filter(ImageFilter.GaussianBlur(radius=1.0))
    leaves = np.asarray(leaves_img, dtype=np.float32) / 255.0

    moss = np.clip((n1 - 0.36) * 2.4, 0.0, 1.0)
    height = np.clip(n1 * 0.45 + n2 * 0.30 + leaves * 0.25, 0.0, 1.0)

    # Rich dark jungle humus + lush emerald moss patches + fallen warm-green/amber leaf litter
    r = 16 * (1.0 - moss) + 12 * moss + leaves * 26 + n3 * 12
    g = 14 * (1.0 - moss) + 52 * moss + leaves * 44 + n2 * 18
    b = 20 * (1.0 - moss) + 32 * moss + leaves * 16 + n3 * 12
    albedo = np.stack([r, g, b], axis=-1)
    normal = _height_to_normal(height, strength=5.2)
    rough = np.clip((0.84 - 0.24 * leaves - 0.10 * moss + 0.10 * n3) * 255.0, 0, 255)
    orm = np.stack([np.clip(165 + 90 * height, 0, 255), rough, np.full((h, w), 12)], axis=-1)
    return (
        _save_rgb(albedo, "ground_albedo.jpg"),
        _save_rgb(normal, "ground_normal.png"),
        _save_rgb(orm, "ground_orm.jpg"),
    )


def build_disco_tile(name, mat_tile):
    """Beveled 3D disco floor tile (1.94 x 1.94 x 0.04m) with clean top-down UVs."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    _add_box_uv(bm, uv, (1.94, 1.94, 0.04), (0, 0, 0.0), mat_idx=0, bevel_w=0.014, uv_scale=1.0 / 1.94)
    return _finish_mesh(name, bm, [mat_tile], smooth=False)


def build_jungle_ground(mat_ground):
    """Subdivided mossy jungle terrain (16 x 56m) centered on the runway: flat under track, drops on camera side (-Y=Godot +Z), rises on far jungle side (+Y=Godot -Z)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    nx, ny = 9, 25
    grid = []
    for iy in range(ny):
        row = []
        ty = iy / float(ny - 1)
        # Span Blender Y = -14 (Godot +Z near camera) .. +42 (Godot -Z deep jungle)
        y = -14.0 + ty * 56.0
        for ix in range(nx):
            tx = ix / float(nx - 1)
            x = (tx - 0.5) * 16.0
            if y > 4.2:
                # Far jungle bank (Godot Z < -4.2): gentle lush rise into the forest
                far_k = min(1.0, (y - 4.2) / 14.0)
                z = far_k * (0.24 * math.sin(tx * math.tau + ty * 8.0) + 0.55 * far_k)
            elif y < -3.8:
                # Near/camera side (Godot Z > +3.8): slope slightly DOWN so it NEVER blocks the curb or Hero!
                near_k = min(1.0, (-3.8 - y) / 6.0)
                z = -0.32 * near_k + 0.04 * math.sin(tx * math.tau)
            else:
                z = 0.0
            row.append(bm.verts.new(Vector((x, y, z))))
        grid.append(row)
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = 0
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.x / 4.0, lp.vert.co.y / 4.0)
    return _finish_mesh("JungleGround", bm, [mat_ground], smooth=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"[jake_kit] Generating high-res PBR textures in {TEX_DIR}...")

    bark_a, bark_n, bark_o = gen_bark_textures()
    leaf_a, leaf_n, leaf_o, leaf_e = gen_leaf_textures()
    stone_a, stone_n, stone_o = gen_mayan_stone_textures()
    mush_a_a, mush_a_n, mush_a_o, mush_a_e = gen_mushroom_textures((255, 42, 162), "a")
    mush_b_a, mush_b_n, mush_b_o, mush_b_e = gen_mushroom_textures((18, 242, 255), "b")
    disco_a, disco_n, disco_o, disco_e = gen_disco_ball_textures()
    spk_a, spk_n, spk_o = gen_speaker_grill_textures()
    ta_a, ta_n, ta_o, ta_e = gen_disco_tile_textures((42, 14, 78), (255, 58, 172), "a")
    tb_a, tb_n, tb_o, tb_e = gen_disco_tile_textures((14, 34, 78), (28, 244, 255), "b")
    gnd_a, gnd_n, gnd_o = gen_jungle_ground_textures()

    mat_bark = make_pbr_mat("Mat_Bark", albedo_p=bark_a, normal_p=bark_n, orm_p=bark_o, normal_str=1.25)
    mat_leaf = make_pbr_mat("Mat_Leaf", albedo_p=leaf_a, normal_p=leaf_n, orm_p=leaf_o, emit_p=leaf_e, emit_str=0.32, normal_str=1.15, double_sided=True)
    mat_stone = make_pbr_mat("Mat_MayanStone", albedo_p=stone_a, normal_p=stone_n, orm_p=stone_o, normal_str=1.35)
    mat_spk = make_pbr_mat("Mat_Speaker", albedo_p=spk_a, normal_p=spk_n, orm_p=spk_o, normal_str=1.2)
    mat_mush_a = make_pbr_mat("Mat_MushA", albedo_p=mush_a_a, normal_p=mush_a_n, orm_p=mush_a_o, emit_p=mush_a_e, emit_str=1.35, normal_str=1.0)
    mat_mush_b = make_pbr_mat("Mat_MushB", albedo_p=mush_b_a, normal_p=mush_b_n, orm_p=mush_b_o, emit_p=mush_b_e, emit_str=1.35, normal_str=1.0)
    mat_stem = make_pbr_mat("Mat_MushStem", base_col=(0.82, 0.78, 0.90, 1.0), rough=0.58, metal=0.0, emit_col=(0.22, 0.16, 0.35), emit_str=0.22)
    mat_disco = make_pbr_mat("Mat_DiscoBall", albedo_p=disco_a, normal_p=disco_n, orm_p=disco_o, emit_p=disco_e, emit_str=0.65, normal_str=1.45)
    mat_tile_a = make_pbr_mat("Mat_TileA", albedo_p=ta_a, normal_p=ta_n, orm_p=ta_o, emit_p=ta_e, emit_str=1.05, normal_str=1.35)
    mat_tile_b = make_pbr_mat("Mat_TileB", albedo_p=tb_a, normal_p=tb_n, orm_p=tb_o, emit_p=tb_e, emit_str=1.0, normal_str=1.35)
    mat_ground = make_pbr_mat("Mat_JungleGround", albedo_p=gnd_a, normal_p=gnd_n, orm_p=gnd_o, normal_str=1.45)
    mat_cliff = make_pbr_mat("Mat_RidgeCliff", albedo_p=gnd_a, normal_p=gnd_n, orm_p=gnd_o, normal_str=1.6)

    mat_gold = make_pbr_mat("Mat_GoldTrim", base_col=(0.94, 0.72, 0.24, 1.0), rough=0.26, metal=0.88, emit_col=(0.85, 0.55, 0.08), emit_str=0.18)
    mat_neon_c = make_pbr_mat("Mat_NeonCyan", base_col=(0.15, 0.96, 1.0, 1.0), rough=0.18, metal=0.2, emit_col=(0.0, 0.95, 1.0), emit_str=2.6)
    mat_neon_m = make_pbr_mat("Mat_NeonMagenta", base_col=(1.0, 0.16, 0.68, 1.0), rough=0.18, metal=0.2, emit_col=(1.0, 0.14, 0.66), emit_str=2.6)
    mat_amber = make_pbr_mat("Mat_NeonAmber", base_col=(1.0, 0.85, 0.12, 1.0), rough=0.16, metal=0.3, emit_col=(1.0, 0.78, 0.05), emit_str=2.8)

    mat_sausage = make_pbr_mat("Mat_GutsSausage", base_col=(0.68, 0.12, 0.08, 1.0), rough=0.16, metal=0.05, emit_col=(0.30, 0.03, 0.02), emit_str=0.22)
    mat_chili = make_pbr_mat("Mat_GutsChili", base_col=(0.44, 0.07, 0.03, 1.0), rough=0.16, metal=0.04, emit_col=(0.20, 0.02, 0.01), emit_str=0.18)
    mat_mustard = make_pbr_mat("Mat_GutsMustard", base_col=(0.94, 0.72, 0.06, 1.0), rough=0.20, metal=0.0, emit_col=(0.55, 0.36, 0.02), emit_str=0.28)
    mat_bun = make_pbr_mat("Mat_GutsBun", base_col=(0.62, 0.36, 0.14, 1.0), rough=0.74, metal=0.0)

    print("[jake_kit] Sculpting high-definition meshes...")
    build_palm_tree(mat_bark, mat_leaf, mat_neon_c, mat_neon_m)
    build_tropical_bush(mat_leaf, mat_bark)
    build_glow_mushroom("GlowMushroomA", mat_mush_a, mat_stem)
    build_glow_mushroom("GlowMushroomB", mat_mush_b, mat_stem)
    build_mayan_arch(mat_stone, mat_gold, mat_neon_c, mat_neon_m, mat_leaf)
    build_disco_ball(mat_disco, mat_gold)
    build_disco_tile("DiscoTileA", mat_tile_a)
    build_disco_tile("DiscoTileB", mat_tile_b)
    build_jungle_ground(mat_ground)
    build_eq_bar(mat_stone, mat_gold)
    build_obs_low(mat_bark, mat_gold, mat_amber)
    build_obs_high(mat_stone, mat_gold, mat_neon_m, mat_leaf)
    build_obs_full(mat_spk, mat_stone, mat_neon_c, mat_neon_m, mat_gold)
    build_obs_boost(mat_amber, mat_neon_c, mat_gold)
    build_track_curb(mat_stone, mat_neon_c, mat_gold)
    build_bg_temple_ridge(mat_stone, mat_neon_c, mat_neon_m, mat_cliff)
    build_guts_meshes(mat_sausage, mat_chili, mat_mustard, mat_bun)

    total_tris = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            t = sum(len(p.vertices) - 2 for p in o.data.polygons)
            total_tris += t
            print(f"  mesh {o.name:16s}: {t:5d} tris, {len(o.data.materials)} mats")
    print(f"[jake_kit] Total kit library: {total_tris} tris across {len(bpy.data.objects)} assets")

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_yup=True,
        export_apply=True,
    )
    sz = os.path.getsize(OUT_GLB)
    print(f"[jake_kit] Exported {OUT_GLB} ({sz / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
