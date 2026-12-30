"""Hunyuan3D-2mini-Turbo ONNX Geometry Engine + 2048px Multi-View UV Photo Projector.

Runs 100% on CPU within ~2.5 GB peak RAM (sequentially loads/unloads each ONNX stage):
  1. DINOv2-Giant 518px int8 image encoder (`dinov2_giant_518_int8.onnx`, rev `27f59de2d0`)
  2. Hunyuan3D-2mini-Turbo 0.6B DiT (5-step flow matching, `dit_turbo.onnx`)
  3. ShapeVAE KV cache decoder (`vae_kv.onnx`)
  4. Our coarse-to-fine narrow-band 3D occupancy query (`44^3 -> 160^3`, `vae_query.onnx`)
  5. Our watertight Kuhn 6-tet mesher + Newton snap + Taubin smoothing (`mesher.py`)
  6. Automatic upright + front/side silhouette alignment (`_align_mesh_to_views`)
  7. Headless Blender decimation + zero-overlap Smart UV Project (`unwrap_smart.py`)
  8. Crisp 2048x2048 occlusion-aware multi-view UV photo projection (`texturer.py`)

Weights cached in `~/.cache/img2model/hunyuan2mini/` (never committed).
Note: Hunyuan3D-2.0 Community License (not granted in EU/UK/South Korea).
"""
from __future__ import annotations

import gc
import json
import os
import time
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image
from scipy import ndimage

from .mesher import MeshData, compute_vertex_normals, extract_mesh
from .sdf_engine import SDFVolume
from .texturer import bake_mesh_textures
from .views import ViewPanel, extract_views, save_views_debug

REPO_ID = "creador/hunyuan3d-2mini-turbo-onnx"
DINO518_REV = "27f59de2d0"
TURBO_SIGMAS = (0.0, 199.0 / 999.0, 399.0 / 999.0, 599.0 / 999.0, 799.0 / 999.0, 1.0)


def _cache_dir() -> Path:
    d = Path(os.environ.get("IMG2MODEL_CACHE", Path.home() / ".cache" / "img2model")) / "hunyuan2mini"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ensure_model(filename: str, revision: str | None = None) -> Path:
    from huggingface_hub import hf_hub_download

    cache = _cache_dir()
    p = cache / filename
    if not p.exists():
        hf_hub_download(REPO_ID, filename, revision=revision, local_dir=str(cache))
    return p


def _make_session(path: Path):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.enable_mem_pattern = False
    return ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])


