"""Modal Serverless GPU App for img2model (scales to $0 when idle, ~15-35s on L40S 48GB).

Deploy in 2 commands (from repo root):
  pip install modal && modal setup
  modal deploy tools/img2model/serverless/modal_app.py

Optional API key protection (recommended before exposing to a public app):
  modal secret create img2model-api-key IMG2MODEL_API_KEY="your-strong-random-token"
  IMG2MODEL_USE_SECRET=1 modal deploy tools/img2model/serverless/modal_app.py

Choose which model container to bake into the image (default: MIT TRELLIS.2-4B):
  IMG2MODEL_GPU_FLAVOR=trellis2 modal deploy tools/img2model/serverless/modal_app.py
  IMG2MODEL_GPU_FLAVOR=hunyuan21 modal deploy tools/img2model/serverless/modal_app.py

Endpoints exposed after deploy:
  GET  https://<workspace>--img2model-gpu-api.modal.run/health
  POST https://<workspace>--img2model-gpu-api.modal.run/v1/generate       (JSON -> JSON with base64 GLB)
  POST https://<workspace>--img2model-gpu-api.modal.run/v1/generate/glb   (JSON -> raw model/gltf-binary)
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import modal

APP_NAME = os.environ.get("IMG2MODEL_MODAL_APP", "img2model-gpu")
GPU_TYPE = os.environ.get("IMG2MODEL_MODAL_GPU", "L40S")  # 48GB VRAM fits TRELLIS.2-4B & Hunyuan3D-2.1+Paint
GPU_FLAVOR = os.environ.get("IMG2MODEL_GPU_FLAVOR", "trellis2")  # "trellis2" (MIT) | "hunyuan21"
USE_SECRET = os.environ.get("IMG2MODEL_USE_SECRET", "0") == "1"
USE_HF_SECRET = os.environ.get("IMG2MODEL_HF_SECRET", "0") == "1"

HERE = Path(__file__).resolve().parent
HF_CACHE_DIR = "/root/.cache/huggingface"

app = modal.App(APP_NAME)
hf_volume = modal.Volume.from_name("img2model-hf-cache", create_if_missing=True)

_SECRETS = [modal.Secret.from_name("img2model-api-key")] if USE_SECRET else []
# Always include hf-token unconditionally so local deploy and remote container hydration see identical Modal deps.
_GPU_SECRETS = [modal.Secret.from_name("hf-token")] + _SECRETS


def _build_trellis2_image() -> modal.Image:
    return (
        modal.Image.from_registry("nvidia/cuda:12.4.1-devel-ubuntu22.04", add_python="3.11")
        .apt_install(
            "git", "wget", "curl", "build-essential", "clang", "cmake", "ninja-build",
            "libgl1", "libglib2.0-0", "libegl1", "libgles2", "libxrender1", "libxi6",
        )
        .env({
            "CUDA_HOME": "/usr/local/cuda-12.4",
            "TORCH_CUDA_ARCH_LIST": "8.9;9.0",  # L40S (Ada 8.9) + H100 (Hopper 9.0)
            "HF_HOME": HF_CACHE_DIR,
            "OPENCV_IO_ENABLE_OPENEXR": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        })
        .pip_install(
            "torch==2.6.0", "torchvision==0.21.0", "torchaudio==2.6.0",
            extra_index_url="https://download.pytorch.org/whl/cu124",
        )
        .pip_install(
            "fastapi[standard]>=0.115", "pillow", "numpy", "scipy",
            "huggingface_hub", "trimesh", "imageio", "opencv-python-headless",
        )
        .run_commands(
            "git clone --depth 1 --recursive https://github.com/microsoft/TRELLIS.2.git /opt/TRELLIS.2",
        )
        .run_commands(
            "cd /opt/TRELLIS.2 && bash setup.sh --basic --flash-attn --nvdiffrast --nvdiffrec --cumesh --o-voxel --flexgemm",
            gpu="L40S",
        )
        .pip_install("einops", "kornia", "timm", "transformers>=4.56,<5")
        .pip_install(
            "xformers==0.0.29.post3",
            extra_index_url="https://download.pytorch.org/whl/cu124",
        )
        .add_local_file(HERE / "schema.py", remote_path="/app/schema.py")
        .add_local_file(HERE / "gpu_runner.py", remote_path="/app/gpu_runner.py")
    )


def _build_hunyuan21_image() -> modal.Image:
    return (
        modal.Image.from_registry("nvidia/cuda:12.4.1-devel-ubuntu22.04", add_python="3.11")
        .apt_install(
            "git", "wget", "curl", "build-essential", "clang", "cmake", "ninja-build",
            "libgl1", "libglib2.0-0", "libegl1", "libgles2", "libxrender1",
        )
        .env({
            "CUDA_HOME": "/usr/local/cuda-12.4",
            "TORCH_CUDA_ARCH_LIST": "8.9;9.0",
            "HF_HOME": HF_CACHE_DIR,
        })
        .pip_install(
            "torch==2.5.1", "torchvision==0.20.1", "torchaudio==2.5.1",
            extra_index_url="https://download.pytorch.org/whl/cu124",
        )
        .pip_install(
            "fastapi[standard]>=0.115", "pillow", "numpy<2", "scipy", "einops", "pandas",
            "huggingface_hub>=0.26,<0.32", "transformers==4.46.0", "diffusers==0.30.0",
            "accelerate==1.1.1", "safetensors", "pytorch-lightning", "torchmetrics",
            "opencv-python-headless", "imageio", "scikit-image", "rembg", "onnxruntime",
            "realesrgan", "basicsr", "trimesh", "pymeshlab", "pygltflib", "xatlas",
            "omegaconf", "pyyaml", "configargparse", "tqdm", "psutil", "pybind11", "ninja",
            "cupy-cuda12x",
        )
        .run_commands(
            "git clone --depth 1 https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1.git /opt/Hunyuan3D-2.1",
            "mkdir -p /opt/Hunyuan3D-2.1/hy3dpaint/ckpt && wget -q https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth -P /opt/Hunyuan3D-2.1/hy3dpaint/ckpt",
        )
        .run_commands(
            "cd /opt/Hunyuan3D-2.1/hy3dpaint/custom_rasterizer && pip install --no-build-isolation -e .",
            "cd /opt/Hunyuan3D-2.1/hy3dpaint/DifferentiableRenderer && bash compile_mesh_painter.sh",
            gpu="L40S",
        )
        .pip_install("timm", "kornia", "peft", "sentencepiece", "ftfy", "fast-simplification")
        .apt_install("libopengl0")
        .run_commands("git clone --depth 1 https://github.com/Tencent-Hunyuan/Hunyuan3D-2.git /opt/Hunyuan3D-2")
        .add_local_file(HERE / "schema.py", remote_path="/app/schema.py")
        .add_local_file(HERE / "gpu_runner.py", remote_path="/app/gpu_runner.py")
    )


gpu_image = _build_hunyuan21_image() if GPU_FLAVOR == "hunyuan21" else _build_trellis2_image()

web_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("fastapi[standard]>=0.115", "pillow")
    .add_local_file(HERE / "schema.py", remote_path="/app/schema.py")
)


@app.cls(
    image=gpu_image,
    gpu=GPU_TYPE,
    timeout=600,
    scaledown_window=120,
    volumes={HF_CACHE_DIR: hf_volume},
    secrets=_GPU_SECRETS,
)
class GPUWorker:
    """Warm-cached serverless GPU container — scales down to $0 after 2 min idle."""

    @modal.enter()
    def warmup(self) -> None:
        import sys

        if "/app" not in sys.path:
            sys.path.insert(0, "/app")
        from gpu_runner import get_runner

        self.runner = get_runner()

    @modal.method()
    def run_generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        from schema import GenerateRequest

        req = GenerateRequest.from_dict(payload)
        resp = self.runner.generate(req)
        hf_volume.commit()
        return resp.to_dict()


@app.function(image=web_image, secrets=_SECRETS, timeout=620)
@modal.asgi_app()
def api():
    """Lightweight CPU HTTP gateway (keeps GPU billing strictly at 0s until POST /v1/generate)."""
    import sys

    if "/app" not in sys.path:
        sys.path.insert(0, "/app")
    from fastapi import FastAPI, Header, HTTPException, Response
    from fastapi.middleware.cors import CORSMiddleware
    from schema import DEFAULT_GPU_MODEL, SUPPORTED_MODELS, GenerateRequest, decode_bytes_b64, verify_bearer_token

    web = FastAPI(title="img2model Serverless GPU API", version="1.0.0")
    web.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @web.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "provider": "modal",
            "gpu": GPU_TYPE,
            "flavor": GPU_FLAVOR,
            "default_model": DEFAULT_GPU_MODEL,
            "supported_models": list(SUPPORTED_MODELS),
            "auth_required": bool(os.environ.get("IMG2MODEL_API_KEY", "").strip()),
        }

    @web.post("/v1/generate")
    async def generate_json(body: dict[str, Any], authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if not verify_bearer_token(authorization):
            raise HTTPException(status_code=401, detail="Invalid or missing Bearer token")
        try:
            req = GenerateRequest.from_dict(body)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        result = GPUWorker().run_generate.remote(req.to_dict())
        if not result.get("ok"):
            raise HTTPException(status_code=500, detail=result.get("error", "GPU inference failed"))
        return result

    @web.post("/v1/generate/glb")
    async def generate_glb(body: dict[str, Any], authorization: str | None = Header(default=None)) -> Response:
        result = await generate_json(body, authorization=authorization)
        glb_bytes = decode_bytes_b64(result["glb_b64"])
        name = str(body.get("name", "asset")).replace('"', "")
        return Response(
            content=glb_bytes,
            media_type="model/gltf-binary",
            headers={
                "Content-Disposition": f'attachment; filename="{name}.glb"',
                "X-Elapsed-Seconds": str(result.get("elapsed_s", "")),
                "X-GPU-Model": str(result.get("model", "")),
                "X-GLB-SHA256": str(result.get("glb_sha256", "")),
            },
        )

    return web
