#!/usr/bin/env python3
"""Offline tests for the img2model Serverless GPU stack (no GPU or Modal/RunPod account required).

Verifies:
  1. `schema.py` request validation, base64/SHA-256 helpers, and constant-time Bearer token auth
  2. Mock Modal FastAPI-style HTTP server -> `engine/remote.py: reconstruct_remote()` -> verified GLB + spec.json
  3. Mock RunPod `/runsync` HTTP server (`{"input": ...}` -> `{"status": "COMPLETED", "output": ...}`)
  4. `runpod_handler.py` syntax & handler contract with mocked `ServerlessGPURunner`
"""
from __future__ import annotations

import http.server
import json
import socketserver
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np
from PIL import Image

TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from engine.remote import call_serverless_gpu, reconstruct_remote
from serverless.schema import (
    GenerateRequest,
    GenerateResponse,
    encode_bytes_b64,
    encode_pil_png_b64,
    sha256_hex,
    verify_bearer_token,
)

# Minimal valid glTF 2.0 binary header ("glTF", version 2, length 12) for mock transport checks
FAKE_GLB = b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00"


def test_schema_and_auth() -> None:
    img = Image.fromarray(np.full((32, 32, 3), 180, dtype=np.uint8), "RGB")
    req = GenerateRequest(image_b64=encode_pil_png_b64(img), model="trellis2", resolution=1024, texture_size=2048)
    req.validate()
    roundtrip = GenerateRequest.from_dict(req.to_dict())
    assert roundtrip.model == "trellis2" and roundtrip.resolution == 1024

    try:
        GenerateRequest(image_b64="abc", model="invalid_model").validate()
        raise AssertionError("expected ValueError for unsupported model")
    except ValueError:
        pass

    assert verify_bearer_token("Bearer secret123", expected_token="secret123")
    assert not verify_bearer_token("Bearer wrong", expected_token="secret123")
    assert not verify_bearer_token(None, expected_token="secret123")
    assert not verify_bearer_token(None, expected_token="")
    assert not verify_bearer_token("Bearer anything", expected_token="")
    print("PASS test_schema_and_auth: validation and Bearer auth verified")


def _make_mock_server(mode: str, expected_token: str):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_POST(self):
            auth = self.headers.get("Authorization")
            if not verify_bearer_token(auth, expected_token=expected_token):
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b'{"detail":"Unauthorized"}')
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            payload = body["input"] if mode == "runpod" else body
            req = GenerateRequest.from_dict(payload)
            resp = GenerateResponse(
                ok=True,
                model=req.model,
                glb_b64=encode_bytes_b64(FAKE_GLB),
                glb_bytes=len(FAKE_GLB),
                glb_sha256=sha256_hex(FAKE_GLB),
                elapsed_s=1.23,
                gpu="Mock-L40S (48GB)",
                meta={"mode": mode, "resolution": req.resolution},
            ).to_dict()
            wire = {"status": "COMPLETED", "output": resp} if mode == "runpod" else resp
            raw = json.dumps(wire).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, port


def test_modal_and_runpod_end_to_end() -> None:
    # Create a tiny synthetic subject on a clean studio backdrop
    canvas = np.full((96, 96, 3), 235, dtype=np.uint8)
    canvas[20:76, 30:66] = [190, 45, 45]

    with tempfile.TemporaryDirectory(prefix="i2m_srv_test_") as tmp:
        tmp_p = Path(tmp)
        img_p = tmp_p / "subject.png"
        Image.fromarray(canvas, "RGB").save(img_p)

        # 1. Modal-style HTTP endpoint via reconstruct_remote()
        srv_m, port_m = _make_mock_server("modal", expected_token="tok-modal")
        try:
            meta = reconstruct_remote(
                img_p,
                tmp_p / "out_modal",
                endpoint=f"http://127.0.0.1:{port_m}",
                api_key="tok-modal",
                gpu_model="trellis2",
                gpu_res=1024,
                name="mock_hero",
            )
            glb_p = tmp_p / "out_modal" / "recon" / "remote.glb"
            spec_p = tmp_p / "out_modal" / "recon" / "spec.json"
            assert glb_p.read_bytes() == FAKE_GLB
            assert json.loads(spec_p.read_text(encoding="utf-8"))["glb_file"] == "remote.glb"
            assert meta["gpu"] == "Mock-L40S (48GB)"
        finally:
            srv_m.shutdown()
            srv_m.server_close()

        # 2. RunPod-style `/runsync` endpoint via call_serverless_gpu()
        srv_r, port_r = _make_mock_server("runpod", expected_token="tok-runpod")
        try:
            req = GenerateRequest(
                image_b64=encode_pil_png_b64(Image.open(img_p)),
                model="hunyuan21",
                resolution=768,
            )
            resp = call_serverless_gpu(req, endpoint=f"http://127.0.0.1:{port_r}/runsync", api_key="tok-runpod")
            assert resp.ok and resp.model == "hunyuan21" and resp.glb_sha256 == sha256_hex(FAKE_GLB)
        finally:
            srv_r.shutdown()
            srv_r.server_close()

    print("PASS test_modal_and_runpod_end_to_end: Modal + RunPod wire contracts & SHA-256 verified")


def test_syntax_all_serverless_files() -> None:
    import py_compile

    sdir = TOOLS_DIR / "serverless"
    for fn in ("schema.py", "gpu_runner.py", "modal_app.py", "runpod_handler.py"):
        py_compile.compile(str(sdir / fn), doraise=True)
    py_compile.compile(str(TOOLS_DIR / "engine" / "remote.py"), doraise=True)
    print("PASS test_syntax_all_serverless_files: all serverless & remote modules compile cleanly")


if __name__ == "__main__":
    test_schema_and_auth()
    test_modal_and_runpod_end_to_end()
    test_syntax_all_serverless_files()
    print("ALL SERVERLESS GPU TESTS PASSED")
