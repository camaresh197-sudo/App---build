#!/usr/bin/env python3
"""Hybrid Image-to-3D Router: Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px UV Projection (default),
with optional fast TripoSR (`neural`) and Parametric Quad (`human`/`cat`) backends.

Auto-routing (`--backend auto`):
  - Defaults to `hunyuan` (Hunyuan3D-2mini-Turbo ONNX + 44^3->160^3 narrow band + Kuhn mesher +
    Blender zero-overlap Smart UV Project + 2048px multi-view UV photo projection) for full-body
    characters, quadrupeds, busts, and props.

Any target can override routing via `--backend hunyuan|neural|human|cat`.
Writes `OUT/recon/hybrid_plan.json` telling `i2m.py` which Blender builder and spec to invoke.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from engine.hunyuan3d import reconstruct_hunyuan
    from engine.neural3d import reconstruct_neural
    from engine.parametric.fitter import fit_cat_sheet, fit_human_sheet
    from engine.remote import reconstruct_remote
    from engine.views import ViewPanel, extract_views
else:
    from .hunyuan3d import reconstruct_hunyuan
    from .neural3d import reconstruct_neural
    from .parametric.fitter import fit_cat_sheet, fit_human_sheet
    from .remote import reconstruct_remote
    from .views import ViewPanel, extract_views


def choose_backend(views: Sequence[ViewPanel]) -> str:
    """Choose the best Hybrid backend ('hunyuan' default for highest local CPU quality)."""
    # Hunyuan3D-2mini-Turbo + 2048px Multi-View UV Photo Projection works cleanly across
    # full-body humans, quadrupeds, busts, and props; callers can also select 'remote' (Serverless GPU),
    # fast 'neural' (TripoSR MIT), or parametric 'human'/'cat'.
    return "hunyuan"


def run_hybrid(
    image_path: Path,
    out_dir: Path,
    backend: str = "auto",
    height: float = 1.0,
    name: str | None = None,
    panels_spec: str | None = None,
    fine_res: int = 192,
    num_latents: int = 1536,
    steps: int = 5,
    atlas_size: int = 2048,
    target_tris: int = 64000,
    front_detail: float = 0.50,
    tol: float = 0.10,
    grad: float = 0.045,
    bg_mode: str = "auto",
    endpoint: str | None = None,
    api_key: str | None = None,
    gpu_model: str = "trellis2",
    gpu_res: int = 1024,
) -> dict:
    """Run the chosen Hybrid backend and write `OUT/recon/hybrid_plan.json`."""
    out_dir = Path(out_dir)
    if backend == "auto":
        views = extract_views(image_path, target_height=height, panels_spec=panels_spec, tol=tol, grad=grad, bg_mode=bg_mode)
        chosen = choose_backend(views)
    elif backend in ("hunyuan", "human", "cat", "neural", "remote"):
        chosen = backend
    else:
        raise SystemExit(f"hybrid: unknown backend '{backend}' (expected auto|hunyuan|remote|neural|human|cat)")

    rdir = out_dir / "recon"
    rdir.mkdir(parents=True, exist_ok=True)

    if chosen == "remote":
        reconstruct_remote(
            image_path,
            out_dir,
            endpoint=endpoint,
            api_key=api_key,
            gpu_model=gpu_model,
            gpu_res=gpu_res,
            atlas_size=atlas_size,
            target_tris=target_tris,
            height=height,
            name=name,
            panels_spec=panels_spec,
            tol=tol,
            grad=grad,
            bg_mode=bg_mode,
        )
        spec_p = rdir / "spec.json"
        spec_d = json.loads(spec_p.read_text(encoding="utf-8"))
        plan = {
            "backend": "remote",
            "builder_script": "build.py",
            "spec_path": str(spec_p),
            "model_name": spec_d.get("name", image_path.stem),
        }
    elif chosen == "hunyuan":
        reconstruct_hunyuan(
            image_path,
            out_dir,
            height=height,
            name=name,
            panels_spec=panels_spec,
            fine_res=fine_res,
            num_latents=num_latents,
            steps=steps,
            atlas_size=atlas_size,
            target_tris=target_tris,
            tol=tol,
            grad=grad,
            bg_mode=bg_mode,
        )
        spec_p = rdir / "spec.json"
        spec_d = json.loads(spec_p.read_text(encoding="utf-8"))
        plan = {
            "backend": "hunyuan",
            "builder_script": "build.py",
            "spec_path": str(spec_p),
            "model_name": spec_d.get("name", image_path.stem),
        }
    elif chosen == "human":
        res = fit_human_sheet(image_path, out_dir, height=height, panels_spec=panels_spec, name=name)
        plan = {
            "backend": "human",
            "builder_script": "engine/parametric/human_builder.py",
            "spec_path": str(rdir / "param_spec.json"),
            "model_name": res["name"],
        }
    elif chosen == "cat":
        res = fit_cat_sheet(image_path, out_dir, height=height, panels_spec=panels_spec, name=name)
        plan = {
            "backend": "cat",
            "builder_script": "engine/parametric/cat_builder.py",
            "spec_path": str(rdir / "param_spec.json"),
            "model_name": res["name"],
        }
    else:
        reconstruct_neural(
            image_path,
            out_dir,
            height=height,
            name=name,
            panels_spec=panels_spec,
            fine_res=min(fine_res, 144),
            target_tris=target_tris,
            front_detail=front_detail,
            tol=tol,
            grad=grad,
            bg_mode=bg_mode,
        )
        spec_p = rdir / "spec.json"
        spec_d = json.loads(spec_p.read_text(encoding="utf-8"))
        plan = {
            "backend": "neural",
            "builder_script": "build.py",
            "spec_path": str(spec_p),
            "model_name": spec_d.get("name", image_path.stem),
        }

    (rdir / "hybrid_plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"HYBRID_ROUTE backend={plan['backend']} builder={plan['builder_script']} name={plan['model_name']}")
    return plan


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--backend", choices=["auto", "hunyuan", "remote", "neural", "human", "cat"], default="auto")
    ap.add_argument("--name", default=None)
    ap.add_argument("--height", type=float, default=1.0)
    ap.add_argument("--panels", default=None)
    ap.add_argument("--fine-res", type=int, default=192)
    ap.add_argument("--latents", type=int, default=1536)
    ap.add_argument("--steps", type=int, default=5)
    ap.add_argument("--atlas", type=int, default=2048)
    ap.add_argument("--target-tris", type=int, default=64000)
    ap.add_argument("--front-detail", type=float, default=0.50)
    ap.add_argument("--tol", type=float, default=0.10)
    ap.add_argument("--grad", type=float, default=0.045)
    ap.add_argument("--bg", choices=["auto", "none"], default="auto")
    ap.add_argument("--endpoint", default=None, help="Serverless GPU endpoint URL (or IMG2MODEL_GPU_URL env)")
    ap.add_argument("--api-key", default=None, help="Bearer token for serverless GPU (or IMG2MODEL_API_KEY env)")
    ap.add_argument("--gpu-model", choices=["trellis2", "hunyuan21", "hunyuan2mv"], default="trellis2")
    ap.add_argument("--gpu-res", type=int, choices=[512, 768, 1024, 1536], default=1024)
    a = ap.parse_args()

    run_hybrid(
        a.image,
        a.out,
        backend=a.backend,
        height=a.height,
        name=a.name,
        panels_spec=a.panels,
        fine_res=a.fine_res,
        num_latents=a.latents,
        steps=a.steps,
        atlas_size=a.atlas,
        target_tris=a.target_tris,
        front_detail=a.front_detail,
        tol=a.tol,
        grad=a.grad,
        bg_mode=a.bg,
        endpoint=a.endpoint,
        api_key=a.api_key,
        gpu_model=a.gpu_model,
        gpu_res=a.gpu_res,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
