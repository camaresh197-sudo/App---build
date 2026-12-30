"""RunPod Serverless GPU Worker for img2model.

Uses the exact same `GenerateRequest` / `GenerateResponse` contract and `ServerlessGPURunner`
as `modal_app.py`. Build with `Dockerfile.runpod` and deploy as a RunPod Serverless Endpoint
on L40S (48 GB) or A100 (80 GB) with scale-to-zero (`min_workers=0`).

RunPod request payload:
  POST https://api.runpod.ai/v2/<ENDPOINT_ID>/runsync
  Headers: Authorization: Bearer <RUNPOD_API_KEY>
  Body: {"input": {"image_b64": "...", "model": "trellis2", "resolution": 1024, "texture_size": 2048}}
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from gpu_runner import get_runner
from schema import GenerateRequest


def handler(job: dict[str, Any]) -> dict[str, Any]:
    """RunPod serverless entrypoint: accepts `job["input"]` matching `GenerateRequest`."""
    payload = job.get("input") or {}
    req = GenerateRequest.from_dict(payload)
    resp = get_runner().generate(req)
    return resp.to_dict()


if __name__ == "__main__":
    import runpod

    runpod.serverless.start({"handler": handler})
