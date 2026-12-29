"""Unified GPU Inference Runner for Serverless Workers (Modal, RunPod, Docker).

Supports two production-grade GPU Image-to-3D backends behind one clean interface:
  1. `trellis2`  (Default, MIT License): Microsoft TRELLIS.2-4B O-Voxel Transformer
                 (`microsoft/TRELLIS.2-4B`) -> full PBR (BaseColor, Roughness, Metallic, Opacity),
                 open surfaces & sharp topology, 512^3 (~3s) / 1024^3 (~17s) / 1536^3 (~60s),
                 native 2048px-4096px `.glb` via `o_voxel.postprocess.to_glb`.
  2. `hunyuan21` (Hunyuan3D-2.1 Community License): Tencent Hunyuan3D-Shape-v2-1 (3.3B) +
                 Hunyuan3D-Paint-v2-1 (2B 6-view PBR texture synthesis + Real-ESRGAN 4x),
                 ~29 GB VRAM (fits cleanly on a single 48 GB L40S / A100-80GB).

Models are lazy-loaded per container and cached across warm serverless invocations.
"""
from __future__ import annotations

import gc
import io
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from PIL import Image

try:
    from .schema import (
        GenerateRequest,
        GenerateResponse,
        decode_bytes_b64,
        encode_bytes_b64,
        sha256_hex,
    )
except ImportError:
    from schema import (
        GenerateRequest,
        GenerateResponse,
        decode_bytes_b64,
        encode_bytes_b64,
        sha256_hex,
    )


def _gpu_name() -> str:
    try:
        import torch

        if torch.cuda.is_available():
            return f"{torch.cuda.get_device_name(0)} ({torch.cuda.get_device_properties(0).total_memory // (1024 ** 3)}GB)"
    except Exception:
        pass
    return "cpu"


