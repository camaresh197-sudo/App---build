# quickrig — headless Blender quick-rig engine (v1)

Turns an unrigged human / humanoid model into a game-ready rig in one headless Blender run:
skeleton fit -> skinning -> weight cleanup -> test-pose validation -> preview sheet -> `.blend` + `.glb`.

Run (local Blender 5.2.4; on Windows use a lock wrapper for heavy jobs):

```powershell
python "$env:TEMP\opencode\blender_locked.py" --background --factory-startup `
  --python tools\quickrig\quickrig.py -- <in.blend|in.glb> <out_dir>
```

Tested inputs: `godot/hula/art/robot_suit.glb` (29 named rigid parts, 7.7 s),
`godot/hula/art/character.glb` (124 named bead parts, 6.6 s),
`tools/quickrig/make_test_humanoid.py` single fused T-pose mesh (heat weights, 1.4 s),
joined 190k-vert robot (heat fails -> inverse-distance fallback, 18.6 s).

## Outputs (in `<out_dir>`, prefix `--name` or input stem)

| File | Content |
|---|---|
| `<name>_rigged.blend` | mesh + `QuickRig` armature, edit-ready |
| `<name>_rigged.glb` | deform-only skin, 56 joints, <=4 influences (no JOINTS_1) |
| `<name>_preview.png` | rest / arms-bent / knees+twist contact sheet |
| `<name>_landmarks.json` | detected joints (edit and pass back with `--landmarks`) |
| `<name>_report.json` | weights map, validation, edge-stretch stats, GLB check |

## Skeleton

56 bones, names match Godot 4 `SkeletonProfileHumanoid` (VRM 1.0), so the GLB auto-maps:
`Root > Hips > Spine > Chest > UpperChest > Neck > Head` (+ `Jaw`, `LeftEye`, `RightEye`),
`Shoulder > UpperArm > LowerArm > Hand` + 15 finger bones per hand,
`UpperLeg > LowerLeg > Foot > Toes`.
Rest pose follows the mesh (A-pose stays A-pose, T-pose stays T-pose); Blender space Z-up,
Left = +X; forward auto-detected from front/back markers (`visor`, `nose`, `chest_core` vs
`backpack`, `thruster`, `tail`), default -Y. Export flips to glTF Y-up (`export_yup=True`).

Note: this repo's game scripts use their own names (`hand.L`, `eye.L`, `lidU.L`,
`tongue_1...`). quickrig v1 emits the Godot-profile names, not those; map/retarget if you
need the repo's existing animations.

## Landmark detection (semi-auto)

1. `--landmarks FILE` joints override (world coordinates).
2. Named joint / limb / body parts: `knee_l_1`, `elbow_l_1`, `hip_l_1`, `ankle_l_1`, `shoulder_L`,
   `thigh_L`, `shin_L`, `foot_L`, `toe_L`, `uarm_l_1`, `fore_l_1`, `hand_l_5`, `pelvis`, `torso`,
   `neck`, `head`, `jaw`, `iris`/`pupil` ... (`_l`/`_r`/`.L`/`.R`/`Left`/`Right`; side is taken from
   geometry so mirrored labels self-correct).
3. Silhouette / proportions, for bare scans: the arm is the straight line from the hand that most
   slices agree on; hips, knees, neck and head are placed from the shoulder height (the leg gap ends
   far below the hips on anything clothed); the centre line is the midpoint of the legs.

Score any change to this on the project's own characters before keeping it:
`blender --background --python tools/quickrig/bench.py -- --shots DIR` (strips each to a bare scan
and compares the guess with its real bones; mean error about 1-4% of height, was up to 14%).

If a limb is off, edit the generated `_landmarks.json` (`{"joints": {"hips": [x,y,z], ...}}`,
optional top-level `forward`, `arm_angle_deg`) and re-run with `--landmarks`.
Bare scans (img2model / hunyuan2mv output) normally need no override. Optional
top-level scalars `cx`, `cy`, `ground`, `height` override the frame (axis, Root position).

## Weighting

Per mesh part, in order: named rigid part -> 100% one bone (`pelvis`, `head`, `visor`, limb
segments, ...); named joint balls -> 50/50 adjacent bones (`knee`, `elbow`, `ankle`, `hip`,
`shoulder`); torso/chest/spine shells -> soft inverse-distance across `Hips/Spine/Chest/UpperChest`;
small unnamed parts -> rigid nearest bone; organic/large meshes -> Blender bone-heat
(`ARMATURE_AUTO`), checked; if the direct solve fails or leaves >2% verts unweighted (typical
for scans split into thousands of open UV shells), heat is retried on a watertight voxel-remesh
proxy (`0.006 * height` voxels) and transferred back by nearest-face interpolation
(`POLYINTERP_NEAREST`); heat weights then get a locality pass (a bone may only influence verts
within `0.06 * height` of the nearest body bone segment — Jaw/Eyes/Root never compete, so faces
cannot snap to helper bones). If the proxy solve also fails, falls back to inverse-distance^4
top-4 (`patrick_weights.py` method, `--organic distance` forces it).
All weights are limited to 4 influences, positives, and quantised to 1/1024 summing to 1.0.

Validation before export: 0 unweighted verts, 0 orphan groups, max 4 influences, sum error
<=1e-3; two test poses with edge-stretch stats; static GLB check (skin, joints, JOINTS_0/
WEIGHTS_0 on every primitive). Exit report lists zero-weight bones (Root/face/finger bones
without geometry are normal).

## One command: a smash-ready fighter from a 3D model

```powershell
python tools\quickrig\make_fighter.py <model.glb|.blend> <key> `
  --game <godot/hula> [--display "DISPLAY NAME"] [--landmarks FILE] `
  [--fight-scale S] [--dye-hue LO,HI] [--force]
