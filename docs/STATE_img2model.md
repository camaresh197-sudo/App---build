# STATE: img2model — Hunyuan3D-2mini-Turbo + Bilateral-Smoothed 2048px PBR Engine (2026-12-29)

## Status
- **Upgraded `tools/img2model/i2m.py hybrid` (`--backend auto`, default `hunyuan`)** with an **edge-preserving bilateral texture smoother + smooth surface/lighting polish** (`engine/texturer.py`, `engine/hunyuan3d.py`, `engine/unwrap_smart.py`, `build.py`), keeping fast MIT TripoSR (`--backend neural`) and parametric quad (`--backend human|cat`) available as explicit fallbacks.
- **Architecture (~2.5 GB peak RAM on CPU via sequential ONNX load/unload):**
  1. `views.py`: extracts calibrated turnaround panels (`front`/`side_r`/`side_l`/`back`), strips neutral studio floor shadows (`b_lum > 0.45, b_sat < 0.07` with white eye/logo guard) and enclosed strap/handle holes.
  2. `hunyuan3d.py`: caches ONNX weights from `creador/hunyuan3d-2mini-turbo-onnx` in `~/.cache/img2model/hunyuan2mini/` (never committed): native 518px `dinov2_giant_518_int8.onnx` (rev `27f59de2d0`) -> 0.6B 5-step Turbo DiT (`dit_turbo.onnx`, default `--latents 1536`, `--latents 2048` for hero assets, cached in `recon/latents.npy`) -> `vae_kv.onnx` -> coarse-to-fine narrow-band `vae_query.onnx` (`48³ -> 192³`, ~2–8% active band). Drops perspective-tilted `three_quarter_*` views when orthogonal `front` + `side` exist (eliminating ear/collar double-ghosting).
  3. `mesher.py` + `unwrap_smart.py`: watertight Kuhn 6-tet extraction + `sigma=0.65` SDF smooth + `taubin_iters=8` + canonical yaw lock (`front -> yup_0`, `side -> yup_90/270`), followed by headless Blender connected-component dust removal (`< 2%` faces), decimation (`64k` tris), gentle volume-safe `SMOOTH` (`factor=0.35, iter=2`), degenerate sliver cleanup, and zero-overlap `Smart UV Project (68°, margin=0.005)`.
  4. `texturer.py` + `build.py`: adaptive `1.2–2.2px` silhouette defringing + **pre-projection & 2-pass post-bake edge-preserving bilateral texture smoothing** (`_bilateral_smooth_rgb`) + **smooth Z-buffer depth-visibility ramp** (eliminates 1px occlusion stipple around ears/hair/collars) + `k=6` **3D-space `cKDTree` seam inpainting** + side rear-rim fallback + gentle `0.12` luminance crispness + clean `tanh`-clamped `bump.png` (`strength=0.055`) & `rough.png` PBR maps, rendered with **wrap-around studio `AREA` softboxes** at **960px / 32 samples** (AgX `+0.20`).
- **License note:** Hunyuan3D-2.0 Community License (free in the US up to 1M MAU; not granted in EU/UK/South Korea). Engine code and `--backend neural` (TripoSR) are MIT.
- **Unit tests** (`python3 tools/img2model/engine/test_engine.py`): **6/6 PASS** (including `test_bilateral_texture_smoother`: 75% flat-patch noise reduction with crisp edge preservation).

## Verified Benchmark (`i2m.py hybrid`, 192³ / 64k tris / Bilateral 2048px PBR / 960px Softbox AgX)
| Target | Conditioning | Output | Front IoU | Side IoU | Back IoU | Color Err |
|---|---|---|---:|---:|---:|---:|
| `freshtoast_sheet.jpg` (`--panels`) | `front` (`2048` latents, F+B UV) | 64k tris + 2048px PBR | **0.976** | 0.472 | **0.968** | 21.8/255 |
| `hero_apose_sheet.jpg` | `front` (`2048` latents, F+B UV) | 64k tris + 2048px PBR | **0.931** | **0.787** | **0.879** | **13.7/255** |
| `cat_ref_sheet.jpg` | `side_r` (3-view UV) | 64k tris + 2048px PBR | **0.757** | **0.833** | 0.485 | **13.2/255** |
| `chili_face_sheet.jpg` | `front` (orthogonal F+S UV) | 64k tris + 2048px PBR | **0.938** | **0.760** | — | 29.3/255 |

## Quick Usage
```bash
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg --out out/hero
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/cat_ref_sheet.jpg --out out/cat
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/chili_face_sheet.jpg --out out/chili
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast_sheet.jpg \
  --panels "front:105,40,775,705;back:785,580,995,795" --latents 2048 --out out/freshtoast
```
