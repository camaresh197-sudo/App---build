#!/usr/bin/env python3
"""img2model: image -> measured spec -> Blender model -> silhouette score, in one command.

Typical use:
  python3 tools/img2model/i2m.py run SPEC.json --ref reference.png --out build_out/freshtoast2
  python3 tools/img2model/i2m.py template                     # print a starter spec
  python3 tools/img2model/i2m.py analyze reference.png --out out/analysis
  python3 tools/img2model/i2m.py build SPEC.json --out out/model --res 640 --samples 16
  python3 tools/img2model/i2m.py compare --analysis out/analysis --renders out/model/renders --out out/model

`run` chains analyze -> build -> compare and prints the numbers plus where the sheets are.
Requires the system python (numpy, pillow, scipy) and Blender 5.x (found via %BLENDER%,
..\\sandbox\\blender\\..., or PATH).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def find_blender() -> str:
    env = os.environ.get("BLENDER")
    if env and Path(env).exists():
        return env
    cands = [
        REPO.parent / "sandbox" / "blender" / "blender-5.2.4-windows-x64" / "blender.exe",
    ]
    for p in sorted((REPO.parent / "sandbox").glob("blender*/blender*/blender.exe"), reverse=True) if (REPO.parent / "sandbox").exists() else []:
        cands.append(p)
    for p in cands:
        if p.exists():
            return str(p)
    for name in ("blender", "blender.exe"):
        w = shutil.which(name)
        if w:
            return w
    pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    for p in sorted(pf.glob("Blender Foundation/Blender */blender.exe"), reverse=True):
        return str(p)
    raise SystemExit("i2m: Blender not found. Set %BLENDER% to blender.exe")


def run_cmd(cmd, echo=True):
    if echo:
        print(">>", " ".join(str(c) for c in cmd[:3]), "..." if len(cmd) > 3 else "")
    env = None
    exe_name = Path(str(cmd[0])).name.lower()
    if "blender" in exe_name:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PYENV", "_PYENV"))}
        if "PATH" in env:
            env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if "pyenv" not in p)
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if p.returncode != 0:
        print(p.stdout[-4000:])
        print(p.stderr[-4000:], file=sys.stderr)
        raise SystemExit(f"command failed ({p.returncode}): {cmd[0]}")
    return p.stdout


TEMPLATE = {
    "name": "example",
    "height": 1.0,
    "auto_normalize": True,
    "materials": {
        "skin": {"color": "#c98a5c", "rough": 0.7},
        "fur": {"color": "#4a2410", "rough": 0.85},
        "white": {"color": "#f2f0ea", "rough": 0.4},
        "black": {"color": "#141414", "rough": 0.35},
    },
    "parts": [
        {"name": "torso", "type": "sphere", "group": "body", "pos": [0, 0, 0.45], "size": [0.42, 0.34, 0.55], "mat": "fur"},
        {"name": "belly", "type": "sphere", "group": "body", "pos": [0, -0.10, 0.44], "size": [0.30, 0.22, 0.40], "mat": "skin"},
        {"name": "head", "type": "sphere", "group": "head", "pos": [0, 0, 0.82], "size": [0.46, 0.42, 0.40], "mat": "fur"},
        {"name": "eye_white", "type": "sphere", "group": "face", "pos": [0.09, -0.19, 0.86], "size": [0.10, 0.05, 0.12], "mat": "white", "mirror_x": True},
        {"name": "pupil", "type": "sphere", "group": "face", "pos": [0.09, -0.22, 0.86], "size": [0.05, 0.03, 0.07], "mat": "black", "mirror_x": True},
        {"name": "nose", "type": "sphere", "group": "face", "pos": [0, -0.22, 0.79], "size": [0.08, 0.06, 0.05], "mat": "black"},
        {"name": "shoe", "type": "box", "group": "feet", "pos": [0.12, -0.05, 0.04], "size": [0.16, 0.30, 0.09], "mat": "white", "bevel": 0.03, "mirror_x": True},
        {"name": "tail", "type": "loft", "group": "body", "mat": "fur",
         "rings": [{"z": 0.0, "rx": 0.06, "ry": 0.06, "x": 0.18, "y": 0.15},
                   {"z": 0.25, "rx": 0.15, "ry": 0.14, "x": 0.30, "y": 0.26},
                   {"z": 0.55, "rx": 0.13, "ry": 0.12, "x": 0.26, "y": 0.28},
                   {"z": 0.72, "rx": 0.05, "ry": 0.05, "x": 0.16, "y": 0.24}]},
    ],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="measure a reference image")
    pa.add_argument("image", type=Path)
    pa.add_argument("--out", type=Path, required=True)
    pa.add_argument("--height", type=float, default=1.0)
    pa.add_argument("--tol", type=float, default=0.10)
    pa.add_argument("--grad", type=float, default=0.045)
    pa.add_argument("--colors", type=int, default=8)
    pa.add_argument("--bg", choices=["auto", "none"], default="auto")
    pa.add_argument("--view", type=int, default=None, help="1-based sheet panel to use as the front view")
    pa.add_argument("--subject", choices=["auto", "largest", "all"], default="auto")
    pa.add_argument("--panels", default=None, help="explicit view boxes 'x0,y0,x1,y1;...' in source pixels")

    pb = sub.add_parser("build", help="build a Blender model from a spec")
    pb.add_argument("spec", type=Path)
    pb.add_argument("--out", type=Path, required=True)
    pb.add_argument("--res", type=int, default=640)
    pb.add_argument("--samples", type=int, default=16)
    pb.add_argument("--views", default="front,three_quarter,side,back")
    pb.add_argument("--no-render", action="store_true")
    pb.add_argument("--no-glb", action="store_true")

    pc = sub.add_parser("compare", help="score renders against the analyzed reference")
    pc.add_argument("--analysis", type=Path, required=True)
    pc.add_argument("--renders", type=Path, required=True)
    pc.add_argument("--out", type=Path, default=None)

    pr = sub.add_parser("run", help="analyze + build + compare in one go")
    pr.add_argument("spec", type=Path)
    pr.add_argument("--ref", type=Path, required=True)
    pr.add_argument("--out", type=Path, required=True)
    pr.add_argument("--height", type=float, default=None, help="default: spec.height or 1.0")
    pr.add_argument("--tol", type=float, default=0.10)
    pr.add_argument("--grad", type=float, default=0.045)
    pr.add_argument("--colors", type=int, default=8)
    pr.add_argument("--bg", choices=["auto", "none"], default="auto")
    pr.add_argument("--view", type=int, default=None, help="1-based sheet panel to use as the front view")
    pr.add_argument("--subject", choices=["auto", "largest", "all"], default="auto")
    pr.add_argument("--panels", default=None, help="explicit view boxes 'x0,y0,x1,y1;...' in source pixels")
    pr.add_argument("--res", type=int, default=640)
    pr.add_argument("--samples", type=int, default=16)
    pr.add_argument("--views", default="front,three_quarter,side,back")
    pr.add_argument("--no-render", action="store_true")
    pr.add_argument("--no-glb", action="store_true")
    pr.add_argument("--skip-analyze", action="store_true", help="reuse OUT/analysis from an earlier run")

    pt = sub.add_parser("template", help="print a starter spec JSON")
    pt.add_argument("--out", type=Path, default=None)

    pq = sub.add_parser("reconstruct", help="photo -> real carved/lofted + photo-projected mesh -> build + score (no spec writing)")
    pq.add_argument("image", type=Path)
    pq.add_argument("--out", type=Path, required=True)
    pq.add_argument("--name", default=None)
    pq.add_argument("--height", type=float, default=1.0)
    pq.add_argument("--tol", type=float, default=0.10)
    pq.add_argument("--grad", type=float, default=0.045)
    pq.add_argument("--colors", type=int, default=8)
    pq.add_argument("--bg", choices=["auto", "none"], default="auto")
    pq.add_argument("--view", type=int, default=None)
    pq.add_argument("--subject", choices=["auto", "largest", "all"], default="auto")
    pq.add_argument("--panels", default=None, help="explicit view boxes 'x0,y0,x1,y1;...' in source pixels (first = front)")
    pq.add_argument("--mode", choices=["auto", "loft", "relief"], default="auto")
    pq.add_argument("--nz", type=int, default=224)
    pq.add_argument("--rings", type=int, default=64)
    pq.add_argument("--seg", type=int, default=48)
    pq.add_argument("--p_exp", type=float, default=2.0)
    pq.add_argument("--smooth", type=int, default=2)
    pq.add_argument("--inflate", type=float, default=1.2)
    pq.add_argument("--res", type=int, default=640)
    pq.add_argument("--samples", type=int, default=12)
    pq.add_argument("--views", default="front,three_quarter,side,back")
    pq.add_argument("--no-render", action="store_true")
    pq.add_argument("--no-glb", action="store_true")
    pq.add_argument("--skip-analyze", action="store_true")

    pe = sub.add_parser("engine", help="SculptSDF custom 3D volumetric SDF engine -> Blender build + multi-view score")
    pe.add_argument("image", type=Path)
    pe.add_argument("--out", type=Path, required=True)
    pe.add_argument("--name", default=None)
    pe.add_argument("--height", type=float, default=1.0)
    pe.add_argument("--panels", default=None, help="explicit boxes '[role:]x0,y0,x1,y1;...' in source pixels")
    pe.add_argument("--mode", choices=["auto", "multiview", "single"], default="auto")
    pe.add_argument("--grid", type=int, default=144)
    pe.add_argument("--smooth-k", type=float, default=0.08)
    pe.add_argument("--sdf-smooth", type=float, default=0.65)
    pe.add_argument("--taubin", type=int, default=6)
    pe.add_argument("--depth-strength", type=float, default=0.22)
    pe.add_argument("--no-depth", action="store_true")
    pe.add_argument("--atlas", type=int, default=1024)
    pe.add_argument("--target-tris", type=int, default=32000)
    pe.add_argument("--tol", type=float, default=0.10)
    pe.add_argument("--grad", type=float, default=0.045)
    pe.add_argument("--bg", choices=["auto", "none"], default="auto")
    pe.add_argument("--res", type=int, default=640)
    pe.add_argument("--samples", type=int, default=12)
    pe.add_argument("--views", default="front,three_quarter,side,back")
    pe.add_argument("--no-render", action="store_true")
    pe.add_argument("--no-glb", action="store_true")

    ph = sub.add_parser("hybrid", help="Hybrid 3D engine: Hunyuan3D-2mini CPU (default), Serverless GPU (--backend remote), TripoSR, or Parametric Quad")
    ph.add_argument("image", type=Path)
    ph.add_argument("--out", type=Path, required=True)
    ph.add_argument("--backend", choices=["auto", "hunyuan", "remote", "neural", "human", "cat"], default="auto")
    ph.add_argument("--name", default=None)
    ph.add_argument("--height", type=float, default=1.0)
    ph.add_argument("--panels", default=None, help="explicit boxes '[role:]x0,y0,x1,y1;...' in source pixels")
    ph.add_argument("--fine-res", type=int, default=192, help="narrow-band fine resolution (default 192)")
    ph.add_argument("--latents", type=int, default=1536, help="Hunyuan3D DiT latent count (default 1536; 3072 max)")
    ph.add_argument("--steps", type=int, default=5, help="Hunyuan3D Turbo flow steps (default 5)")
    ph.add_argument("--atlas", type=int, default=2048, help="UV texture atlas resolution (default 2048)")
    ph.add_argument("--target-tris", type=int, default=64000)
    ph.add_argument("--front-detail", type=float, default=0.50, help="TripoSR front high-res detail blend [0..1]")
    ph.add_argument("--endpoint", default=None, help="Serverless GPU endpoint URL (or IMG2MODEL_GPU_URL env)")
    ph.add_argument("--api-key", default=None, help="Serverless GPU bearer token (or IMG2MODEL_API_KEY env)")
    ph.add_argument("--gpu-model", choices=["trellis2", "hunyuan21", "hunyuan2mv"], default="trellis2", help="Serverless GPU model (default trellis2 MIT)")
    ph.add_argument("--gpu-res", type=int, choices=[512, 768, 1024, 1536], default=1024, help="Serverless GPU resolution (default 1024)")
    ph.add_argument("--tol", type=float, default=0.10)
    ph.add_argument("--grad", type=float, default=0.045)
    ph.add_argument("--bg", choices=["auto", "none"], default="auto")
    ph.add_argument("--res", type=int, default=960)
    ph.add_argument("--samples", type=int, default=32)
    ph.add_argument("--views", default="front,three_quarter,side,back")
    ph.add_argument("--no-render", action="store_true")
    ph.add_argument("--no-glb", action="store_true")

    a = ap.parse_args()
    py = sys.executable

    if a.cmd == "template":
        txt = json.dumps(TEMPLATE, indent=1)
        if a.out:
            a.out.write_text(txt, encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            print(txt)
        return 0

    if a.cmd == "analyze":
        cmd = [py, HERE / "analyze.py", a.image, "--out", a.out, "--height", a.height, "--tol", a.tol, "--grad", a.grad, "--colors", a.colors, "--bg", a.bg]
        if getattr(a, "subject", None):
            cmd += ["--subject", a.subject]
        if getattr(a, "panels", None):
            cmd += ["--panels", a.panels]
        if a.view:
            cmd += ["--view", a.view]
        print(run_cmd(cmd, echo=False), end="")
        return 0

    if a.cmd == "build":
        blender = find_blender()
        cmd = [blender, "--background", "--python", HERE / "build.py", "--", a.spec, "--out", a.out, "--res", a.res, "--samples", a.samples, "--views", a.views]
        if a.no_render:
            cmd.append("--no-render")
        if a.no_glb:
            cmd.append("--no-glb")
        out = run_cmd(cmd, echo=False)
        keep = [l for l in out.splitlines() if l.startswith(("BUILD_OK", "out:", "build:")) or "Error" in l or "Traceback" in l]
        print("\n".join(keep))
        return 0

    if a.cmd == "compare":
        print(run_cmd([py, HERE / "compare.py", "--analysis", a.analysis, "--renders", a.renders] + (["--out", a.out] if a.out else []), echo=False), end="")
        return 0

    if a.cmd == "reconstruct":
        h = float(a.height)
        adir = a.out / "analysis"; rdir = a.out / "recon"; mdir = a.out / "model"
        if not (a.skip_analyze and (adir / "analysis.json").exists()):
            acmd = [py, HERE / "analyze.py", a.image, "--out", adir, "--height", h, "--tol", a.tol,
                    "--grad", a.grad, "--colors", a.colors, "--bg", a.bg, "--subject", a.subject]
            if a.panels:
                acmd += ["--panels", a.panels]
            if a.view:
                acmd += ["--view", a.view]
            print(run_cmd(acmd, echo=False), end="")
        rcmd = [py, HERE / "reconstruct.py", adir, "--out", rdir, "--height", h, "--mode", a.mode,
                "--nz", a.nz, "--rings", a.rings, "--seg", a.seg, "--p_exp", a.p_exp,
                "--smooth", a.smooth, "--inflate", a.inflate]
        if a.name:
            rcmd += ["--name", a.name]
        print(run_cmd(rcmd, echo=False), end="")
        spec_path = rdir / "spec.json"
        blender = find_blender()
        cmd = [blender, "--background", "--python", HERE / "build.py", "--", spec_path, "--out", mdir,
               "--res", a.res, "--samples", a.samples, "--views", a.views]
        if a.no_render:
            cmd.append("--no-render")
        if a.no_glb:
            cmd.append("--no-glb")
        out = run_cmd(cmd, echo=False)
        keep = [l for l in out.splitlines() if l.startswith(("BUILD_OK", "out:", "build:")) or "Error" in l or "Traceback" in l]
        print("\n".join(keep))
        if not a.no_render and (mdir / "renders" / "front.png").exists():
            print(run_cmd([py, HERE / "compare.py", "--analysis", adir, "--renders", mdir / "renders", "--out", mdir], echo=False), end="")
            print(f"sheets: {mdir / 'compare.png'} | {mdir / 'views.png'} | {mdir / (json.loads(spec_path.read_text(encoding='utf-8')).get('name', 'model') + '.glb')}")
        return 0

    if a.cmd == "engine":
        adir = a.out / "analysis"; rdir = a.out / "recon"; mdir = a.out / "model"
        ecmd = [
            py, HERE / "engine" / "pipeline.py", a.image, "--out", a.out,
            "--height", a.height, "--mode", a.mode, "--grid", a.grid,
            "--smooth-k", a.smooth_k, "--sdf-smooth", a.sdf_smooth, "--taubin", a.taubin,
            "--depth-strength", a.depth_strength, "--atlas", a.atlas, "--target-tris", a.target_tris,
            "--tol", a.tol, "--grad", a.grad, "--bg", a.bg,
        ]
        if a.name:
            ecmd += ["--name", a.name]
        if a.panels:
            ecmd += ["--panels", a.panels]
        if a.no_depth:
            ecmd.append("--no-depth")
        print(run_cmd(ecmd, echo=False), end="")
        spec_path = rdir / "spec.json"
        blender = find_blender()
        cmd = [blender, "--background", "--python-exit-code", "1", "--python", HERE / "build.py", "--", spec_path, "--out", mdir,
               "--res", a.res, "--samples", a.samples, "--views", a.views]
        if a.no_render:
            cmd.append("--no-render")
        if a.no_glb:
            cmd.append("--no-glb")
        out = run_cmd(cmd, echo=False)
        keep = [l for l in out.splitlines() if l.startswith(("BUILD_OK", "out:", "build:")) or "Error" in l or "Traceback" in l]
        print("\n".join(keep))
        if not a.no_render and (mdir / "renders" / "front.png").exists():
            print(run_cmd([py, HERE / "compare.py", "--analysis", adir, "--renders", mdir / "renders", "--out", mdir], echo=False), end="")
            print(f"sheets: {mdir / 'compare.png'} | {mdir / 'views.png'} | {mdir / (json.loads(spec_path.read_text(encoding='utf-8')).get('name', 'model') + '.glb')}")
        return 0

    if a.cmd == "hybrid":
        adir = a.out / "analysis"; rdir = a.out / "recon"; mdir = a.out / "model"
        hcmd = [
            py, HERE / "engine" / "hybrid.py", a.image, "--out", a.out,
            "--backend", a.backend, "--height", a.height, "--fine-res", a.fine_res,
            "--latents", a.latents, "--steps", a.steps, "--atlas", a.atlas,
            "--target-tris", a.target_tris, "--front-detail", a.front_detail,
            "--gpu-model", a.gpu_model, "--gpu-res", a.gpu_res,
            "--tol", a.tol, "--grad", a.grad, "--bg", a.bg,
        ]
        if a.name:
            hcmd += ["--name", a.name]
        if a.panels:
            hcmd += ["--panels", a.panels]
        if a.endpoint:
            hcmd += ["--endpoint", a.endpoint]
        if a.api_key:
            hcmd += ["--api-key", a.api_key]
        print(run_cmd(hcmd, echo=False), end="")
        plan = json.loads((rdir / "hybrid_plan.json").read_text(encoding="utf-8"))
        builder_script = HERE / plan["builder_script"]
        spec_path = Path(plan["spec_path"])
        blender = find_blender()
        cmd = [blender, "--background", "--python-exit-code", "1", "--python", builder_script, "--", spec_path, "--out", mdir,
               "--res", a.res, "--samples", a.samples, "--views", a.views]
        if a.no_render:
            cmd.append("--no-render")
        if a.no_glb:
            cmd.append("--no-glb")
        out = run_cmd(cmd, echo=False)
        keep = [l for l in out.splitlines() if l.startswith(("BUILD_OK", "out:", "build:")) or "Error" in l or "Traceback" in l]
        print("\n".join(keep))
        if not a.no_render and (mdir / "renders" / "front.png").exists():
            print(run_cmd([py, HERE / "compare.py", "--analysis", adir, "--renders", mdir / "renders", "--out", mdir], echo=False), end="")
            print(f"sheets: {mdir / 'compare.png'} | {mdir / 'views.png'} | {mdir / (plan['model_name'] + '.glb')}")
        return 0

    if a.cmd == "run":
        spec = json.loads(a.spec.read_text(encoding="utf-8"))
        h = a.height if a.height is not None else float(spec.get("height", 1.0))
        adir = a.out / "analysis"
        mdir = a.out / "model"
        rdir = mdir / "renders"
        if not (a.skip_analyze and (adir / "analysis.json").exists()):
            acmd = [py, HERE / "analyze.py", a.ref, "--out", adir, "--height", h, "--tol", a.tol, "--grad", a.grad, "--colors", a.colors, "--bg", a.bg]
            if getattr(a, "subject", None):
                acmd += ["--subject", a.subject]
            if getattr(a, "panels", None):
                acmd += ["--panels", a.panels]
            if a.view:
                acmd += ["--view", a.view]
            print(run_cmd(acmd, echo=False), end="")
        if a.no_render:
            print("(no-render: skipping render/compare)")
        blender = find_blender()
        cmd = [blender, "--background", "--python", HERE / "build.py", "--", a.spec, "--out", mdir, "--res", a.res, "--samples", a.samples, "--views", a.views]
        if a.no_render:
            cmd.append("--no-render")
        if a.no_glb:
            cmd.append("--no-glb")
        out = run_cmd(cmd, echo=False)
        keep = [l for l in out.splitlines() if l.startswith(("BUILD_OK", "out:", "build:")) or "Error" in l or "Traceback" in l]
        print("\n".join(keep))
        if not a.no_render and (rdir / "front.png").exists():
            print(run_cmd([py, HERE / "compare.py", "--analysis", adir, "--renders", rdir, "--out", mdir], echo=False), end="")
            print(f"sheets: {mdir / 'compare.png'} | {mdir / 'views.png'} | {mdir / (spec.get('name', a.spec.stem) + '.glb')}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
