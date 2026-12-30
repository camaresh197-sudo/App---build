# img2model — reference image → Blender model → silhouette score

Four paths, same Blender render/export/score tail:

1. **`hybrid` (Recommended — Hunyuan3D-2mini-Turbo + Zero-Overlap 2048px UV Projection):** unified
   router (`tools/img2model/engine/hybrid.py`, `--backend auto|hunyuan|neural|human|cat`):
   - **`hunyuan` (default):** caches Hunyuan3D-2mini-Turbo ONNX weights (`creador/hunyuan3d-2mini-turbo-onnx`:
     native 518px DINOv2-Giant int8 + 0.6B 5-step Turbo DiT + ShapeVAE) in `~/.cache/img2model/hunyuan2mini/`
     (never committed; ~2.5 GB peak RAM via sequential load/unload), evaluates our coarse-to-fine narrow-band
     grid (`48³ -> 192³`, ~2–8% active band), extracts watertight geometry (`mesher.py`), strips floating
     dust, decimates to 64k tris with gentle smoothing & zero-overlap Smart UV (`unwrap_smart.py`), and bakes
     2048×2048 PBR maps (`albedo.png`, `bump.png`, `rough.png`) with edge-preserving bilateral texture
     smoothing, smooth Z-buffer visibility, 3D KDTree seam inpainting, and wrap-around softbox AgX lighting.
     Runs 100% on CPU in ~3.5 min (`--latents 1536`, `--latents 2048` for hero assets; cached `latents.npy`).
     *License note:* Hunyuan3D-2.0 Community License (free in the US up to 1M MAU; not granted in EU/UK/South Korea).
   - **`remote` (Serverless GPU — highest mobile/AAA PBR quality, ~$0.01–$0.04/model):** calls our
     scale-to-zero Modal or RunPod worker (`tools/img2model/serverless/`, `--gpu-model trellis2` MIT
     or `hunyuan21`) via `engine/remote.py`, returning a ready-to-stream `.glb` (default 32k mobile tris,
     2048px native PBR) and feeding the exact same Blender softbox preview & IoU compare tail.
   - **`neural` (fast MIT fallback, ~20–35 s CPU):** open MIT TripoSR ONNX (`~/.cache/img2model/triposr/`)
     + `44³ -> 144³` narrow-band Kuhn mesher + front detail sharpening (`neural3d.py`).
   - **`human` / `cat` (fast parametric quad fallback, ~8 s CPU):** clean Subdivision-Surface multi-part
     parametric builders (`parametric/{fitter,human_builder,cat_builder}.py`).
2. **`engine` (SculptSDF — pure volumetric SDF):** pure multi-view/single-view voxel SDF carver +
   Depth Anything V2-Small ONNX (`--no-depth` pure math fallback) + 6-chart UV atlas bake.
3. **`reconstruct` (legacy loft / relief):** older vertical-axis loft or 2.5D relief path.
4. **`run` with `spec.json` (manual stylized primitives):** declarative JSON primitive builder.

```bash
# Default Hunyuan3D-2mini + Zero-Overlap 2048px Multi-View UV Projection (~3 min on CPU)
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/hero_apose_sheet.jpg --out out/hero
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/cat_ref_sheet.jpg --out out/cat
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/chili_face_sheet.jpg --out out/chili
python3 tools/img2model/i2m.py hybrid tools/img2model/examples/refs/freshtoast2_ref.jpg --out out/toast
# Fast MIT TripoSR fallback (~30 s) or parametric quad fallback (~8 s):
python3 tools/img2model/i2m.py hybrid IMAGE.jpg --out out/fast --backend neural
# -> out/<name>/analysis/  (calibrated view cutouts + analysis.json)
# -> out/<name>/recon/     (hybrid_plan.json, latents.npy cache, mesh.npz, 2048px albedo.png, spec.json)
# -> out/<name>/model/     (<name>.blend, .glb, renders/, compare.png, views.png, compare.json)
```

Why it is faster and more accurate than a model writing a one-off Blender script:

| Old way | This pipeline |
|---|---|
| Model eyeballs positions/sizes and writes hundreds of lines of `bpy` | Model fills a small JSON list of parts from measured numbers; builder code is fixed and tested |
| No feedback until the user reviews a render | Every run prints silhouette IoU, aspect error, worst height bands and colour error |
| Camera/lighting/export mistakes each round | Ortho front/side/3-4/back cameras, lights, `.blend` and `.glb` export are automatic |
| Multi-view sheets confuse the model | `analyze` splits panels, uses the middle/front view for X/Z and a profile view for depth |

## Quick start

```powershell
# photo / turnaround -> direct mesh + photo atlas (no spec needed)
python tools/img2model/i2m.py reconstruct reference.jpg --out out/model --res 640 --samples 12

# structured primitives path (stylized characters): analyze -> build -> compare
python tools/img2model/i2m.py run spec.json --ref reference.jpg --out out/model --res 640 --samples 12

# individual steps
python tools/img2model/i2m.py analyze IMAGE --out out/analysis --height 1.0
python tools/img2model/reconstruct.py out/analysis --out out/recon --height 1.0
python tools/img2model/i2m.py build spec.json --out out/model --res 640 --samples 12
python tools/img2model/i2m.py compare --analysis out/analysis --renders out/model/renders --out out/model
python tools/img2model/i2m.py template          # print a starter spec
```