class ServerlessGPURunner:
    """Lazy-loading, warm-cached GPU inference runner shared by Modal & RunPod workers."""

    def __init__(self) -> None:
        self._loaded_name: str | None = None
        self._trellis2_pipe: Any = None
        self._hy3d_shape: Any = None
        self._hy3d_paint: Any = None

    def _unload(self) -> None:
        self._trellis2_pipe = None
        self._hy3d_shape = None
        self._hy3d_paint = None
        self._loaded_name = None
        gc.collect()
        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def _ensure_trellis2(self) -> Any:
        if self._loaded_name == "trellis2" and self._trellis2_pipe is not None:
            return self._trellis2_pipe
        self._unload()
        os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        os.environ.setdefault("ATTN_BACKEND", "sdpa")
        os.environ.setdefault("SPARSE_ATTN_BACKEND", "xformers")
        trellis_root = os.environ.get("TRELLIS2_DIR", "/opt/TRELLIS.2")
        if os.path.isdir(trellis_root) and trellis_root not in sys.path:
            sys.path.insert(0, trellis_root)
        # Swap gated/non-commercial briaai/RMBG-2.0 (CC BY-NC 4.0) for MIT ZhengPeng7/BiRefNet.
        # Patch BOTH rembg.BiRefNet AND transformers.AutoModelForImageSegmentation so every load path redirects cleanly.
        mit_rembg = os.environ.get("REMBG_MODEL", "ZhengPeng7/BiRefNet")
        try:
            from transformers import AutoModelForImageSegmentation as _AutoSeg

            if not getattr(_AutoSeg.from_pretrained, "_i2m_mit_patched", False):
                _orig_seg_fp = _AutoSeg.from_pretrained

                def _mit_seg_fp(pretrained_model_name_or_path, *args, **kwargs):
                    if "RMBG-2.0" in str(pretrained_model_name_or_path):
                        pretrained_model_name_or_path = mit_rembg
                    return _orig_seg_fp(pretrained_model_name_or_path, *args, **kwargs)

                _mit_seg_fp._i2m_mit_patched = True
                _AutoSeg.from_pretrained = _mit_seg_fp
        except Exception:
            pass
        try:
            from trellis2.pipelines import rembg as _rembg

            if not getattr(_rembg.BiRefNet, "_i2m_mit_patched", False):
                _orig_biref_init = _rembg.BiRefNet.__init__

                def _mit_biref_init(self_obj, model_name: str = mit_rembg, *args, **kwargs):
                    if "RMBG-2.0" in str(model_name):
                        model_name = mit_rembg
                    return _orig_biref_init(self_obj, model_name, *args, **kwargs)

                _rembg.BiRefNet.__init__ = _mit_biref_init
                _rembg.BiRefNet._i2m_mit_patched = True
        except Exception:
            pass

        from trellis2.pipelines import Trellis2ImageTo3DPipeline
        try:
            from trellis2.modules.attention import config as _attn_cfg
            _attn_cfg.BACKEND = "sdpa"
        except Exception:
            pass
        try:
            from trellis2.modules.sparse import config as _sparse_cfg
            _sparse_cfg.ATTN = "xformers"
            if hasattr(_sparse_cfg, "set_attn_backend"):
                _sparse_cfg.set_attn_backend("xformers")
        except Exception:
            pass

        repo = os.environ.get("TRELLIS2_MODEL", "microsoft/TRELLIS.2-4B")
        pipe = Trellis2ImageTo3DPipeline.from_pretrained(repo)
        pipe.cuda()
        self._trellis2_pipe = pipe
        self._loaded_name = "trellis2"
        return pipe

    def _ensure_hunyuan21(self) -> tuple[Any, Any]:
        if self._loaded_name == "hunyuan21" and self._hy3d_shape is not None and self._hy3d_paint is not None:
            return self._hy3d_shape, self._hy3d_paint
        self._unload()
        hy_root = os.environ.get("HUNYUAN3D21_DIR", "/opt/Hunyuan3D-2.1")
        for sub in ("hy3dshape", "hy3dpaint"):
            p = os.path.join(hy_root, sub)
            if os.path.isdir(p) and p not in sys.path:
                sys.path.insert(0, p)
        from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
        from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

        repo = os.environ.get("HUNYUAN21_MODEL", "tencent/Hunyuan3D-2.1")
        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(repo)
        paint_cfg = Hunyuan3DPaintConfig(max_num_view=6, resolution=512)
        paint_pipe = Hunyuan3DPaintPipeline(paint_cfg)
        self._hy3d_shape = shape_pipe
        self._hy3d_paint = paint_pipe
        self._loaded_name = "hunyuan21"
        return shape_pipe, paint_pipe

    def _run_trellis2(self, img: Image.Image, req: GenerateRequest, workdir: Path) -> tuple[Path, dict[str, Any]]:
        import o_voxel

        pipe = self._ensure_trellis2()
        res_map = {512: "512", 768: "1024_cascade", 1024: "1024_cascade", 1536: "1536_cascade"}
        pipeline_type = res_map.get(req.resolution, "1024_cascade")
        run_kwargs: dict[str, Any] = {"seed": int(req.seed)}
        try:
            # TRELLIS.2 supports pipeline_type ("512" | "1024_cascade" | "1536_cascade")
            mesh = pipe.run(img, pipeline_type=pipeline_type, **run_kwargs)[0]
        except TypeError:
            mesh = pipe.run(img, **run_kwargs)[0]

        mesh.simplify(16_777_216)  # nvdiffrast limit from official TRELLIS.2 README
        glb = o_voxel.postprocess.to_glb(
            vertices=mesh.vertices,
            faces=mesh.faces,
            attr_volume=mesh.attrs,
            coords=mesh.coords,
            attr_layout=mesh.layout,
            voxel_size=mesh.voxel_size,
            aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
            decimation_target=int(req.decimation_target),
            texture_size=int(req.texture_size),
            remesh=bool(req.remesh),
            remesh_band=1,
            remesh_project=0,
            verbose=False,
        )
        out_glb = workdir / f"{req.name}.glb"
        glb.export(str(out_glb), extension_webp=bool(req.webp_textures))
        return out_glb, {
            "pipeline_type": pipeline_type,
            "texture_size": req.texture_size,
            "decimation_target": req.decimation_target,
            "webp_textures": bool(req.webp_textures),
            "license": "MIT",
        }

    def _run_hunyuan21(self, img: Image.Image, req: GenerateRequest, workdir: Path) -> tuple[Path, dict[str, Any]]:
        import torch

        shape_pipe, paint_pipe = self._ensure_hunyuan21()
        in_png = workdir / "input.png"
        img.save(in_png)

        gen = torch.Generator(device="cuda").manual_seed(int(req.seed)) if torch.cuda.is_available() else None
        shape_kwargs: dict[str, Any] = {"image": str(in_png)}
        if gen is not None:
            shape_kwargs["generator"] = gen
        mesh_untextured = shape_pipe(**shape_kwargs)[0]
        raw_glb = workdir / "shape_raw.glb"
        mesh_untextured.export(str(raw_glb))

        out_glb = workdir / f"{req.name}.glb"
        painted = paint_pipe(str(raw_glb), image_path=str(in_png), output_mesh_path=str(out_glb))
        if isinstance(painted, (str, Path)) and Path(painted).exists():
            out_glb = Path(painted)
        elif not out_glb.exists() and hasattr(painted, "export"):
            painted.export(str(out_glb))
        return out_glb, {
            "views": 6,
            "texture_size": req.texture_size,
            "license": "Hunyuan3D-2.1-Community",
        }

    def generate(self, req: GenerateRequest) -> GenerateResponse:
        t0 = time.time()
        try:
            req.validate()
            raw_img = decode_bytes_b64(req.image_b64)
            img = Image.open(io.BytesIO(raw_img))
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")

            with tempfile.TemporaryDirectory(prefix="i2m_gpu_") as tmp:
                workdir = Path(tmp)
                if req.model == "trellis2":
                    out_glb, meta = self._run_trellis2(img, req, workdir)
                elif req.model == "hunyuan21":
                    out_glb, meta = self._run_hunyuan21(img, req, workdir)
                else:
                    raise ValueError(f"Unknown model: {req.model}")

                glb_bytes = out_glb.read_bytes()
                return GenerateResponse(
                    ok=True,
                    model=req.model,
                    glb_b64=encode_bytes_b64(glb_bytes),
                    glb_bytes=len(glb_bytes),
                    glb_sha256=sha256_hex(glb_bytes),
                    elapsed_s=round(time.time() - t0, 2),
                    gpu=_gpu_name(),
                    meta=meta,
                )
        except Exception as exc:
            return GenerateResponse(
                ok=False,
                model=req.model,
                elapsed_s=round(time.time() - t0, 2),
                gpu=_gpu_name(),
                error=f"{type(exc).__name__}: {exc}",
            )


# Singleton warm runner reused across serverless container invocations
_RUNNER: ServerlessGPURunner | None = None


def get_runner() -> ServerlessGPURunner:
    global _RUNNER
    if _RUNNER is None:
        _RUNNER = ServerlessGPURunner()
    return _RUNNER
