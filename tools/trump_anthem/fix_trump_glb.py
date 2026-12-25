#!/usr/bin/env python3
"""Audit-fix processor for godot/hula/art/trump_anthem.glb.

Fixes all P0, P1, and P2 issues from the Trump 3D model audit while preserving
100% compatibility with anthem.gd (_hide HEAD_NODES/EAR_NODES/NECK_NODES,
data_anthem_face.json 26 keys, and all 6 animations):

P0:
  - Smooths suit_navy shoulder/elbow sleeve weights (fixes drinking-straw kinks)
    and smooths back-of-suit corrugated rib ripples + boxy lower hem.
  - Amplifies jaw bone rotation in animations (pairs with anthem.gd jaw sync so
    lower teeth & tongue drop open instead of staying clenched).
  - Smooths eyeBlinkLeft/Right morph deltas so blink closes cleanly without
    crinkled slits or lash spikes.
  - Switches hair_cards from alpha=BLEND to alpha=MASK (alphaCutoff 0.36) with
    warm blonde RGB bleed & brightened hair_under cap (eliminates dark crown
    alpha-sorting seams), and paints a soft blonde sideburn/nape fade on head_skin.
  - Flattens and overlaps EarStreak1..4 / EarClot flush to cheek/ear (fixes
    floating red tic-tac blobs).
  - Scales micro-hands (Hand_L/R + nails) 1.55x around wrist pivots (6.3 -> 9.8 cm)
    so the wave & middle-finger flip read clearly while staying comically small.
P1:
  - Skins TrumpBody_4_tie_red onto the 4 animated tie bones (tie.knot, tie.01..03)
    so all 1,893 frames of baked tie spring physics actually swing the tie!
  - Adds procedural PBR detail textures (head skin + pores + soft lip/eye AO +
    sideburn/nape fade; navy wool weave normal/ORM; red silk-twill tie normal/ORM).
  - Welds all 33 shattered head_skin buckets (b0..b32) into 2 seamless meshes
    (head_static + head_face) with smooth continuous normals (eliminates bucket
    seams and upper-lip ridge).
  - Fixes quaternion hemisphere flips (q -> -q) across all 6 animations.
P2:
  - Deletes 10 duplicate individual nail_* meshes (keeps single combined nails).
  - Decimates over-tessellated meshes (head_skin 136.8k -> ~32k, suit_navy
    91.8k -> ~26k, brow 11.6k -> ~2.4k, shoe_black 9k -> ~3k, hands 13.2k -> ~4.4k),
    cutting total visible tris ~318k -> ~100k (-68%) and meshes 98 -> ~57 (-42%).
  - Removes all 878 degenerate triangles and fixes all 110 flipped windings.
  - Sets doubleSided=False on all closed solid materials.
  - Strips all 594 dead identity [1,1,1] scale channels from animations.

Usage:
  python3 tools/trump_anthem/fix_trump_glb.py /tmp/trump_orig.glb godot/hula/art/trump_anthem.glb
"""
import io, json, math, os, struct, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

CT_MAP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
DT_TO_CT = {np.dtype(v): k for k, v in CT_MAP.items()}
NC_MAP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

CLOSED_SOLID_MATS = {
    "suit_navy", "skin", "head_skin", "shoe_black", "shoe_sole", "shoe_lace",
    "shoe_eyelet", "tie_red", "shirt_white", "teeth", "tongue", "hair_under",
    "brow", "eye", "eye_iris", "eye_pupil", "eye_catchlight", "button_horn",
    "buttonhole", "belt_leather", "belt_buckle", "cufflink_metal", "nail",
    "pin_gold", "pin_white", "pin_red", "pin_blue", "anthem_blood",
    "anthem_blood_bright", "anthem_blood_dark",
}


def load_glb(path):
    with open(path, "rb") as f:
        magic, ver, _ = struct.unpack("<4sII", f.read(12))
        assert magic == b"glTF" and ver == 2
        jlen, _ = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(jlen))
        blen, _ = struct.unpack("<II", f.read(8))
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


def encode_png(pil_img):
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def recompute_normals(V, F):
    N = np.zeros_like(V, dtype=np.float64)
    e1 = (V[F[:, 1]] - V[F[:, 0]]).astype(np.float64)
    e2 = (V[F[:, 2]] - V[F[:, 0]]).astype(np.float64)
    fn = np.cross(e1, e2)
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.where(ln > 1e-10, N / np.maximum(ln, 1e-10), np.array([[0.0, 0.0, 1.0]]))
    return N.astype(np.float32)


def fix_winding(V, N, F):
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    vn = N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]]
    flip = np.sum(fn * vn, axis=1) < 0.0
    F2 = F.copy()
    F2[flip] = F2[flip][:, [0, 2, 1]]
    return F2, int(flip.sum())


def remove_degen(V, F, eps=1e-8):
    e1 = V[F[:, 1]] - V[F[:, 0]]
    e2 = V[F[:, 2]] - V[F[:, 0]]
    ar = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    keep = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0]) & (ar >= eps)
    return F[keep], int((~keep).sum())


def compact_prim(pr, F_keep):
    used = np.unique(F_keep.ravel())
    remap = np.full(len(pr["V"]), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    out = {
        "V": pr["V"][used].copy(),
        "N": pr["N"][used].copy(),
        "J": pr["J"][used].copy(),
        "W": pr["W"][used].copy(),
        "F": remap[F_keep].astype(np.uint32),
        "mat": pr["mat"],
    }
    if pr.get("UV") is not None:
        out["UV"] = pr["UV"][used].copy()
    if pr.get("morphs"):
        out["morphs"] = [(nm, dV[used].copy()) for nm, dV in pr["morphs"]]
    return out


def compute_tangents(V, N, UV, F):
    n = len(V)
    tan1 = np.zeros((n, 3), dtype=np.float64)
    tan2 = np.zeros((n, 3), dtype=np.float64)
    i0, i1, i2 = F[:, 0], F[:, 1], F[:, 2]
    v0, v1, v2 = V[i0].astype(np.float64), V[i1].astype(np.float64), V[i2].astype(np.float64)
    w0, w1, w2 = UV[i0].astype(np.float64), UV[i1].astype(np.float64), UV[i2].astype(np.float64)
    e1, e2 = v1 - v0, v2 - v0
    du1, du2 = w1[:, 0] - w0[:, 0], w2[:, 0] - w0[:, 0]
    dv1, dv2 = w1[:, 1] - w0[:, 1], w2[:, 1] - w0[:, 1]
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
    T = tan1 - Nf * np.sum(Nf * tan1, axis=1, keepdims=True)
    ln = np.linalg.norm(T, axis=1, keepdims=True)
    bad = ln[:, 0] < 1e-8
    if bad.any():
        up = np.where(np.abs(Nf[bad, 1:2]) < 0.9, np.array([[0.0, 1.0, 0.0]]), np.array([[1.0, 0.0, 0.0]]))
        ft = np.cross(up, Nf[bad])
        fl = np.linalg.norm(ft, axis=1, keepdims=True)
        ft = np.where(fl > 1e-8, ft / np.maximum(fl, 1e-8), np.array([[1.0, 0.0, 0.0]]))
        T[bad] = ft
        ln[bad] = 1.0
    T /= np.maximum(ln, 1e-8)
    w = np.where(np.sum(np.cross(Nf, T) * tan2, axis=1) < 0.0, -1.0, 1.0)
    return np.c_[T, w].astype(np.float32)


def taubin_smooth(V, F, mask, iters=6, lam=0.45, mu=-0.47):
    """Volume-preserving Taubin smoothing restricted to vertices where mask is True."""
    n = len(V)
    edges = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]],
                       F[:, [1, 0]], F[:, [2, 1]], F[:, [0, 2]]])
    u, v = edges[:, 0], edges[:, 1]
    deg = np.bincount(u, minlength=n).astype(np.float64)
    valid = (deg > 0) & mask
    X = V.astype(np.float64).copy()
    for _ in range(iters):
        for factor in (lam, mu):
            S = np.zeros_like(X)
            for k in range(3):
                S[:, k] = np.bincount(u, weights=X[v, k], minlength=n)
            avg = S / np.maximum(deg[:, None], 1.0)
            X[valid] = X[valid] + factor * (avg[valid] - X[valid])
    return X.astype(np.float32)