## `reconstruct` — photo-accurate mesh from the sheet

- `analyze` cuts out each view (3-view sheets: left profile / front / right profile; front = middle
  panel). `reconstruct.py` then uses the measured front profile (widths per height) + side profile
  (depth extents per height) to loft a closed head/body mesh: front and side silhouettes match the
  reference by construction.
- UV atlas `recon/albedo.png` (1024×512) is baked by projecting front photo→front faces and
  profile photos→side/back faces; `recon/spec.json` (`mesh_file`, `texture`) feeds the normal
  `build.py`, so `model/<name>.glb` has the photo texture embedded.
- Single-view image: `--mode relief` (auto when no profile panel) extrudes the silhouette with a
  distance-transform thickness and projects the front photo; keeps arbitrary outlines (tails, arms).
- Options: `--rings 64 --seg 48` (loft resolution), `--p_exp 2.0` (2 = ellipse; >2 = fuller face),
  `--smooth 2`, `--mode auto|loft|relief`, `--nz 112` (relief voxel height), `--skip-analyze`,
  `--view N` (override which sheet panel is front).
- Likeness comes from the projected photos; geometry is a smooth mannequin volume (no separate nose/
  ears/eyelids), and the back half blends the two profiles (seam possible on the back). For riggable
  topology this is not a substitute for retopo/rigging.

Requires the normal system Python (`numpy`, `pillow`, `scipy` already installed here) and Blender
5.x (found via `%BLENDER%`, `..\sandbox\blender\blender-5.2.4-windows-x64\blender.exe`, or `PATH`).
Heavy runs (Blender) should take `%TEMP%\opencode\heavy.lock` first.

Outputs of `run --out OUT`:

| Path | What it is |
|---|---|
| `OUT/analysis/analysis.json` | all measurements (model units) |
| `OUT/analysis/cutout.png` / `views/view_N.png` | transparent reference, front panel + each sheet view |
| `OUT/analysis/analysis_preview.png` | cutout with height grid + palette boxes |
| `OUT/model/<name>.blend`, `.glb` | the model (also `build_info.json`: tris, bbox, part count) |
| `OUT/model/renders/front.png`, `three_quarter.png`, `side.png`, `back.png` | transparent ortho renders |
| `OUT/model/compare.png` | reference / Blender front / silhouette overlay (red = ref only, blue = render only) |
| `OUT/model/views.png` | all rendered views side by side |
| `OUT/model/compare.json` | IoU, aspect, colour error, per-height rows |

## The loop (for an AI model or a human)

1. Run `analyze`, read `analysis.json` (NOT the image by eye alone): silhouette profile, palette
   bboxes, and `side.profile` for depth.
2. Write `spec.json` **only from those numbers**. Materials = palette hexes. Parts placed so their
   bboxes match the palette/region bboxes and the heights match the profile rows.
3. Run `run` (or `build` if `analysis` is already fresh). **Look at `compare.png`** and read the
   worst height bands: `z=0.79 0.121 -> 0.260 +0.139` means your model is 0.139 too wide at
   z=0.79 (model units). Fix the parts at that height, re-run (skip re-analysis with `--skip-analyze`).
4. Aim for IoU >= 0.85 on the front silhouette before polishing colour/detail. Typical wins:
   - Sides/top wrong → adjust the biggest sphere/loft ring radius or add a hair/beard volume.
   - Whole model too wide/narrow → check `width_model` vs `aspect` in `analysis.json`.
   - A part sits too high/low → `z = (z_norm * height)`; the preview grid shows 0.1 steps in model units.
   - Depth is only judged from a side panel (or guessed); keep `size[1]` around the side depth
     numbers, not the front width.
5. Export is part of every build: `<name>.glb` (Y-up glTF, apply modifiers on) and `<name>.blend`.

### Copy-paste prompt for another model

> Use `tools/img2model/README.md`. Run `python tools/img2model/i2m.py analyze <image> --out <out>/analysis`,
> read `<out>/analysis/analysis.json`, write `<out>/spec.json` in the schema below using only measured
> coordinates/palette, then run `python tools/img2model/i2m.py run <out>/spec.json --ref <image> --out <out> --skip-analyze`.
> Read `<out>/model/compare.png` and `compare.json`, adjust parts at the worst height bands, re-run until
> front IoU >= 0.85. Don't write ad-hoc Blender scripts; only edit `spec.json`.

## `spec.json` schema

```jsonc
{
  "name": "my_model",            // used for .blend/.glb filenames
  "height": 1.0,                 // final Blender height (meters/units)
  "auto_normalize": true,        // default true: uniformly scale to `height`, centre X, put base at Z=0
  "materials": {
    "fur": {"color": "#4a2410", "rough": 0.85, "metal": 0.0},   // hex is sRGB; rough/metal optional
    "gel": {"color": "#eee6c9", "alpha": 0.7, "emit": "#000000", "emit_strength": 1.0}  // optional
  },
  "parts": [ /* see below */ ]
}
```

