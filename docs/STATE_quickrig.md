# STATE quickrig: headless Blender quick-rig engine (human/humanoid)

## Task
User wants an engine to quick-rig Blender models. v1 scope chosen by user: human & humanoid characters, semi-auto.

## Confirmed (built + tested 2026-12-29, Greg v1)
- Tool lives in `tools/quickrig/`: `quickrig.py` (CLI/orchestration), `detect.py` (landmarks), `rigdef.py` (56-bone skeleton), `weights.py` (skinning), `checks.py` (validation, poses, renders, GLB check), `make_test_humanoid.py` (single-mesh fixture), `README.md`.
- Run: `python "$env:TEMP\opencode\blender_locked.py" --background --factory-startup --python tools\quickrig\quickrig.py -- <in.blend|.glb> <out_dir> [--landmarks F] [--organic auto|heat|distance] [--no-render] [--name N] [--keep-blend] [--no-export]`.
- Skeleton: 56 bones, Godot 4 `SkeletonProfileHumanoid` / VRM 1.0 names (Root>Hips>Spine>Chest>UpperChest>Neck>Head, Jaw/LeftEye/RightEye, Left/RightShoulder>UpperArm>LowerArm>Hand + 30 finger bones, Left/RightUpperLeg>LowerLeg>Foot>Toes). Left=+X. Rest pose follows mesh. Deform-only GLB, 4 influences, no JOINTS_1.
- Facing auto-detected from front markers (visor/nose/chest_core/lip...) vs back markers (backpack/thruster/tail); default -Y. robot_suit faces +Y, character.glb faces -Y.
- Landmark order: JSON `{"joints": {...}}` overrides > named parts (joint balls hip/knee/ankle/shoulder/elbow, segments thigh/shin/foot/toe/uarm/fore/hand, pelvis/torso/neck/head/jaw/iris) > silhouette+anthropometric fallback.
- Weights per mesh: named rigid (100%), joint blends (50/50), torso/chest/spine soft spine chain, small unknown -> nearest bone rigid, organic -> ARMATURE_AUTO validated (<=2% unweighted) else inverse-distance^4 top-4 (force with `--organic distance`). All quantised 1/1024, sum 1, max 4.
- Outputs: `<name>_rigged.blend`, `<name>_rigged.glb`, `<name>_preview.png` (rest/arms_bent/knees_twist), `<name>_landmarks.json`, `<name>_report.json`.
- Tests run (all validation ok, GLB ok): `robot_suit.glb` 7.7s (29 parts, 26 rigid/2 blend/1 soft, good preview); `character.glb` 6.6s (124 parts, mirrored old names self-corrected, good preview); synthetic single mesh heat 1.4s; synthetic forced distance 1.4s; landmarks override applied; `.blend` input re-rig 5.7s; joined 190k robot heat fails -> distance 18.6s (silhouette landmarks rough due to sombrero; expected fallback).
- Traps fixed: bake mesh matrix_world BEFORE deleting glTF parent empties (bounds blew up otherwise); `on_side("{}Bone")` must `.format(side)`; whole-body mesh named `Body`/diag>0.6H goes organic not torso-soft; DEFORM_BONES ordering `s + n`.
- Finding logged: S177 in docs/FINDINGS.md.

## Fight profile (added 2026-12-29, Greg v2)
- `tools/quickrig/fight.py` + `quickrig.py --fight KEY [--game godot/hula] [--force] [--no-render]`: turns a quickrig'd humanoid into a playable fight-level fighter (`scripts/fight/rig_glb.gd`, SCHEME dot).
- Normalises scene: facing -Y Blender/+Z Godot, hips over origin, feet z=0, rescale only if height outside 0.6..3.2 m; `fix_elbows` nudges straight elbows for rig_glb rest hinge.
- Renames 56 profile bones to dot scheme (`hips`, `upperarm.L`, `index.1.L` ...); mesh nodes that collide with bone names get `_mesh` suffix (Godot import otherwise renames joints head->head_2, neck->neck_2).
- Static GLB check `verify_fight_glb`: required joints, parents, eyes front, left=+X, toes forward, elbow hinge, feet on ground, centred.
- `--game` install: `art/KEY.glb`, `scripts/fight/rig_KEY.gd`, `moves_KEY.gd` (cloned from Jeff, AttackData.of(KEY)), `frames_KEY.tres`, `attacks/KEY/*.tres`, roster.gd LIST entry. Needs `godot --headless --path <hula> --import`.
- Tested headless on robot_suit.glb (key robot, 2.74 m -> scale 0.704), character.glb (bead), synthetic (bot): all fight GLB checks ok; Godot import 56 bones; 80 clips apply with 0 script errors via temp check script. Party-mode smoke run had 1 pre-existing failure identical on base roster (not caused by quickrig).
- Finding logged: S178. Test installs removed from levels_wt worktree and roster.gd restored.

