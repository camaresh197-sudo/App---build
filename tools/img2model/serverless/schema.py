"""Shared request/response schema and helpers for the img2model Serverless GPU API.

Used identically by:
  - `modal_app.py`      (Modal FastAPI ASGI app on L40S / A100)
  - `runpod_handler.py` (RunPod Serverless worker)
  - `engine/remote.py`  (Local CLI / web-app HTTP client)

Zero heavy dependencies (stdlib + optional pydantic/PIL) so both client and server import cleanly.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
from dataclasses import asdict, dataclass, field
from typing import Any

SUPPORTED_MODELS = ("trellis2", "hunyuan21", "hunyuan2mv")
DEFAULT_GPU_MODEL = "trellis2"


@dataclass
class GenerateRequest:
    """JSON payload accepted by POST /v1/generate and RunPod `input`."""

    image_b64: str
    model: str = DEFAULT_GPU_MODEL           # "trellis2" (MIT 4B O-Voxel) | "hunyuan21" (3.3B + 2B PBR Paint)
    extra_views_b64: dict[str, str] = field(default_factory=dict)  # optional {"side_r": ..., "back": ...}
    resolution: int = 1024                   # TRELLIS.2: 512 | 1024 | 1536; Hunyuan2.1 Paint: 512 | 768
    texture_size: int = 2048                 # Exported PBR texture resolution: 1024 | 2048 | 4096
    decimation_target: int = 100000          # High-detail triangle budget (avoids o_voxel limb speckles; decimate locally for low-poly LODs)
    seed: int = 42
    remesh: bool = True                      # Clean remeshing in TRELLIS.2 o_voxel.postprocess.to_glb
    webp_textures: bool = False              # Set True for 3-4x smaller mobile-streaming GLBs (EXT_texture_webp)
    name: str = "asset"

    def validate(self) -> None:
        if not self.image_b64 or not isinstance(self.image_b64, str):
            raise ValueError("image_b64 must be a non-empty base64 string")
        if self.model not in SUPPORTED_MODELS:
            raise ValueError(f"Unsupported model '{self.model}'. Expected one of {SUPPORTED_MODELS}")
        if self.resolution not in (512, 768, 1024, 1536):
            raise ValueError(f"Unsupported resolution {self.resolution}; expected 512, 768, 1024, or 1536")
        if self.texture_size not in (1024, 2048, 4096):
            raise ValueError(f"Unsupported texture_size {self.texture_size}; expected 1024, 2048, or 4096")
        if not (5000 <= int(self.decimation_target) <= 2_000_000):
            raise ValueError("decimation_target must be between 5000 and 2000000")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenerateRequest":
        req = cls(
            image_b64=str(data.get("image_b64", "")),
            model=str(data.get("model", DEFAULT_GPU_MODEL)),
            extra_views_b64=dict(data.get("extra_views_b64") or {}),
            resolution=int(data.get("resolution", 1024)),
            texture_size=int(data.get("texture_size", 2048)),
            decimation_target=int(data.get("decimation_target", 32000)),
            seed=int(data.get("seed", 42)),
            remesh=bool(data.get("remesh", True)),
            webp_textures=bool(data.get("webp_textures", False)),
            name=str(data.get("name", "asset")),
        )
        req.validate()
        return req


@dataclass
class GenerateResponse:
    """JSON payload returned by POST /v1/generate and RunPod handler."""

    ok: bool
    model: str
    glb_b64: str = ""
    glb_bytes: int = 0
    glb_sha256: str = ""
    elapsed_s: float = 0.0
    gpu: str = ""
    meta: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GenerateResponse":
        return cls(
            ok=bool(data.get("ok", False)),
            model=str(data.get("model", "")),
            glb_b64=str(data.get("glb_b64", "")),
            glb_bytes=int(data.get("glb_bytes", 0)),
            glb_sha256=str(data.get("glb_sha256", "")),
            elapsed_s=float(data.get("elapsed_s", 0.0)),
            gpu=str(data.get("gpu", "")),
            meta=dict(data.get("meta") or {}),
            error=str(data.get("error", "")),
        )


def encode_bytes_b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def decode_bytes_b64(b64_str: str) -> bytes:
    # Strip optional data URL prefix (e.g. "data:image/png;base64,...")
    if "," in b64_str[:64] and b64_str.startswith("data:"):
        b64_str = b64_str.split(",", 1)[1]
    return base64.b64decode(b64_str)


def encode_pil_png_b64(pil_img) -> str:
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return encode_bytes_b64(buf.getvalue())


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def verify_bearer_token(auth_header: str | None, expected_token: str | None = None) -> bool:
    """Constant-time bearer token verification. If no server token is configured, allow open dev access."""
    expected = expected_token if expected_token is not None else os.environ.get("IMG2MODEL_API_KEY", "").strip()
    if not expected:
        return True
    if not auth_header:
        return False
    prefix = "Bearer "
    provided = auth_header[len(prefix):].strip() if auth_header.startswith(prefix) else auth_header.strip()
    return hmac.compare_digest(provided, expected)