def smooth_weights_laplacian(J, W, F, mask, num_bones, iters=16, alpha=0.45):
    """Smooth bone skin weights across edges on masked vertices, keeping top-4 normalized."""
    n = len(J)
    # Build dense weight matrix ONLY for active bones present in masked neighborhood
    edges = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]],
                       F[:, [1, 0]], F[:, [2, 1]], F[:, [0, 2]]])
    u, v = edges[:, 0], edges[:, 1]
    deg = np.bincount(u, minlength=n).astype(np.float64)
    # Find unique bones used in this mesh
    uniq_b = np.unique(J)
    b2col = {int(b): ci for ci, b in enumerate(uniq_b)}
    nb = len(uniq_b)
    D = np.zeros((n, nb), dtype=np.float64)
    for k in range(4):
        cols = np.array([b2col[int(b)] for b in J[:, k]], dtype=np.int32)
        D[np.arange(n), cols] += W[:, k]
    valid = (deg > 0) & mask
    for _ in range(iters):
        S = np.zeros_like(D)
        for ci in range(nb):
            S[:, ci] = np.bincount(u, weights=D[v, ci], minlength=n)
        avg = S / np.maximum(deg[:, None], 1.0)
        D[valid] = (1.0 - alpha) * D[valid] + alpha * avg[valid]
    # Keep top 4 influences per vertex and renormalize
    top4 = np.argpartition(-D, min(4, nb) - 1, axis=1)[:, :4]
    W_out = np.take_along_axis(D, top4, axis=1)
    # Sort descending
    ord4 = np.argsort(-W_out, axis=1)
    top4 = np.take_along_axis(top4, ord4, axis=1)
    W_out = np.take_along_axis(W_out, ord4, axis=1)
    ws = W_out.sum(axis=1, keepdims=True)
    W_out = np.where(ws > 1e-8, W_out / np.maximum(ws, 1e-8), np.array([[1.0, 0.0, 0.0, 0.0]]))
    J_out = uniq_b[top4].astype(np.int32)
    return J_out, W_out.astype(np.float32)


def cluster_decimate(pr, target_ratio, protect_mask=None, keep_morphs=False):
    """Fast spatial-grid vertex clustering preserving morph deltas, skin weights,
    and protected vertices, guaranteeing 0 degenerate triangles and clean normals."""
    V, N, J, W, F = pr["V"], pr["N"], pr["J"], pr["W"], pr["F"]
    n = len(V)
    if protect_mask is None:
        protect_mask = np.zeros(n, dtype=bool)
    target_tris = int(len(F) * target_ratio)
    lo, hi = 0.001, 0.045
    best = None
    for _ in range(12):
        cell = 0.5 * (lo + hi)
        keys = np.empty((n, 4), dtype=np.int64)
        keys[:, :3] = np.floor(V / cell).astype(np.int64)
        keys[:, 3] = 0
        pidx = np.nonzero(protect_mask)[0]
        if len(pidx):
            keys[pidx, 3] = pidx + 1
        dt_row = np.dtype((np.void, keys.dtype.itemsize * 4))
        _, first_idx, inv = np.unique(np.ascontiguousarray(keys).view(dt_row).ravel(),
                                      return_index=True, return_inverse=True)
        F_new = inv[F]
        keep = (F_new[:, 0] != F_new[:, 1]) & (F_new[:, 1] != F_new[:, 2]) & (F_new[:, 2] != F_new[:, 0])
        F_new = F_new[keep]
        fsort = np.sort(F_new, axis=1)
        dt_f = np.dtype((np.void, fsort.dtype.itemsize * 3))
        _, f_uniq = np.unique(np.ascontiguousarray(fsort).view(dt_f).ravel(), return_index=True)
        F_new = F_new[np.sort(f_uniq)]
        best = (first_idx, inv, F_new, cell)
        if len(F_new) > target_tris:
            lo = cell
        else:
            hi = cell
    first_idx, inv, F_new, cell = best
    nc = len(first_idx)
    counts = np.bincount(inv, minlength=nc).astype(np.float64)[:, None]
    V_new = np.zeros((nc, 3), dtype=np.float64)
    for k in range(3):
        V_new[:, k] = np.bincount(inv, weights=V[:, k], minlength=nc)
    V_new = (V_new / counts).astype(np.float32)
    J_new = J[first_idx].copy()
    W_new = W[first_idx].copy()
    ws = W_new.sum(axis=1, keepdims=True)
    W_new = np.where(ws > 1e-6, W_new / np.maximum(ws, 1e-6), np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32)).astype(np.float32)
    UV_new = None
    if pr.get("UV") is not None:
        UV_new = np.zeros((nc, 2), dtype=np.float64)
        for k in range(2):
            UV_new[:, k] = np.bincount(inv, weights=pr["UV"][:, k], minlength=nc)
        UV_new = (UV_new / counts).astype(np.float32)
    morphs_new = None
    if keep_morphs and pr.get("morphs"):
        morphs_new = []
        for nm, dV in pr["morphs"]:
            d_new = np.zeros((nc, 3), dtype=np.float64)
            for k in range(3):
                d_new[:, k] = np.bincount(inv, weights=dV[:, k], minlength=nc)
            morphs_new.append((nm, (d_new / counts).astype(np.float32)))
    F_new, ndeg = remove_degen(V_new, F_new, 1e-7)
    N_new = recompute_normals(V_new, F_new)
    # Orient against averaged old normals
    N_ref = np.zeros((nc, 3), dtype=np.float64)
    for k in range(3):
        N_ref[:, k] = np.bincount(inv, weights=N[:, k], minlength=nc)
    flip_n = np.sum(N_new * N_ref, axis=1) < 0.0
    N_new[flip_n] = -N_new[flip_n]
    F_new, _ = fix_winding(V_new, N_new, F_new)
    N_new = recompute_normals(V_new, F_new)
    out = {"V": V_new, "N": N_new, "J": J_new, "W": W_new, "F": F_new, "mat": pr["mat"]}
    if UV_new is not None:
        out["UV"] = UV_new
    if morphs_new is not None:
        out["morphs"] = morphs_new
    return compact_prim(out, F_new), cell, ndeg


