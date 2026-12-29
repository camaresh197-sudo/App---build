# STATE: img2model (image -> Blender 3D pipeline) — STOPPED for a better model (2026-12-29)

## Status
- **Work stopped at user's request**: "You should make your own engine. Use others as references but it should be something you made. Stop work on this and save it for a better model."
- All changes are **uncommitted** in main worktree `godot-build`, branch `greg-chili-v4-audit`. Nothing pushed.
- User's core unmet requirement: output must be **real 3D geometry**, not a photo on a slab / mannequin.
  - Primitive spec path verdict: "That isn't even remotely close."
  - Single-view relief path verdict (chili dog guy): "You didn't even make him 3d. You just layered it on a mesh."
  - Engine requirement: "You are building a tool to do this quickly. Not just for this image." + own engine, others only as reference.

## Files (tools/img2model/)
- `analyze.py` — cutout + measurements. Current features:
  - `_flat_bg` border-colour flood / `_gradient_bg` fallback; `cut_subject()` now strips thin annotation strokes via 5x5 binary opening then regrows into fg (guide lines/arrows/text on reference sheets), `keep_blobs()` drops specks <2%.
  - `isolate_subject(fg, "auto"|"largest"|"all")`: concept sheets with inset drawings/callouts -> auto keeps only dominant blob when area >=3x and height >=1.4x next blob (validated on chili_dog_guy_ref: main figure 491x1055 kept, 4 insets dropped, text excluded).
  - `--panels "x0,y0,x1,y1;x0,y0,x1,y1;..."`: explicit pixel boxes per view for complex sheets (first box = front unless `--view N`); per-panel mask drops blobs <5% of its main blob; `views/view_i.png` are now tight panel crops (rows+cols). `view_*.png` cleared each run.
  - Outputs analysis.json (now includes `panels_explicit`, `subject`, panel `cols_px`/`rows_px`/`width_px`/`height_px`), cutout.png, mask.png, analysis_preview.png, views/. Front profile 24 bands, side depth profile, k-means palette.
- `reconstruct.py` — two geometry modes, both feed `recon/mesh.npz` (`verts, faces, colors, normals`, optional `uv`) + `recon/albedo.png` + `spec.json` (`mesh_file`, `texture`) + `meta.json`:
  - `profile_loft` (multi-view sheet, front + profile): smooth vertical-axis loft; ring x-extents from front widths, y-extents from one side profile (superellipse p_exp 2.0); UV atlas 1024x512 baked by projecting front photo->front faces (priority bonus 0.75) and profile photo->sides/back (mirrored for unseen side); seam at back; top taper exponent 0.65; `--rings 64 --seg 48 --smooth 2`.
  - `inflated_relief` (single view): two-sheet grid mesh (front/back y=±thick) + boundary walls, thickness from Gaussian-smoothed silhouette EDT * inflate + 0.008*height, planar photo UVs (photo stays sharp on coarse mesh); grid rows `nz = clamp(round(H/3), 48, --nz 224)`. **This is still a 2.5D relief and was rejected as "not 3D".**
  - Note: older visual-hull marching-tets code (`surface_marching_tets`, `smooth_mesh`, `texture`) remains in the file but is unused by the default path; early hull run produced 292k verts/293k tris for head_3view.
- `build.py` — Blender 5.2 headless: loads `mesh_file` recon mesh with UV + image texture (or vertex-colour fallback, linearised); otherwise builds primitive spec parts; auto-normalize height; ortho renders front/three_quarter/side/back; writes .blend/.glb.
- `compare.py` — front silhouette IoU / coverage / aspect / worst bands / colour err; compare.png + views.png.
- `i2m.py` — CLI: `reconstruct` (analyze->reconstruct->build->compare), `analyze`, `build`, `compare`, `run`, `template`. All analyze-reaching subcommands accept `--panels`, `--subject`, `--view`; reconstruct `--mode auto|loft|relief`, `--nz 224`, `--inflate 1.2`, `--res 640 --samples 12 --skip-analyze`.
- `README.md` — documents both reconstruct modes/options + primitive path (not yet updated for `--panels`/`--subject`).
- `examples/head_3view/` — old primitive outputs + recon sheets (compare_recon.png, views_recon.png, albedo.png, recon_meta.json).

## Saved reference images (tools/img2model/examples/refs/)
- `head_3view.jpg` — 3-view male head sheet (front + L/R profiles), clean flat bg.
- `freshtoast2_ref.jpg` — single cartoon hamster head on gradient studio bg.
- `chili_dog_guy_ref.jpg` — "Wacky Chili Dog Guy" full-body concept sheet (main figure + hot dog + 2 small turnaround figures bottom-left + 2 inset drawings right + text/callouts), 864x1152.
- `chili_face_sheet.jpg` — "3D MODELING FACIAL REFERENCE SHEET", 1344x756: big front face (box 24,78,452,578), big left-facing profile (box 476,96,810,578), 3/4 face, back of head, small bust, eye/mouth closeups, expression heads, guide lines + labels. All views of the same guy.
- `cat_ref_sheet.jpg` — black cat model sheet, 1344x756: standing side profile (x~35..400,y~110..378), front view (~375..505), back view (~505..665), seated pose bottom-left (~75..220,y~480..690), labels, guide lines; right side boxes: anatomy base mesh (690..1010,y 28..370), head close-up (1020..1310,y 28..370), quad topology (690..1010,y 385..725), fur cards (1020..1310,y 385..725). **Not run yet.**
- Extraction helper: `%TEMP%\opencode\get_attach.py` pulls newest image attachment from `~/.local/share/opencode/opencode.db` table `session_message` (files[].data base64); pass output path. (JPG bytes saved as .png initially; renamed to .jpg.)

