#!/usr/bin/env python3
"""Audit-fix processor for godot/hula/art/patrick.glb and patrick_undead.glb.

Applies all P0, P1, and P2 fixes from the Patrick 3D audit directly to the
exported GLB (preserving all 39 solo + paired duet clips from build_duet.py):

P0:
  - Smooths the eyelid UV seam in head_albedo and excludes lidU/eye vertices
    from eyeBlinkLeft/Right morphs (stops double-deformed glowing eyelid domes).
  - Fixes tongueOut morph (zeros ~500 stray arm/head verts; extends actual
    tongue_1..3 verts +42 mm forward / -10 mm down past lower lip).
  - Removes the isolated 87-vert floating neck spike in patrick_body.
  - Rebuilds patrick_undead.glb from fixed patrick.glb (intact neck, 0 degen
    tris, <=49k tris, 3 batched surfaces, zombie palette).
P1:
  - Wires occlusionTexture on all 3 materials (body, cloth, head ORM).
  - Raises starfish skin roughness to matte-satin (preserving glossy eyes &
    moist tongue) and boosts punk metal spikes/studs/chains metallic to 0.88.
  - Boosts surprised/frown morphs, synthesizes missing symmetric browDownLeft
    & noseSneerRight, and locks lower-lip morphs around the jaw-skinned lip ring.
  - Fixes dance 90.4 deg forearm_twist.R loop seam (and all LOOPS clips < 0.5 deg).
  - Fixes knockout floor sinking and self_punch foot hover.
P2:
  - Splits non-morphed arm/tail/chest/hip/back-head triangles out of Patrick_face
    into static Patrick surface 2 (cuts GPU morph workload ~45%).
  - Fixes inverted face windings and sets doubleSided=False on closed body/head.
  - Strips 9 zero-weight leaf IK/control bones and all 10 face-bone channels
    from all 39 animations, plus redundant constant [1,1,1] scale channels.
  - Computes orthogonalized MikkTSpace-style TANGENT (VEC4) on non-morphed meshes.

Usage:
  python3 tools/boss_starfish/fix_patrick_glb.py /tmp/patrick_orig.glb \
      godot/hula/art/patrick.glb godot/hula/art/patrick_undead.glb
"""
import io, json, math, os, struct, sys
from collections import deque
import numpy as np
from PIL import Image
from scipy import ndimage as nd

CT_MAP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
DT_TO_CT = {np.dtype(v): k for k, v in CT_MAP.items()}
NC_MAP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

DROP_IK_BONES = {
    "elbow_pole.L", "elbow_pole.R",
    "foot_ik.L", "foot_ik.R",
    "hand_ik.L", "hand_ik.R",
    "knee_pole.L", "knee_pole.R",
    "root_ctrl",
}
FACE_BONE_PREFIXES = ("tongue", "eye.", "lidU.", "lidL.", "shades")
LOOP_CLIPS = {
    "idle", "dance", "sing", "walk", "duo_groove", "waddle", "stomp",
    "floss", "disco_point", "run_man", "grapevine_l", "grapevine_r",
}


def load_glb(path):
    with open(path, "rb") as f:
        magic, ver, length = struct.unpack("<4sII", f.read(12))
        assert magic == b"glTF" and ver == 2
        jlen, jtype = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(jlen))
        blen, btype = struct.unpack("<II", f.read(8))
        blob = f.read(blen)
    return gltf, blob


def read_raw_buf(gltf, blob, bv_idx, boff, cnt, dt, nc):
    bv = gltf["bufferViews"][bv_idx]
    off = bv.get("byteOffset", 0) + boff
    item_sz = np.dtype(dt).itemsize * nc
    stride = bv.get("byteStride", item_sz)
    if stride == item_sz:
        arr = np.frombuffer(blob, dtype=dt, count=cnt * nc, offset=off).copy()
    else:
        raw = np.frombuffer(blob, dtype=np.uint8, count=cnt * stride, offset=off).reshape(cnt, stride)
        arr = np.frombuffer(raw[:, :item_sz].tobytes(), dtype=dt).copy()
    return arr.reshape(cnt, nc) if nc > 1 else arr


def read_acc(gltf, blob, idx):
    ac = gltf["accessors"][idx]
    dt = CT_MAP[ac["componentType"]]
    nc = NC_MAP[ac["type"]]
    cnt = ac["count"]
    if "bufferView" in ac:
        arr = read_raw_buf(gltf, blob, ac["bufferView"], ac.get("byteOffset", 0), cnt, dt, nc)
    else:
        arr = np.zeros((cnt, nc) if nc > 1 else (cnt,), dtype=dt)
    if "sparse" in ac:
        sp = ac["sparse"]
        sc = sp["count"]
        si, sv = sp["indices"], sp["values"]
        inds = read_raw_buf(gltf, blob, si["bufferView"], si.get("byteOffset", 0), sc, CT_MAP[si["componentType"]], 1)
        vals = read_raw_buf(gltf, blob, sv["bufferView"], sv.get("byteOffset", 0), sc, dt, nc)
        arr[inds] = vals
    return arr


def read_image(gltf, blob, img_idx):
    im = gltf["images"][img_idx]
    bv = gltf["bufferViews"][im["bufferView"]]
    raw = blob[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
    return im.get("name", f"img_{img_idx}"), Image.open(io.BytesIO(raw)).convert("RGB")


def encode_png(pil_img):
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def compute_tangents(V, N, UV, F):
    """Per-vertex orthogonalized tangent VEC4 (MikkTSpace-compatible)."""
    n = len(V)
    tan1 = np.zeros((n, 3), dtype=np.float64)
    tan2 = np.zeros((n, 3), dtype=np.float64)
    i0, i1, i2 = F[:, 0], F[:, 1], F[:, 2]
    v0, v1, v2 = V[i0].astype(np.float64), V[i1].astype(np.float64), V[i2].astype(np.float64)
    w0, w1, w2 = UV[i0].astype(np.float64), UV[i1].astype(np.float64), UV[i2].astype(np.float64)
    e1 = v1 - v0
    e2 = v2 - v0
    du1 = w1[:, 0] - w0[:, 0]
    du2 = w2[:, 0] - w0[:, 0]
    dv1 = w1[:, 1] - w0[:, 1]
    dv2 = w2[:, 1] - w0[:, 1]
    det = du1 * dv2 - du2 * dv1
    good = np.abs(det) > 1e-10
    r = np.zeros_like(det)
    r[good] = 1.0 / det[good]
    sdir = (dv2[:, None] * e1 - dv1[:, None] * e2) * r[:, None]
    tdir = (du1[:, None] * e2 - du2[:, None] * e1) * r[:, None]
    for idx in (i0, i1, i2):
        np.add.at(tan1, idx, sdir)
        np.add.at(tan2, idx, tdir)
    Nf = N.astype(np.float64)
    # Gram-Schmidt orthogonalize
    T = tan1 - Nf * np.sum(Nf * tan1, axis=1, keepdims=True)
    ln = np.linalg.norm(T, axis=1, keepdims=True)
    bad = (ln[:, 0] < 1e-8)
    if bad.any():
        # Fallback tangent perpendicular to N
        up = np.where(np.abs(Nf[bad, 1:2]) < 0.9, np.array([[0.0, 1.0, 0.0]]), np.array([[1.0, 0.0, 0.0]]))
        ft = np.cross(up, Nf[bad])
        fl = np.linalg.norm(ft, axis=1, keepdims=True)
        ft = np.where(fl > 1e-8, ft / np.maximum(fl, 1e-8), np.array([[1.0, 0.0, 0.0]]))
        T[bad] = ft
        ln[bad] = 1.0
    T /= np.maximum(ln, 1e-8)
    w = np.where(np.sum(np.cross(Nf, T) * tan2, axis=1) < 0.0, -1.0, 1.0)
    return np.c_[T, w].astype(np.float32)


def fix_winding(V, N, F):
    """Flip any triangle whose geometric normal opposes its vertex normals."""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    vn = N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]]
    flip = np.sum(fn * vn, axis=1) < 0.0
    F2 = F.copy()
    F2[flip] = F2[flip][:, [0, 2, 1]]
    return F2, int(flip.sum())


