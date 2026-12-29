# STATE: img2model — Hybrid 3D Reconstruction Engine (2026-12-29)

## Status
- **Built and verified the Hybrid 3D Engine (`tools/img2model/i2m.py hybrid`)**, uniting two specialized CPU-native backends behind an automatic router (`engine/hybrid.py`):
  1. **Parametric Multi-Part Quad-Topology Character Engine** (`tools/img2model/engine/parametric/`) for riggable game characters (**Human A-pose / standing** and **Quadruped Cat**): clean Subdivision-Surface quad parts, measured proportions & arm angle, auto-detected headphones & backpack, interior median PBR colours, and foreground-masked feathered front decals (face & chest graphic) — zero melted clay, zero ghost limbs, zero seam smears (~8 s end-to-end).
  2. **Neural Triplane SDF Engine** (`tools/img2model/engine/neural3d.py`) for arbitrary props, mascots, busts/heads, and single-view assets: caches open MIT TripoSR ONNX weights (`fernandotonon/QtMeshEditor-triposr-onnx`) in `~/.cache/img2model/triposr/` (never committed), runs our own coarse-to-fine narrow-band CPU evaluator (`44³ -> 144³`, querying only ~4–8% active surface band in ~19–28 s), extracts watertight geometry with our own Kuhn 6-tet mesher (`mesher.py`), queries 360° vertex colours, and sharpens unoccluded front detail via a z-buffered normal blend.
- **Unit tests** (`python3 tools/img2model/engine/test_engine.py`): **5/5 PASS** (Kuhn sphere `mean_r_err=0.0002`, 4-leg quadruped + hollow arch, non-mirrored single-view back, hybrid auto-routing, enclosed background loop cutout).
- Runs 100% on CPU within 8 GB RAM and exports `.blend`, `.glb`, Cycles studio `views.png`, and `compare.png`.

## Modules (`tools/img2model/engine/`)
- `hybrid.py` — auto-router (`--backend auto|human|cat|neural`) writing `recon/hybrid_plan.json` for `i2m.py hybrid`.
- `parametric/fitter.py` — measures turnaround landmarks, torso core widths (ignoring outstretched A-pose arms), true A-pose arm angle, depths, headphones/backpack flags, warm cheek skin & garment PBR colours, and foreground-masked RGBA decals (`shirt_front.png`, `face_front.png`).
- `parametric/human_builder.py` — Blender headless Subsurf quad-topology human (sculpted head/ears/neck, 12 tousled hair locks, headphones, sloped T-shirt + sleeves + feathered chest decal, arms + 5-finger hands, continuous pelvis/jeans, horizontal-sole sneakers, optional backpack + straps).
- `parametric/cat_builder.py` — Blender headless Subsurf quad-topology quadruped cat (curved torso, layered chest ruff, compact feline skull/muzzle/nose, cupped pointed ears, horizontal almond eyes with slit pupils, 4 articulated feline legs, curved tail).
- `neural3d.py` — coarse-to-fine narrow-band TripoSR ONNX evaluator + `mesher.py` Kuhn 6-tet + auto yaw alignment + z-buffered front RGB detail sharpening.
- `views.py`, `cues.py`, `sdf_engine.py`, `mesher.py`, `texturer.py`, `pipeline.py` — shared view parser (now including `_cut_enclosed_bg_holes` for strap/handle loops), mesher, and standalone volumetric `SculptSDF` (`i2m.py engine`).

## Verified Hybrid Benchmark (`i2m.py hybrid`, Cycles renders + `.blend` + `.glb`)
| Target | Auto Backend | Geometry | Front IoU | Side IoU | Back IoU | Color Err | Total Time |
|---|---|---|---:|---:|---:|---:|---:|
| `hero_apose_sheet.jpg` | `human` (Parametric Quad) | 47 Subsurf parts, 54.9k tris | **0.750** | **0.756** | **0.759** | 23.6/255 | **8.2 s** |
| `hero_backpack_sheet.jpg` (`--panels`) | `human` (Parametric Quad + backpack) | 46 Subsurf parts, 52.7k tris | **0.788** | 0.531 | 0.498 | 25.0/255 | **7.7 s** |
| `cat_ref_sheet.jpg` | `cat` (Parametric Quad) | 22 Subsurf parts, 31.2k tris | **0.837** | 0.548 | 0.541 | **15.5/255** | **8.8 s** |
| `chili_face_sheet.jpg` | `neural` (Triplane + front detail) | 1 mesh, 48k tris | **0.911** | — | — | 32.1/255 | ~32 s |
| `cat_ref_sheet.jpg` (seated crop) | `neural` (Triplane + front detail) | 1 mesh, 48k tris | **0.926** | — | — | **15.3/255** | ~31 s |
| `freshtoast2_ref.jpg` | `neural` (Triplane + front detail) | 1 mesh, 48k tris | **0.981** | — | — | **15.4/255** | 45.8 s |

## Quick Usage
```bash
# Auto-routed Hybrid (human turnaround -> parametric human; quadruped -> parametric cat; props/busts -> neural 3D)
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg --out out/hero
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/cat_ref_sheet.jpg --out out/cat
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/chili_face_sheet.jpg --out out/chili
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast2_ref.jpg --out out/toast

# Explicit backend override
python3 tools/img2model/i2m.py hybrid IMAGE.jpg --out out/obj --backend neural --fine-res 144
```