def _prepare_white_input(view: ViewPanel, size: int = 518, fg_ratio: float = 0.85) -> np.ndarray:
    """Center isolated subject on pure white [1,1,1] canvas at fg_ratio -> [1, 3, H, W] float32 in [0, 1]."""
    h, w = view.mask.shape
    side = max(1, int(round(max(h, w) / fg_ratio)))
    canvas = np.ones((side, side, 3), dtype=np.float32)
    ox = (side - w) // 2
    oy = (side - h) // 2
    alpha = ndimage.gaussian_filter(view.mask.astype(np.float32), sigma=0.5)
    alpha = np.where(view.mask, np.maximum(alpha, 0.6), alpha * 0.4)
    comp = view.rgb * alpha[:, :, None] + 1.0 * (1.0 - alpha[:, :, None])
    canvas[oy:oy + h, ox:ox + w] = comp
    pil = Image.fromarray(np.clip(canvas * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")
    pil = pil.resize((size, size), Image.LANCZOS)
    arr = np.asarray(pil, dtype=np.float32) / 255.0
    return arr.transpose(2, 0, 1)[None, :, :, :].astype(np.float32)


def _raster_iou(vx: np.ndarray, vz: np.ndarray, ref_mask: np.ndarray, H_t: int = 96) -> float:
    rh, rw = ref_mask.shape
    z_min, z_max = float(vz.min()), float(vz.max())
    x_min, x_max = float(vx.min()), float(vx.max())
    zh = max(z_max - z_min, 1e-5)
    asp_r = rw / float(max(1, rh))
    W_t = max(16, int(round(H_t * asp_r)))
    r_small = np.asarray(
        Image.fromarray((ref_mask.astype(np.uint8) * 255)).resize((W_t, H_t), Image.NEAREST)
    ) > 127
    sc = (H_t - 1) / zh
    cx = 0.5 * (x_min + x_max)
    px = np.round((vx - cx) * sc + 0.5 * (W_t - 1)).astype(np.int32)
    pz = np.round((z_max - vz) * sc).astype(np.int32)
    valid = (px >= 0) & (px < W_t) & (pz >= 0) & (pz < H_t)
    m_proj = np.zeros((H_t, W_t), dtype=bool)
    m_proj[pz[valid], px[valid]] = True
    m_proj = ndimage.binary_dilation(m_proj, iterations=1)
    m_proj = ndimage.binary_fill_holes(m_proj)
    return float((m_proj & r_small).sum()) / float(max(1, (m_proj | r_small).sum()))


def _align_mesh_to_views(
    verts: np.ndarray,
    front: ViewPanel,
    side: ViewPanel | None = None,
    cond_role: str = "front",
) -> tuple[np.ndarray, str, float]:
    """Align raw Hunyuan3D-2mini coords to Blender (X right, -Y front, Z up).

    Hunyuan3D-2mini-Turbo always generates meshes upright (Y-up) facing the input conditioning camera (+Z -> Blender -Y).
    Constraining yaw by `cond_role` prevents 180-deg front/back flips on symmetric human silhouettes.
    """
    x, y, z = verts[:, 0], verts[:, 1], verts[:, 2]
    yup = np.stack([x, -z, y], axis=1).astype(np.float32)

    if cond_role == "front":
        ks = (0,)
    elif cond_role in ("side_r", "side_l"):
        ks = (1, 3)
    elif cond_role == "back":
        ks = (2,)
    else:
        ks = (0, 1, 2, 3)

    best_score = -1.0
    best_v = yup
    best_tag = "yup_0"
    best_fiou = 0.0

    for k in ks:
        ang = k * (np.pi * 0.5)
        ca, sa = float(np.cos(ang)), float(np.sin(ang))
        vx = yup[:, 0] * ca - yup[:, 1] * sa
        vy = yup[:, 0] * sa + yup[:, 1] * ca
        vz = yup[:, 2]
        cand = np.stack([vx, vy, vz], axis=1).astype(np.float32)

        fiou = _raster_iou(vx, vz, front.mask)
        score = fiou
        if side is not None:
            su = vy if side.role == "side_r" else -vy
            siou = _raster_iou(su, vz, side.mask)
            score = 0.60 * fiou + 0.40 * siou
        if score > best_score:
            best_score = score
            best_v = cand
            best_tag = f"yup_{k * 90}"
            best_fiou = fiou
    return best_v, best_tag, best_fiou


def _filter_views_for_projection(views: Sequence[ViewPanel]) -> list[ViewPanel]:
    """Keep clean orthogonal views for UV projection — avoid A-pose arm bleed and 3/4 ear/collar ghosting."""
    front = next((v for v in views if v.role == "front"), views[0])
    back = next((v for v in views if v.role == "back"), None)
    side = next((v for v in views if v.role in ("side_r", "side_l")), None)

    if back is not None and side is not None:
        f_asp = front.width_model / max(front.height_model, 1e-5)
        if f_asp < 0.78 and front.width_model > side.width_model * 1.65:
            return [front, back]
    # When clean orthogonal front + side both exist, drop perspective-tilted 3/4 views so they never
    # double-project mismatched ears, jawlines, or collars on top of the clean side profile!
    if side is not None:
        clean = [v for v in views if v.role not in ("three_quarter_r", "three_quarter_l")]
        if clean:
            return clean
    return list(views)


def reconstruct_hunyuan(
    image_path: Path,
    out_dir: Path,
    height: float = 1.0,
    name: str | None = None,
    panels_spec: str | None = None,
    fine_res: int = 192,
    coarse_res: int = 48,
    num_latents: int = 1536,
    steps: int = 5,
    guidance: float = 5.0,
    seed: int = 42,
    taubin_iters: int = 8,
    atlas_size: int = 2048,
    target_tris: int = 64000,
    tol: float = 0.10,
    grad: float = 0.045,
    bg_mode: str = "auto",
) -> dict:
    """Run Hunyuan3D-2mini-Turbo ONNX geometry + 2048px Multi-View UV Photo Projection."""
    t0 = time.time()
    out_dir = Path(out_dir)
    adir = out_dir / "analysis"
    rdir = out_dir / "recon"
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    # 1. Extract calibrated views from sheet
    views = extract_views(image_path, target_height=height, panels_spec=panels_spec, tol=tol, grad=grad, bg_mode=bg_mode)
    hero = next((v for v in views if v.role == "front"), views[0])
    side = next((v for v in views if v.role in ("side_r", "side_l")), None)
    save_views_debug(views, adir)
    (adir / "analysis.json").write_text(
        json.dumps({
            "source": str(image_path),
            "target_height": float(height),
            "width_model": round(hero.width_model, 4),
            "aspect": round(hero.width_model / max(hero.height_model, 1e-5), 4),
            "views": [{"role": v.role, "bbox_px": list(v.bbox_px), "width_model": round(v.width_model, 4)} for v in views],
        }, indent=1),
        encoding="utf-8",
    )

    # 2 & 3. DINOv2-Giant 518px + Hunyuan3D-2mini-Turbo 0.6B DiT (cached per out_dir so re-meshing is instant!)
    # For quadruped turnarounds, feed the wide side profile into DINOv2 so full body/4-legs/tail are visible;
    # _align_mesh_to_views automatically rotates the result to match front (-Y) and side (+X/-X).
    cond_view = side if (side is not None and side.width_model > hero.width_model * 1.38) else hero
    lat_cache_p = rdir / "latents.npy"
    t_enc = 0.0
    t_dit = 0.0
    if lat_cache_p.exists():
        latents = np.load(lat_cache_p).astype(np.float32)
        print(f"  [hy3d] reused cached latents {latents.shape}", flush=True)
    else:
        t1 = time.time()
        inp = _prepare_white_input(cond_view, size=518, fg_ratio=0.85)
        enc = _make_session(_ensure_model("dinov2_giant_518_int8.onnx", revision=DINO518_REV))
        enc_in = enc.get_inputs()[0].name
        cond = enc.run(None, {enc_in: inp})[0]
        del enc
        gc.collect()
        t_enc = time.time() - t1
        print(f"  [hy3d] dinov2_518 ({cond_view.role}) done in {t_enc:.1f}s cond={cond.shape}", flush=True)

        t2 = time.time()
        dit = _make_session(_ensure_model("dit_turbo.onnx"))
        dit_ins = {i.name: i.type for i in dit.get_inputs()}
        rng = np.random.default_rng(seed)
        x = rng.standard_normal((1, int(num_latents), 64)).astype(np.float32)
        sigmas = TURBO_SIGMAS if steps == 5 else np.linspace(0.0, 1.0, steps + 1, dtype=np.float32).tolist()
        g_arr = np.array([guidance], dtype=np.float32)
        cond_in_name = next((n for n in dit_ins if "cond" in n), list(dit_ins.keys())[2])
        cond_use = cond.astype(np.float16) if "float16" in dit_ins[cond_in_name] else cond.astype(np.float32)

        for si in range(len(sigmas) - 1):
            ts = time.time()
            s_cur = float(sigmas[si])
            s_nxt = float(sigmas[si + 1])
            feed = {}
            for nm, tp in dit_ins.items():
                if nm == cond_in_name:
                    feed[nm] = cond_use
                elif "guid" in nm:
                    feed[nm] = g_arr.astype(np.float16 if "float16" in tp else np.float32)
                elif nm in ("t", "timestep", "sigma"):
                    feed[nm] = np.array([s_cur], dtype=np.float16 if "float16" in tp else np.float32)
                else:
                    feed[nm] = x.astype(np.float16 if "float16" in tp else np.float32)
            v_pred = dit.run(None, feed)[0].astype(np.float32)
            x = x + (s_nxt - s_cur) * v_pred
            print(f"  [hy3d] dit step {si + 1}/{len(sigmas) - 1} ({time.time() - ts:.1f}s)", flush=True)
        latents = x
        np.save(lat_cache_p, latents)
        del dit, cond, cond_use
        gc.collect()
        t_dit = time.time() - t2

    # 4. ShapeVAE KV decode
    t3 = time.time()
    vae_kv = _make_session(_ensure_model("vae_kv.onnx"))
    kv_in = vae_kv.get_inputs()[0]
    lat_in = latents.astype(np.float16 if "float16" in kv_in.type else np.float32)
    kv_outs = vae_kv.run(None, {kv_in.name: lat_in})
    k_cache, v_cache = kv_outs[0], kv_outs[1]
    del vae_kv, latents
    gc.collect()
    t_kv = time.time() - t3
    print(f"  [hy3d] vae_kv done in {t_kv:.1f}s", flush=True)

    # 5. Coarse-to-fine narrow-band occupancy evaluation (`vae_query.onnx`)
    t4 = time.time()
    vae_q = _make_session(_ensure_model("vae_query.onnx"))
    q_ins = [i.name for i in vae_q.get_inputs()]

    def query_pts(pts: np.ndarray, chunk: int = 8192) -> np.ndarray:
        n = len(pts)
        out = np.empty(n, dtype=np.float32)
        for i0 in range(0, n, chunk):
            p = pts[i0:i0 + chunk][None, :, :].astype(np.float32)
            feed = {q_ins[0]: p, q_ins[1]: k_cache, q_ins[2]: v_cache}
            logits = vae_q.run(None, feed)[0].reshape(-1)
            out[i0:i0 + chunk] = logits
        return out

    R = 1.01
    c_lin = np.linspace(-R, R, coarse_res, dtype=np.float32)
    cX, cY, cZ = np.meshgrid(c_lin, c_lin, c_lin, indexing="ij")
    c_pts = np.stack([cX.ravel(), cY.ravel(), cZ.ravel()], axis=1)
    c_log = query_pts(c_pts, chunk=8192).reshape(coarse_res, coarse_res, coarse_res)
    print(f"  [hy3d] vae_query coarse {coarse_res}^3 done in {time.time() - t4:.1f}s (range [{c_log.min():.2f}, {c_log.max():.2f}])", flush=True)

    # Active surface narrow band strictly around zero crossing (c_log in ~[-1.1, +1.1], >0 inside)
    c_in = c_log >= 0.0
    c_band = ndimage.binary_dilation(c_in, iterations=1) & (~ndimage.binary_erosion(c_in, iterations=1))
    # Also include near-zero margin voxels (|c_log| < 0.25) so thin limbs/ears are never clipped
    c_band = c_band | (np.abs(c_log) < 0.25)
    zoom_f = fine_res / float(coarse_res)
    f_band = ndimage.zoom(c_band.astype(np.float32), zoom_f, order=0) > 0.5
    f_coarse = ndimage.zoom(c_log, zoom_f, order=1).astype(np.float32)
    f_band = f_band[:fine_res, :fine_res, :fine_res]
    f_coarse = f_coarse[:fine_res, :fine_res, :fine_res]

    f_lin = np.linspace(-R, R, fine_res, dtype=np.float32)
    step = float(f_lin[1] - f_lin[0])
    bi, bj, bk = np.nonzero(f_band)
    if len(bi) > 0:
        f_pts = np.stack([f_lin[bi], f_lin[bj], f_lin[bk]], axis=1)
        f_vals = query_pts(f_pts, chunk=8192)
        f_log = f_coarse.copy()
        f_log[bi, bj, bk] = f_vals
    else:
        f_log = f_coarse
    del vae_q, k_cache, v_cache
    gc.collect()
    t_eval = time.time() - t4
    print(f"  [hy3d] vae_query fine {fine_res}^3 ({len(bi)} pts, {100.0*float(f_band.mean()):.1f}%) done in {t_eval:.1f}s", flush=True)

    # Convert logits (positive inside, ~[-1, +1]) -> signed distance (negative inside)
    t5 = time.time()
    sdf_raw = (-f_log).astype(np.float32)
    sdf_scaled = np.tanh(sdf_raw * 2.0) * (3.0 * step)
    sdf_scaled = ndimage.gaussian_filter(sdf_scaled, sigma=0.65).astype(np.float32)

    origin = np.array([-R, -R, -R], dtype=np.float32)
    vol = SDFVolume(sdf=sdf_scaled, origin=origin, step=step, bbox_min=origin, bbox_max=-origin, mode_used="hunyuan2mini", meta={})
    mesh_raw = extract_mesh(vol, taubin_iters=taubin_iters, newton_steps=1, center_mesh=False)
    t_mesh = time.time() - t5

    # 6. Align to Blender (X right, -Y front, Z up) & normalize height = target_height, base Z = 0
    verts_b, align_tag, align_fiou = _align_mesh_to_views(mesh_raw.verts, hero, side, cond_role=cond_view.role)
    mn = verts_b.min(axis=0)
    mx = verts_b.max(axis=0)
    sc = float(height) / max(float(mx[2] - mn[2]), 1e-5)
    verts_b[:, 0] = (verts_b[:, 0] - 0.5 * (mn[0] + mx[0])) * sc
    verts_b[:, 1] = (verts_b[:, 1] - 0.5 * (mn[1] + mx[1])) * sc
    verts_b[:, 2] = (verts_b[:, 2] - mn[2]) * sc

    # 7. Zero-overlap Smart UV unwrap in Blender (after decimation!) + 2048px Multi-View UV Photo Projection!
    t6 = time.time()
    proj_views = _filter_views_for_projection(views)
    raw_npz = rdir / "mesh_raw.npz"
    unw_npz = rdir / "mesh_unwrapped.npz"
    np.savez_compressed(raw_npz, verts=verts_b.astype(np.float32), faces=mesh_raw.faces.astype(np.int32))

    used_smart_uv = False
    try:
        import shutil
        import subprocess
        from .texturer import bake_on_existing_uvs, build_pbr_maps

        blender_bin = os.environ.get("BLENDER") or shutil.which("blender") or shutil.which("blender.exe")
        if blender_bin:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PYENV", "_PYENV"))}
            if "PATH" in env:
                env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if "pyenv" not in p)
            unw_script = Path(__file__).resolve().parent / "unwrap_smart.py"
            p = subprocess.run(
                [blender_bin, "--background", "--python-exit-code", "1", "--python", str(unw_script),
                 "--", str(raw_npz), str(unw_npz), "--target-tris", str(int(target_tris))],
                capture_output=True, text=True, env=env,
            )
            if p.returncode == 0 and unw_npz.exists():
                ud = np.load(unw_npz)
                uv_verts = ud["verts"].astype(np.float32)
                uv_faces = ud["faces"].astype(np.int32)
                uv_loops = ud["loop_uv"].astype(np.float32)
                uv_norms = compute_vertex_normals(uv_verts, uv_faces)
                mesh_uv = MeshData(verts=uv_verts, faces=uv_faces, normals=uv_norms)
                tex = bake_on_existing_uvs(mesh_uv, uv_loops, proj_views, height=float(height), atlas_size=atlas_size)
                used_smart_uv = True
    except Exception as ex:
        print(f"  [hy3d] smart_uv fallback ({ex})", flush=True)

    if not used_smart_uv:
        from .texturer import build_pbr_maps
        vnorm = compute_vertex_normals(verts_b, mesh_raw.faces)
        mesh_aligned = MeshData(verts=verts_b, faces=mesh_raw.faces, normals=vnorm)
        tex = bake_mesh_textures(mesh_aligned, proj_views, height=float(height), atlas_size=atlas_size)
    bump_u8, rough_u8 = build_pbr_maps(tex.atlas)
    t_tex = time.time() - t6

    model_name = name or (image_path.stem + "_hy3d")
    Image.fromarray(tex.atlas, "RGB").save(rdir / "albedo.png")
    Image.fromarray(bump_u8, "L").save(rdir / "bump.png")
    Image.fromarray(rough_u8, "L").save(rdir / "rough.png")
    np.savez_compressed(
        rdir / "mesh.npz",
        verts=tex.verts.astype(np.float32),
        faces=tex.faces.astype(np.int32),
        normals=tex.normals.astype(np.float32),
        colors=tex.colors.astype(np.float32),
        loop_uv=tex.loop_uv.astype(np.float32),
    )
    spec = {
        "name": model_name,
        "height": float(height),
        "auto_normalize": True,
        "mesh_file": "mesh.npz",
        "texture": "albedo.png",
        "rough_texture": "rough.png",
        "bump_texture": "bump.png",
        "bump_strength": 0.055,
        "bump_distance": 0.0020,
        "recon_rough": 0.72,
        # Already cleanly decimated BEFORE Smart UV Project so build.py never needs to touch UV topology
        "target_tris": 0 if used_smart_uv else int(target_tris),
    }
    (rdir / "spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")

    size = verts_b.max(axis=0) - verts_b.min(axis=0)
    meta = {
        "engine": "Hunyuan3D-2mini-Turbo-ONNX+UVProj",
        "source": str(image_path),
        "align": align_tag,
        "align_front_iou": round(align_fiou, 4),
        "coarse_res": coarse_res,
        "fine_res": fine_res,
        "band_pct": round(100.0 * float(f_band.mean()), 1),
        "proj_views": [v.role for v in proj_views],
        "atlas_size": atlas_size,
        "verts": int(len(verts_b)),
        "tris": int(len(mesh_raw.faces)),
        "size_xyz": [round(float(s), 4) for s in size],
        "timings_s": {
            "dinov2": round(t_enc, 2),
            "dit_turbo": round(t_dit, 2),
            "vae_kv": round(t_kv, 2),
            "vae_query": round(t_eval, 2),
            "mesh": round(t_mesh, 2),
            "uv_bake": round(t_tex, 2),
            "total": round(time.time() - t0, 2),
        },
    }
    (rdir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(
        f"HY3D_OK {model_name}: align={align_tag} (fiou={align_fiou:.3f}) band={meta['band_pct']}% "
        f"views={meta['proj_views']} verts={meta['verts']} tris={meta['tris']} "
        f"size={size[0]:.2f}x{size[1]:.2f}x{size[2]:.2f} "
        f"(dino={t_enc:.1f}s dit={t_dit:.1f}s q={t_eval:.1f}s tex={t_tex:.1f}s tot={meta['timings_s']['total']:.1f}s)"
    )
    return meta