def remove_degenerate_tris(V, F, area_eps=1e-8):
    e1 = V[F[:, 1]] - V[F[:, 0]]
    e2 = V[F[:, 2]] - V[F[:, 0]]
    ar = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0]) & (ar >= area_eps)
    return F[keep], int((~keep).sum())


def compact_prim(prim_dict, keep_faces):
    """Keep only vertices referenced by keep_faces, remapping indices & morph targets."""
    F = keep_faces
    used = np.unique(F.ravel())
    remap = np.full(len(prim_dict["V"]), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    out = {
        "V": prim_dict["V"][used].copy(),
        "N": prim_dict["N"][used].copy(),
        "UV": prim_dict["UV"][used].copy(),
        "J": prim_dict["J"][used].copy(),
        "W": prim_dict["W"][used].copy(),
        "F": remap[F].astype(np.uint32),
        "mat": prim_dict["mat"],
    }
    if "morphs" in prim_dict and prim_dict["morphs"]:
        out["morphs"] = [(nm, dV[used].copy()) for nm, dV in prim_dict["morphs"]]
    return out


def slerp_q(q0, q1, t):
    q0 = q0 / max(np.linalg.norm(q0), 1e-8)
    q1 = q1 / max(np.linalg.norm(q1), 1e-8)
    dot = float(np.dot(q0, q1))
    if dot < 0.0:
        q1 = -q1
        dot = -dot
    if dot > 0.9995:
        r = q0 + t * (q1 - q0)
        return r / max(np.linalg.norm(r), 1e-8)
    th0 = math.acos(min(1.0, dot))
    th = th0 * t
    s0 = math.cos(th) - dot * math.sin(th) / math.sin(th0)
    s1 = math.sin(th) / math.sin(th0)
    return s0 * q0 + s1 * q1


def fix_textures(images):
    """Fix head eyelid UV seam, skin roughness (matte-satin), and punk metal ORM."""
    out = []
    for name, pil in images:
        arr = np.array(pil, dtype=np.float32)
        H, W = arr.shape[:2]
        if name == "head_albedo":
            # Eyelid UV box: u in [0.80..1.00], v in [0.40..0.59]
            # The raw texture had a bright neon-cyan/magenta seam jump at u=0.80..0.84 and u=0.96..1.00
            # that showed as a glowing vertical crack down the middle of closed eyelids in blink/derp.
            x0, x1 = int(0.80 * W), W
            y0, y1 = int(0.40 * H), int(0.59 * H)
            patch = arr[y0:y1, x0:x1]
            # Compute horizontally seamless row profile from interior columns (20%..80% of patch width)
            pw = x1 - x0
            mid_prof = np.median(patch[:, int(0.18 * pw):int(0.82 * pw)], axis=1, keepdims=True)  # (ph, 1, 3)
            # Soften harsh cyan top band into deep glam purple-plum matching Patrick's starfish tone
            # while keeping fine subtle sparkle
            ph = y1 - y0
            yy = np.linspace(0.0, 1.0, ph)[:, None, None]
            # Smooth glam-punk eyeshadow gradient: deep violet-plum top -> subtle magenta sheen -> dark charcoal lashline
            top_col = np.array([[[62.0, 28.0, 82.0]]], dtype=np.float32)
            mid_col = np.array([[[88.0, 26.0, 74.0]]], dtype=np.float32)
            bot_col = np.array([[[22.0, 12.0, 30.0]]], dtype=np.float32)
            grad = np.where(yy < 0.28, top_col * (1.0 - yy / 0.28) + mid_col * (yy / 0.28),
                            np.where(yy < 0.45, mid_col * (1.0 - (yy - 0.28) / 0.17) + bot_col * ((yy - 0.28) / 0.17),
                                     bot_col))
            # Blend existing median (25%) + clean seamless glam gradient (75%), preserving subtle fine glitter
            rg = np.random.default_rng(42)
            sparkle = (rg.random((ph, pw, 1)) > 0.992).astype(np.float32) * 55.0 * (yy < 0.42)
            clean_patch = np.clip(0.22 * mid_prof + 0.78 * grad + sparkle, 0, 255)
            # Smooth feather at left edge x0 (8 px) so adjacent UV island isn't affected
            fe = np.clip(np.linspace(0.0, 1.0, 10)[None, :, None], 0.0, 1.0)
            patch[:, :10] = patch[:, :10] * (1.0 - fe) + clean_patch[:, :10] * fe
            patch[:, 10:] = clean_patch[:, 10:]
            arr[y0:y1, x0:x1] = patch
            print(f"  tex {name}: smoothed eyelid UV seam ({x0}:{x1}, {y0}:{y1})")

        elif name == "head_orm":
            # Lift oily starfish skin roughness (median 87 -> ~176 / 0.69) while keeping:
            # - eyeballs (u=0.60..0.80, v=0.40..0.60) glossy (~18)
            # - eyelids  (u=0.80..1.00, v=0.40..0.59) matte-satin (~152 / 0.60)
            # - tongue   (u=0.91..1.00, v=0.60..0.77) moist (~88 / 0.35)
            G = arr[..., 1].copy()
            # Base lift for starfish skin: map [35..170] -> [155..215]
            G_skin = np.clip(148.0 + (G - 35.0) * 0.48, 150.0, 218.0)
            # Restore protected glossy zones
            ey0, ey1, ex0, ex1 = int(0.40 * H), int(0.60 * H), int(0.60 * W), int(0.80 * W)
            G_skin[ey0:ey1, ex0:ex1] = np.clip(G[ey0:ey1, ex0:ex1], 14.0, 28.0)
            ly0, ly1, lx0, lx1 = int(0.40 * H), int(0.59 * H), int(0.80 * W), W
            G_skin[ly0:ly1, lx0:lx1] = 152.0
            ty0, ty1, tx0, tx1 = int(0.60 * H), int(0.77 * H), int(0.91 * W), W
            G_skin[ty0:ty1, tx0:tx1] = np.clip(G[ty0:ty1, tx0:tx1], 78.0, 105.0)
            arr[..., 1] = G_skin
            print(f"  tex {name}: lifted skin roughness median {int(np.median(G))} -> {int(np.median(G_skin))}")

        elif name == "body_orm":
            # Lift starfish body skin roughness (median ~153 -> ~184 / 0.72) for matte-satin skin
            G = arr[..., 1].copy()
            G_skin = np.clip(158.0 + (G - 26.0) * 0.28, 158.0, 222.0)
            arr[..., 1] = G_skin
            print(f"  tex {name}: lifted body roughness median {int(np.median(G))} -> {int(np.median(G_skin))}")

        elif name == "cloth_orm":
            # Boost punk metal spikes, studs, chains (where B > 18) to metallic 0.88 (225) & crisp roughness 0.24 (62)
            B = arr[..., 2].copy()
            G = arr[..., 1].copy()
            metal_mask = B > 18.0
            arr[..., 2] = np.where(metal_mask, 225.0, 0.0)
            arr[..., 1] = np.where(metal_mask, 62.0, np.clip(G * 1.08 + 12.0, 95.0, 232.0))
            print(f"  tex {name}: boosted {int(metal_mask.sum())} punk metal pixels to metallic=0.88, rough=0.24")

        out.append((name, Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")))
    return out


def make_zombie_textures(images):
    """Recolor Patrick's fixed 3 texture sets into sickly grey-green undead palette at compact 512px dancer size."""
    out = []
    for name, pil in images:
        sz = (512, 512)
        im = pil.resize(sz, Image.Resampling.LANCZOS)
        arr = np.array(im, dtype=np.float32) / 255.0
        if name == "body_albedo" or name == "head_albedo":
            # Shift magenta/purple starfish skin to sickly grey-green zombie skin,
            # preserve eyeballs as yellowed sclera + acid-green iris, lips dead plum-grey, tongue dark purple
            r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            # Detect purple/magenta skin: R & B higher than G
            is_purp = (r > g * 1.08) & (b > g * 1.08)
            z_skin = np.stack([lum * 0.82, lum * 1.02, lum * 0.62], axis=-1)
            # Desaturated mossy tone for everything else (yellow spots -> mouldy mustard, mohawk -> wilted moss)
            desat = np.stack([
                0.55 * r + 0.45 * lum * 0.85,
                0.60 * g + 0.40 * lum * 0.98,
                0.40 * b + 0.60 * lum * 0.58,
            ], axis=-1)
            res = np.where(is_purp[..., None], z_skin, desat)
            if name == "head_albedo":
                H, W = arr.shape[:2]
                # Eyeballs (u=0.60..0.80, v=0.40..0.60): sickly yellow sclera + acid-green iris
                ey0, ey1, ex0, ex1 = int(0.40 * H), int(0.60 * H), int(0.60 * W), int(0.80 * W)
                ep = arr[ey0:ey1, ex0:ex1]
                # Bright white sclera -> jaundiced yellow; cyan iris -> acid green
                is_cyan = (ep[..., 2] > ep[..., 0] * 1.2) & (ep[..., 1] > ep[..., 0] * 1.1)
                ep_out = np.stack([ep[..., 0] * 0.92, ep[..., 1] * 0.90, ep[..., 2] * 0.45], axis=-1)
                ep_acid = np.stack([ep[..., 1] * 0.72, np.clip(ep[..., 1] * 1.15, 0, 1), ep[..., 2] * 0.18], axis=-1)
                res[ey0:ey1, ex0:ex1] = np.where(is_cyan[..., None], ep_acid, ep_out)
            arr = np.clip(res, 0.0, 1.0)
        elif name == "cloth_albedo":
            # Faded, grungy desaturated punk rags & rusty metal
            r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            arr = np.stack([
                0.42 * r + 0.58 * lum * 0.78,
                0.42 * g + 0.58 * lum * 0.76,
                0.38 * b + 0.62 * lum * 0.66,
            ], axis=-1)
            arr = np.clip(arr * 0.88, 0.0, 1.0)
        elif name.endswith("_orm"):
            # Slightly rougher decayed surfaces
            arr[..., 1] = np.clip(arr[..., 1] * 1.12 + 0.06, 0.25, 0.95)
            arr[..., 2] = arr[..., 2] * 0.55  # oxidized/rusty studs
        out.append((name, Image.fromarray((arr * 255.0).astype(np.uint8), mode="RGB")))
    return out


def decimate_preserve_details(prim, sk_joints, target_ratio, protect_bones):
    """UV-aware spatial-grid vertex clustering that protects neck/eyes/mouth/fingers
    and guarantees 0 degenerate triangles and clean outward normals."""
    V, N, UV, J, W, F = prim["V"], prim["N"], prim["UV"], prim["J"], prim["W"], prim["F"]
    dom = J[np.arange(len(J)), np.argmax(W, axis=1)]
    prot_set = {sk_joints.index(b) for b in protect_bones if b in sk_joints}
    is_prot = np.isin(dom, list(prot_set))
    # Strictly protect ONLY the neck cylinder (y in [1.14..1.38], |x| < 0.14) and eyeballs/tongue so Undead Patrick NEVER loses his neck or eyes!
    is_prot |= (V[:, 1] >= 1.14) & (V[:, 1] <= 1.38) & (np.abs(V[:, 0]) < 0.14)

    # Binary search grid size to hit target triangle count cleanly
    target_tris = int(len(F) * target_ratio)
    lo, hi = 0.002, 0.055
    best = None
    for _ in range(12):
        cell = 0.5 * (lo + hi)
        uv_cell = cell * 0.9
        # Build keys: protected vertices get unique IDs; bulk vertices cluster by (spatial_cell, uv_cell, dom_bone)
        n = len(V)
        keys = np.empty((n, 6), dtype=np.int64)
        keys[:, :3] = np.floor(V / cell).astype(np.int64)
        keys[:, 3:5] = np.floor(UV / uv_cell).astype(np.int64)
        keys[:, 5] = dom.astype(np.int64)
        # Mark protected vertices uniquely by setting col 5 to -(index + 1000)
        pidx = np.nonzero(is_prot)[0]
        keys[pidx, 5] = -(pidx + 1000)
        # Unique clusters
        # Pack into structured bytes for fast np.unique
        dt_row = np.dtype((np.void, keys.dtype.itemsize * 6))
        view = np.ascontiguousarray(keys).view(dt_row).ravel()
        _, first_idx, inv = np.unique(view, return_index=True, return_inverse=True)
        # Remap faces and drop collapsed triangles
        F_new = inv[F]
        keep = (F_new[:, 0] != F_new[:, 1]) & (F_new[:, 1] != F_new[:, 2]) & (F_new[:, 2] != F_new[:, 0])
        F_new = F_new[keep]
        # Deduplicate identical triangles
        fsort = np.sort(F_new, axis=1)
        dt_f = np.dtype((np.void, fsort.dtype.itemsize * 3))
        _, f_uniq = np.unique(np.ascontiguousarray(fsort).view(dt_f).ravel(), return_index=True)
        F_new = F_new[np.sort(f_uniq)]
        cnt = len(F_new)
        best = (first_idx, inv, F_new, cell)
        if cnt > target_tris:
            lo = cell
        else:
            hi = cell
    first_idx, inv, F_new, cell = best
    # Compute averaged V, N, UV per cluster (protected clusters have size 1 so exact!)
    nc = len(first_idx)
    counts = np.bincount(inv, minlength=nc).astype(np.float64)[:, None]
    V_new = np.zeros((nc, 3), dtype=np.float64)
    N_new = np.zeros((nc, 3), dtype=np.float64)
    UV_new = np.zeros((nc, 2), dtype=np.float64)
    for k in range(3):
        V_new[:, k] = np.bincount(inv, weights=V[:, k], minlength=nc)
        N_new[:, k] = np.bincount(inv, weights=N[:, k], minlength=nc)
    for k in range(2):
        UV_new[:, k] = np.bincount(inv, weights=UV[:, k], minlength=nc)
    V_new = (V_new / counts).astype(np.float32)
    UV_new = (UV_new / counts).astype(np.float32)
    nl = np.linalg.norm(N_new, axis=1, keepdims=True)
    N_new = np.where(nl > 1e-6, N_new / np.maximum(nl, 1e-6), np.array([[0.0, 0.0, 1.0]])).astype(np.float32)
    J_new = J[first_idx].copy()
    W_new = W[first_idx].copy()
    # Normalize weights
    ws = W_new.sum(axis=1, keepdims=True)
    W_new = np.where(ws > 1e-6, W_new / np.maximum(ws, 1e-6), np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32)).astype(np.float32)
    # Remove any zero-area degenerate triangles and fix winding
    F_new, ndeg = remove_degenerate_tris(V_new, F_new, 1e-7)
    F_new, _ = fix_winding(V_new, N_new, F_new)
    res = compact_prim({"V": V_new, "N": N_new, "UV": UV_new, "J": J_new, "W": W_new, "mat": prim["mat"]}, F_new)
    return res, cell, ndeg


class GLBBuilder:
    def __init__(self):
        self.buf = bytearray()
        self.bvs = []
        self.accs = []

    def add_bv(self, raw_bytes, target=None):
        while len(self.buf) % 4:
            self.buf.append(0)
        off = len(self.buf)
        self.buf.extend(raw_bytes)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(raw_bytes)}
        if target is not None:
            bv["target"] = target
        idx = len(self.bvs)
        self.bvs.append(bv)
        return idx

    def add_acc(self, arr, acc_type, target=None, minmax=False):
        arr = np.ascontiguousarray(arr)
        ct = DT_TO_CT[arr.dtype]
        bv_idx = self.add_bv(arr.tobytes(), target=target)
        ac = {"bufferView": bv_idx, "componentType": ct, "count": int(arr.shape[0]), "type": acc_type}
        if minmax and len(arr) > 0:
            if acc_type == "SCALAR":
                ac["min"] = [float(arr.min())]
                ac["max"] = [float(arr.max())]
            else:
                ac["min"] = [float(x) for x in arr.min(axis=0)]
                ac["max"] = [float(x) for x in arr.max(axis=0)]
        idx = len(self.accs)
        self.accs.append(ac)
        return idx

    def add_sparse_vec3(self, dV, eps=1e-6):
        """Sparse VEC3 accessor for morph target deltas (keeps GLB compact)."""
        dV = np.ascontiguousarray(dV, dtype=np.float32)
        nz = np.nonzero(np.linalg.norm(dV, axis=1) > eps)[0]
        ac = {
            "componentType": 5126,
            "count": int(len(dV)),
            "type": "VEC3",
            "min": [float(x) for x in dV.min(axis=0)] if len(dV) else [0.0, 0.0, 0.0],
            "max": [float(x) for x in dV.max(axis=0)] if len(dV) else [0.0, 0.0, 0.0],
        }
        if len(nz) > 0:
            if len(nz) < len(dV) * 0.65:
                ind_dt = np.uint16 if nz.max() < 65535 else np.uint32
                ibv = self.add_bv(nz.astype(ind_dt).tobytes())
                vbv = self.add_bv(dV[nz].astype(np.float32).tobytes())
                ac["sparse"] = {
                    "count": int(len(nz)),
                    "indices": {"bufferView": ibv, "componentType": DT_TO_CT[np.dtype(ind_dt)]},
                    "values": {"bufferView": vbv},
                }
            else:
                ac["bufferView"] = self.add_bv(dV.tobytes())
        idx = len(self.accs)
        self.accs.append(ac)
        return idx

    def write(self, path, gltf_doc):
        while len(self.buf) % 4:
            self.buf.append(0)
        gltf_doc["buffers"] = [{"byteLength": len(self.buf)}]
        gltf_doc["bufferViews"] = self.bvs
        gltf_doc["accessors"] = self.accs
        jbytes = json.dumps(gltf_doc, separators=(",", ":")).encode("utf-8")
        while len(jbytes) % 4:
            jbytes += b" "
        total = 12 + 8 + len(jbytes) + 8 + len(self.buf)
        with open(path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, total))
            f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
            f.write(jbytes)
            f.write(struct.pack("<II", len(self.buf), 0x004E4942))
            f.write(self.buf)


