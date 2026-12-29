# STATE: img2model — Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px UV Engine (2026-12-29)

## Status
- **Upgraded `tools/img2model/i2m.py hybrid` (`--backend auto`, default `hunyuan`)** to a 100% CPU-native **Hunyuan3D-2mini-Turbo ONNX + Zero-Overlap 2048px Multi-View UV Photo Projection** engine (`engine/hunyuan3d.py` + `engine/unwrap_smart.py` + `engine/texturer.py`), keeping fast MIT TripoSR (`--backend neural`) and parametric quad (`--backend human|cat`) available as explicit fallbacks.
- **Architecture (~2.5 GB peak RAM on CPU via sequential ONNX load/unload):**
  1. `views.py`: extracts calibrated turnaround panels (`front`/`side_r`/`side_l`/`back`), strips neutral studio floor shadows (`b_lum > 0.45, b_sat < 0.07` with bright white eye/logo guard) and enclosed strap/handle holes.
  2. `hunyuan3d.py`: caches ONNX weights from `creador/hunyuan3d-2mini-turbo-onnx` in `~/.cache/img2model/hunyuan2mini/` (never committed): native 518px `dinov2_giant_518_int8.onnx` (rev `27f59de2d0`, 15× faster than 1022px) -> 0.6B 5-step Turbo DiT (`dit_turbo.onnx`, default `--latents 1536`, cached in `recon/latents.npy`) -> `vae_kv.onnx` -> coarse-to-fine narrow-band `vae_query.onnx` (`44³ -> 160³`, ~2–7% active band in 7–16 s). Quadruped turnarounds (`side.width_model > 1.38 * front.width_model`) condition on the wide side profile so all 4 legs and tail are sculpted cleanly.
  3. `mesher.py` + `_align_mesh_to_views`: watertight Kuhn 6-tet extraction + Newton snap + Taubin smoothing, aligned to Blender `(X right, -Y front, Z up)` with yaw constrained by conditioning role (`front -> yup_0`, `side -> yup_90/270`) so symmetric humanoids never flip 180° backwards.
  4. `unwrap_smart.py` + `texturer.py: bake_on_existing_uvs`: headless Blender decimates to `48k` tris and runs `bpy.ops.uv.smart_project(angle_limit=62°, island_margin=0.008)` for guaranteed **zero UV overlap**, then bakes a crisp 2048×2048 occlusion-aware multi-view photo atlas with eroded `strict_mask`, UV-island EDT fill, and front-cheek dominance over side profiles (eliminating arm-to-torso bleed and double cheek eyes).
- **License note:** Hunyuan3D-2.0 Community License (free in the US; not granted in EU/UK/South Korea). `--backend neural` uses MIT TripoSR (`~/.cache/img2model/triposr/`).
- **Unit tests** (`python3 tools/img2model/engine/test_engine.py`): **5/5 PASS** (Kuhn sphere `mean_r_err=0.0002`, 4-leg quadruped + hollow arch, non-mirrored single-view back, hunyuan default routing + zero-overlap `bake_on_existing_uvs`, enclosed background loop cutout with white-patch guard).

## Modules (`tools/img2model/engine/`)
- `hunyuan3d.py` — sequential CPU Hunyuan3D-2mini-Turbo ONNX geometry + narrow-band `44³ -> 160³` ShapeVAE query + canonical yaw alignment + `unwrap_smart.py` + 2048px UV projection.
- `unwrap_smart.py` — headless Blender decimation (`48k` tris) + zero-overlap Smart UV Project helper.
- `texturer.py` — `MultiViewProjector` (eroded `strict_mask`, front-cheek attenuation over side profiles), 6-chart `bake_mesh_textures`, and zero-overlap `bake_on_existing_uvs` with UV-island EDT seam fill.
- `views.py` — turnaround panel extractor with neutral studio shadow cleanup and enclosed background hole cutout.
- `hybrid.py` — router (`--backend auto|hunyuan|neural|human|cat`) writing `recon/hybrid_plan.json` for `i2m.py hybrid`.
- `neural3d.py` — fast (~30 s) MIT TripoSR ONNX narrow-band fallback (`--backend neural`).
- `parametric/{fitter,human_builder,cat_builder}.py` — fast (~8 s) Subdivision-Surface parametric quad fallback (`--backend human|cat`).
- `cues.py`, `sdf_engine.py`, `mesher.py`, `pipeline.py`, `test_engine.py` — Kuhn 6-tet mesher, unit tests, and standalone volumetric `SculptSDF` (`i2m.py engine`).

## Verified Benchmark (`i2m.py hybrid`, default `hunyuan`, Cycles 640px renders + `.blend` + `.glb`)
| Target | Conditioning | Output | Front IoU | Side IoU | Back IoU | Color Err | Cold CPU Time | Re-bake |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `hero_apose_sheet.jpg` | `front` (3-view UV) | 48k tris + 2048px UV | **0.916** | **0.780** | **0.876** | **13.7/255** | ~3.1 min | 33 s |
| `cat_ref_sheet.jpg` | `side_r` (3-view UV) | 48k tris + 2048px UV | **0.761** | **0.840** | 0.485 | **11.2/255** | 3.4 min | 41 s |
| `chili_face_sheet.jpg` | `front` (3-view UV) | 48k tris + 2048px UV | **0.932** | **0.751** | — | 30.1/255 | **2.8 min** | ~35 s |
| `freshtoast2_ref.jpg` | `front` (single view) | 48k tris + 2048px UV | **0.967** | — | — | **16.9/255** | **2.9 min** | ~30 s |

## Quick Usage
```bash
# Default Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px Multi-View UV Projection (~3 min CPU)
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg --out out/hero
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/cat_ref_sheet.jpg --out out/cat
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/chili_face_sheet.jpg --out out/chili
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast2_ref.jpg --out out/toast

# Fast MIT TripoSR fallback (~30 s) or parametric quad fallback (~8 s)
python3 tools/img2model/i2m.py hybrid IMAGE.jpg --out out/fast --backend neural
```