Coordinates: **X right, Z up, front of the model faces -Y** (Blender's front camera sits at -Y and
looks +Y). `pos` is the part centre. `rot` is Euler degrees `[rx, ry, rz]` applied before `pos`.
Sizes are **full extents** (a sphere with `size [0.5, 0.4, 0.6]` is 0.5 wide, 0.4 deep, 0.6 tall) so
nothing depends on Blender's primitive radius conventions. `group` puts parts under an Empty for
tidier outliner/rigging; `mirror_x: true` duplicates the part mirrored across X=0 (negates pos.x and
rot y/z). Optional fields: `segments`, `bevel`, `bevel_segments`, `smooth`.

| `type` | Fields | Notes |
|---|---|---|
| `sphere` | `size:[dx,dy,dz]` | ellipsoid; default 28×14 segments |
| `box` | `size:[dx,dy,dz]`, optional `bevel` (world units, clamped to 49% of min edge) | rounded boxes via applied bevel + auto smooth |
| `cylinder` | `size:[dx,dy,dz]` (dz = length along Z; dx/dy = diameter) | auto-smooth caps |
| `cone` | `size`, `r2` (top radius fraction 0..1, default 0 = point) | |
| `torus` | `major`, `minor` | ring in XY plane before `rot` |
| `loft` | `rings:[{z, rx, ry, x?, y?}, ...]` | organic tubes: tail, torso, limbs, hair locks; smooth capped mesh |
| `lathe` | `profile:[[r, z], ...]` | solid of revolution around Z (bottles, hats, heads of revolution) |

Use `loft`/`lathe` for anything organic that a single ellipsoid can't hit; use several overlapping
spheres/boxes for silhouette bumps (ears, brows, tufts, shoes). Depth (`size[1]`) is not measured by
the front silhouette — take it from `side.width_model` / `side.profile` when the sheet has a profile
panel, otherwise guess from anatomy (heads ~0.85–0.95 of width, bodies slightly less deep than wide).

## Reading `analysis.json`

- `width_model`, `aspect`, `target_height`: front bbox: `aspect = width/height`.
- `profile`: 24 bands bottom→top; each `{z, x0, x1, w}` in model units (X=0 is bbox centre,
  bottom-centre origin). Use it to size head/hats/tails/shoes at that height.
- `side`: present when the sheet has ≥2 panels. `profile` rows `{z, x0, x1, w}` = depth extents
  along the side view's horizontal axis (front/back direction depends on which way it faces). Use
  `w` as the depth at that height.
- `palette`: k-means clusters of the front panel: `hex`, `share`, `centroid [x,z]`, `bbox
  [x0,x1,z0,z1]` in model units. Each cluster's bbox tells you where that colour lives (hair, eyes,
  shirt, beard) — build parts to those boxes. Palette hexes are measured **under the reference's
  lighting**; materials use them directly as base colours (`render` lighting will darken/brighten
  them, so compare the `color_err` number, not exact pixels).
- `sheet_views`, `front_panel`, `panels`: how a multi-view sheet was split. Auto front = middle panel
  (3+ odd views) or widest of 2; override with `analyze --view N` (1-based).

## How `compare.py` scores

- Takes `cutout.png` (front panel) and `renders/front.png` (transparent ortho front).
- Tight-crops both, scales the render tight crop to the reference height, aligns bottom-centre,
  computes mask IoU, % of reference covered, % of render inside reference.
- Reports aspect ratio difference and per-band width differences in model units (`worst_rows`).
- Mean absolute RGB error over the overlap silhouette (`mean_color_err_0_255`) — rough because the
  render is lit; useful for spotting wrong palette or missing brown/black volumes, not for grading.
- Writes `compare.png` (reference | render | overlay: red reference-only, blue render-only, pale
  overlap) and `views.png`.

## Limitations / tips

- **Single image = 2.5D guess.** Front silhouette and palette are measured exactly; depth is only as
  good as the side panel or your judgment. A 3-view sheet works best (like `tools/img2model/examples/refs/head_3view.jpg`).
- Background removal: flat studio backgrounds use border-colour flood (`--tol`, default 0.10);
  smooth gradient backdrops fall back to low-gradient region flood (`--grad`, default 0.045). If a
  cutout eats dark parts (shoes, pupils), lower `--tol`; if it keeps the backdrop, raise `--tol` /
  `--grad`. `--bg none` keeps the whole image (handy for pre-cut PNGs with alpha).
- Photos: the pipeline models shape/palette, not pores, cloth folds or strand-level hair; add small
  overlapping spheres/lofts for recognizable locks/beard/ear shapes rather than trying to match
  every pixel. The renderer is Cycles CPU at 640px/12 samples (~10–20 s for 4 views on this machine).
- `--no-render` builds `.blend`/`.glb` only; `--no-glb` skips glTF export. Use `--skip-analyze` on
  `run` while iterating on the spec (the cutout/palette measurements don't change).
