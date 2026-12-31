# STATE mama side B (Cry for Ice Cream)

Task: Trashy Mama's left/right special (side B, `sspec`) is "Cry for Ice Cream": she sobs and tears fall; a foe in
range is drawn in and forced to rush over and hold out an ice cream cone; when she takes it she yells at them and
the yell blasts them back.

Confirmed:
- `godot/hula/scripts/fight/moves_mama.gd` `o.sspec`: end 48, `"max": 175` (whole move cap, cry/wait + yell, hit or
  miss; control back by then), any/land 10, `"cry": [2, 147]` (tears), `"yell": 28`, sfx `mama_cry` f3; sob pose
  keys f6..f48. New `o.sspec_yell` clip (30 frames) plays when the cone is taken.
- `godot/hula/scripts/fight/anim.gd`: `"yell"` added to RT_FRAME, `"cry"` added to RT_RANGE so `"len"` retimes them.
- `godot/hula/scripts/fight/states/attack.gd`: while `move == "sspec"` calls `L.mama_cry(me, n)` every frame; while
  `me.did.has("yelling")` the move waits for the `"yell"` frame count (28) and sspec sfx stop (yell clip has its own).
- `godot/hula/scripts/fight/level.gd`: `mama_cry(m, n)` tears = `fx.rise_dot` at the head on every 3rd cry frame
  (cry window [2, 170] frames so tears keep falling while she waits); between cry[0] and cry[1] the first grounded
  foe within `GIFT_RANGE` 6.5 is put in `gift` state with a cone (one pull per move, `did.ss_done`; max pull range
  also requires the foe to reach the offer spot within the frames left before the 175 cap: `dist <= max(ST.run*1.05, 9) * left * DT`);
  `_gift_step()` pins the cone to his right hand; `gift_handoff()` -> `mama_yell(m)`
  plays `sspec_yell`, sfx `mama_yell` 1.25, cam kick/flash/rings/burst and `strike(..., MAMA_YELL, ...)` on foes
  within 3.6 or still holding a cone. `attacks/mama/yell_blast.tres`: 18 dmg, bkb 32, kbg 42, angle 32, radius 3.2, "h"
  (user 12-31: old 58/92 was way too much knockback; QA measures the blast shove at 1.58 m and Jake stays in `hurt`,
  not `tumble`; QA caps blast <= 3.2 m).
  `THROUGH` / `busy()` include gift; endings call `clear_gift()`.
- `godot/hula/scripts/fight/states/gift.gd`: forced foe state. Runs to `mama.x + face*OFFER_X` (2.0), holds the
  arms-out pose (`grab` clip f4) for `OFFER_HOLD` 6 frames (0.1 s), then `gift_handoff`: she stops crying the
  moment he reaches her with the cone out, yells and knocks him back (no waiting for the cry audio to finish; user
  12-31). No input. A foe hit while running is dropped: `mama_cry` clears his `gift_to`/phase, the attack ends at its
  own end (48) with no yell, `_gift_step` frees the cone. Run safety bails at 170 frames.
- `godot/hula/scripts/fight/states/attack.gd`: the generated `frames_*.tres` animations carry a `.:move_over`
  key at `"end"` (f48), which sets `move_over = true` through the AnimationPlayer regardless of the state script.
  While `move == "sspec"` and `did.ss_wait` (and not yet yelling) the state now forces `move_over = false` each
  frame, so she holds the sobbing pose until the cone is handed over (previously the clip ended f48, she went idle
  and the gift ended before the offer/yell). Once `did.yelling` is set, `n >= yell` ends the move as before.
- `godot/hula/scripts/fight/rig_glb.gd`: her facial pose during sspec = "sad" + blink/squint; yell = "yell";
  gift state face = "happy".
- `godot/hula/audio/fight/mama_cry*.ogg` (3 takes, 2.67/2.93/2.68 s) and `mama_yell*.ogg` (2 takes, 1.64/1.80 s) from
  **SoulX-Singer** with the VocalSet female7 `row_straight` reference (CC BY 4.0;
  `tools/jake_fight/soulx_meta_mama.py`, `tools/jake_fight/build_mama_voice.py`,
  `tools/scratch/soulx/f7_row_straight_align.json`, takes in `E:\hula-render\work\mama_soulx\out_s12306..12307`).
  No speed-up of her voice (user 12-31). Cry lines: sobbing while demanding ice cream; yell lines:
  "Wrong flavor, bitch!". Both registered in `level.gd _audio()`; `mama_` counts as vox there (a new line stops the
  previous one and pitch stays 1.0), so sspec fires a single `mama_cry` at frame 3 and the yell cuts it off.
- Foe keeps his distance: `states/gift.gd` `OFFER_X` = 2.0 (was 1.12) so he stops clear of her; `qa mamass` checks
  offer separation >= 1.7 m. The "ICE CREAM!" bubble is over Mama (she is the one demanding it).
- `frames_mama.tres` / `frames_cannon.tres` rebuilt with `tools/quickrig/frames.py` (`--check` clean).
  Obsolete melee hit resource `attacks/mama/sspec.tres` stays removed; yell hit is `attacks/mama/yell_blast.tres`.

QA (Godot 4.6.3):
- `qa fight mamass` (new mode `_mamass` in `qa.gd`): 7 PASS / 0 FAIL. Captures 265 frames (30 fps) into
  `E:\autori_work\qa_mamass_cry\`; scenes: mid range, close range, out of range (nobody comes), mirrored,
  max range (6.5 m); plus a hit-while-running case (move ends early, no yell, no stuck cone).
  Checks gift + offer + yell + knockback + 18% + sounds (mama_cry, mama_yell, hit_h) or nobody for out of range,
  offer separation >= 1.7 m (actual 2.00), arms-out hold <= 10 frames (actual 6), whole move <= 175 frames and
  control back (actual 54-70 frames in-range, 48 whiff).
- `tools/jake_fight/build_mama_qa.py` rebuilt for this move: `E:\autori_work\mama_side_b.mp4` (8.83 s, 265 frames,
  replayed sound mix `mix.wav`, 28/28 events placed), `E:\autori_work\mama_side_b_sheet.jpg`,
  `E:\autori_work\stills\*.jpg` (21 stills).
- `qa fight mamababy` 18/0; `qa fight cannon` 6/0; `qa fight party` 68 PASS / 1 pre-existing FAIL
  ("each controller moves its own fighter and nobody else": F[2] walking right shoves F[3] 0.11 m, unrelated).
- `--import` exit 0, headless `--smoke` no SCRIPT ERROR.

Next: done — pushed to `origin/godot` (d59c..3e8c..ce17..587fb130): swaddled baby-doll side B replaced by Cry for Ice Cream.
- CI: `godot-apk` run 52913287052 pending on 587fb130 (import + smoke ran clean locally before push).