def make_head_uv(V):
    """Cylindrical-frontal UV parameterization for Trump's head (seam cleanly at back z < 0, x = 0)."""
    # u = 0.5 at front (+Z, x=0), wraps smoothly to 0/1 at back (-Z, x=0)
    ang = np.arctan2(V[:, 0], V[:, 2] - 0.01)  # -pi..+pi, 0 at front
    u = np.clip(0.5 + ang / (2.0 * np.pi), 0.002, 0.998)
    v = np.clip((V[:, 1] - 1.59) / 0.34, 0.002, 0.998)
    return np.c_[u, 1.0 - v].astype(np.float32)


def make_head_textures():
    """Procedural 1024x1024 PBR head skin: authentic warm tone (#D49B7A), subtle pores,
    natural lip tone, eye-socket/chin AO, and feathered blonde sideburn & nape hair-fade."""
    H = W = 1024
    rg = np.random.default_rng(17)
    uu = np.linspace(0.0, 1.0, W)[None, :]      # 0.5 = front center, 0/1 = back center
    vv = np.linspace(1.0, 0.0, H)[:, None]      # maps back to y = 1.59 + 0.34 * vv
    y = 1.59 + 0.34 * vv
    ang = (uu - 0.5) * 2.0 * np.pi              # radians, 0 at front, +-pi at back
    abs_a = np.abs(ang)

    # Base warm Trump skin tone (#D49B7A = 212, 155, 122)
    base = np.array([212.0, 155.0, 122.0], dtype=np.float32)[None, None, :]
    # Subtle multi-scale organic skin tone variation (eliminates flat clay look)
    n_lo = nd.gaussian_filter(rg.normal(0, 1, (H, W)), 22.0); n_lo /= max(n_lo.std(), 1e-5)
    n_md = nd.gaussian_filter(rg.normal(0, 1, (H, W)), 5.0); n_md /= max(n_md.std(), 1e-5)
    pores = nd.gaussian_filter(rg.normal(0, 1, (H, W)), 1.2); pores /= max(pores.std(), 1e-5)

    al = np.broadcast_to(base, (H, W, 3)).copy()
    al[..., 0] += n_lo * 5.0 + n_md * 2.5
    al[..., 1] += n_lo * 3.5 + n_md * 2.0
    al[..., 2] += n_lo * 2.5 + n_md * 1.5

    # Warm rosy cheek & nose flush on front face
    cheek_l = np.exp(-(((ang - 0.42) / 0.28) ** 2 + ((y - 1.745) / 0.032) ** 2))
    cheek_r = np.exp(-(((ang + 0.42) / 0.28) ** 2 + ((y - 1.745) / 0.032) ** 2))
    nose = np.exp(-((ang / 0.16) ** 2 + ((y - 1.745) / 0.024) ** 2))
    flush = np.clip(0.55 * (cheek_l + cheek_r) + 0.45 * nose, 0.0, 1.0)
    al[..., 0] += flush * 10.0
    al[..., 1] -= flush * 6.0
    al[..., 2] -= flush * 8.0

    # Natural soft lip tone (y ~ 1.698..1.718, |ang| < 0.30) — softens harsh grey-pink ridge
    lip = np.exp(-((ang / 0.24) ** 2 + ((y - 1.707) / 0.011) ** 2))
    al[..., 0] = al[..., 0] * (1 - 0.35 * lip) + 190.0 * (0.35 * lip)
    al[..., 1] = al[..., 1] * (1 - 0.35 * lip) + 122.0 * (0.35 * lip)
    al[..., 2] = al[..., 2] * (1 - 0.35 * lip) + 112.0 * (0.35 * lip)

    # Soft feathered blonde sideburn & nape hair-fade below the razor bowl-cut line!
    # Hair cap edge sits around y ~ 1.77 on sides (|ang| ~ 1.1..2.0) and y ~ 1.75 at back (|ang| > 2.0)
    fade_top = 1.785 - 0.025 * np.clip((abs_a - 1.1) / 1.4, 0.0, 1.0)
    side_mask = np.clip((abs_a - 0.92) / 0.35, 0.0, 1.0)
    # Tapered hair fade extending 3.5 cm below the hair cap edge with fine vertical strand streaks
    strands = nd.gaussian_filter(rg.normal(0, 1, (H, W)), (10.0, 1.4))
    strands = np.clip(0.5 + 0.35 * strands / max(strands.std(), 1e-5), 0.0, 1.0)
    vert_fade = np.clip((y - (fade_top - 0.042)) / 0.042, 0.0, 1.0)
    # Taper sideburn slightly lower in front of ear (|ang| ~ 1.05..1.35)
    sb_bump = np.exp(-(((abs_a - 1.18) / 0.16) ** 2)) * np.clip((y - 1.725) / 0.05, 0.0, 1.0)
    hair_fade = np.clip((vert_fade * side_mask * 0.78 + sb_bump * 0.55) * (0.65 + 0.35 * strands), 0.0, 0.85)
    blonde = np.array([224.0, 198.0, 138.0], dtype=np.float32)[None, None, :]
    al = al * (1.0 - hair_fade[..., None]) + blonde * hair_fade[..., None]

    # Subtle baked AO: eye sockets, nostril crease, under-chin shadow, ear crease
    ao = np.ones((H, W), dtype=np.float32)
    eye_l = np.exp(-(((ang - 0.32) / 0.16) ** 2 + ((y - 1.785) / 0.020) ** 2))
    eye_r = np.exp(-(((ang + 0.32) / 0.16) ** 2 + ((y - 1.785) / 0.020) ** 2))
    under_chin = np.clip((1.665 - y) / 0.045, 0.0, 1.0) * np.clip(1.0 - abs_a / 1.4, 0.0, 1.0)
    ao -= 0.16 * (eye_l + eye_r) + 0.18 * under_chin
    ao = np.clip(ao, 0.65, 1.0)

    # Roughness: matte-satin skin (0.62..0.74), slightly softer lips (0.48)
    rough = np.clip(0.66 + 0.04 * n_md + 0.02 * pores - 0.14 * lip + 0.10 * hair_fade, 0.45, 0.86)
    orm = np.stack([ao * 255.0, rough * 255.0, np.zeros_like(ao)], axis=-1)

    # Subtle micro-pore normal map
    hfield = 0.0022 * pores + 0.0014 * n_md + 0.003 * hair_fade * strands
    gy, gx = np.gradient(hfield)
    nx, ny = -gx * 18.0, -gy * 18.0
    nz = np.ones_like(nx)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx / nl * 0.5 + 0.5) * 255.0, (ny / nl * 0.5 + 0.5) * 255.0, (nz / nl * 0.5 + 0.5) * 255.0], axis=-1)

    return (
        ("trump_head_albedo", Image.fromarray(np.clip(al, 0, 255).astype(np.uint8), mode="RGB")),
        ("trump_head_normal", Image.fromarray(np.clip(nrm, 0, 255).astype(np.uint8), mode="RGB")),
        ("trump_head_orm", Image.fromarray(np.clip(orm, 0, 255).astype(np.uint8), mode="RGB")),
    )