## Scan-mesh heat + frame overrides (added 2026-12-30, Greg v3)
- `weights.py`: direct heat fail -> `_heat_proxy` (copy mesh, voxel remesh `0.006*height`, 2 smooth iters, `ARMATURE_AUTO`, `DATA_TRANSFER` `POLYINTERP_NEAREST` back to original verts; original topology/UV/split normals stay). `_cleanup_existing(obj, segs, H)` drops weights whose bone is >`0.06*H` from the nearest `BODY_BONES` segment then quantises; helper bones (Jaw/Eyes/Root) never compete for nearest (this matters: with Jaw in the nearest set the whole face snapped to Jaw/Eye rigid).
- `detect.py`: `--landmarks` JSON top-level scalars `cx`, `cy`, `ground`, `height` override the frame (`cx/cy` drive Root/clavicles; joint overrides still win).
- El Charro (`preview/el_charro_model/rig/`): input `el_charro_landmarks_src.json` (symmetric joints measured from mesh slices; silhouette fallback failed: vertex-density median x=+0.021, baggy pants blocked crotch gap, arms 35 deg). Direct heat 100% unweighted -> proxy heat 0.2% -> transfer 0.1% -> cleanup drops 7,932 far weights -> validation 0 unweighted, 36 bones, poses p99 1.193/1.308, max 5.22/7.49, over2x 0.06/0.17%. Rigged GLB 18.85 MB, 56 joints, 2 prims, 6 textures.
- Regressions all validation ok / glb ok: synthetic humanoid (direct heat 0.0%, dropped 61 far weights, 0.5 s), robot_suit (26/2/1 weights unchanged, 6.5 s), character (96/16/12 unchanged, 3.4 s).
- Trap: locality must compare against body bones only; including Jaw/Eyes made nose/eye verts fall back to those rigid bones and explode in poses. Voxel proxy must be ~0.006*H or small; at that size heat on the proxy solves cleanly.

## Known limits / next steps if asked
- No lid/brow/tongue/face extras, no IK/control bones, no A->T re-posing; finger bones synthesised from hand frame and only weighted on organic meshes.
- Repo game scripts use their own bone names (`hand.L`, `jaw`, `lidU.L`, `eye.L`, `tongue_1..3`); add `--profile repo` mapper if quickrig output must drive existing `hero3d.gd`/`boss*.gd`.
- Single-mesh silhouette fallback is rough on hats/crests/stylised proportions; use `--landmarks` override or named parts.
## Smash-ready one-command build (added 2026-12-30, Greg v4)
- `tools/quickrig/make_fighter.py <model> <key> --game <hula> [--display NAME] [--landmarks F] [--fight-scale S] [--force]` (host Python, not Blender): runs Blender quickrig with `--fight`/`--game` under the heavy lock (12.8 s on El Charro), then `godot --headless --import`, a temporary `_qr_probe.gd` reads material resource_names + extracted albedo texture res:// paths, `fight.patch_dye_py` adds/replaces `JOBS` entries in `tools/jake_fight/dye.py` (path via `fight.dye_py_path`: `<game>/../../tools/jake_fight/dye.py`), rig gets `const DYED := {matkey: [material_name]}` + `func outfit(skin: int = 0)` -> `Roster.dye(key, skin, meshes(), DYED)`, runs the game's dye.py with host python, re-imports, renders `art/fight/portraits/<key>.png` via the game's `portraits` QA mode (windowed Godot), imports again. Total 134 s on autori.
- `fight.py`: mathutils import optional (host Python can import install helpers); `rig_script_text(..., dyed=)`, `roster_entry_line(..., display_name=)`, `dyed_block`, `_split_top`/`dye_job_line`/`patch_dye_py`/`dye_py_path`, `install_fighter(..., display_name=, dyed=, dye_jobs=)`.
- `quickrig.py`: new `--fight-name NAME` passes the roster display name.
- Trap: override of `rig_glb.gd`'s `func outfit(_skin := 0)` must declare the default too (`func outfit(skin: int = 0) -> void:`) or Godot fails to parse the rig script.
- Trap: Godot's GLB import extracts embedded textures itself as `art/<key>_albedo.png` etc.; probe the imported scene for the exact names instead of guessing (materials here were `photo_skin` + `photo_skin.001`).
- `shots.py` (added v27): `python tools/quickrig/shots.py <key> [--out DIR] [--faces a,b]` copies `shots.gd` into the game, runs one windowed gl_compatibility Godot pass (all FACES expressions + idle blink via `dress()` + yell side/three-quarter), deletes the temp script and tiles `<out>_sheet.png`. 13 PNG in ~10 s vs minutes of Blender Cycles face renders.
- `make_fighter.py --quick` (v27): implies `--no-dye --no-portrait` (one Godot import) for rebuild checks; full run (dye skins + portrait) only for the final build.
- `tools/bank_lookup.py` (v27): `--limit N`, `--brief`; errors on unknown `--flags` (before, `--limit` was treated as a search term and returned a silent no-match); old records (dated before 2026-12-20) rotated to `docs/archive/FINDINGS_archive.md` and searched automatically.
- Not committed/pushed yet. Changed paths are `tools/quickrig/**`, `docs/STATE_quickrig.md`, `docs/STATE_autori_smash.md` and S177/S197/S198 in docs/FINDINGS.md; the game-side autori files live uncommitted in the fight_wt worktree.
