#!/usr/bin/env python3
"""SculptSDF pipeline runner: image/sheet -> views -> cues -> 3D SDF -> mesh -> UV atlas -> spec.json.

Run directly:
  python3 tools/img2model/engine/pipeline.py IMAGE --out OUTDIR [--panels ...] [--grid 144]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

# Allow running either as `python -m tools.img2model.engine.pipeline` or directly as a script
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from engine import EngineConfig
    from engine.cues import extract_cues
    from engine.mesher import extract_mesh
    from engine.sdf_engine import solve_sdf
    from engine.texturer import bake_mesh_textures, save_atlas
    from engine.views import extract_views, save_views_debug
else:
    from . import EngineConfig
    from .cues import extract_cues
    from .mesher import extract_mesh
    from .sdf_engine import solve_sdf
    from .texturer import bake_mesh_textures, save_atlas
    from .views import extract_views, save_views_debug


def run_engine(
    image_path: Path,
    out_dir: Path,
    cfg: EngineConfig,
    name: str | None = None,
    panels_spec: str | None = None,
) -> dict:
    """Execute the complete SculptSDF 5-stage 3D reconstruction pipeline."""
    t0 = time.time()
    out_dir = Path(out_dir)
    adir = out_dir / "analysis"
    rdir = out_dir / "recon"
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    # Stage 1: Sheet parser & calibrated views
    t1 = time.time()
    views = extract_views(
        image_path,
        target_height=cfg.height,
        panels_spec=panels_spec,
        tol=cfg.tol,
        grad=cfg.grad,
        bg_mode=cfg.bg_mode,
    )
    save_views_debug(views, adir)
    t_views = time.time() - t1

    # Write minimal analysis.json compatible with compare.py
    front_v = next((v for v in views if v.role == "front"), views[0])
    analysis_info = {
        "source": str(image_path),
        "target_height": float(cfg.height),
        "width_model": round(front_v.width_model, 4),
        "aspect": round(front_v.width_model / max(front_v.height_model, 1e-5), 4),
        "views": [
            {
                "role": v.role,
                "azimuth_deg": v.azimuth_deg,
                "bbox_px": list(v.bbox_px),
                "width_model": round(v.width_model, 4),
                "height_model": round(v.height_model, 4),
                "sym_score": round(v.sym_score, 3),
                "size_px": v.meta.get("size_px"),
            }
            for v in views
        ],
    }
    (adir / "analysis.json").write_text(json.dumps(analysis_info, indent=1), encoding="utf-8")

    # Stage 2: 2.5D geometric cues (SDF2D + medial-axis tube field + depth sensor)
    t2 = time.time()
    cues = [extract_cues(v, use_depth=cfg.use_depth) for v in views]
    t_cues = time.time() - t2

    # Stage 3: 3D Volumetric SDF Solver
    t3 = time.time()
    vol = solve_sdf(cues, cfg)
    t_sdf = time.time() - t3

    # Stage 4: Watertight Mesh Extraction + Newton snap + Taubin smoothing
    t4 = time.time()
    mesh = extract_mesh(vol, taubin_iters=cfg.taubin_iters)
    t_mesh = time.time() - t4

    # Stage 5: Occlusion-aware multi-view projection & 6-chart UV atlas bake
    t5 = time.time()
    tex = bake_mesh_textures(mesh, views, height=cfg.height, atlas_size=cfg.atlas_size)
    t_tex = time.time() - t5

    # Save outputs compatible with build.py
    model_name = name or (image_path.stem + "_sdf")
    npz_path = rdir / "mesh.npz"
    atlas_path = rdir / "albedo.png"
    spec_path = rdir / "spec.json"

    np.savez_compressed(
        npz_path,
        verts=tex.verts.astype(np.float32),
        faces=tex.faces.astype(np.int32),
        normals=tex.normals.astype(np.float32),
        colors=tex.colors.astype(np.float32),
        loop_uv=tex.loop_uv.astype(np.float32),
    )
    save_atlas(tex.atlas, atlas_path)

    spec = {
        "name": model_name,
        "height": float(cfg.height),
        "auto_normalize": True,
        "mesh_file": "mesh.npz",
        "texture": "albedo.png",
        "recon_rough": 0.82,
        "target_tris": int(cfg.target_tris),
    }
    spec_path.write_text(json.dumps(spec, indent=1), encoding="utf-8")

    mn = tex.verts.min(axis=0)
    mx = tex.verts.max(axis=0)
    size = mx - mn
    meta = {
        "engine": "SculptSDF",
        "mode": vol.mode_used,
        "source": str(image_path),
        "views": [v.role for v in views],
        "grid": vol.meta["grid"],
        "step": vol.meta["step"],
        "depth_sources": vol.meta["depth_sources"],
        "verts": int(len(tex.verts)),
        "tris": int(len(tex.faces)),
        "size_xyz": [round(float(s), 4) for s in size],
        "timings_s": {
            "views": round(t_views, 2),
            "cues": round(t_cues, 2),
            "sdf": round(t_sdf, 2),
            "mesh": round(t_mesh, 2),
            "texture": round(t_tex, 2),
            "total": round(time.time() - t0, 2),
        },
    }
    (rdir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(
        f"SCULPTSDF_OK {model_name}: mode={vol.mode_used} views={meta['views']} "
        f"grid={'x'.join(map(str, meta['grid']))} verts={meta['verts']} tris={meta['tris']} "
        f"size={size[0]:.2f}x{size[1]:.2f}x{size[2]:.2f} depth={list(set(meta['depth_sources'].values()))} "
        f"({meta['timings_s']['total']:.1f}s)"
    )
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--name", default=None)
    ap.add_argument("--height", type=float, default=1.0)
    ap.add_argument("--panels", default=None, help="explicit boxes '[role:]x0,y0,x1,y1;...' in source pixels")
    ap.add_argument("--mode", choices=["auto", "multiview", "single"], default="auto")
    ap.add_argument("--grid", type=int, default=144, help="vertical SDF voxel resolution")
    ap.add_argument("--smooth-k", type=float, default=0.08, help="smooth-max corner rounding factor")
    ap.add_argument("--sdf-smooth", type=float, default=0.65)
    ap.add_argument("--taubin", type=int, default=6)
    ap.add_argument("--depth-strength", type=float, default=0.22)
    ap.add_argument("--no-depth", action="store_true", help="disable ONNX depth sensor (pure-math only)")
    ap.add_argument("--atlas", type=int, default=1024)
    ap.add_argument("--target-tris", type=int, default=32000)
    ap.add_argument("--tol", type=float, default=0.10)
    ap.add_argument("--grad", type=float, default=0.045)
    ap.add_argument("--bg", choices=["auto", "none"], default="auto")
    a = ap.parse_args()

    cfg = EngineConfig(
        height=a.height,
        grid_res=a.grid,
        smooth_k=a.smooth_k,
        sdf_smooth=a.sdf_smooth,
        taubin_iters=a.taubin,
        depth_strength=a.depth_strength,
        use_depth=not a.no_depth,
        atlas_size=a.atlas,
        target_tris=a.target_tris,
        mode=a.mode,
        tol=a.tol,
        grad=a.grad,
        bg_mode=a.bg,
    )
    run_engine(a.image, a.out, cfg, name=a.name, panels_spec=a.panels)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
