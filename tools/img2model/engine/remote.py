"""Remote Serverless GPU client connector for img2model (`--backend remote`).

Calls any deployed Modal (`modal_app.py`), RunPod Serverless (`runpod_handler.py`), or custom
FastAPI worker speaking `serverless/schema.py`, validates the returned GLB SHA-256, and writes
`OUT/recon/remote.glb` + `OUT/recon/spec.json` so `build.py` can normalize, save `.blend`,
render softbox views, and score IoU identically to local backends.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

_TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from serverless.schema import (
    DEFAULT_GPU_MODEL,
    GenerateRequest,
    GenerateResponse,
    decode_bytes_b64,
    encode_pil_png_b64,
    sha256_hex,
)

from .views import ViewPanel, extract_views, save_views_debug


def _view_to_rgba_pil(view: ViewPanel) -> Image.Image:
    """Convert an isolated ViewPanel to a crisp transparent RGBA PIL image for GPU conditioning."""
    rgb_u8 = np.clip(view.rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    a_u8 = (view.mask.astype(np.uint8) * 255)
    rgba = np.concatenate([rgb_u8, a_u8[:, :, None]], axis=2)
    return Image.fromarray(rgba, "RGBA")


def _normalize_endpoint(endpoint: str) -> tuple[str, bool]:
    """Return `(target_url, is_runpod)` from a user-supplied base or full endpoint URL."""
    url = endpoint.strip().rstrip("/")
    is_runpod = ("runpod.ai" in url) or url.endswith("/runsync") or url.endswith("/run")
    if is_runpod:
        return url, True
    if not url.endswith("/v1/generate"):
        url = url + "/v1/generate"
    return url, False


def call_serverless_gpu(
    req: GenerateRequest,
    endpoint: str,
    api_key: str | None = None,
    timeout_s: float = 600.0,
) -> GenerateResponse:
    """POST a `GenerateRequest` to a Modal or RunPod serverless GPU endpoint using stdlib HTTP."""
    req.validate()
    target_url, is_runpod = _normalize_endpoint(endpoint)
    token = (api_key if api_key is not None else os.environ.get("IMG2MODEL_API_KEY", "")).strip()
    key_file = Path.home() / ".img2model_key"  # written by serverless/secure_deploy.py
    if not token and api_key is None and key_file.exists() and ".modal.run" in target_url:
        token = key_file.read_text().strip()

    body_obj = {"input": req.to_dict()} if is_runpod else req.to_dict()
    body_bytes = json.dumps(body_obj).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "img2model-remote/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    http_req = urllib.request.Request(target_url, data=body_bytes, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(http_req, timeout=timeout_s) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Serverless GPU HTTP {exc.code} from {target_url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach serverless GPU endpoint {target_url}: {exc.reason}") from exc

    parsed = json.loads(raw)
    if is_runpod and isinstance(parsed, dict) and "output" in parsed:
        status = parsed.get("status", "")
        if status and status not in ("COMPLETED", "OK"):
            raise RuntimeError(f"RunPod job failed (status={status}): {parsed.get('error', parsed)}")
        parsed = parsed["output"]

    out = GenerateResponse.from_dict(parsed)
    if not out.ok:
        raise RuntimeError(f"Serverless GPU inference failed: {out.error}")
    if not out.glb_b64:
        raise RuntimeError("Serverless GPU response succeeded but returned empty glb_b64")
    return out


def reconstruct_remote(
    image_path: Path,
    out_dir: Path,
    endpoint: str | None = None,
    api_key: str | None = None,
    gpu_model: str = DEFAULT_GPU_MODEL,
    gpu_res: int = 1024,
    atlas_size: int = 2048,
    target_tris: int = 100000,
    height: float = 1.0,
    name: str | None = None,
    panels_spec: str | None = None,
    seed: int = 42,
    tol: float = 0.10,
    grad: float = 0.045,
    bg_mode: str = "auto",
    timeout_s: float = 600.0,
) -> dict:
    """Isolate clean view cutouts locally, call Serverless GPU for high-res PBR GLB, and write `recon/spec.json`."""
    t0 = time.time()
    url = (endpoint or os.environ.get("IMG2MODEL_GPU_URL", "")).strip()
    if not url:
        raise SystemExit(
            "remote: missing serverless GPU endpoint. Pass --endpoint https://<app>.modal.run "
            "or set IMG2MODEL_GPU_URL (see tools/img2model/serverless/README.md)."
        )

    out_dir = Path(out_dir)
    adir = out_dir / "analysis"
    rdir = out_dir / "recon"
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)

    views = extract_views(image_path, target_height=height, panels_spec=panels_spec, tol=tol, grad=grad, bg_mode=bg_mode)
    hero = next((v for v in views if v.role == "front"), views[0])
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

    model_name = name or f"{image_path.stem}_{gpu_model}"
    hero_b64 = encode_pil_png_b64(_view_to_rgba_pil(hero))
    extras_b64 = {v.role: encode_pil_png_b64(_view_to_rgba_pil(v)) for v in views if v is not hero}

    tex_sz = atlas_size if atlas_size in (1024, 2048, 4096) else 2048
    req = GenerateRequest(
        image_b64=hero_b64,
        model=gpu_model,
        extra_views_b64=extras_b64,
        resolution=int(gpu_res),
        texture_size=tex_sz,
        decimation_target=max(5000, int(target_tris)),
        seed=int(seed),
        remesh=True,
        name=model_name,
    )
    resp = call_serverless_gpu(req, endpoint=url, api_key=api_key, timeout_s=timeout_s)
    glb_bytes = decode_bytes_b64(resp.glb_b64)
    if resp.glb_sha256:
        actual_sha = sha256_hex(glb_bytes)
        if actual_sha != resp.glb_sha256:
            raise RuntimeError(f"Serverless GPU GLB checksum mismatch: expected {resp.glb_sha256}, got {actual_sha}")

    glb_path = rdir / "remote.glb"
    glb_path.write_bytes(glb_bytes)

    spec: dict = {
        "name": model_name,
        "height": float(height),
        "auto_normalize": True,
        "glb_file": "remote.glb",
    }

    # Hunyuan3D-2mv returns an untextured 380^3 multi-view shape GLB: automatically unwrap
    # zero-overlap Smart UVs and bake crisp 2048px real-photo textures + matte PBR maps.
    if gpu_model == "hunyuan2mv" and views:
        import shutil
        import subprocess
        from .mesher import MeshData
        from .texturer import bake_on_existing_uvs, build_pbr_maps, save_atlas

        blender_bin = os.environ.get("BLENDER") or shutil.which("blender") or shutil.which("blender.exe")
        if blender_bin:
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PYENV", "_PYENV"))}
            if "PATH" in env:
                env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if "pyenv" not in p)
            unw_script = Path(__file__).resolve().parent / "unwrap_smart.py"
            unw_npz = rdir / "mesh_unwrapped.npz"
            p = subprocess.run(
                [
                    blender_bin, "--background", "--python-exit-code", "1",
                    "--python", str(unw_script), "--",
                    str(glb_path), str(unw_npz),
                    "--target-tris", str(int(target_tris)),
                    "--height", str(float(height)),
                ],
                capture_output=True, text=True, env=env,
            )
            if p.returncode == 0 and unw_npz.exists():
                ud = np.load(unw_npz)
                uv_verts = ud["verts"].astype(np.float32)
                uv_faces = ud["faces"].astype(np.int32)
                loop_uv = ud["loop_uv"].astype(np.float32).reshape(-1, 2)
                vn = np.zeros_like(uv_verts, dtype=np.float64)
                p0 = uv_verts[uv_faces[:, 0]].astype(np.float64)
                p1 = uv_verts[uv_faces[:, 1]].astype(np.float64)
                p2 = uv_verts[uv_faces[:, 2]].astype(np.float64)
                fn = np.cross(p1 - p0, p2 - p0)
                np.add.at(vn, uv_faces[:, 0], fn)
                np.add.at(vn, uv_faces[:, 1], fn)
                np.add.at(vn, uv_faces[:, 2], fn)
                vn = (vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)).astype(np.float32)
                mesh_data = MeshData(verts=uv_verts, faces=uv_faces, normals=vn)
                tm = bake_on_existing_uvs(
                    mesh_data, loop_uv, views, height=float(height), atlas_size=tex_sz,
                    pre_denoise=False, smooth_passes=0, unsharp_amount=0.35,
                )
                bump, rough = build_pbr_maps(tm.atlas)
                save_atlas(tm.atlas, rdir / "albedo.png")
                Image.fromarray(bump, "L").save(rdir / "bump.png")
                Image.fromarray(rough, "L").save(rdir / "rough.png")
                np.savez_compressed(rdir / "mesh.npz", verts=uv_verts, faces=uv_faces, colors=tm.colors, loop_uv=loop_uv)
                spec = {
                    "name": model_name,
                    "height": float(height),
                    "auto_normalize": True,
                    "mesh_file": "mesh.npz",
                    "texture": "albedo.png",
                    "rough_texture": "rough.png",
                    "bump_texture": "bump.png",
                    "bump_strength": 0.065,
                    "bump_distance": 0.0015,
                    "recon_rough": 0.86,
                    "target_tris": 0,
                }

    (rdir / "spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")

    meta = {
        "engine": f"ServerlessGPU:{resp.model}",
        "endpoint": url,
        "gpu": resp.gpu,
        "glb_bytes": len(glb_bytes),
        "glb_sha256": sha256_hex(glb_bytes),
        "server_elapsed_s": resp.elapsed_s,
        "total_elapsed_s": round(time.time() - t0, 2),
        "server_meta": resp.meta,
    }
    (rdir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(
        f"REMOTE_GPU_OK {model_name}: model={resp.model} gpu={resp.gpu} "
        f"glb={len(glb_bytes) // 1024}KB server={resp.elapsed_s:.1f}s tot={meta['total_elapsed_s']:.1f}s"
    )
    return meta