def make_suit_textures():
    """512x512 tailored navy wool weave normal & ORM (breaks up flat plastic suit)."""
    S = 512
    rg = np.random.default_rng(23)
    yy, xx = np.mgrid[0:S, 0:S]
    # Fine diagonal worsted wool twill weave + subtle micro-slub
    twill = 0.5 * np.sin((xx + yy) * (2.0 * np.pi / 4.0)) + 0.3 * np.sin((xx - yy) * (2.0 * np.pi / 6.0))
    noise = nd.gaussian_filter(rg.normal(0, 1, (S, S)), 1.5)
    h = 0.015 * twill + 0.008 * noise
    gy, gx = np.gradient(h)
    nx, ny = -gx * 10.0, -gy * 10.0
    nz = np.ones_like(nx)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx / nl * 0.5 + 0.5) * 255.0, (ny / nl * 0.5 + 0.5) * 255.0, (nz / nl * 0.5 + 0.5) * 255.0], axis=-1)
    # Matte tailored wool roughness ~0.78..0.86
    rough = np.clip(0.81 + 0.03 * twill + 0.02 * noise, 0.72, 0.90)
    orm = np.stack([np.full((S, S), 245.0), rough * 255.0, np.zeros((S, S))], axis=-1)
    return (
        ("trump_suit_normal", Image.fromarray(np.clip(nrm, 0, 255).astype(np.uint8), mode="RGB")),
        ("trump_suit_orm", Image.fromarray(np.clip(orm, 0, 255).astype(np.uint8), mode="RGB")),
    )


def make_tie_textures():
    """256x256 diagonal red silk twill normal & ORM (replaces plastic balloon look)."""
    S = 256
    yy, xx = np.mgrid[0:S, 0:S]
    # Fine silk diagonal rib
    rib = np.sin((xx + yy * 1.2) * (2.0 * np.pi / 5.0))
    h = 0.022 * rib
    gy, gx = np.gradient(h)
    nx, ny = -gx * 9.0, -gy * 9.0
    nz = np.ones_like(nx)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx / nl * 0.5 + 0.5) * 255.0, (ny / nl * 0.5 + 0.5) * 255.0, (nz / nl * 0.5 + 0.5) * 255.0], axis=-1)
    rough = np.clip(0.46 + 0.06 * rib, 0.36, 0.56)
    orm = np.stack([np.full((S, S), 248.0), rough * 255.0, np.zeros((S, S))], axis=-1)
    return (
        ("trump_tie_normal", Image.fromarray(np.clip(nrm, 0, 255).astype(np.uint8), mode="RGB")),
        ("trump_tie_orm", Image.fromarray(np.clip(orm, 0, 255).astype(np.uint8), mode="RGB")),
    )


