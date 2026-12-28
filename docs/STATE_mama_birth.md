# STATE mama birth

Confirmed base: neutral special is a 66f birth (moves_mama.gd); baby spawns f24 (`mv.baby`), sits on the cord (stage 1) after 11f emerge; belly_flat 1.0 while the baby is out, 0.0 when she is pregnant again. Baby faces mom.face every step.

Birth state machine (worktree greg-custom-levels, 2026-12-28):
- Flow: neutral X birth -> baby on cord (stage 1) -> down-B = `cordcut` (moves_mama.gd, `cut_cord` f8) -> level.cut_cord: baby.cut() (stage 2 loose on floor, LOOSE_TIME 2.5 s) + crib.gd spawns at mama.pos.x + face*1.85 (clamped to main stage), open_at(y=PLATS[0][2]).
- A near the loose baby (`can_take_baby`, dx<1.0, dy<0.45, on ground) picks it up (stage 3, `holding_baby`); A or grab while holding throws it toward the stick (baby.throw_from stage 4, dir*15 + y 3.5; take/drop/roll/smash-dodge guards in fighter.gd). If nobody picks it up within 2.5 s it crawls back to her by itself (`_begin_return(false)`, stage 6/7).
- Thrown baby inside the crib opening (|x-cr.x|<0.72, y in cr.y+0.02..+2.15) -> stage 5 `_enter_crib` -> level.baby_entered_crib: mama.set_form(ALT_BORN {"neutral":"recall","dspec":"twerk"}, STATS_BORN power .82 run 14.0 dash 15.4 air 7.8 jump 20.0 weight 108), belly_flat 1.0.
- Born: neutral X = `recall` (clip 40f, `call_baby` f8) -> baby.recall() only if stage 5 -> crawl (stage 6, CRAWL 6.4 + catch-up) -> climb (stage 7, CLIMB 20) -> level.baby_returned: baby.stop(), crib.close(), _reset_mama (STATS, belly_flat 0). down X = `twerk` (clip 47f, 4 hitbox windows via attacks/mama/twerk_1..4.tres). KO or round end -> clear_baby resets to pregnant form. Baby lost (fell off / far) -> baby_lost = baby_returned.
- fighter.gd: `moves_script`, `clip_swap`, `move_name()`, `set_form()`; `_special()` translates neutral / dspec / sspec via clip_swap (and only auto-turns to foe when not in alt neutral); `L.down_special(self)` hook before normal down-B.
- brain.gd: bot runs the baby line (picks up loose baby, throws toward crib, cordcut down-B, call_baby on rare chance).
- frames_mama.tres: new animations cordcut, recall, twerk (+ dspec subresource repair).
- Thrown anywhere: a thrown or loose baby that leaves the stage (outside `L.BLAST` or pit `p.y < -2.2` with no floor under it) enters stage 8 (`_begin_superman` / `_rescue_step` / `_slam_into_mama`): accelerates 14->34 m/s into Mama's anchor, full Superman pose (`root.rotation.x = PI*.5`, right fist straight ahead `arm_r.rotation.x=-2.18`, left arm tucked, legs on hip pivots `leg_l/leg_r.rotation.x=1.32` straightened behind, chin up), two pulsing glow shockwave rings attached (`super_wave`) + expanding `fx.ring` trail + launch burst; on arrival big shockwave rings, burst, dust, `cam_kick(.45)`, then `L.baby_returned(mom)` -> pregnant again, bump back, crib closes. Verified windowed: `%TEMP%\opencode\qa_mama_baby\mama_superman_0.jpg`, `mama_slam.jpg`; QA mamababy 14/14.

Verified (headless, Godot 4.6.3):
- `--import` exit 0, no Parse Error; `-- --smoke --quit-after 120` no SCRIPT ERROR.
- qa fight mamababy: 13/13 PASS (birth, cordcut, pickup, throw->crib form swap, twerk hit, recall->pregnant, 2.5 s auto-return, KO reset).
- qa fight play: 130 PASS 0 FAIL.
- qa fight spec/tech/grabs/glitch: see HANDOFF log.

Files: scripts/fight/{moves_mama, fighter, baby, brain, level, qa}.gd, states/attack.gd, frames_mama.tres, crib.gd (new), attacks/mama/twerk_1..4.tres (new), crib.gd.uid.

Next: commit in worktree greg-custom-levels, not pushed (needs user go-ahead for code push).
