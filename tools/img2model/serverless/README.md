# img2model Serverless GPU Worker (Scale-to-Zero L40S)

Deploy full-scale GPU Image-to-3D + native PBR synthesis behind a scale-to-zero HTTPS API (**$0/month idle**, ~$0.01–$0.04 per 3D model in ~15–35 s on an NVIDIA L40S 48 GB GPU).

## Supported GPU Backends

| `--gpu-model` | Model | License | Native PBR Outputs | Typical Speed (L40S/H100) |
|---|---|---|---|---|
| `trellis2` *(default)* | `microsoft/TRELLIS.2-4B` (4B O-Voxel) | **MIT** (global commercial-safe) | Base Color, Roughness, Metallic, Opacity (2048–4096px `.glb`) | ~3 s (`512³`) / ~17 s (`1024³`) / ~60 s (`1536³`) |
| `hunyuan21` | `tencent/Hunyuan3D-2.1` (3.3B Shape + 2B Paint) | Hunyuan3D-2.1 Community | 6-view PBR Albedo / Roughness / Metallic + Real-ESRGAN 4× | ~25–45 s (~29 GB VRAM) |

---

## Option A — Deploy on Modal (Recommended, 2 Commands)

1. Install & authenticate Modal once:
   ```bash
   pip install modal
   modal setup
   ```
2. *(Optional, recommended for apps)* Store a bearer API token:
   ```bash
   modal secret create img2model-api-key IMG2MODEL_API_KEY="replace-with-random-secret"
   ```
3. Deploy (default: MIT `trellis2` on L40S 48 GB; weights persist on a Modal Volume `img2model-hf-cache`):
   ```bash
   # Open dev deploy:
   modal deploy tools/img2model/serverless/modal_app.py

   # Auth-protected deploy:
   IMG2MODEL_USE_SECRET=1 modal deploy tools/img2model/serverless/modal_app.py

   # Or deploy Hunyuan3D-2.1 + Paint PBR instead:
   IMG2MODEL_GPU_FLAVOR=hunyuan21 IMG2MODEL_USE_SECRET=1 modal deploy tools/img2model/serverless/modal_app.py
   ```
Modal prints your live base URL: `https://<workspace>--img2model-gpu-api.modal.run`.

---

## Option B — Deploy on RunPod Serverless

1. Build & push the Docker image:
   ```bash
   docker build -f tools/img2model/serverless/Dockerfile.runpod \
     --build-arg MODEL_FLAVOR=trellis2 \
     -t <dockerhub-user>/img2model-gpu:trellis2 \
     tools/img2model/serverless
   docker push <dockerhub-user>/img2model-gpu:trellis2
   ```
2. Create a RunPod Serverless Endpoint with that image, attach a **48 GB L40S** (or A100) GPU, mount a Network Volume at `/runpod-volume` for cached HF weights, and set `Active Workers = 0` (scales to $0 idle).
3. Use endpoint URL `https://api.runpod.ai/v2/<ENDPOINT_ID>/runsync` with `IMG2MODEL_API_KEY=<RUNPOD_API_KEY>`.

---

## Calling From `i2m.py` (Same Turnaround Cutout + Blender Preview + IoU Score!)

```bash
export IMG2MODEL_GPU_URL="https://<workspace>--img2model-gpu-api.modal.run"
export IMG2MODEL_API_KEY="replace-with-random-secret"

# Runs local cutout -> uploads clean PNG to Serverless GPU -> saves .glb + optional Blender softbox views & IoU!
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg \
  --backend remote --gpu-model trellis2 --gpu-res 1024 --atlas 2048 --out out/hero_gpu

# Works with explicit --panels on concept sheets too:
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast_sheet.jpg \
  --panels "front:105,40,775,705;back:785,580,995,795" \
  --backend remote --gpu-model trellis2 --out out/freshtoast_gpu
```

## Calling Directly From Any Web / Mobile / Desktop App

```bash
curl -X POST "$IMG2MODEL_GPU_URL/v1/generate/glb" \
  -H "Authorization: Bearer $IMG2MODEL_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"image_b64": "<BASE64_PNG>", "model": "trellis2", "resolution": 1024, "texture_size": 2048}' \
  --output model.glb
```

## Offline Tests (No GPU Required)

```bash
python3 tools/img2model/serverless/test_serverless.py
```
