# tools/pillar_anims — "Pillar of Jeff" boss clips appended to `godot/hula/art/jeff_boss.glb`

Eight new solo animations for the pillar boss fight, appended at the **glTF level** so the existing 42
clips, meshes, morph targets, hair, materials and node names are byte-identical:

| clip | length | loop | what Jeff does |
|---|---|---|---|
| `pillar_point` | 2.4 s | yes | showman taunt: weight on one hip, left hand on hip, right arm points down at the camera twice (point-bounce-point), head bob, hat/cape follow |
| `pillar_beckon` | 2.0 s | yes | arms sweep wide open ("look at me!"), both hands beckon "come here" twice (fingers curl), chest out, hips sway |
| `pillar_clap_sing` | 2.0 s | yes | conducting/singing: head tilted back then swaying, right arm raised conducting, left hand on chest, bouncy knees, shoulders grooving |
| `pillar_cast` | 1.0 s | no | wipe both hands back to his hip, then a two-handed palm thrust at the viewer with lean-in; holds, relaxes in the last 0.15 s |
| `pillar_throw` | 1.3 s | no | crouch/wind-up with the ball down and back, overhead two-hand heave, release, follow-through lean, back to hold |
| `pillar_stagger` | 1.0 s | no | sharp recoil back, arms flail up/out, torso twist, hat/cape fly, ends in an angry forward hunch easing toward idle |
| `pillar_defeat` | 3.5 s | no | hands to cheeks, wobble, knees buckle, tips over backward and sits slumped/dazed on the stage floor (holds 2.56 s → 3.5 s) |
| `pillar_shit` | 2.8 s | no | spins around (Root yaw 0 → 180°), squats with two big straining pushes (hands on knees, hat/cape jolt), release thrust with arms flying up, spins back (→ 360°) into a smug laugh-point |

Durations are exact (`dur = n / 30` s, last key at `dur`), keys are 30 fps LINEAR on the bones that move;
everything else gets the usual 2-key STEP channel with its constant value. Every new clip has channels for
all 189 (node, path) pairs (63 joints × translation/rotation/scale) so Godot never leaves a bone in a
previous clip's pose. Quaternions are sign-continuous along each clip. Loop clips have pose(0) == pose(dur).

## How it works

* `glb_io.py` — pure Python GLB reader/writer + FK. `GLB.append_view/append_acc_f32` append new BIN bytes
  (4-byte aligned) and new `bufferViews`/`accessors`; nothing existing is rewritten. `Rig` builds rest
  world rotations `W0`, positions `P0`, inverse bind matrices, and a numpy skinning bound check.
* `anims.py` — pose algebra. A pose is `{root, hips_t, E}`: `E[bone]` is an extra rotation of the joint in
  character axes (+X = Jeff's left, +Y up, +Z front) relative to its parent's posed frame; `Studio.arm`
  (2-bone arm IK / direction aim, chest frame), `Studio.arm_w` (same in world axes), `Studio.legs`
  (2-bone leg IK, ankle targets + foot pitch/yaw + knee pole), `Track` keyframes with easing.
* `clips.py` — the eight clips as `t -> pose` functions. Legs are solved *after* pose interpolation so
  boots stay planted; `pillar_defeat` has a `ground_lift` fallback that keeps every skinned part ≥ floor.
  `pillar_shit` puts the body yaw on the Root joint (`E['Root'] = ry(yaw)`) inside that clip only.
* `bake.py` — evaluates a clip on the 30 fps grid, fixes quaternion signs, decides LINEAR vs STEP, appends
  accessors and the animation entry.
* `append_anims.py` — driver: reads a clean GLB, registers the clips, appends the eight animations, writes
  the output (default in = out = `godot/hula/art/jeff_boss.glb`; the source must not already contain
  `pillar_*` clips).
* `check_glb.py` — structural + numeric verification against a clean source (old 42 clips / accessors /
  bufferViews / BIN prefix identical, 8 new clips with expected durations, loop seam, 189 targets each,
  skinned min-Y / bounds per clip, file size).
* `render_check.py` + `make_sheets.py` — Blender 5.3 headless import into an empty scene, renders chosen
  actions/frames with Cycles CPU into `<out>/_tiles/`, and `py` (PIL) assembles per-clip contact sheets.

## Rebuild / verify

```powershell
# clean source = backup of the original GLB (has the 42 old clips only)
$b = "$env:TEMP\opencode\pillar_backup\jeff_boss.glb"
py tools/pillar_anims/append_anims.py --src $b --out tools/pillar_anims/_work/test.glb
py tools/pillar_anims/check_glb.py --src $b --out tools/pillar_anims/_work/test.glb

# contact sheets (Blender -> tiles, py -> sheets)
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup `
    -P tools/pillar_anims/render_check.py -- tools/pillar_anims/_work/test.glb tools/pillar_anims/_work/v3 `
    "pillar_point,pillar_beckon" --frames 0,0.12,0.25,0.38,0.5,0.62,0.75,0.88,1.0 --yaws -25,60 --prefix v3_
py tools/pillar_anims/make_sheets.py tools/pillar_anims/_work/v3 --prefix v3_

# final: overwrite the game GLB from the backup
py tools/pillar_anims/append_anims.py --src $b --out godot/hula/art/jeff_boss.glb
```

Note: `--src`/`--out` must not be the same file when the source already has the pillar clips; the tool
refuses to double-append. Blender's scene fps is set to 30 before import so frames equal keys (frame 72 =
2.4 s).


## Rev 2 (2026-12-21): big-range dances (`dance.py`)

User: "Jeff's dance moves are really stiff ... he is super limber ... rework everything he does." Cause: the old gesture clips moved a few
degrees and `pillar_cast` was a one-shot that froze in its end pose for most of S2/S3. `dance.py` replaces them with **parameter tracks**
(hips/spine wave/neck/head/arms by elevation+azimuth/feet) baked at 30 fps; 8-beat loops are exactly 107 frames (3.567 s, played at 0.9987x
by `_jdance` so they land on 134.4 BPM). New clips: `pillar_dance_groove` (hip circles, spine wave, figure-8 arms), `_disco` (Travolta
diagonals, heel kick), `_vogue` (hand frames, duck walk, deep dip), `_hype` (jumps, fist pumps, straight-leg high kick), `_spin`
(pirouette in arabesque -> side splits -> pop). Reworked same-name clips: `pillar_point`, `pillar_beckon`, `pillar_clap_sing` (4-beat
loops, 1.8 s) and one-shots `pillar_cast` (thrust lands 0.42 s), `pillar_throw` (release 0.60 s), `pillar_stagger`. `pillar_defeat` and
`pillar_shit` are unchanged. `clips.register()` appends them via `dance.register_dance`, so a fresh `append_anims.py` build gets them.
Installed GLB: `python3 tools/pillar_anims/append_dance.py --src <glb with old clips> --out <new glb>` (drops the same-named old
animations; their BIN bytes stay as dead weight, ~0.7 MB). Check: `render_check.py ... pillar_dance_groove,...` + `make_sheets.py`.
Author rules: rx(+) forward, rz(+) toward Jeff's right, ry(+) toward his left; arm theta 0 down/90 out/180 up, phi 0 side/+90 forward;
`mirror()` swaps L/R; feet are IK targets (`fX_lift` raises them, so a jump needs `ry` AND the same lift); never leave the cape/hat to
velocity unclamped (jumps threw the cape horizontal).
