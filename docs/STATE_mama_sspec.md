# STATE mama side B (Cry for Ice Cream)

Task: Trashy Mama's left/right special (side B, `sspec`) is "Cry for Ice Cream": she sobs and tears fall; a foe in
range is drawn in and forced to rush over and hold out an ice cream cone; when she takes it she yells at them and
the yell blasts them back.

Confirmed:
- `godot/hula/scripts/fight/moves_mama.gd` `o.sspec`: end 48, any/land 10, `"cry": [2, 36]`, `"yell": 28`,
  sfx mama_cry f3 / f18; sob pose keys f6..f48. New `o.sspec_yell` clip (30 frames) plays when the cone is taken.
- `godot/hula/scripts/fight/anim.gd`: `"yell"` added to RT_FRAME, `"cry"` added to RT_RANGE so `"len"` retimes them.
- `godot/hula/scripts/fight/states/attack.gd`: while `move == "sspec"` calls `L.mama_cry(me, n)` every frame; while
  `me.did.has("yelling")` the move waits for the `"yell"` frame count (28) and sspec sfx stop (yell clip has its own).
- `godot/hula/scripts/fight/level.gd`: `mama_cry(m, n)` tears = `fx.rise_dot` at the head on every 3rd cry frame;
  between cry[0] and cry[1] the first grounded foe within `GIFT_RANGE` 6.5 is put in `gift` state with a cone;
  `_gift_step()` pins the cone to his right hand; `gift_handoff()` -> `mama_yell(m)` plays `sspec_yell`, sfx
  `mama_yell` 1.25, cam kick/flash/rings/burst and `strike(..., MAMA_YELL, ...)` on foes within 3.6 or still
  holding a cone. `attacks/mama/yell_blast.tres`: 18 dmg, bkb 58, kbg 92, angle 32, radius 3.2, "h".
  `THROUGH` / `busy()` include gift; endings call `clear_gift()`.
- `godot/hula/scripts/fight/states/gift.gd`: forced foe state. Runs to `mama.x + face*OFFER_X` (1.12), then holds
  the arms-out pose (`grab` clip f4) for `OFFER_HOLD` 14 frames; either path ends in `gift_handoff`. No input.
- `godot/hula/scripts/fight/rig_glb.gd`: her facial pose during sspec = "sad" + blink/squint; yell = "yell";
  gift state face = "happy".
- `godot/hula/audio/fight/mama_cry*.ogg` (3 takes) and `mama_yell*.ogg` (3 takes) from Piper TTS + ffmpeg
  libvorbis; both registered in `level.gd _audio()`.
- `frames_mama.tres` / `frames_cannon.tres` rebuilt with `tools/quickrig/frames.py` (`--check` clean).
  Obsolete melee hit resource `attacks/mama/sspec.tres` stays removed; yell hit is `attacks/mama/yell_blast.tres`.

QA (Godot 4.6.3):
- `qa fight mamass` (new mode `_mamass` in `qa.gd`): 5 PASS / 0 FAIL. Captures 176 frames (30 fps) into
  `E:\autori_work\qa_mamass_cry\`; scenes: mid range, close range, out of range (nobody comes), mirrored.
  Checks gift + offer + yell + knockback + 18% + sounds (mama_cry, mama_yell, hit_h) or nobody for out of range.
- `tools/jake_fight/build_mama_qa.py` rebuilt for this move: `E:\autori_work\mama_side_b.mp4` (5.87 s, 176 frames,
  replayed sound mix `mix.wav`), `E:\autori_work\mama_side_b_sheet.jpg`, `E:\autori_work\stills\*.jpg` (16 stills).
- `qa fight mamababy` 15/0; `qa fight cannon` 6/0; `qa fight party` 68 PASS / 1 pre-existing FAIL
  ("each controller moves its own fighter and nobody else": F[2] walking right shoves F[3] 0.11 m, unrelated).
- `--import` exit 0, headless `--smoke` no SCRIPT ERROR.

Next: done — pushed to `origin/godot` (d59c..3e8c..ce17..587fb130): swaddled baby-doll side B replaced by Cry for Ice Cream.
- CI: `godot-apk` run 52913287052 pending on 587fb130 (import + smoke ran clean locally before push).
