# STATE: img2model — SculptSDF Custom 3D Engine (2026-12-29)

## Status
- **Built and verified our own custom volumetric 3D SDF engine (`SculptSDF`)** under `tools/img2model/engine/`, wired into `tools/img2model/i2m.py engine`, with upgraded `build.py` (per-loop UV, UV-seam-safe decimation, per-view ortho framing, OIDN guard) and multi-view `compare.py` (Front + Side + Back IoU).
- Runs 100% on CPU within 8 GB RAM (~16–39 s end-to-end including Blender Cycles renders & `.glb` export).
- Uses Depth Anything V2-Small ONNX (~99 MB, Apache-2.0) strictly as a 2D depth sensor feeding our SDF relief carver, with automatic pure-math fallback (`--no-depth`).
- Unit tests (`python3 tools/img2model/engine/test_engine.py`): 3/3 PASS (sphere radius err 0.0002, 4-leg quadruped + hollow arch topology, non-mirrored single-view back).

## Engine Modules (`tools/img2model/engine/`)
- `views.py` — spike-safe cutout (flat border flood + colour-guarded low-gradient flood for studio vignettes/gradients; removes thin guide lines, label pills, and framed diagram boxes without eroding hair spikes or cat fur), touching-panel valley splitter, automatic turnaround row & role classifier (`front`, `back`, `side_r`, `side_l`, `three_quarter_r/l`), plus `--panels "[role:]x0,y0,x1,y1;..."` override.
- `cues.py` — exact 2D signed distance field (`sdf_2d`), medial-axis circular tube field (`medial_depth`, `local_radius`), per-row horizontal segment peak inward radius (`slice_radius`), and local ONNX depth sensor (`onnx_da2s`) with pure-math fallback (`math_sfs`).
- `sdf_engine.py` — unified 3D volumetric SDF solver:
  - Multi-view: depth-scoped Front/Back blending (preserves curved back-visible tails), off-centerline vertical smoothing of side SDF (prevents nose/lip/chest-fur ridges from extruding across cheeks/flanks), exact continuous **Superellipse Volumetric Hull** (`(u^p + v^p)^(1/p) <= 1` using `slice_radius`, killing boxy 90° corners while preserving 100% silhouettes and arbitrary topology), thin-limb A-pose/T-pose arm envelope, pose-divergent appendage preservation, and visibility-gated depth relief carving.
  - Single-view: medial-axis circular tubular base volume + monocular depth centerline shifting + front depth relief + smooth anatomical back.
- `mesher.py` — watertight Kuhn 6-tetrahedra Marching Tetrahedra with exact shared-edge deduplication, SDF gradient outward winding verification, 2-pass damped Newton zero-surface projection, speckle pruning, and zero-shrinkage Taubin smoothing.
- `texturer.py` — per-view Z-buffer occlusion visibility test, halo-free edge-padded RGB sampling, virtual mirrored opposite-flank camera when only one side profile is present, non-mirrored rim-colour fallback for unseen backs, and depth-sorted 6-chart `1024×1024` UV atlas baking (`loop_uv`).
- `pipeline.py` — end-to-end runner writing `analysis/`, `recon/{mesh.npz,albedo.png,spec.json,meta.json}`.
- `test_engine.py` — fast pure-math invariant regression suite.

## Verified Results (all 32,000 tris decimated, `.blend` + `.glb` exported)
| Sheet | Mode & Auto Views | Front IoU | Side IoU | Back IoU | Color Err | Total Time |
|---|---|---:|---:|---:|---:|---:|
| `hero_apose_sheet.jpg` | multiview (`front`, `back`, `side_r`) | **0.890** | **0.887** | **0.921** | 16.6/255 | 16.1 s |
| `cat_ref_sheet.jpg` | multiview (`side_r`, `front`, `back`) | **0.895** | **0.950** | 0.723 | 17.9/255 | 38.8 s |
| `head_3view.jpg` | multiview (`side_r`, `front`, `side_l`) | **0.937** | **0.887** | — | 24.3/255 | 34.8 s |
| `chili_face_sheet.jpg` | multiview (`front`, `side_r`, `three_quarter_r`) | **0.930** | **0.909** | — | 35.3/255 | 37.0 s |
| `freshtoast2_ref.jpg` | single (`front`) | **0.985** | — | — | 24.0/255 | 32.5 s |
| `chili_dog_guy_ref.jpg` | single (`front`) | **0.920** | — | — | 22.6/255 | 20.5 s |
| `hero_backpack_sheet.jpg` | multiview (`--panels` 3-view) | 0.790 | 0.858 | 0.830 | 18.7/255 | 20.4 s |

## Next Polish Ideas (if requested)
1. **A-pose side-arm texture bleed:** on `hero_apose_sheet.jpg`, the side profile has the arm hanging straight down over the red shirt, so the torso's side flanks pick up arm skin from `side_r`. Masking out side-view skin/arm pixels on torso flanks (or preferring Front/Back on torso sides when Front/Back are in A-pose) will keep the shirt flanks pure red.
2. **Head close-up swap:** `hero_backpack_sheet.jpg` includes high-res `HEAD — FRONT`, `HEAD — PROFILE`, `HEAD — 3/4` close-ups — can reconstruct a high-detail head mesh separately and splice onto the A-pose body for game-ready facial fidelity.
3. **Single-view full-body depth:** for standalone single-view figures without turnaround panels (`chili_dog_guy_ref.jpg`), optional TripoSR-class triplane prior fused into our SDF grid can synthesize unseen side/back limbs when no turnaround exists.