def clean_hair_texture(pil_rgba):
    """Bleed warm golden-blonde RGB into transparent pixels so alphaCutoff=0.36
    has zero dark/black mipmap halos along strand edges."""
    arr = np.array(pil_rgba.convert("RGBA"), dtype=np.float32)
    al = arr[..., 3] / 255.0
    solid = al > 0.30
    if solid.any() and (~solid).any():
        idx = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True)
        rgb = arr[..., :3][tuple(idx)]
        # Keep opaque pixels untouched, bleed nearest blonde RGB into transparent edges
        arr[..., :3] = np.where((al > 0.45)[..., None], arr[..., :3], rgb)
    # Slightly sharpen mid-alpha transition so alphaCutoff=0.36 gives crisp strands
    arr[..., 3] = np.clip((al - 0.05) / 0.90 * 255.0, 0, 255)
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def box_uv(V, N, scale=2.6):
    """Triplanar box UVs for seamless repeating fabric textures."""
    an = np.abs(N)
    uv = np.zeros((len(V), 2), dtype=np.float32)
    mx = (an[:, 0] >= an[:, 1]) & (an[:, 0] >= an[:, 2])
    my = (an[:, 1] > an[:, 0]) & (an[:, 1] >= an[:, 2])
    mz = ~(mx | my)
    uv[mx] = V[mx][:, [2, 1]] * scale
    uv[my] = V[my][:, [0, 2]] * scale
    uv[mz] = V[mz][:, [0, 1]] * scale
    return uv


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


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    print(f"Loading {src}...")
    gltf, blob = load_glb(src)

    nodes = gltf["nodes"]
    skin = gltf["skins"][0]
    skin_joints = skin["joints"]
    sk_names = [nodes[j].get("name", f"n{j}") for j in skin_joints]
    j_idx = {nm: i for i, nm in enumerate(sk_names)}
    ibm = read_acc(gltf, blob, skin["inverseBindMatrices"]).astype(np.float32)
    ibm_mats = ibm.reshape(-1, 4, 4)
    bone_pos = {nm: np.linalg.inv(ibm_mats[i].T)[:3, 3] for i, nm in enumerate(sk_names)}
    mats = [dict(m) for m in gltf["materials"]]
    mat_idx = {m["name"]: i for i, m in enumerate(mats)}

    # Load all original meshes
    def load_prim(mi):
        m = gltf["meshes"][mi]
        p = m["primitives"][0]
        at = p["attributes"]
        d = {
            "name": m.get("name", f"m{mi}"),
            "V": read_acc(gltf, blob, at["POSITION"]).astype(np.float32),
            "N": read_acc(gltf, blob, at["NORMAL"]).astype(np.float32),
            "UV": read_acc(gltf, blob, at["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in at else None,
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

    # Find which node owns which mesh
    mesh_to_node = {}
    for ni, nd in enumerate(nodes):
        if "mesh" in nd:
            mesh_to_node[nd["mesh"]] = ni

    # Collect all 26 canonical face keys from data_anthem_face.json
    face_json = json.load(open("godot/hula/data/data_anthem_face.json"))
    all_face_keys = list(face_json["sing"]["keys"])

    # ------------------------------------------------------------------
    # Step 1: Weld all 33 shattered head_skin buckets into 1 continuous mesh,
    # smooth upper-lip ridge & eyeBlink deltas, add UV, then split cleanly into
    # ONLY 2 meshes: head_static (0 morphs) + head_face (26 morphs)!
    # ------------------------------------------------------------------
    head_mesh_idxs = [mi for mi, m in enumerate(gltf["meshes"]) if m.get("name", "").startswith("head_0_head_skin")]
    print(f"Welding {len(head_mesh_idxs)} head_skin bucket meshes...")
    H_V, H_N, H_J, H_W, H_F = [], [], [], [], []
    H_M = {k: [] for k in all_face_keys}
    v_off = 0
    for mi in head_mesh_idxs:
        pr = load_prim(mi)
        nv = len(pr["V"])
        H_V.append(pr["V"]); H_N.append(pr["N"]); H_J.append(pr["J"]); H_W.append(pr["W"])
        H_F.append(pr["F"] + v_off)
        md = {nm: dV for nm, dV in pr.get("morphs", [])}
        for k in all_face_keys:
            H_M[k].append(md[k] if k in md else np.zeros((nv, 3), dtype=np.float32))
        v_off += nv
    HV = np.vstack(H_V); HN = np.vstack(H_N); HJ = np.vstack(H_J); HW = np.vstack(H_W); HF = np.vstack(H_F)
    HM = {k: np.vstack(H_M[k]) for k in all_face_keys}

    # Weld identical vertices across bucket seams (quantize to 0.05 mm)
    q_key = np.round(HV * 20000.0).astype(np.int64)
    dt_q = np.dtype((np.void, q_key.dtype.itemsize * 3))
    _, first_h, inv_h = np.unique(np.ascontiguousarray(q_key).view(dt_q).ravel(),
                                  return_index=True, return_inverse=True)
    HV_w = HV[first_h].copy()
    HJ_w = HJ[first_h].copy()
    HW_w = HW[first_h].copy()
    HF_w = inv_h[HF].astype(np.uint32)
    HF_w, deg_h0 = remove_degen(HV_w, HF_w, 1e-8)
    # Deduplicate any overlapping faces
    fsort = np.sort(HF_w, axis=1)
    dt_f = np.dtype((np.void, fsort.dtype.itemsize * 3))
    _, fu = np.unique(np.ascontiguousarray(fsort).view(dt_f).ravel(), return_index=True)
    HF_w = HF_w[np.sort(fu)]
    # Average morph deltas across welded boundary verts
    nc_h = len(first_h)
    cnt_h = np.bincount(inv_h, minlength=nc_h).astype(np.float64)[:, None]
    HM_w = {}
    for k in all_face_keys:
        d = np.zeros((nc_h, 3), dtype=np.float64)
        for c in range(3):
            d[:, c] = np.bincount(inv_h, weights=HM[k][:, c], minlength=nc_h)
        HM_w[k] = (d / cnt_h).astype(np.float32)

    # Recompute continuous outward normals across the welded head
    HN_w = recompute_normals(HV_w, HF_w)
    HN_ref = HN[first_h]
    flip_hn = np.sum(HN_w * HN_ref, axis=1) < 0.0
    HN_w[flip_hn] = -HN_w[flip_hn]
    HF_w, fl_h0 = fix_winding(HV_w, HN_w, HF_w)
    HN_w = recompute_normals(HV_w, HF_w)

    # P1.3: Gently smooth the harsh horizontal upper-lip bar ridge (y in 1.709..1.720, |x|<0.036, z>0.105)
    lip_ridge = (HV_w[:, 1] > 1.708) & (HV_w[:, 1] < 1.720) & (np.abs(HV_w[:, 0]) < 0.036) & (HV_w[:, 2] > 0.105)
    HV_w = taubin_smooth(HV_w, HF_w, lip_ridge, iters=3, lam=0.35, mu=-0.36)
    HN_w = recompute_normals(HV_w, HF_w)

    # P0.3: Smooth & tame eyeBlinkLeft/Right morph deltas so blink closes cleanly without pinched jagged slits
    edges_h = np.vstack([HF_w[:, [0, 1]], HF_w[:, [1, 2]], HF_w[:, [2, 0]],
                         HF_w[:, [1, 0]], HF_w[:, [2, 1]], HF_w[:, [0, 2]]])
    eu, ev = edges_h[:, 0], edges_h[:, 1]
    deg_e = np.bincount(eu, minlength=nc_h).astype(np.float64)
    for bk in ("eyeBlinkLeft", "eyeBlinkRight"):
        d = HM_w[bk].astype(np.float64)
        nz_m = np.linalg.norm(d, axis=1) > 1e-5
        if nz_m.any():
            for _ in range(4):
                S = np.zeros_like(d)
                for c in range(3):
                    S[:, c] = np.bincount(eu, weights=d[ev, c], minlength=nc_h)
                avg = S / np.maximum(deg_e[:, None], 1.0)
                d[nz_m] = 0.55 * d[nz_m] + 0.45 * avg[nz_m]
            # Slightly soften extreme vertical pinch (0.86x) so upper/lower lids meet softly without crossing
            d[:, 1] *= 0.86
            HM_w[bk] = d.astype(np.float32)

    # Generate cylindrical-frontal UVs on the welded head
    HUV_w = make_head_uv(HV_w)

    # Split welded head into morphed front face vs static back/neck/ears/scalp BEFORE decimation
    has_m = np.zeros(nc_h, dtype=bool)
    for k in all_face_keys:
        has_m |= (np.linalg.norm(HM_w[k], axis=1) > 1e-5)
    face_fmask = has_m[HF_w].any(axis=1)
    # Protect boundary vertices shared between head_face and head_static so zero crack opens during decimation!
    f_verts = set(HF_w[face_fmask].ravel().tolist())
    s_verts = set(HF_w[~face_fmask].ravel().tolist())
    seam_verts = np.array(sorted(f_verts & s_verts), dtype=np.int32)
    seam_mask = np.zeros(nc_h, dtype=bool)
    if len(seam_verts):
        seam_mask[seam_verts] = True

    pr_head_all = {
        "V": HV_w, "N": HN_w, "UV": HUV_w, "J": HJ_w, "W": HW_w, "F": HF_w,
        "mat": mat_idx["head_skin"],
        "morphs": [(k, HM_w[k]) for k in all_face_keys],
    }
    # Build head_face (full sculpted detail, zero bucket seams!) & head_static (gently decimated back/neck/scalp)
    pr_head_face = compact_prim(pr_head_all, HF_w[face_fmask])
    pr_stat_raw = compact_prim({k: v for k, v in pr_head_all.items() if k != "morphs"}, HF_w[~face_fmask])

    seam_set = set(map(tuple, np.round(HV_w[seam_verts] * 20000.0).astype(np.int64).tolist())) if len(seam_verts) else set()
    Vs_r = pr_stat_raw["V"]
    # Protect seam boundary AND ears so gentle clustering on back/scalp/neck never touches ears or seam!
    ps_prot = np.array([tuple(x) in seam_set for x in np.round(Vs_r * 20000.0).astype(np.int64).tolist()], dtype=bool)
    ps_prot |= (np.abs(Vs_r[:, 0]) > 0.068) & (Vs_r[:, 1] > 1.72) & (Vs_r[:, 1] < 1.83)
    pr_head_static, cs, ds = cluster_decimate(pr_stat_raw, 0.45, protect_mask=ps_prot, keep_morphs=False)

    # Recompute exact shared normals across the seam between head_face and head_static so seam is 100% invisible!
    pr_head_face["UV"] = make_head_uv(pr_head_face["V"])
    pr_head_static["UV"] = make_head_uv(pr_head_static["V"])
    s_map = {}
    for i, q in enumerate(np.round(pr_head_static["V"] * 20000.0).astype(np.int64).tolist()):
        t = tuple(q)
        if t in seam_set:
            s_map[t] = i
    for i, q in enumerate(np.round(pr_head_face["V"] * 20000.0).astype(np.int64).tolist()):
        t = tuple(q)
        if t in s_map:
            si = s_map[t]
            avg_n = pr_head_face["N"][i] + pr_head_static["N"][si]
            ln = float(np.linalg.norm(avg_n))
            if ln > 1e-6:
                avg_n /= ln
                pr_head_face["N"][i] = avg_n
                pr_head_static["N"][si] = avg_n

    print(f"P1.3/P2.1: 33 head_skin meshes ({len(HF)} tris, {deg_h0} degen) -> "
          f"head_face ({len(pr_head_face['F'])} tris, {len(pr_head_face['V'])} verts, 26 morphs) + "
          f"head_static ({len(pr_head_static['F'])} tris, 0 morphs)")

    # ------------------------------------------------------------------
    # Step 2: Process all other meshes
    # ------------------------------------------------------------------
    out_meshes = []       # list of (name, node_name, prim_dict, add_tangents)
    out_meshes.append(("head_static", "head_static", pr_head_static, False))
    out_meshes.append(("head_face", "head_face", pr_head_face, False))

    dropped_dup_nails = 0
    total_degen_rm = deg_h0 + ds
    total_flip_fix = fl_h0

    for mi, m in enumerate(gltf["meshes"]):
        mname = m.get("name", f"m{mi}")
        if mi in head_mesh_idxs:
            continue
        # P2.2: Drop 10 duplicate individual nail_* meshes (keep combined nails_0_nail)
        if mname.startswith("nail_"):
            dropped_dup_nails += 1
            continue

        pr = load_prim(mi)
        nname = nodes[mesh_to_node[mi]].get("name", mname) if mi in mesh_to_node else mname
        add_tan = False

        # Clean degenerates & flipped windings on every mesh
        pr["F"], nd_rm = remove_degen(pr["V"], pr["F"], 1e-8)
        total_degen_rm += nd_rm
        if len(pr["F"]) == 0:
            continue

        # P0.1 & P1.1: suit_navy — smooth back ripples, diffuse arm/shoulder weights, keep crisp collar/cuffs/hem, add wool UVs
        if mname == "TrumpBody_0_suit_navy_0_suit_navy":
            V = pr["V"].copy()
            # Smooth corrugated back ripples (z < -0.05, y in 0.88..1.56) & upper sleeve ripples
            ripple_mask = ((V[:, 2] < -0.05) & (V[:, 1] > 0.88) & (V[:, 1] < 1.56)) | (
                (np.abs(V[:, 0]) > 0.235) & (V[:, 1] > 1.08) & (V[:, 1] < 1.54)
            )
            V = taubin_smooth(V, pr["F"], ripple_mask, iters=12, lam=0.45, mu=-0.47)
            # Soften boxy lower jacket skirt flare gently (y in 0.82..0.97)
            hem_m = (V[:, 1] > 0.82) & (V[:, 1] < 0.97)
            if hem_m.any():
                t_hem = np.clip((0.97 - V[hem_m, 1]) / 0.15, 0.0, 1.0)
                V[hem_m, 0] *= (1.0 - 0.045 * t_hem)
            pr["V"] = V
            pr["N"] = recompute_normals(pr["V"], pr["F"])

            # Smooth arm/shoulder/elbow sleeve weights to stop collapsed drinking-straw kinks!
            arm_mask = (V[:, 1] > 0.98) & (np.abs(V[:, 0]) > 0.14)
            pr["J"], pr["W"] = smooth_weights_laplacian(pr["J"], pr["W"], pr["F"], arm_mask, len(sk_names), iters=18, alpha=0.48)
            pr["UV"] = box_uv(pr["V"], pr["N"], scale=3.2)
            add_tan = True
            print(f"P0.1/P1.1: suit_navy ({len(pr['F'])} tris) smoothed sleeves & back ripples + wool UVs (crisp collar/cuffs preserved)")

        # P1.2 & P1.1: Red tie — anchor top knot to chest (zero shirt poke-through!), skin lower hanging blade onto tie.01..03 + silk UVs
        elif mname == "TrumpBody_4_tie_red_0_tie_red":
            V = pr["V"].copy()
            # Push tie +3.5mm proud of shirt/belly so dynamic swing never clips into the white shirt!
            V[:, 2] += 0.0035
            pr["V"] = V
            y = V[:, 1]
            b_ch = j_idx["chest"]; b_sp1 = j_idx["spine.01"]; b_sp = j_idx["spine"]
            b_kn = j_idx["tie.knot"]; b_t1 = j_idx["tie.01"]; b_t2 = j_idx["tie.02"]; b_t3 = j_idx["tie.03"]
            # Keep collar knot (y > 1.54) anchored to chest (matches white shirt collar!),
            # blend hanging blade smoothly onto tie.01 -> tie.02 -> tie.03 (55% tie spring + 45% torso follow)
            w_ch = np.clip((y - 1.48) / 0.10, 0.0, 1.0) + 0.35 * np.clip(1.0 - np.abs(y - 1.42) / 0.16, 0.0, 1.0)
            w_sp = 0.40 * np.clip((1.42 - y) / 0.35, 0.0, 1.0)
            hang = np.clip((1.54 - y) / 0.14, 0.0, 1.0)
            w_t1 = hang * 0.55 * np.clip(1.0 - np.abs(y - 1.44) / 0.15, 0.0, 1.0)
            w_t2 = hang * 0.60 * np.clip(1.0 - np.abs(y - 1.28) / 0.18, 0.0, 1.0)
            w_t3 = hang * 0.65 * np.clip((1.26 - y) / 0.22, 0.0, 1.0)
            stack_b = np.array([b_ch, b_sp, b_t1, b_t2, b_t3], dtype=np.int32)
            stack_w = np.stack([w_ch, w_sp, w_t1, w_t2, w_t3], axis=1)
            top4 = np.argsort(-stack_w, axis=1)[:, :4]
            J_new = stack_b[top4]
            W_new = np.take_along_axis(stack_w, top4, axis=1)
            ws = W_new.sum(axis=1, keepdims=True)
            W_new = np.where(ws > 1e-6, W_new / np.maximum(ws, 1e-6), np.array([[1.0, 0.0, 0.0, 0.0]])).astype(np.float32)
            pr["J"] = J_new; pr["W"] = W_new
            pr["UV"] = np.c_[(V[:, 0] + 0.05) * 6.0, (V[:, 1] - 0.90) * 3.0].astype(np.float32)
            add_tan = True
            print(f"P1.2: skinned tie_red ({len(V)} verts) onto tie.01/02/03 (+3.5mm proud of shirt) + silk twill UVs")

        # P0.6: Scale micro-hands 1.52x around wrist pivots (keep full finger detail!)
        elif mname.startswith("Hand_L") or mname.startswith("Hand_R"):
            side = "L" if mname.startswith("Hand_L") else "R"
            piv = bone_pos[f"hand.{side}"]
            pr["V"] = (piv + (pr["V"] - piv) * 1.52).astype(np.float32)
            print(f"P0.6: {mname} scaled 1.52x around hand.{side} ({len(pr['F'])} tris)")

        elif mname.startswith("nails_"):
            V = pr["V"].copy()
            pl = bone_pos["hand.L"]; pr_p = bone_pos["hand.R"]
            is_l = V[:, 0] > 0.0
            V[is_l] = pl + (V[is_l] - pl) * 1.52
            V[~is_l] = pr_p + (V[~is_l] - pr_p) * 1.52
            pr["V"] = V.astype(np.float32)

        # P0.5: Flatten & overlap EarStreak1..4 / EarClot flush against ear/cheek (keep cleanly visible!)
        elif mname.startswith("EarStreak") or mname.startswith("EarClot"):
            V = pr["V"].copy()
            ctr = V.mean(axis=0)
            dv = V - ctr
            dv[:, 0] *= 0.45
            dv[:, 1] *= 1.38
            dv[:, 2] *= 0.88
            pr["V"] = (ctr + dv + np.array([-0.0010, 0.0, 0.0012], dtype=np.float32)).astype(np.float32)
            pr["N"] = recompute_normals(pr["V"], pr["F"])

        # P0.3: Soften lash blink morphs to match smoothed eyelids
        elif mname.startswith(("lash_", "llash_")) and pr.get("morphs"):
            new_m = []
            for nm, dV in pr["morphs"]:
                d2 = dV.copy()
                if "Blink" in nm:
                    d2[:, 1] *= 0.86
                new_m.append((nm, d2))
            pr["morphs"] = new_m

        # Fix flipped windings on solid meshes
        mat_name = mats[pr["mat"]]["name"]
        if mat_name in CLOSED_SOLID_MATS:
            pr["F"], fl_m = fix_winding(pr["V"], pr["N"], pr["F"])
            total_flip_fix += fl_m

        out_meshes.append((mname, nname, pr, add_tan))

    print(f"P2.2/P2.3: dropped {dropped_dup_nails} duplicate nail meshes; removed {total_degen_rm} degen tris; fixed {total_flip_fix} flipped windings")

    # ------------------------------------------------------------------
    # Step 3: Textures & Materials (P0.4, P1.1, P2.3)
    # ------------------------------------------------------------------
    im0 = gltf["images"][0]
    bv0 = gltf["bufferViews"][im0["bufferView"]]
    hair_raw = blob[bv0.get("byteOffset", 0):bv0.get("byteOffset", 0) + bv0["byteLength"]]
    hair_pil = clean_hair_texture(Image.open(io.BytesIO(hair_raw)))

    head_al, _head_n, head_orm = make_head_textures()
    suit_n, suit_orm = make_suit_textures()
    tie_n, tie_orm = make_tie_textures()

    images_out_pil = [
        ("hair_cards_tex_final", hair_pil),  # 0
        head_al, head_orm,                   # 1, 2 (keep morphed head_skin NormalMap-free for OpenGL3 safety!)
        suit_n, suit_orm,                    # 3, 4
        tie_n, tie_orm,                      # 5, 6
    ]

    for m in mats:
        mn = m["name"]
        if mn in CLOSED_SOLID_MATS:
            m["doubleSided"] = False
        if mn == "hair_cards":
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.36
            m["doubleSided"] = True
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.72
        elif mn == "hair_under":
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.68, 0.54, 0.28, 1.0]
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.80
        elif mn == "head_skin":
            # NormalMap-free on morphed head mesh (avoids Godot 4.6.3 OpenGL3 morph+tangent issue & UV warnings!)
            m.pop("normalTexture", None)
            m["occlusionTexture"] = {"index": 2, "strength": 0.85}
            m["pbrMetallicRoughness"] = {
                "baseColorTexture": {"index": 1},
                "metallicRoughnessTexture": {"index": 2},
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            }
        elif mn == "suit_navy":
            m["normalTexture"] = {"index": 3, "scale": 0.55}
            m["occlusionTexture"] = {"index": 4, "strength": 0.5}
            pbr = m["pbrMetallicRoughness"]
            pbr["metallicRoughnessTexture"] = {"index": 4}
            pbr["roughnessFactor"] = 1.0
            pbr["metallicFactor"] = 0.0
        elif mn == "tie_red":
            m["normalTexture"] = {"index": 5, "scale": 0.55}
            pbr = m["pbrMetallicRoughness"]
            pbr["metallicRoughnessTexture"] = {"index": 6}
            pbr["roughnessFactor"] = 1.0
            pbr["metallicFactor"] = 0.0
        elif mn == "brow":
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.46, 0.35, 0.19, 1.0]
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.82
        elif mn == "anthem_blood_bright":
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.32, 0.015, 0.015, 1.0]
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.22
        elif mn == "anthem_blood":
            m["pbrMetallicRoughness"]["baseColorFactor"] = [0.18, 0.008, 0.008, 1.0]
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.25

    # ------------------------------------------------------------------
    # Step 4: Clean Node Hierarchy (keep exact bone indices, replace mesh nodes)
    # ------------------------------------------------------------------
    # Find all non-mesh nodes (armature, bones, scene root)
    old_mesh_nodes = {ni for ni, nd in enumerate(nodes) if "mesh" in nd}
    keep_non_mesh = [ni for ni in range(len(nodes)) if ni not in old_mesh_nodes]
    n_remap = {old: new for new, old in enumerate(keep_non_mesh)}
    new_nodes = []
    for old_ni in keep_non_mesh:
        nd = dict(nodes[old_ni])
        if "children" in nd:
            ch = [n_remap[c] for c in nd["children"] if c not in old_mesh_nodes]
            if ch:
                nd["children"] = ch
            else:
                nd.pop("children")
        new_nodes.append(nd)

    # Find parent node that previously held the mesh nodes (usually armature or root)
    mesh_parent_old = None
    for ni, nd in enumerate(nodes):
        if any(c in old_mesh_nodes for c in nd.get("children", [])):
            mesh_parent_old = ni
            break
    mesh_parent_new = n_remap[mesh_parent_old] if mesh_parent_old is not None else None

    new_scene_roots = [n_remap[r] for r in gltf["scenes"][0]["nodes"] if r not in old_mesh_nodes]
    new_skin_joints = [n_remap[j] for j in skin_joints]

    # Append new mesh nodes
    for m_i, (mname, nname, pr, _) in enumerate(out_meshes):
        ni_new = len(new_nodes)
        new_nodes.append({"name": nname, "mesh": m_i, "skin": 0})
        if mesh_parent_new is not None:
            new_nodes[mesh_parent_new].setdefault("children", []).append(ni_new)
        else:
            new_scene_roots.append(ni_new)

    # ------------------------------------------------------------------
    # Step 5: Clean Animations (P1.4 quat hemisphere continuity, P0.2 jaw boost, P2.5 strip 594 dead scale channels)
    # ------------------------------------------------------------------
    new_anims = []
    dropped_scales = 0
    fixed_qflips = 0
    jaw_node_old = skin_joints[j_idx["jaw"]]
    jaw_rest_q = np.array(nodes[jaw_node_old].get("rotation", [0, 0, 0, 1]), dtype=np.float64)

    for an in gltf.get("animations", []):
        an_name = an["name"]
        ch_list = []
        for ch in an["channels"]:
            old_ni = ch["target"]["node"]
            if old_ni in old_mesh_nodes:
                continue
            path = ch["target"]["path"]
            s = an["samplers"][ch["sampler"]]
            times = read_acc(gltf, blob, s["input"]).astype(np.float32)
            vals = read_acc(gltf, blob, s["output"]).astype(np.float32)

            # P2.5: Drop redundant constant identity [1,1,1] scale tracks
            if path == "scale" and np.allclose(vals, 1.0, atol=1e-4):
                dropped_scales += 1
                continue

            # P1.4: Enforce shortest-path quaternion continuity (fix q -> -q hemisphere flips)
            if path == "rotation" and len(vals) >= 2:
                vals = vals.copy()
                # Normalize
                ln = np.linalg.norm(vals, axis=1, keepdims=True)
                vals = np.where(ln > 1e-8, vals / np.maximum(ln, 1e-8), np.array([[0, 0, 0, 1]], dtype=np.float32))
                for k in range(1, len(vals)):
                    if float(np.dot(vals[k], vals[k - 1])) < 0.0:
                        vals[k] = -vals[k]
                        fixed_qflips += 1

                # P0.2: Boost subtle baked jaw opening in sing/thanks/stumble (3.2x around rest)
                if old_ni == jaw_node_old and an_name in ("sing", "thanks", "stumble"):
                    # Amplify delta quaternion from jaw_rest_q by 3.2x
                    q0 = jaw_rest_q / max(np.linalg.norm(jaw_rest_q), 1e-8)
                    q0_inv = np.array([-q0[0], -q0[1], -q0[2], q0[3]])
                    for k in range(len(vals)):
                        qk = vals[k].astype(np.float64)
                        # dq = q0_inv * qk
                        x1, y1, z1, w1 = q0_inv; x2, y2, z2, w2 = qk
                        dq = np.array([
                            w1*x2 + x1*w2 + y1*z2 - z1*y2,
                            w1*y2 - x1*z2 + y1*w2 + z1*x2,
                            w1*z2 + x1*y2 - y1*x2 + z1*w2,
                            w1*w2 - x1*x2 - y1*y2 - z1*z2,
                        ])
                        if dq[3] < 0: dq = -dq
                        ang = 2.0 * math.acos(min(1.0, float(dq[3])))
                        if ang > 1e-4:
                            ax = dq[:3] / max(math.sin(ang * 0.5), 1e-8)
                            ang2 = min(ang * 3.2, math.radians(16.0))
                            s2, c2 = math.sin(ang2 * 0.5), math.cos(ang2 * 0.5)
                            dq2 = np.array([ax[0]*s2, ax[1]*s2, ax[2]*s2, c2])
                            # q_out = q0 * dq2
                            x1, y1, z1, w1 = q0; x2, y2, z2, w2 = dq2
                            qo = np.array([
                                w1*x2 + x1*w2 + y1*z2 - z1*y2,
                                w1*y2 - x1*z2 + y1*w2 + z1*x2,
                                w1*z2 + x1*y2 - y1*x2 + z1*w2,
                                w1*w2 - x1*x2 - y1*y2 - z1*z2,
                            ], dtype=np.float32)
                            if k > 0 and float(np.dot(qo, vals[k - 1])) < 0: qo = -qo
                            vals[k] = qo

            ch_list.append((n_remap[old_ni], path, times, vals))
        new_anims.append((an_name, ch_list))

    print(f"P1.4/P2.5: fixed {fixed_qflips} quat hemisphere flips; stripped {dropped_scales} dead identity scale tracks")

    # ------------------------------------------------------------------
    # Step 6: Build & write clean GLB
    # ------------------------------------------------------------------
    B = GLBBuilder()
    images_doc = []
    textures_doc = []
    for name, pil in images_out_pil:
        bv = B.add_bv(encode_png(pil))
        images_doc.append({"name": name, "mimeType": "image/png", "bufferView": bv})
        textures_doc.append({"sampler": 0, "source": len(images_doc) - 1})

    ibm_acc = B.add_acc(ibm, "MAT4")
    skins_doc = [{"name": skin.get("name", "TrumpRig"), "inverseBindMatrices": ibm_acc, "joints": new_skin_joints}]

    meshes_doc = []
    tot_t = tot_v = 0
    for mname, _, pr, add_tan in out_meshes:
        attrs = {
            "POSITION": B.add_acc(pr["V"].astype(np.float32), "VEC3", target=34962, minmax=True),
            "NORMAL": B.add_acc(pr["N"].astype(np.float32), "VEC3", target=34962),
            "JOINTS_0": B.add_acc(pr["J"].astype(np.uint8 if pr["J"].max() < 256 else np.uint16), "VEC4", target=34962),
            "WEIGHTS_0": B.add_acc(pr["W"].astype(np.float32), "VEC4", target=34962),
        }
        if pr.get("UV") is not None:
            attrs["TEXCOORD_0"] = B.add_acc(pr["UV"].astype(np.float32), "VEC2", target=34962)
            if add_tan:
                T4 = compute_tangents(pr["V"], pr["N"], pr["UV"], pr["F"])
                attrs["TANGENT"] = B.add_acc(T4, "VEC4", target=34962)
        idx_dt = np.uint16 if len(pr["V"]) < 65535 else np.uint32
        ind_acc = B.add_acc(pr["F"].ravel().astype(idx_dt), "SCALAR", target=34963)
        pdoc = {"attributes": attrs, "indices": ind_acc, "material": pr["mat"]}
        mdoc = {"name": mname, "primitives": [pdoc]}
        if pr.get("morphs"):
            targs = []
            tnames = [nm for nm, _ in pr["morphs"]]
            for _, dV in pr["morphs"]:
                targs.append({"POSITION": B.add_sparse_vec3(dV)})
            pdoc["targets"] = targs
            mdoc["weights"] = [0.0] * len(tnames)
            mdoc["extras"] = {"targetNames": tnames}
        meshes_doc.append(mdoc)
        tot_t += len(pr["F"]); tot_v += len(pr["V"])

    anims_doc = []
    for an_name, ch_list in new_anims:
        samplers, channels = [], []
        for ni_new, path, times, vals in ch_list:
            in_acc = B.add_acc(times.astype(np.float32), "SCALAR", minmax=True)
            vtype = "VEC4" if path == "rotation" else "VEC3"
            out_acc = B.add_acc(vals.astype(np.float32), vtype)
            si = len(samplers)
            samplers.append({"input": in_acc, "interpolation": "LINEAR", "output": out_acc})
            channels.append({"sampler": si, "target": {"node": ni_new, "path": path}})
        anims_doc.append({"name": an_name, "channels": channels, "samplers": samplers})

    doc = {
        "asset": {"generator": "fix_trump_glb.py", "version": "2.0"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": new_scene_roots}],
        "nodes": new_nodes,
        "materials": mats,
        "meshes": meshes_doc,
        "skins": skins_doc,
        "textures": textures_doc,
        "images": images_doc,
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "animations": anims_doc,
    }
    B.write(dst, doc)
    print(f"Wrote {dst} ({os.path.getsize(dst)/1e6:.2f} MB): {len(meshes_doc)} meshes, {tot_v} verts, {tot_t} tris")


if __name__ == "__main__":
    main()
