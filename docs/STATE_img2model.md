# STATE: img2model — Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px PBR Engine (2026-12-29)

## Status
- **Upgraded `tools/img2model/i2m.py hybrid` (`--backend auto`, default `hunyuan`)** to a 100% CPU-native **Hunyuan3D-2mini-Turbo ONNX + Zero-Overlap 2048px Multi-View PBR Engine** (`engine/hunyuan3d.py`, `engine/unwrap_smart.py`, `engine/texturer.py`, `build.py`), keeping fast MIT TripoSR (`--backend neural`) and parametric quad (`--backend human|cat`) available as explicit fallbacks.
- **Architecture (~2.5 GB peak RAM on CPU via sequential ONNX load/unload):**
  1. `views.py`: extracts calibrated turnaround panels (`front`/`side_r`/`side_l`/`back`), strips neutral studio floor shadows (`b_lum > 0.45, b_sat < 0.07` with white eye/logo guard) and enclosed strap/handle holes.
  2. `hunyuan3d.py`: caches ONNX weights from `creador/hunyuan3d-2mini-turbo-onnx` in `~/.cache/img2model/hunyuan2mini/` (never committed): native 518px `dinov2_giant_518_int8.onnx` (rev `27f59de2d0`) -> 0.6B 5-step Turbo DiT (`dit_turbo.onnx`, default `--latents 1536`, `--latents 2048` for hero assets, cached in `recon/latents.npy`) -> `vae_kv.onnx` -> coarse-to-fine narrow-band `vae_query.onnx` (`48³ -> 192³`, ~2–8% active band in 14–34 s). Quadruped turnarounds (`side.width_model > 1.38 * front.width_model`) condition on the wide side profile so all 4 legs and tail are sculpted cleanly.
  3. `mesher.py` + `_align_mesh_to_views`: watertight Kuhn 6-tet extraction + `sigma=0.55` SDF smooth + `taubin_iters=5` + canonical yaw alignment (`front -> yup_0`, `side -> yup_90/270`) preventing 180° front/back flips.
  4. `unwrap_smart.py` + `texturer.py` + `build.py`: headless Blender decimates to `64k` tris, removes degenerate slivers, and runs `bpy.ops.uv.smart_project(angle_limit=66°, island_margin=0.006)` for guaranteed **zero UV overlap**. `bake_on_existing_uvs()` strips adaptive `1.2–2.2px` silhouette halos, fills unseen grazing seams/crevices via **3D-space `cKDTree` inpainting** (zero cross-island speckles), applies luminance-only unsharp sharpening, and exports companion 2048px **`bump.png`** + **`rough.png`** PBR maps wired into Blender Principled BSDF + balanced **AgX** (`exposure +0.20`) 800px / 24-sample Cycles renders & `.glb`.
- **License note:** Hunyuan3D-2.0 Community License (free in the US; not granted in EU/UK/South Korea). `--backend neural` uses MIT TripoSR (`~/.cache/img2model/triposr/`).
- **Unit tests** (`python3 tools/img2model/engine/test_engine.py`): **5/5 PASS**.

## Modules (`tools/img2model/engine/`)
- `hunyuan3d.py` — sequential CPU Hunyuan3D-2mini-Turbo ONNX geometry + `48³ -> 192³` narrow-band ShapeVAE query + canonical yaw lock + `unwrap_smart.py` + 2048px albedo/bump/roughness PBR bake.
- `unwrap_smart.py` — headless Blender decimation (`64k` tris), degenerate sliver cleanup, and zero-overlap Smart UV Project helper.
- `texturer.py` — `MultiViewProjector` (adaptive silhouette defringe, eroded `strict_mask`, front-cheek attenuation over side profiles), `bake_on_existing_uvs` (3D-space `cKDTree` seam inpainting + luminance unsharp mask), and `build_pbr_maps` (`bump.png` + `rough.png`).
- `views.py`, `hybrid.py`, `neural3d.py`, `parametric/{fitter,human_builder,cat_builder}.py`, `cues.py`, `sdf_engine.py`, `mesher.py`, `pipeline.py`, `test_engine.py`.

## Verified Benchmark (`i2m.py hybrid`, 192³ / 64k tris / 2048px PBR + AgX 800px renders + `.blend` + `.glb`)
| Target | Conditioning | Output | Front IoU | Side IoU | Back IoU | Color Err | Cold CPU | Re-bake |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `freshtoast_sheet.jpg` (`--panels`) | `front` (`2048` latents, F+B UV) | 64k tris + 2048px PBR | **0.976** | 0.472 | **0.962** | 24.6/255 | 4.5 min | ~85 s |
| `hero_apose_sheet.jpg` | `front` (`2048` latents, F+B UV) | 64k tris + 2048px PBR | **0.924** | **0.781** | **0.879** | **17.2/255** | ~4.2 min | 52 s |
| `cat_ref_sheet.jpg` | `side_r` (3-view UV) | 64k tris + 2048px PBR | **0.765** | **0.837** | 0.480 | **12.3/255** | 3.6 min | 62 s |
| `chili_face_sheet.jpg` | `front` (3-view UV) | 64k tris + 2048px PBR | **0.938** | **0.768** | — | 28.8/255 | 3.3 min | 108 s |
| `freshtoast2_ref.jpg` | `front` (single view) | 64k tris + 2048px PBR | **0.968** | — | — | 18.8/255 | 3.2 min | 90 s |

## Quick Usage
```bash
# Default Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px Multi-View PBR (~3.5 min CPU)
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg --out out/hero
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/cat_ref_sheet.jpg --out out/cat
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/chili_face_sheet.jpg --out out/chili
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast_sheet.jpg \
  --panels "front:105,40,775,705;back:785,580,995,795" --latents 2048 --out out/freshtoast
```
