#!/usr/bin/env python3
"""Hybrid Image-to-3D Router: combines Parametric Quad-Topology Characters + Neural Triplane 3D.

Auto-routing rules (`--backend auto`):
  - Quadruped turnaround (wide side profile + front/back, e.g. cat_ref_sheet) -> `cat` (parametric quad cat)
  - Upright humanoid turnaround (front + back/side with tall aspect < 0.80)   -> `human` (parametric quad human)
  - Everything else (props, mascots, busts/heads, sneakers, backpacks, single view) -> `neural` (TripoSR ONNX + our Kuhn mesher)

Any target can also override routing via `--backend human|cat|neural`.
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
    from engine.neural3d import reconstruct_neural
    from engine.parametric.fitter import fit_cat_sheet, fit_human_sheet
    from engine.views import ViewPanel, extract_views
else:
    from .neural3d import reconstruct_neural
    from .parametric.fitter import fit_cat_sheet, fit_human_sheet
    from .views import ViewPanel, extract_views


def choose_backend(views: Sequence[ViewPanel]) -> str:
    """Automatically choose the best Hybrid backend ('human', 'cat', or 'neural') for the extracted views."""
    if len(views) < 2:
        return "neural"
    front = next((v for v in views if v.role == "front"), views[0])
    back = next((v for v in views if v.role == "back"), None)
    side = next((v for v in views if v.role in ("side_r", "side_l")), None)

    f_asp = front.width_model / max(front.height_model, 1e-5)
    # 1. Quadruped turnaround: side profile is substantially wider than front view
    if side is not None and side.width_model > front.width_model * 1.38:
        return "cat"

    # 2. Full-body humanoid turnaround: tall upright figure (aspect < 0.78) with front + side or back
    if f_asp < 0.78 and (back is not None or (side is not None and side.width_model < front.width_model * 0.85)):
        return "human"

    # 3. Heads/busts (e.g. chili_face_sheet: aspect ~0.84, front+side+3/4), props, mascots -> Neural 3D
    return "neural"


def run_hybrid(
    image_path: Path,
    out_dir: Path,
    backend: str = "auto",
    height: float = 1.0,
    name: str | None = None,
    panels_spec: str | None = None,
    fine_res: int = 144,
    target_tris: int = 48000,
    front_detail: float = 0.50,
    tol: float = 0.10,
    grad: float = 0.045,
    bg_mode: str = "auto",
) -> dict:
    """Run the chosen Hybrid backend and write `OUT/recon/hybrid_plan.json`."""
    out_dir = Path(out_dir)
    if backend == "auto":
        views = extract_views(image_path, target_height=height, panels_spec=panels_spec, tol=tol, grad=grad, bg_mode=bg_mode)
        chosen = choose_backend(views)
    elif backend in ("human", "cat", "neural"):
        chosen = backend
    else:
        raise SystemExit(f"hybrid: unknown backend '{backend}' (expected auto|human|cat|neural)")

    rdir = out_dir / "recon"
    rdir.mkdir(parents=True, exist_ok=True)

    if chosen == "human":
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
            fine_res=fine_res,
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
    ap.add_argument("--backend", choices=["auto", "human", "cat", "neural"], default="auto")
    ap.add_argument("--name", default=None)
    ap.add_argument("--height", type=float, default=1.0)
    ap.add_argument("--panels", default=None)
    ap.add_argument("--fine-res", type=int, default=144)
    ap.add_argument("--target-tris", type=int, default=48000)
    ap.add_argument("--front-detail", type=float, default=0.50)
    ap.add_argument("--tol", type=float, default=0.10)
    ap.add_argument("--grad", type=float, default=0.045)
    ap.add_argument("--bg", choices=["auto", "none"], default="auto")
    a = ap.parse_args()

    run_hybrid(
        a.image,
        a.out,
        backend=a.backend,
        height=a.height,
        name=a.name,
        panels_spec=a.panels,
        fine_res=a.fine_res,
        target_tris=a.target_tris,
        front_detail=a.front_detail,
        tol=a.tol,
        grad=a.grad,
        bg_mode=a.bg,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
