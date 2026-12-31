# STATE freshtoast2 moveset redo (Crumb class toast) + Up-B glide

Task (user 12-31): give freshtoast2 a weight class and a whole moveset that makes sense for a piece of toast
(jumps, specials, attacks), and "He should have a glide implemented after using his up b."

## Confirmed (before edits)
- Worktree `E:\wt_autori_push` (branch `greg-autori-smash`), fight code under `godot/hula/scripts/fight/`.
- freshtoast2 was still the old moveset: weight 94, no `hb` windows (frames.py --check errors on all its attacks),
  `moves_freshtoast2.gd` takes `moves_jake.gd` clips and erases gun/gunair/guns2/rocket/trap only - Jake's `lace`
  clip (Down B shoe ties) leaks in since `_special()` checks `C.has("lace")` before `dspec`.
- No glide state exists anywhere (`state_machine.gd` STATES has no glide; `states/fall.gd` is plain air).
- Rig (`rig_freshtoast2.gd`): legless toast; bones PE CH HD MO LH RH LE RE LF RF LK RK BE; pose channels
  sy/dy/fl/pr/lh/rh etc.; face() expr; dress() reads st/mv (`toast_heat`, `toast_eject`, `toast_crumb`, `butter_slam`).
- QA: `_party()` in `qa.gd` has the only freshtoast2 block (crumb bounce, sspec hit, rise launches vy>16).

## Design
- Weight class: **Crumb (featherweight)** - weight 68 (lightest; next Hero 96), fast (run 13.0, dash 14.2, air 8.4),
  low gravity 39 / fall 12.0 / crisp fast-fall 21.0, squat 2 frames (toaster spring), power 0.94.
- Jumps: 2-frame toaster squat, spring-pop jump, backflip double jump ("Butter Flip", crumb burst in fighter.gd),
  fluttering fall, crisp land.
- Specials:
  - Neutral B: Crouton Cannon - spits a bouncing hot crouton (proj toast_crumb, still 2 bounces).
  - Side B: Rolling Pinwheel Toast - spinning forward roll.
  - Up B: Toaster Spring Eject - spring launch + `"glide"` move field: new `states/glide.gd` state, steerable
    glide (slow fall, ~9.5 m/s horizontal) until timer ends / down / jump / land / ledge; then helpless.
  - Down B: Melted Butter Bounce-Slam - hop, slam with butter splash + quake, bounce back up.
- Normals: all body-based (crust/corner/whole-toast) - jab1/2 corner flicks, jab3 crust headbutt, ftilt
  buttered backhand (RH corner), utilt toaster pop-up, dtilt low crust poke (PE), dashatk butter slide,
  fsmash burnt crust ram (HD), usmash toaster pop-up uppercut (HD), dsmash butter-side-down slam (CH, either_side),
  nair Crumb Cyclone (2 hits, CH either_side), fair hot crust chop (RH), bair burnt backcrust (CH, back),
  uair butter flip uppercut (HD), dair toaster stomp (PE, meteor).
- Every attack gets explicit `hb` windows + rewritten `attacks/freshtoast2/*.tres`; rebuild `frames_freshtoast2.tres`
  with `python tools/quickrig/frames.py freshtoast2`.

## Done (2026-12-31)
- `moves_freshtoast2.gd` rewritten (Crumb stats, 19 hb moves + all specials + idle/loco/jump/glide/taunt/win/lose);
  `attacks/freshtoast2/*.tres` regenerated for 19 moves (old multi-hit files removed); `frames_freshtoast2.tres` rebuilt.
- `states/glide.gd` added + `state_machine.gd` entry; `fighter.gd`: `glide_t`/`glide_cfg`, `_start_glide` (sets `st = "glide"`
  after `_air("glide")`), glide gravity 0.26x + fall cap, soft land lag 6, ledge grab, interp slide, Butter Flip crumb burst.
- `states/attack.gd`: when an airborne move ends and `mv.has("glide")`, calls `_start_glide(mv.glide)`; rise stays `helpless`
  after the glide ends. `rig_freshtoast2.gd`: grin face while gliding.
- `qa.gd`: freshtoast2 glide assertion added; fixed stale Mama side-B knockback check (measure from offer x, dx > 1.0).
- Verified: `python tools/quickrig/frames.py freshtoast2` clean; `python tools/quickrig/frames.py --check` only jake/jeff
  OUT OF DATE (pre-existing); `fight party` headless 71 PASS / 0 FAIL (glide=true vx=9.5 end=air helpless=true);
  smoke `main.tscn --quit-after 180 -- --smoke` exit 0, no script errors.

## Next
- Commit; optional visual QA of freshtoast2 moves/glide in windowed run.