```

Plain Python (not inside Blender). It runs the whole pipeline: headless Blender quickrig
(held by the shared heavy-job lock) -> install into the Godot fight project -> Godot
`--import` -> probes the GLB materials/albedo maps, adds his cloth colours to
`tools/jake_fight/dye.py`, writes `DYED` + `outfit()` into `rig_<key>.gd` and generates
`art/fight/skins/<key>_<mat>_1..5.webp` -> renders `art/fight/portraits/<key>.png` with
the game's `portraits` QA mode -> final `--import`.

Installed: `art/<key>.glb` (+ extracted textures/imports), `scripts/fight/rig_<key>.gd`,
`moves_<key>.gd` (Jeff-cloned moveset), `frames_<key>.tres`, `attacks/<key>/*.tres`,
`roster.gd` entry, dyed skins, portrait, `tools/jake_fight/dye.py` job line.

Options: `--dye-hue LO,HI` (cloth hue window in degrees; default auto from the albedo
maps), `--dye-sat`, `--dye-light`, `--no-dye`, `--no-portrait`, `--no-import`,
`--blender PATH`, `--godot PATH`, `--out-dir DIR` (default `preview/<key>_smash/rig`).

Example (El Charro -> AUTORI SMASH, 1.0-unit scan scaled to 1.8 m):

```powershell
python tools\quickrig\make_fighter.py preview\el_charro_model\el_charro.glb autori `
  --display "AUTORI SMASH" --fight-scale 1.8 `
  --landmarks preview\el_charro_model\rig\el_charro_landmarks_src.json `
  --game <godot/hula> --force
```

## Fight profile (`--fight KEY`)

Turns the rigged model into a playable fighter for the game's smash-test fight system
(`scripts/fight/rig_glb.gd`, SCHEME `dot`):

```powershell
python "$env:TEMP\opencode\blender_locked.py" --background --factory-startup `
  --python tools\quickrig\quickrig.py -- godot\hula\art\robot_suit.glb out\robot_fight `
  --fight robot --game godot\hula [--fight-name "ROBOT"] [--force] [--no-render]
```

- Normalises the scene: faces -Y Blender / +Z Godot, hips over origin, feet on z=0, rescaled
  only when height is outside 0.6..3.2 m (or `--fight-scale`); straight T-pose elbows are
  nudged slightly so `rig_glb`'s rest elbow hinge is non-zero.
- Renames the 56 bones to dot names (`hips`, `upperarm.L`, `index.1.L` ...); mesh nodes
  whose names collide with a bone get a `_mesh` suffix (Godot import would otherwise
  rename the joint to `head_2`/`neck_2`).
- Static GLB verification: all required joints + parents, eyes in front, left = +X, toes
  forward, elbow hinge, feet on ground, centred.
- Writes `<name>_fight.json` (MID = height/2, K = height/1.75, roster scale = 1.93/height).
- `--fight` replaces the scan's hands with sculpted five-finger hands (`hands.py` + `hands_donor.glb`), coloured with the character's own cheek material; `--scan-hands` keeps the old ones. For a fighter already rigged: `blender --background --python tools/quickrig/hands.py -- in.glb out.glb`.
- Tool fighters keep their hands out of their own chest (`CLEAR = true` in `rig_KEY.gd`), for thick
  bodies with short arms playing a borrowed moveset.
- The same fighters hold a boxer's guard (elbows to the ribs, fists up) instead of the borrowed
  one, which folds flat across a thick chest. The sleeve end is shaped round the wrist and sealed.
- A head-and-bust sunk into a headless body is tucked back inside where it pokes out (tuck.py).
- `--heal-seams` repaints the dark smears a photo-projected texture gets on sleeves and shoulders
  (seams.py). Off by default: it would also paint out a real black stripe.
- Colour swaps skip the face (`faceuv.py` -> `tools/jake_fight/keep/`), and each fighter gets its own
  lobby tile colour.
- Every installed fighter gets a low crouch with its hands on its knees, sized to its own height, and a crouch jab (press attack while crouched). Source: `duck.gd`.
- Every installed fighter walks and runs exactly like the hero, at the hero's speeds. Source: `gait.gd`. Check it with `WHO=<key>` and the harness mode `fight gait`.
- `--game DIR` installs `<key>.glb`, `rig_<key>.gd`, `moves_<key>.gd` (Jeff's moveset),
  `frames_<key>.tres`, `attacks/<key>/*.tres` and appends the `roster.gd` entry (display
  name from `--fight-name`); then run `godot --headless --path DIR --import` once.
  Dye skins and the lobby portrait are added by `make_fighter.py` (above).
- **88 bones (hero-style)**: `bones.py` adds 32 helpers to every `--fight` rig: limb twists, half-way joint bones,
  second neck bone, belly, brows, lids, lip, hat and hair; `scripts/fight/hybrid.gd` drives them when the rig sets
  `HYBRID`. `detect.find_details` finds where they go (armpits, chest, belly, buttocks, heels, crotch, face, hat brim).
- **Two ears, blotches on the sides of the head**: `--paint-sides` repaints both sides from their shape (`ears.py`).

## Limits (v1)

- No face extras beyond `Jaw`/`LeftEye`/`RightEye` (no lid/brow/tongue bones yet).
- Finger bones are synthesised from the hand frame; weights only reach them on organic
  meshes through auto/distance weights (rigid named finger parts go to `Hand` unless named
  `index/middle/ring/little/thumb ...Proximal/...`).
- Silhouette fallback is approximate on hat/crest-heavy or heavily stylised meshes, and
  assumes a T/A rest pose; use landmark overrides or named parts there.
- No IK/control bones in the export (deform-only FK), no A->T re-posing, no mesh repair.