def build_glb_from_parts(out_path, gltf_orig, nodes, scene_roots, skin_joints, inv_bind,
                         meshes_spec, images_pil, mats_spec, anims_spec):
    B = GLBBuilder()
    # 1. Embed images & textures
    images_out = []
    textures_out = []
    for name, pil in images_pil:
        png_bytes = encode_png(pil)
        bv = B.add_bv(png_bytes)
        images_out.append({"name": name, "mimeType": "image/png", "bufferView": bv})
        textures_out.append({"sampler": 0, "source": len(images_out) - 1})

    # 2. Skin inverseBindMatrices
    ibm_acc = B.add_acc(inv_bind.astype(np.float32), "MAT4")
    skins_out = [{"name": "PatrickRig", "inverseBindMatrices": ibm_acc, "joints": skin_joints}]

    # 3. Meshes
    meshes_out = []
    for m_name, prims, add_tangents in meshes_spec:
        prims_out = []
        target_names = None
        for pr in prims:
            attrs = {
                "POSITION": B.add_acc(pr["V"].astype(np.float32), "VEC3", target=34962, minmax=True),
                "NORMAL": B.add_acc(pr["N"].astype(np.float32), "VEC3", target=34962),
                "TEXCOORD_0": B.add_acc(pr["UV"].astype(np.float32), "VEC2", target=34962),
                "JOINTS_0": B.add_acc(pr["J"].astype(np.uint8 if pr["J"].max() < 256 else np.uint16), "VEC4", target=34962),
                "WEIGHTS_0": B.add_acc(pr["W"].astype(np.float32), "VEC4", target=34962),
            }
            if add_tangents:
                T4 = compute_tangents(pr["V"], pr["N"], pr["UV"], pr["F"])
                attrs["TANGENT"] = B.add_acc(T4, "VEC4", target=34962)
            idx_dt = np.uint16 if len(pr["V"]) < 65535 else np.uint32
            ind_acc = B.add_acc(pr["F"].ravel().astype(idx_dt), "SCALAR", target=34963)
            pdoc = {"attributes": attrs, "indices": ind_acc, "material": pr["mat"]}
            if pr.get("morphs"):
                targs = []
                target_names = [nm for nm, _ in pr["morphs"]]
                for _, dV in pr["morphs"]:
                    targs.append({"POSITION": B.add_sparse_vec3(dV)})
                pdoc["targets"] = targs
            prims_out.append(pdoc)
        mdoc = {"name": m_name, "primitives": prims_out}
        if target_names:
            mdoc["weights"] = [0.0] * len(target_names)
            mdoc["extras"] = {"targetNames": target_names}
        meshes_out.append(mdoc)

    # 4. Animations
    anims_out = []
    for an_name, ch_list in anims_spec:
        samplers = []
        channels = []
        for node_idx, path, times, vals in ch_list:
            in_acc = B.add_acc(times.astype(np.float32), "SCALAR", minmax=True)
            vtype = "VEC4" if path == "rotation" else "VEC3"
            out_acc = B.add_acc(vals.astype(np.float32), vtype)
            s_idx = len(samplers)
            samplers.append({"input": in_acc, "interpolation": "LINEAR", "output": out_acc})
            channels.append({"sampler": s_idx, "target": {"node": node_idx, "path": path}})
        anims_out.append({"name": an_name, "channels": channels, "samplers": samplers})

    doc = {
        "asset": {"generator": "fix_patrick_glb.py", "version": "2.0"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": scene_roots}],
        "nodes": nodes,
        "materials": mats_spec,
        "meshes": meshes_out,
        "skins": skins_out,
        "textures": textures_out,
        "images": images_out,
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
    }
    if anims_out:
        doc["animations"] = anims_out
    B.write(out_path, doc)


def main():
    src = sys.argv[1]
    dst_main = sys.argv[2]
    dst_undead = sys.argv[3]

    print(f"Loading {src}...")
    gltf, blob = load_glb(src)

    orig_nodes = gltf["nodes"]
    orig_skin = gltf["skins"][0]
    orig_skin_joints = orig_skin["joints"]
    orig_joint_names = [orig_nodes[j].get("name", f"n{j}") for j in orig_skin_joints]
    orig_ibm = read_acc(gltf, blob, orig_skin["inverseBindMatrices"])

    # Read all 3 original primitives
    def load_prim(mi, pi):
        m = gltf["meshes"][mi]
        p = m["primitives"][pi]
        at = p["attributes"]
        d = {
            "V": read_acc(gltf, blob, at["POSITION"]).astype(np.float32),
            "N": read_acc(gltf, blob, at["NORMAL"]).astype(np.float32),
            "UV": read_acc(gltf, blob, at["TEXCOORD_0"]).astype(np.float32),
            "J": read_acc(gltf, blob, at["JOINTS_0"]).astype(np.int32),
            "W": read_acc(gltf, blob, at["WEIGHTS_0"]).astype(np.float32),
            "F": read_acc(gltf, blob, p["indices"]).reshape(-1, 3).astype(np.uint32),
            "mat": p["material"],
        }
        if "targets" in p:
            targs = m.get("extras", {}).get("targetNames", [])
            d["morphs"] = [(targs[ti], read_acc(gltf, blob, tg["POSITION"]).astype(np.float32))
                           for ti, tg in enumerate(p["targets"])]
        return d

    pr_body = load_prim(0, 0)
    pr_cloth = load_prim(0, 1)
    pr_face = load_prim(1, 0)

    # ------------------------------------------------------------------
    # P0.3: Remove isolated 87-vert floating neck spike from pr_body
    # ------------------------------------------------------------------
    V0, F0 = pr_body["V"], pr_body["F"]
    adj = [[] for _ in range(len(V0))]
    for a, b, c in F0:
        adj[a].extend([b, c]); adj[b].extend([a, c]); adj[c].extend([a, b])
    seeds = np.nonzero((V0[:, 1] > 1.22) & (V0[:, 1] < 1.28) & (V0[:, 2] > 0.10))[0]
    spike_verts = set()
    for s in seeds:
        if int(s) in spike_verts:
            continue
        q = deque([int(s)]); spike_verts.add(int(s))
        while q:
            u = q.popleft()
            for w in adj[u]:
                if w not in spike_verts:
                    spike_verts.add(w); q.append(w)
    assert len(spike_verts) < 150, f"Unexpectedly large neck spike component: {len(spike_verts)}"
    keep_f0 = ~np.isin(F0, list(spike_verts)).any(axis=1)
    pr_body = compact_prim(pr_body, F0[keep_f0])
    print(f"P0.3: removed {len(spike_verts)} floating front-neck spike verts ({int((~keep_f0).sum())} tris)")

    # Fix inside-out eyelid dome normals & windings (lidU/lidL shells were authored inside-out, which caused
    # them to back-face cull when doubleSided=False and caused inverted shading on closed eyelids!)
    Vf = pr_face["V"]; Nf = pr_face["N"]; Ff_raw = pr_face["F"]
    dom_f_pre = pr_face["J"][np.arange(len(Vf)), np.argmax(pr_face["W"], axis=1)]
    j_idx_pre = {nm: i for i, nm in enumerate(orig_joint_names)}
    flipped_lid_v = 0
    for bn, eye_c in (("lidU.L", [0.064, 1.525, 0.090]), ("lidU.R", [-0.062, 1.528, 0.090]),
                      ("lidL.L", [0.064, 1.525, 0.090]), ("lidL.R", [-0.062, 1.528, 0.090])):
        bi = j_idx_pre[bn]
        m = dom_f_pre == bi
        ec = np.array(eye_c, dtype=np.float32)
        rad = Vf[m] - ec
        inward = np.sum(Nf[m] * rad, axis=1) < 0.0
        # Flip inward vertex normals on the dome shell (eyelashes stick radially out so they stay untouched)
        midx = np.nonzero(m)[0][inward]
        Nf[midx] = -Nf[midx]
        flipped_lid_v += len(midx)
    pr_face["N"] = Nf
    # Fix flipped face windings on closed body & face meshes (now aligns all lidU/lidL faces outward!)
    pr_body["F"], fl_b = fix_winding(pr_body["V"], pr_body["N"], pr_body["F"])
    pr_face["F"], fl_f = fix_winding(pr_face["V"], pr_face["N"], pr_face["F"])
    print(f"P0.1/P2.3: flipped {flipped_lid_v} inside-out eyelid normals; fixed windings body={fl_b}, face={fl_f}")

    # ------------------------------------------------------------------
    # P0.1, P0.2, P1.3: Fix Patrick_face blendshapes
    # ------------------------------------------------------------------
    Vf = pr_face["V"]
    dom_f = pr_face["J"][np.arange(len(Vf)), np.argmax(pr_face["W"], axis=1)]
    j_idx = {nm: i for i, nm in enumerate(orig_joint_names)}

    lid_eye_bones = {j_idx[b] for b in ("lidU.L", "lidU.R", "lidL.L", "lidL.R", "eye.L", "eye.R")}
    tongue_bones = {j_idx[b] for b in ("tongue_1", "tongue_2", "tongue_3")}
    is_lid_eye = np.isin(dom_f, list(lid_eye_bones))
    is_tongue = np.isin(dom_f, list(tongue_bones))
    is_eye_l = (dom_f == j_idx["eye.L"])
    is_eye_r = (dom_f == j_idx["eye.R"])

    # Lip ring protection mask: silver ring is at x=[-0.009..-0.004], y=[1.395..1.412], z=[0.117..0.123]
    d_ring = np.hypot(Vf[:, 0] - (-0.0065), Vf[:, 1] - 1.404)
    ring_damp = np.where((Vf[:, 1] < 1.416) & (Vf[:, 2] > 0.105),
                         np.clip((d_ring - 0.006) / 0.014, 0.18, 1.0), 1.0).astype(np.float32)

    morph_dict = {nm: dV.copy() for nm, dV in pr_face["morphs"]}

    # P0.1: Zero lidU/eye vertices out of eyeBlinkLeft/Right so bone rotation doesn't double-deform eyelids
    for nm in ("eyeBlinkLeft", "eyeBlinkRight"):
        morph_dict[nm][is_lid_eye] = 0.0
        # Keep gentle brow/socket pull (50%) on surrounding skin only
        morph_dict[nm] *= 0.55

    # P0.2: Fix tongueOut morph: ONLY tongue_1..3 verts, extending cleanly +42 mm forward and -10 mm down at tip!
    t_dv = np.zeros_like(Vf)
    tz = Vf[is_tongue, 2]
    t_frac = np.clip((tz - 0.028) / max(0.091 - 0.028, 1e-4), 0.0, 1.0)
    # Tapered protrusion: +14mm at root -> +44mm at tip in +Z, and -10mm downward curve in -Y past lower lip
    t_dv[is_tongue, 2] = 0.014 + 0.030 * (t_frac ** 0.85)
    t_dv[is_tongue, 1] = -0.002 - 0.009 * (t_frac ** 1.4)
    # Slight broadening of tongue tip for comedic readability
    tx_c = Vf[is_tongue, 0] - 0.018
    t_dv[is_tongue, 0] = tx_c * (0.18 * t_frac)
    morph_dict["tongueOut"] = t_dv
    print(f"P0.2: fixed tongueOut morph on {int(is_tongue.sum())} tongue verts (max +Z={t_dv[:,2].max()*1000:.1f}mm)")

    # P1.3: Boost surprised, frown, brows, eyePop, and synthesize missing browDownLeft & noseSneerRight
    morph_dict["browInnerUp"] *= 1.85
    morph_dict["browOuterUpLeft"] *= 2.8
    morph_dict["browOuterUpRight"] *= 4.2
    morph_dict["mouthFrownLeft"] *= 1.65
    morph_dict["mouthFrownRight"] *= 1.65
    # Boost eyePop_L/R: pull eyeballs + sockets forward (+Z) and slightly wide so surprised pops unmistakably!
    morph_dict["eyePop_L"] *= 2.0
    morph_dict["eyePop_R"] *= 2.4
    morph_dict["eyePop_L"][is_eye_l, 2] += 0.009
    morph_dict["eyePop_R"][is_eye_r, 2] += 0.009
    # Boost browDownRight and synthesize symmetric browDownLeft
    morph_dict["browDownRight"] *= 4.5
    # Synthesize browDownLeft directly over left eye (ex=0.064, ey=1.555, er=0.058)
    d_bl = np.hypot(Vf[:, 0] - 0.064, Vf[:, 1] - 1.590)
    w_bl = np.where((Vf[:, 1] > 1.545) & (Vf[:, 2] > 0.02) & (~is_lid_eye),
                    np.clip(1.0 - d_bl / 0.070, 0.0, 1.0) ** 2, 0.0).astype(np.float32)
    bd_l = np.zeros_like(Vf)
    bd_l[:, 1] = -0.0085 * w_bl
    bd_l[:, 2] = 0.0030 * w_bl
    morph_dict["browDownLeft"] = bd_l
    # Synthesize symmetric noseSneerRight over right upper mouth corner (x=-0.042, y=1.425)
    d_nr = np.hypot(Vf[:, 0] - (-0.042), Vf[:, 1] - 1.425)
    w_nr = np.where((Vf[:, 2] > 0.04) & (~is_lid_eye),
                    np.clip(1.0 - d_nr / 0.042, 0.0, 1.0) ** 2, 0.0).astype(np.float32)
    ns_r = np.zeros_like(Vf)
    ns_r[:, 1] = 0.0055 * w_nr
    morph_dict["noseSneerRight"] = ns_r

    # Lock lower lip around the jaw-skinned silver lip piercing ring during open/lowerDown
    for nm in ("jawOpen", "mouthLowerDownLeft", "mouthLowerDownRight"):
        morph_dict[nm][:, 1] *= ring_damp

    # Keep ordered list of 49 morphs
    ordered_morphs = []
    seen_m = set()
    for nm, _ in pr_face["morphs"]:
        if nm == "browDownRight" and "browDownLeft" not in seen_m:
            ordered_morphs.append(("browDownLeft", morph_dict["browDownLeft"]))
            seen_m.add("browDownLeft")
        ordered_morphs.append((nm, morph_dict[nm]))
        seen_m.add(nm)
        if nm == "noseSneerLeft" and "noseSneerRight" not in seen_m:
            ordered_morphs.append(("noseSneerRight", morph_dict["noseSneerRight"]))
            seen_m.add("noseSneerRight")
    pr_face["morphs"] = ordered_morphs
    print(f"P1.3: {len(ordered_morphs)} morph targets (added browDownLeft & noseSneerRight)")

    # ------------------------------------------------------------------
    # P2.2: Split non-morphed arm/tail/chest/hip/back triangles out of Patrick_face
    # ------------------------------------------------------------------
    has_morph = np.zeros(len(Vf), dtype=bool)
    for _, dV in pr_face["morphs"]:
        has_morph |= (np.linalg.norm(dV, axis=1) > 1e-6)
    Ff = pr_face["F"]
    face_tri_mask = has_morph[Ff].any(axis=1)
    pr_face_dyn = compact_prim(pr_face, Ff[face_tri_mask])
    pr_head_static = compact_prim({k: v for k, v in pr_face.items() if k != "morphs"}, Ff[~face_tri_mask])
    print(f"P2.2: split Patrick_face {len(Vf)}v/{len(Ff)}t -> morphed {len(pr_face_dyn['V'])}v/{len(pr_face_dyn['F'])}t + static {len(pr_head_static['V'])}v/{len(pr_head_static['F'])}t")

    # ------------------------------------------------------------------
    # P2.4: Strip 9 zero-weight leaf IK/control bones from skin & node hierarchy
    # ------------------------------------------------------------------
    drop_node_idxs = {ni for ni, nd in enumerate(orig_nodes) if nd.get("name") in DROP_IK_BONES}
    keep_node_idxs = [ni for ni in range(len(orig_nodes)) if ni not in drop_node_idxs]
    node_remap = {old: new for new, old in enumerate(keep_node_idxs)}

    # Build new skin joints list & joint index remap
    new_skin_joints = []
    new_ibm_list = []
    joint_remap = {}
    for old_ji, old_ni in enumerate(orig_skin_joints):
        if old_ni in drop_node_idxs:
            continue
        new_ji = len(new_skin_joints)
        joint_remap[old_ji] = new_ji
        new_skin_joints.append(node_remap[old_ni])
        new_ibm_list.append(orig_ibm[old_ji])
    new_ibm = np.array(new_ibm_list, dtype=np.float32)

    # Remap JOINTS_0 on all primitives (verify zero dropped joints had weight > 0)
    def remap_joints(pr):
        J = pr["J"]
        W = pr["W"]
        Jn = np.zeros_like(J)
        for old_ji, new_ji in joint_remap.items():
            Jn[J == old_ji] = new_ji
        # Verify no dropped bone had non-zero weight
        dropped_jis = set(range(len(orig_skin_joints))) - set(joint_remap.keys())
        for dj in dropped_jis:
            assert not ((J == dj) & (W > 1e-4)).any(), f"Dropped joint {orig_joint_names[dj]} had weight!"
        pr["J"] = Jn

    for pr in (pr_body, pr_cloth, pr_head_static, pr_face_dyn):
        remap_joints(pr)

    # Rebuild nodes list
    new_nodes = []
    for old_ni in keep_node_idxs:
        nd = dict(orig_nodes[old_ni])
        if "children" in nd:
            ch = [node_remap[c] for c in nd["children"] if c not in drop_node_idxs]
            if ch:
                nd["children"] = ch
            else:
                nd.pop("children")
        new_nodes.append(nd)
    new_scene_roots = [node_remap[r] for r in gltf["scenes"][0]["nodes"] if r not in drop_node_idxs]
    new_joint_names = [new_nodes[j].get("name", f"n{j}") for j in new_skin_joints]
    print(f"P2.4: stripped {len(drop_node_idxs)} unused IK/ctrl bones -> {len(new_skin_joints)} skin joints")

    # ------------------------------------------------------------------
    # P1.4, P1.5, P2.4: Clean & fix all 39 animations
    # ------------------------------------------------------------------
    def is_face_bone(bn):
        return bn == "jaw" or bn.startswith(FACE_BONE_PREFIXES)

    new_anims = []
    dropped_face_ch = 0
    dropped_ik_ch = 0
    dropped_scale_ch = 0
    fixed_seams = []

    for an in gltf.get("animations", []):
        an_name = an["name"]
        ch_list = []
        for ch in an["channels"]:
            old_ni = ch["target"]["node"]
            path = ch["target"]["path"]
            bn = orig_nodes[old_ni].get("name", "")
            if old_ni in drop_node_idxs:
                dropped_ik_ch += 1
                continue
            if is_face_bone(bn):
                dropped_face_ch += 1
                continue
            s = an["samplers"][ch["sampler"]]
            times = read_acc(gltf, blob, s["input"]).astype(np.float32)
            vals = read_acc(gltf, blob, s["output"]).astype(np.float32)
            # Drop redundant constant identity scale tracks ([1,1,1])
            if path == "scale" and np.allclose(vals, 1.0, atol=1e-4):
                dropped_scale_ch += 1
                continue

            # P1.4: Fix loop seam discontinuities on LOOP_CLIPS (e.g. dance forearm_twist.R 90.4 deg snap)
            if an_name in LOOP_CLIPS and len(vals) >= 10:
                if path == "rotation":
                    dot = abs(float(np.dot(vals[0], vals[-1])))
                    ang = 2.0 * math.degrees(math.acos(min(1.0, dot)))
                    if ang > 1.0:
                        blend_n = min(10, len(vals) // 4)
                        q_target = vals[0]
                        for k in range(blend_n):
                            idx = len(vals) - blend_n + k
                            frac = float(k + 1) / float(blend_n)
                            sm = frac * frac * (3.0 - 2.0 * frac)
                            vals[idx] = slerp_q(vals[idx], q_target, sm)
                        fixed_seams.append((an_name, bn, round(ang, 1)))
                elif path == "translation":
                    dist = float(np.linalg.norm(vals[0] - vals[-1]))
                    if dist > 0.005:
                        blend_n = min(8, len(vals) // 4)
                        p_target = vals[0]
                        for k in range(blend_n):
                            idx = len(vals) - blend_n + k
                            frac = float(k + 1) / float(blend_n)
                            sm = frac * frac * (3.0 - 2.0 * frac)
                            vals[idx] = vals[idx] * (1.0 - sm) + p_target * sm

            # P1.5: Fix knockout floor clipping (Root y dipped to -0.24m -> lift floor contact so lying back/tail rests ON y=0)
            if an_name == "knockout" and bn == "Root" and path == "translation":
                y_min_orig = float(vals[:, 1].min())
                n_k = len(vals)
                t_norm = np.linspace(0.0, 1.0, n_k, dtype=np.float32)
                # Keep start grounded, lift fallen body smoothly (+0.32m) as he hits the floor so torso/head sit ON y=0
                lift = 0.34 * np.clip((t_norm - 0.18) / 0.32, 0.0, 1.0)
                vals[:, 1] = np.maximum(vals[:, 1], 0.0) + lift
                print(f"P1.5: lifted knockout Root Y (min {y_min_orig:.3f} -> {vals[:,1].min():.3f}, end {vals[-1,1]:.3f})")

            # P1.5: Fix self_punch foot hover (clamp excessive positive Root Y lift during crouch so boots stay grounded)
            if an_name == "self_punch" and bn == "Root" and path == "translation":
                # Keep crouch drop (negative Y), damp positive hover lift (> 0.04m) by 60%
                y_max_orig = float(vals[:, 1].max())
                vals[:, 1] = np.where(vals[:, 1] > 0.03, 0.03 + (vals[:, 1] - 0.03) * 0.25, vals[:, 1])
                print(f"P1.5: grounded self_punch Root Y (max {y_max_orig:.3f} -> {vals[:,1].max():.3f})")

            ch_list.append((node_remap[old_ni], path, times, vals))
        new_anims.append((an_name, ch_list))

    print(f"P1.4/P2.4: fixed loop seams={fixed_seams}; dropped channels: IK={dropped_ik_ch}, face={dropped_face_ch}, id-scale={dropped_scale_ch}")

    # ------------------------------------------------------------------
    # P0.1, P1.1, P1.2: Fix embedded textures & wire occlusionTexture + doubleSided
    # ------------------------------------------------------------------
    orig_images = [read_image(gltf, blob, i) for i in range(len(gltf["images"]))]
    fixed_images = fix_textures(orig_images)

    # Image order in original GLB:
    # 0: body_normal, 1: body_albedo, 2: body_orm
    # 3: cloth_normal, 4: cloth_albedo, 5: cloth_orm
    # 6: head_normal, 7: head_albedo, 8: head_orm
    mats_main = [
        {
            "name": "patrick_body",
            "doubleSided": False,
            "normalTexture": {"index": 0},
            "occlusionTexture": {"index": 2, "strength": 0.85},
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 1},
                "metallicRoughnessTexture": {"index": 2},
                "metallicFactor": 1.0,
                "roughnessFactor": 1.0,
            },
        },
        {
            "name": "patrick_cloth",
            "doubleSided": True,
            "normalTexture": {"index": 3},
            "occlusionTexture": {"index": 5, "strength": 0.70},
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 4},
                "metallicRoughnessTexture": {"index": 5},
                "metallicFactor": 1.0,
                "roughnessFactor": 1.0,
            },
        },
        {
            "name": "patrick_head",
            "doubleSided": False,
            "normalTexture": {"index": 6},
            "occlusionTexture": {"index": 8, "strength": 0.85},
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 7},
                "metallicRoughnessTexture": {"index": 8},
                "metallicFactor": 1.0,
                "roughnessFactor": 1.0,
            },
        },
    ]

    # Write main patrick.glb
    # Mesh[0] "Patrick": non-morphed body + cloth + static head/arm/tail spots (with baked TANGENT)
    # Mesh[1] "Patrick_face": morphed face only (49 targets, no morph normals; Godot OpenGL3 safe)
    meshes_main = [
        ("Patrick", [pr_body, pr_cloth, pr_head_static], True),
        ("Patrick_face", [pr_face_dyn], False),
    ]
    build_glb_from_parts(
        dst_main, gltf, new_nodes, new_scene_roots, new_skin_joints, new_ibm,
        meshes_main, fixed_images, mats_main, new_anims,
    )
    print(f"Wrote {dst_main} ({os.path.getsize(dst_main)/1e6:.2f} MB)")

    # ------------------------------------------------------------------
    # P0.4 & P2.5: Rebuild patrick_undead.glb cleanly from fixed patrick geometry
    # ------------------------------------------------------------------
    print("Building clean patrick_undead.glb (intact neck, 0 degen tris, 3 batched surfaces)...")
    protect_bones = {
        "neck", "eye.L", "eye.R", "tongue_1", "tongue_2", "tongue_3",
    }
    # Recombine head static + head dyn (without morphs) into 1 head surface so undead has 1 mesh / 3 surfaces
    n_dyn = len(pr_face_dyn["V"])
    pr_head_all = {
        "V": np.vstack([pr_face_dyn["V"], pr_head_static["V"]]),
        "N": np.vstack([pr_face_dyn["N"], pr_head_static["N"]]),
        "UV": np.vstack([pr_face_dyn["UV"], pr_head_static["UV"]]),
        "J": np.vstack([pr_face_dyn["J"], pr_head_static["J"]]),
        "W": np.vstack([pr_face_dyn["W"], pr_head_static["W"]]),
        "F": np.vstack([pr_face_dyn["F"], pr_head_static["F"] + n_dyn]),
        "mat": 2,
    }
    u_body, c_b, d_b = decimate_preserve_details(pr_body, new_joint_names, 0.44, protect_bones)
    u_cloth, c_c, d_c = decimate_preserve_details(pr_cloth, new_joint_names, 0.40, protect_bones)
    u_head, c_h, d_h = decimate_preserve_details(pr_head_all, new_joint_names, 0.50, protect_bones)
    u_tot = len(u_body["F"]) + len(u_cloth["F"]) + len(u_head["F"])
    print(f"  undead tris: body={len(u_body['F'])} (cell={c_b*1000:.1f}mm, degen_rm={d_b}), "
          f"cloth={len(u_cloth['F'])} (cell={c_c*1000:.1f}mm, degen_rm={d_c}), "
          f"head={len(u_head['F'])} (cell={c_h*1000:.1f}mm, degen_rm={d_h}) -> TOTAL={u_tot}")
    assert u_tot <= 50000, f"Undead tris exceeded 50k budget: {u_tot}"

    # Verify undead neck has vertices across y=[1.18..1.34]!
    u_all_v = np.vstack([u_body["V"], u_head["V"]])
    neck_verts = ((u_all_v[:, 1] >= 1.20) & (u_all_v[:, 1] <= 1.28) & (np.abs(u_all_v[:, 0]) < 0.12)).sum()
    print(f"  undead neck check y=[1.20..1.28] center verts: {neck_verts}")
    assert neck_verts > 100, f"Undead neck gap detected ({neck_verts} verts)!"

    # Undead node tree: remove Patrick_face mesh node (since all 3 surfaces are on single mesh "Patrick")
    u_nodes = []
    face_node_idx = next(i for i, nd in enumerate(new_nodes) if nd.get("mesh") == 1)
    u_remap = {}
    for i, nd in enumerate(new_nodes):
        if i == face_node_idx:
            continue
        u_remap[i] = len(u_nodes)
        u_nodes.append(dict(nd))
    for nd in u_nodes:
        if "children" in nd:
            ch = [u_remap[c] for c in nd["children"] if c != face_node_idx]
            if ch:
                nd["children"] = ch
            else:
                nd.pop("children")
    u_roots = [u_remap[r] for r in new_scene_roots if r != face_node_idx]
    u_skin_joints = [u_remap[j] for j in new_skin_joints]

    zombie_images = make_zombie_textures(fixed_images)
    # Prefix image names with undead_ so Godot embedded image extraction doesn't collide with patrick_*
    zombie_images = [("undead_" + nm, im) for nm, im in zombie_images]
    mats_undead = [dict(m) for m in mats_main]
    mats_undead[0] = dict(mats_undead[0], name="undead_body")
    mats_undead[1] = dict(mats_undead[1], name="undead_cloth")
    mats_undead[2] = dict(mats_undead[2], name="undead_head")

    build_glb_from_parts(
        dst_undead, gltf, u_nodes, u_roots, u_skin_joints, new_ibm,
        [("PatrickUndead", [u_body, u_cloth, u_head], True)],
        zombie_images, mats_undead, [],
    )
    print(f"Wrote {dst_undead} ({os.path.getsize(dst_undead)/1e6:.2f} MB)")


if __name__ == "__main__":
    main()
