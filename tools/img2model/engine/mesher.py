"""Stage 4: Watertight Surface Extraction, SDF Newton Projection & Zero-Shrinkage Smoothing.

100% custom NumPy implementation (zero external meshing libraries):
- Kuhn 6-tetrahedra Marching Tetrahedra on the continuous 3D SDF (watertight, manifold,
  zero ambiguous faces, exact shared-edge vertex deduplication).
- Outward normal orientation verified directly against SDF gradient ∇F.
- 2-step damped Newton projection onto F(p) = 0 to eliminate voxel stair-stepping while
  keeping crisp features (cat ears, hair spikes, props).
- Connected-component speckle pruning + zero-shrinkage Taubin smoothing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

from .sdf_engine import SDFVolume


@dataclass
class MeshData:
    verts: np.ndarray    # (V, 3) float32
    faces: np.ndarray    # (F, 3) int32
    normals: np.ndarray  # (V, 3) float32 unit vertex normals


# 6 positively-oriented Kuhn tetrahedra decomposing a unit cube along main diagonal (0,0,0)->(1,1,1)
# Corner indices: c = dx + 2*dy + 4*dz
#   0:(0,0,0) 1:(1,0,0) 2:(0,1,0) 3:(1,1,0) 4:(0,0,1) 5:(1,0,1) 6:(0,1,1) 7:(1,1,1)
KUHN_TETS = (
    (0, 1, 3, 7),
    (0, 3, 2, 7),
    (0, 2, 6, 7),
    (0, 6, 4, 7),
    (0, 4, 5, 7),
    (0, 5, 1, 7),
)

CORNER_OFFSETS = np.array(
    [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0],
     [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]],
    dtype=np.int32,
)


def _trilinear_sdf_and_grad(vol: SDFVolume, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate SDF F(p) and analytical trilinear gradient ∇F(p) at arbitrary world points."""
    F = vol.sdf
    nx, ny, nz = F.shape
    g = (pts - vol.origin[None, :]) / vol.step
    gx = np.clip(g[:, 0], 0.0, nx - 1.0001)
    gy = np.clip(g[:, 1], 0.0, ny - 1.0001)
    gz = np.clip(g[:, 2], 0.0, nz - 1.0001)
    ix = gx.astype(np.int32)
    iy = gy.astype(np.int32)
    iz = gz.astype(np.int32)
    fx = (gx - ix).astype(np.float32)
    fy = (gy - iy).astype(np.float32)
    fz = (gz - iz).astype(np.float32)

    c000 = F[ix, iy, iz]
    c100 = F[ix + 1, iy, iz]
    c010 = F[ix, iy + 1, iz]
    c110 = F[ix + 1, iy + 1, iz]
    c001 = F[ix, iy, iz + 1]
    c101 = F[ix + 1, iy, iz + 1]
    c011 = F[ix, iy + 1, iz + 1]
    c111 = F[ix + 1, iy + 1, iz + 1]

    ox, oy, oz = 1.0 - fx, 1.0 - fy, 1.0 - fz
    val = (
        c000 * ox * oy * oz + c100 * fx * oy * oz +
        c010 * ox * fy * oz + c110 * fx * fy * oz +
        c001 * ox * oy * fz + c101 * fx * oy * fz +
        c011 * ox * fy * fz + c111 * fx * fy * fz
    )
    inv_s = 1.0 / vol.step
    dfx = (
        (c100 - c000) * oy * oz + (c110 - c010) * fy * oz +
        (c101 - c001) * oy * fz + (c111 - c011) * fy * fz
    ) * inv_s
    dfy = (
        (c010 - c000) * ox * oz + (c110 - c100) * fx * oz +
        (c011 - c001) * ox * fz + (c111 - c101) * fx * fz
    ) * inv_s
    dfz = (
        (c001 - c000) * ox * oy + (c101 - c100) * fx * oy +
        (c011 - c010) * ox * fy + (c111 - c110) * fx * fy
    ) * inv_s
    return val.astype(np.float32), np.stack([dfx, dfy, dfz], axis=1).astype(np.float32)


