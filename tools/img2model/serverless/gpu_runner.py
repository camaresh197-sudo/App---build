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
        self._hy3d_mv: Any = None

    def _unload(self) -> None:
        self._trellis2_pipe = None
        self._hy3d_shape = None
        self._hy3d_paint = None
        self._hy3d_mv = None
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
        for sub in ("", "hy3dshape", "hy3dpaint"):
            p = os.path.join(hy_root, sub) if sub else hy_root
            if os.path.isdir(p) and p not in sys.path:
                sys.path.insert(0, p)
        try:
            from torchvision_fix import apply_fix
            apply_fix()
        except Exception:
            pass
        from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
        from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

        repo = os.environ.get("HUNYUAN21_MODEL", "tencent/Hunyuan3D-2.1")
        shape_pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(repo)
        paint_res = int(os.environ.get("HUNYUAN21_PAINT_RES", "768"))
        paint_views = int(os.environ.get("HUNYUAN21_PAINT_VIEWS", "6"))
        paint_cfg = Hunyuan3DPaintConfig(max_num_view=paint_views, resolution=paint_res)
        paint_cfg.realesrgan_ckpt_path = os.path.join(hy_root, "hy3dpaint/ckpt/RealESRGAN_x4plus.pth")
        paint_cfg.multiview_cfg_path = os.path.join(hy_root, "hy3dpaint/cfgs/hunyuan-paint-pbr.yaml")
        paint_cfg.custom_pipeline = os.path.join(hy_root, "hy3dpaint/hunyuanpaintpbr")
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
        import numpy as np
        import torch
        import trimesh

        shape_pipe, paint_pipe = self._ensure_hunyuan21()
        # Strip background if input has no real transparency so ShapeVAE never extrudes a photo rectangle
        shape_img = img
        has_alpha = (shape_img.mode == "RGBA") and (int(np.asarray(shape_img.getchannel("A")).min()) < 250)
        if not has_alpha:
            try:
                from rembg import remove as rembg_remove
                shape_img = rembg_remove(shape_img.convert("RGB")).convert("RGBA")
            except Exception:
                from hy3dshape.rembg import BackgroundRemover
                shape_img = BackgroundRemover()(shape_img.convert("RGB")).convert("RGBA")
        # Tight-crop alpha and center inside a 768x768 transparent square canvas with margin
        arr = np.asarray(shape_img)
        ys, xs = np.where(arr[:, :, 3] > 16)
        if len(ys) > 16:
            crop = shape_img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
            side = 768
            sc = (side * 0.86) / max(crop.width, crop.height)
            nw, nh = max(1, int(round(crop.width * sc))), max(1, int(round(crop.height * sc)))
            res = crop.resize((nw, nh), Image.LANCZOS)
            sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            sq.paste(res, ((side - nw) // 2, (side - nh) // 2))
            shape_img = sq
        in_png = workdir / "input.png"
        shape_img.save(in_png)

        gen = torch.Generator(device="cuda").manual_seed(int(req.seed)) if torch.cuda.is_available() else None
        shape_kwargs: dict[str, Any] = {"image": shape_img}
        if gen is not None:
            shape_kwargs["generator"] = gen
        mesh_untextured = shape_pipe(**shape_kwargs)[0]
        # Simplify raw ShapeVAE mesh in-memory (<=60k tris) so xatlas UV unwrap finishes in ~2-3s
        # instead of stalling on 560k faces.
        paint_target = max(10000, min(int(req.decimation_target), 60000))
        if hasattr(mesh_untextured, "faces") and len(mesh_untextured.faces) > paint_target:
            try:
                import fast_simplification
                v_in = np.asarray(mesh_untextured.vertices, dtype=np.float32)
                f_in = np.asarray(mesh_untextured.faces, dtype=np.int32)
                v_out, f_out = fast_simplification.simplify(v_in, f_in, target_count=int(paint_target))
                mesh_untextured = trimesh.Trimesh(vertices=v_out, faces=f_out, process=False)
            except Exception:
                import pymeshlab
                ms = pymeshlab.MeshSet()
                ms.add_mesh(pymeshlab.Mesh(
                    vertex_matrix=np.asarray(mesh_untextured.vertices, dtype=np.float64),
                    face_matrix=np.asarray(mesh_untextured.faces, dtype=np.int32),
                ))
                ms.meshing_decimation_quadric_edge_collapse(targetfacenum=paint_target, preservenormal=True)
                cm = ms.current_mesh()
                mesh_untextured = trimesh.Trimesh(
                    vertices=cm.vertex_matrix(),
                    faces=cm.face_matrix(),
                    process=False,
                )
        raw_glb = workdir / "shape_raw.glb"
        mesh_untextured.export(str(raw_glb))

        out_obj = workdir / f"{req.name}_painted.obj"
        painted_path = paint_pipe(
            mesh_path=str(raw_glb),
            image_path=shape_img,
            output_mesh_path=str(out_obj),
            use_remesh=False,
            save_glb=False,
        )
        obj_file = Path(painted_path) if isinstance(painted_path, (str, Path)) and Path(painted_path).exists() else out_obj

        # Pack textured OBJ + PBR albedo/metallic/roughness into a clean glTF 2.0 GLB via trimesh
        out_glb = workdir / f"{req.name}.glb"
        tm = trimesh.load(str(obj_file), force="mesh")
        base = obj_file.with_suffix("")
        def _find_tex(suffix: str) -> Path | None:
            for ext in (".jpg", ".png", ".jpeg"):
                cand = Path(f"{base}{suffix}{ext}")
                if cand.exists():
                    return cand
            return None

        diff_p = _find_tex("")
        met_p = _find_tex("_metallic")
        rgh_p = _find_tex("_roughness")
        if diff_p is not None:
            diff_im = Image.open(diff_p).convert("RGB")
            mr_im = None
            if met_p is not None or rgh_p is not None:
                sz = diff_im.size
                r_ch = np.asarray(Image.open(rgh_p).convert("L").resize(sz, Image.BILINEAR), dtype=np.uint8) if rgh_p else np.full((sz[1], sz[0]), 200, dtype=np.uint8)
                m_ch = np.asarray(Image.open(met_p).convert("L").resize(sz, Image.BILINEAR), dtype=np.uint8) if met_p else np.zeros((sz[1], sz[0]), dtype=np.uint8)
                z_ch = np.zeros_like(r_ch)
                # glTF 2.0 metallicRoughnessTexture: G = roughness, B = metallic
                mr_im = Image.fromarray(np.stack([z_ch, r_ch, m_ch], axis=-1), "RGB")
            mat = trimesh.visual.material.PBRMaterial(
                baseColorTexture=diff_im,
                metallicRoughnessTexture=mr_im,
                metallicFactor=1.0 if mr_im is not None else 0.0,
                roughnessFactor=1.0 if mr_im is not None else 0.72,
            )
            if hasattr(tm.visual, "uv") and tm.visual.uv is not None:
                tm.visual = trimesh.visual.TextureVisuals(uv=tm.visual.uv, material=mat)
        # Ensure smooth per-vertex normals are baked into the glTF binary for mobile/game engines
        _ = tm.vertex_normals
        tm.export(str(out_glb), include_normals=True)
        return out_glb, {
            "paint_views": int(os.environ.get("HUNYUAN21_PAINT_VIEWS", "6")),
            "paint_res": int(os.environ.get("HUNYUAN21_PAINT_RES", "768")),
            "texture_size": req.texture_size,
            "license": "Hunyuan3D-2.1-Community",
        }

    @staticmethod
    def _prep_rgba_square(img: Image.Image, side: int = 768) -> Image.Image:
        import numpy as np

        has_alpha = (img.mode == "RGBA") and (int(np.asarray(img.getchannel("A")).min()) < 250)
        out = img
        if not has_alpha:
            from rembg import remove as rembg_remove
            out = rembg_remove(img.convert("RGB")).convert("RGBA")
        arr = np.asarray(out)
        ys, xs = np.where(arr[:, :, 3] > 16)
        if len(ys) > 16:
            crop = out.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
            sc = (side * 0.86) / max(crop.width, crop.height)
            nw, nh = max(1, int(round(crop.width * sc))), max(1, int(round(crop.height * sc)))
            res = crop.resize((nw, nh), Image.LANCZOS)
            sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            sq.paste(res, ((side - nw) // 2, (side - nh) // 2))
            return sq
        return out

    def _ensure_hunyuan2mv(self) -> Any:
        if self._loaded_name == "hunyuan2mv" and self._hy3d_mv is not None:
            return self._hy3d_mv
        self._unload()
        hy2_root = os.environ.get("HUNYUAN3D2_DIR", "/opt/Hunyuan3D-2")
        if os.path.isdir(hy2_root) and hy2_root not in sys.path:
            sys.path.insert(0, hy2_root)
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline

        repo = os.environ.get("HUNYUAN2MV_MODEL", "tencent/Hunyuan3D-2mv")
        sub = os.environ.get("HUNYUAN2MV_SUBFOLDER", "hunyuan3d-dit-v2-mv")
        pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(repo, subfolder=sub, variant="fp16")
        self._hy3d_mv = pipe
        self._loaded_name = "hunyuan2mv"
        return pipe

    def _run_hunyuan2mv(self, img: Image.Image, req: GenerateRequest, workdir: Path) -> tuple[Path, dict[str, Any]]:
        import numpy as np
        import torch
        import trimesh

        pipe = self._ensure_hunyuan2mv()
        mv_images: dict[str, Image.Image] = {"front": self._prep_rgba_square(img)}
        role_map = {
            "left": "left",
            "side_r": "left",   # engine/views.py side_r faces left (matching Hunyuan3D-2mv left.png)
            "right": "right",
            "side_l": "right",  # engine/views.py side_l faces right
            "back": "back",
        }
        for k, vb64 in (req.extra_views_b64 or {}).items():
            mv_key = role_map.get(k.lower())
            if not mv_key or mv_key in mv_images:
                continue
            vi = Image.open(io.BytesIO(decode_bytes_b64(vb64)))
            if vi.mode not in ("RGB", "RGBA"):
                vi = vi.convert("RGBA")
            mv_images[mv_key] = self._prep_rgba_square(vi)

        octree_res = 380 if req.resolution >= 768 else 256
        gen = torch.Generator(device="cuda").manual_seed(int(req.seed)) if torch.cuda.is_available() else None
        mesh = pipe(
            image=mv_images,
            num_inference_steps=50,
            octree_resolution=octree_res,
            num_chunks=20000,
            generator=gen,
            output_type="trimesh",
        )[0]

        target_faces = max(10000, int(req.decimation_target))
        if hasattr(mesh, "faces") and len(mesh.faces) > target_faces:
            import fast_simplification
            v_out, f_out = fast_simplification.simplify(
                np.asarray(mesh.vertices, dtype=np.float32),
                np.asarray(mesh.faces, dtype=np.int32),
                target_count=target_faces,
            )
            mesh = trimesh.Trimesh(vertices=v_out, faces=f_out, process=False)

        _ = mesh.vertex_normals
        out_glb = workdir / f"{req.name}.glb"
        mesh.export(str(out_glb), include_normals=True)
        return out_glb, {
            "views_used": sorted(mv_images.keys()),
            "octree_resolution": octree_res,
            "tris": int(len(mesh.faces)),
            "license": "Hunyuan3D-2-Community",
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
                elif req.model == "hunyuan2mv":
                    out_glb, meta = self._run_hunyuan2mv(img, req, workdir)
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