## Test results
- `head_3view.jpg` loft: 3074 v / 6144 tris, 36 s build+render at 640/12; IoU 0.920, ref covered 1.000, aspect +0.2%, colour err 19.5/255. Front textured face reads as the person; 3/4 + side show mannequin geometry and texture seams; crown too wide at z=0.98 (+0.145).
- `freshtoast2_ref.jpg` relief (before Gaussian thickness smoothing, IoU 0.983; after smoothing 0.983, colour err 24.3, grid 26.9k v/41.7k tris, 24 s); side view is a lens wedge; still 2.5D.
- `chili_dog_guy_ref.jpg` relief with subject isolation: bbox 491x1055, 46.6k v / 48.3k tris, 35 s; IoU 0.908, aspect -3.3%, colour err 41.3; **rejected by user as not 3D (texture layered on slab; side/back show mirrored front + wedge).**
- `chili_face_sheet.jpg` loft (`--panels "24,78,452,578;476,96,810,578"`): 3074 v / 6144 tris, 36 s; IoU 0.889, aspect +0.4%, colour err 27.7. Front render acceptable-ish face; hair spikes cause white/bg texture smears + cutout trimming (5x5 opening trims thin hair tips ~2-3 px; hair spike top z=0.98 too wide +0.158); 3/4 shows profile texture bleeding onto cheek/ear; side/back show mirrored profile texture and distorted head (loft ring axis cannot represent a face). Geometry is mannequin-only.
- Full outputs live in `%TEMP%\opencode\i2m_head_recon\`, `i2m_ft2ref\`, `i2m_chili\`, `i2m_face\` (analysis/, recon/, model/ incl .blend/.glb/renders/compare.png/views.png).

## Research done (subagent, 2026-12-29) — references only, user wants own engine
- **TripoSR** (MIT, Tripo AI + Stability AI): single-image -> 3D triplane radiance field. ONNX export on HF `fernandotonon/QtMeshEditor-triposr-onnx` (gated=False, MIT): `triposr_encoder_int8.onnx` 436 MB / fp32 1.7 GB (input image [1,3,512,512] RGB 0..1, subject isolated/composited gray-128, fg padded to 0.85 ratio -> scene_codes [1,3,40,64,64]); `triposr_decoder.onnx` 180 KB (scene_codes + points [1,P,3] -> density [1,P,1], color [1,P,3], chunked query); surface = marching cubes on density-25.0 iso 0 within radius 0.87, inside-positive, flip winding; rotate -90X then +90Y to stand upright. Lowmem ONNX reported 96^3 in 76 s / 793 MB RAM on old i7, faster CPUs ~15 s. Also GitHub `rodanicho/TripoSR` release v1.0.0: Lowmem-win64.zip 17 MB + fp32 zip parts (~1.5 GB) + SHA256SUMS.
  - QtMeshEditor reference inference code (to read, not copy): `src/ImageTo3D/MeshGenPredictor.cpp`, `MarchingCubes.cpp`, `MeshGenBuilder.cpp`, `MeshGenCleaner/Cleanup`, `scripts/export-triposr-onnx.py`, `docs/IMAGE_TO_3D_QUALITY.md`. Downloaded copies in `%TEMP%\opencode\qtmodels\`.
- **Depth Anything**: `onnx-community/depth-anything-v2-small` onnx/model.onnx 99 MB (Apache-2.0, transformers.js preproc 518x518, ~0.5 s CPU); `depth-anything/DA3-SMALL` safetensors 137 MB + ONNX exporter `devin-lai/Depth-Anything-3-Onnx` (~96 MB onnx, ~0.5 s at 504). Depth+silhouette envelope beats EDT inflation modestly; multi-view depth can carve/clamp visual hull.
- Others rejected on CPU/licence: Stable Fast 3D (gated, 4 GB, slow CPU), InstantMesh/OpenLRM/MV-Adapter/Zero123++ (CUDA/NC), Shap-E (poor likeness), Hunyuan3D (licence + CUDA), TRELLIS/2 (CUDA sparse ops).
- Classical: visual hull strongest multi-view but 2-view hull is loose on limbs/tails (slab artifacts); Teddy/SmoothSketch spine-aware inflation (no maintained Python pkg); LDI/shape-from-shading skip. rembg u2net/isnet (Apache) if background hard. Packages: trimesh, open3d-cpu, PyMeshLab, PyMCubes/scikit-image (not installed), trimesh/open3d/cv2/skimage currently absent; present: torch 2.15.0+cpu, onnxruntime, huggingface_hub, PIL, scipy, numpy. Network to HF/PyPI reachable. Machine: RX 580 4 GB (no CUDA), 8 GB RAM, Python 3.12.4.

## Next steps (for next model)
1. Build our own reconstruction engine (not a wrapper): real 3D geometry from single image / multi-view sheets. Options ranked by research: (a) TripoSR-class triplane feed-forward as architecture reference implemented/integrated own-way, (b) depth prior (DA3/V2-small ONNX) + silhouette-bounded depth carving/fusion -> TSDF/mesh, (c) multi-view visual hull + photo projection for consistent turnarounds.
2. Texture: project the high-res concept photos onto the reconstructed mesh (front-weighted projection like current `texture()`) rather than relying on soft per-vertex colours; render/score with current build.py + compare.py.
3. Handle concept-sheet layouts robustly (current `--panels` requires manual boxes; an auto layout detector for big views vs insets would be general).
4. Fixes pending in current code: top taper exponent (crown too wide), hair-spike trimming from 5x5 opening, scoring of main figure vs insets.
5. Run cat sheet (`tools/img2model/examples/refs/cat_ref_sheet.jpg`) once engine can do quadrupeds (vertical-axis loft is wrong for animals: tail/legs need carving or learned 3D).
6. Not committed / not pushed; user has not approved committing.