def compute_vertex_normals(verts: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Area-weighted smooth vertex normals."""
    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts, dtype=np.float32)
    np.add.at(vn, faces[:, 0], fn)
    np.add.at(vn, faces[:, 1], fn)
    np.add.at(vn, faces[:, 2], fn)
    nlen = np.linalg.norm(vn, axis=1, keepdims=True)
    return (vn / np.maximum(nlen, 1e-8)).astype(np.float32)


def _prune_tiny_components(verts: np.ndarray, faces: np.ndarray, min_frac: float = 0.015) -> tuple[np.ndarray, np.ndarray]:
    """Keep all mesh components with >= min_frac of the largest component's face count."""
    if len(faces) == 0:
        return verts, faces
    nv = len(verts)
    rows = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    cols = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    adj = csr_matrix((np.ones(len(rows), dtype=np.int8), (rows, cols)), shape=(nv, nv))
    n_comp, labels = connected_components(adj, directed=False)
    if n_comp <= 1:
        return verts, faces
    f_comp = labels[faces[:, 0]]
    counts = np.bincount(f_comp, minlength=n_comp)
    keep_c = counts >= max(12, int(counts.max() * min_frac))
    f_mask = keep_c[f_comp]
    faces = faces[f_mask]
    # Compact unused vertices
    used, inv = np.unique(faces.ravel(), return_inverse=True)
    return verts[used], inv.reshape(-1, 3).astype(np.int32)


def taubin_smooth(verts: np.ndarray, faces: np.ndarray, iters: int = 6, lam: float = 0.42, mu: float = -0.44) -> np.ndarray:
    """Zero-shrinkage Taubin smoothing (alternating shrink/inflate Laplacian passes)."""
    if iters <= 0 or len(faces) == 0:
        return verts
    nv = len(verts)
    e0 = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
    e1 = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
    deg = np.bincount(e0, minlength=nv).astype(np.float32)
    inv_deg = 1.0 / np.maximum(deg, 1.0)[:, None]

    V = verts.astype(np.float32, copy=True)
    for _ in range(iters):
        for w in (lam, mu):
            acc = np.zeros_like(V)
            np.add.at(acc, e0, V[e1])
            avg = acc * inv_deg
            V = V + w * (avg - V)
    return V


def extract_mesh(vol: SDFVolume, taubin_iters: int = 6, newton_steps: int = 2) -> MeshData:
    """Extract a clean, watertight, outward-oriented triangle mesh from the zero isosurface F = 0."""
    F = vol.sdf
    nx, ny, nz = F.shape
    # Identify active cubes (containing both negative and non-negative corners)
    c_vals = [
        F[ox:nx - 1 + ox, oy:ny - 1 + oy, oz:nz - 1 + oz]
        for ox, oy, oz in CORNER_OFFSETS
    ]
    c_stack = np.stack(c_vals, axis=-1)  # (nx-1, ny-1, nz-1, 8)
    inside_any = (c_stack < 0.0).any(axis=-1)
    outside_any = (c_stack >= 0.0).any(axis=-1)
    active = inside_any & outside_any
    ci, cj, ck = np.nonzero(active)
    if len(ci) == 0:
        raise SystemExit("mesher: SDF has no zero crossing (empty volume)")

    vals_act = c_stack[ci, cj, ck]  # (M, 8)
    base_ijk = np.stack([ci, cj, ck], axis=1).astype(np.int64)  # (M, 3)

    stride_x = np.int64(ny * nz)
    stride_y = np.int64(nz)
    n_grid_pts = np.int64(nx) * np.int64(ny) * np.int64(nz)

    tri_p0_list: list[np.ndarray] = []
    tri_p1_list: list[np.ndarray] = []
    tri_p2_list: list[np.ndarray] = []
    tri_k0_list: list[np.ndarray] = []
    tri_k1_list: list[np.ndarray] = []
    tri_k2_list: list[np.ndarray] = []

    def emit_edge(ijk_a, ijk_b, va, vb):
        """Interpolate zero crossing between grid corners a and b and compute canonical edge key."""
        t = np.clip(-va / np.where(np.abs(vb - va) > 1e-12, vb - va, 1e-12), 0.0, 1.0).astype(np.float32)
        pa = vol.origin[None, :] + ijk_a.astype(np.float32) * vol.step
        pb = vol.origin[None, :] + ijk_b.astype(np.float32) * vol.step
        pos = pa + (pb - pa) * t[:, None]
        ga = ijk_a[:, 0] * stride_x + ijk_a[:, 1] * stride_y + ijk_a[:, 2]
        gb = ijk_b[:, 0] * stride_x + ijk_b[:, 1] * stride_y + ijk_b[:, 2]
        lo = np.minimum(ga, gb)
        hi = np.maximum(ga, gb)
        key = lo * n_grid_pts + hi
        return pos, key

    # Process all 6 Kuhn tetrahedra vectorized across all active cubes
    for tet in KUHN_TETS:
        tv = vals_act[:, tet]  # (M, 4)
        tin = tv < 0.0
        cnt = tin.sum(axis=1)

        # Case 1 (1 inside, 3 outside) or Case 3 (3 inside, 1 outside): 1 triangle per tet
        for target_in in (1, 3):
            sel = np.nonzero(cnt == target_in)[0]
            if len(sel) == 0:
                continue
            sub_in = tin[sel]
            sub_v = tv[sel]
            sub_ijk = base_ijk[sel]
            # The lone vertex has boolean value (target_in == 1)
            lone_flag = (target_in == 1)
            # Sort local indices 0..3 so lone vertex is column 0, other 3 are columns 1,2,3
            is_lone = (sub_in == lone_flag)
            order = np.argsort(~is_lone, axis=1)  # lone at col 0
            r = np.arange(len(sel))
            i0 = order[:, 0]; i1 = order[:, 1]; i2 = order[:, 2]; i3 = order[:, 3]
            c_arr = np.array(tet, dtype=np.int32)
            ijk0 = sub_ijk + CORNER_OFFSETS[c_arr[i0]]
            ijk1 = sub_ijk + CORNER_OFFSETS[c_arr[i1]]
            ijk2 = sub_ijk + CORNER_OFFSETS[c_arr[i2]]
            ijk3 = sub_ijk + CORNER_OFFSETS[c_arr[i3]]
            v0 = sub_v[r, i0]; v1 = sub_v[r, i1]; v2 = sub_v[r, i2]; v3 = sub_v[r, i3]
            p0, k0 = emit_edge(ijk0, ijk1, v0, v1)
            p1, k1 = emit_edge(ijk0, ijk2, v0, v2)
            p2, k2 = emit_edge(ijk0, ijk3, v0, v3)
            tri_p0_list.append(p0); tri_p1_list.append(p1); tri_p2_list.append(p2)
            tri_k0_list.append(k0); tri_k1_list.append(k1); tri_k2_list.append(k2)

        # Case 2 (2 inside, 2 outside): 1 quad = 2 triangles per tet
        sel2 = np.nonzero(cnt == 2)[0]
        if len(sel2) > 0:
            sub_in = tin[sel2]
            sub_v = tv[sel2]
            sub_ijk = base_ijk[sel2]
            order = np.argsort(~sub_in, axis=1)  # cols 0,1 = inside; cols 2,3 = outside
            r = np.arange(len(sel2))
            ia = order[:, 0]; ib = order[:, 1]; ic = order[:, 2]; id_ = order[:, 3]
            c_arr = np.array(tet, dtype=np.int32)
            ijka = sub_ijk + CORNER_OFFSETS[c_arr[ia]]
            ijkb = sub_ijk + CORNER_OFFSETS[c_arr[ib]]
            ijkc = sub_ijk + CORNER_OFFSETS[c_arr[ic]]
            ijkd = sub_ijk + CORNER_OFFSETS[c_arr[id_]]
            va = sub_v[r, ia]; vb = sub_v[r, ib]; vc = sub_v[r, ic]; vd = sub_v[r, id_]
            # Quad corners in cyclic order: (a-c), (a-d), (b-d), (b-c)
            pac, kac = emit_edge(ijka, ijkc, va, vc)
            pad, kad = emit_edge(ijka, ijkd, va, vd)
            pbd, kbd = emit_edge(ijkb, ijkd, vb, vd)
            pbc, kbc = emit_edge(ijkb, ijkc, vb, vc)
            # Tri 1: (ac, ad, bd), Tri 2: (ac, bd, bc)
            tri_p0_list.append(pac); tri_p1_list.append(pad); tri_p2_list.append(pbd)
            tri_k0_list.append(kac); tri_k1_list.append(kad); tri_k2_list.append(kbd)
            tri_p0_list.append(pac); tri_p1_list.append(pbd); tri_p2_list.append(pbc)
            tri_k0_list.append(kac); tri_k1_list.append(kbd); tri_k2_list.append(kbc)

    if not tri_k0_list:
        raise SystemExit("mesher: no triangles emitted")

    p0 = np.concatenate(tri_p0_list, axis=0)
    p1 = np.concatenate(tri_p1_list, axis=0)
    p2 = np.concatenate(tri_p2_list, axis=0)
    k0 = np.concatenate(tri_k0_list, axis=0)
    k1 = np.concatenate(tri_k1_list, axis=0)
    k2 = np.concatenate(tri_k2_list, axis=0)

    all_keys = np.concatenate([k0, k1, k2], axis=0)
    all_pts = np.concatenate([p0, p1, p2], axis=0)
    _, first_idx, inv = np.unique(all_keys, return_index=True, return_inverse=True)
    verts = all_pts[first_idx].astype(np.float32)
    nt = len(k0)
    faces = np.stack([inv[:nt], inv[nt:2 * nt], inv[2 * nt:]], axis=1).astype(np.int32)

    # Drop degenerate zero-area triangles
    nondeg = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 2] != faces[:, 0])
    faces = faces[nondeg]

    # Enforce outward winding directly from SDF gradient ∇F at each triangle centroid
    centroids = (verts[faces[:, 0]] + verts[faces[:, 1]] + verts[faces[:, 2]]) * (1.0 / 3.0)
    _, grad_c = _trilinear_sdf_and_grad(vol, centroids)
    fn = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    flip = (fn * grad_c).sum(axis=1) < 0.0
    if flip.any():
        faces[flip] = faces[flip][:, [0, 2, 1]]

    # Remove tiny floating speckles
    verts, faces = _prune_tiny_components(verts, faces, min_frac=0.015)

    # Damped Newton projection onto exact continuous zero isosurface F(p) = 0
    for _ in range(newton_steps):
        fv, gv = _trilinear_sdf_and_grad(vol, verts)
        gn2 = (gv * gv).sum(axis=1, keepdims=True) + 1e-8
        disp = -0.65 * fv[:, None] * gv / gn2
        dmag = np.linalg.norm(disp, axis=1, keepdims=True)
        cap = 0.45 * vol.step
        disp = np.where(dmag > cap, disp * (cap / np.maximum(dmag, 1e-8)), disp)
        verts = (verts + disp).astype(np.float32)

    # Zero-shrinkage Taubin smoothing
    verts = taubin_smooth(verts, faces, iters=taubin_iters)

    # Snap once gently back toward exact F = 0 so silhouettes stay razor-accurate
    if newton_steps > 0:
        fv, gv = _trilinear_sdf_and_grad(vol, verts)
        gn2 = (gv * gv).sum(axis=1, keepdims=True) + 1e-8
        disp = -0.45 * fv[:, None] * gv / gn2
        dmag = np.linalg.norm(disp, axis=1, keepdims=True)
        cap = 0.30 * vol.step
        disp = np.where(dmag > cap, disp * (cap / np.maximum(dmag, 1e-8)), disp)
        verts = (verts + disp).astype(np.float32)

    # Shift base to Z=0 and center X=0 (matching build.py convention)
    mn = verts.min(axis=0)
    mx = verts.max(axis=0)
    verts[:, 0] -= 0.5 * (mn[0] + mx[0])
    verts[:, 2] -= mn[2]
    # Keep Y centered around 0
    verts[:, 1] -= 0.5 * (mn[1] + mx[1])

    vnorm = compute_vertex_normals(verts, faces)
    return MeshData(verts=verts, faces=faces, normals=vnorm)
