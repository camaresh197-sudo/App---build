# STATE: combat feel 2 (hitlag carry, aerial cancel, wavedash-grab, down-throw) + Melee input pass

## Confirmed
- Worktree `%TEMP%\opencode\levels_wt` branch `greg-custom-levels` (ahead 1 of origin/godot: 40ffebf4).
- QA: `godot --headless --path %TEMP%\opencode\levels_wt\godot\hula -- <out> 0 fight <play|tech|glitch|edge>` (Godot 4.7.2 console at `%USERPROFILE%\Downloads\Godot_v4.7.2-stable_win64.exe (2)\Godot_v4.7.2-stable_win64_console.exe`).
- QA after changes (fresh runs): play 124 PASS / 0 FAIL; tech 140 PASS / 0 FAIL; glitch 23 PASS / 0 FAIL; edge 1 PASS / 0 FAIL. (tech known flaky `...a wrong read does not help` failed once on first run, passed on rerun as before.)
- Air down-throw already smashed to floor; ground `throwd` is now a meteor ground-slam too.

## Implemented
- `fighter.gd`: HIT_CARRY 0.25 on sweetspot aerials during lag; aerial cancel request during hitlag; slide_f/slide_grab/SLIDE_GRAB 8; guard_lock + dodge_cd SLIDE_LOCK 25 on missed slide grab; SLAM_HOP 7; queued_smash from dodge/roll (skipped while holding an item so glide toss still works); tapjump TAP_Y 0.68; rstick flag; _smash_gesture/_dodge_smash helpers.
- `attack_data.gd` + `attacks/*/*.tres`: `sweet = true` on primary aerial hitboxes (bair_1, dair_1, fair_1, nair_1, uair).
- `states/attack.gd`: aerial-on-hit chains into a second aerial; a follow-up that whiffs leaves him helpless; smash stick never charges; jab cancel works with held/early shield; jump on end.
- `states/grab.gd`: slide grab skips friction; miss locks shield/spot dodge; ground down-throw = Meteor Ground-Slam (slam into floor, bounce + stun, techable in hitstun window, thrower hops up after with SLAM_HOP). `throwd.tres` all 5 fighters: base 30, growth 90, angle -80, meteor true.
- `states/dodge.gd` / `shield.gd`: roll/spot dodge end into held guard, queued smash fires on dodge end, shield+A is a grab unless it is a smash gesture.
- `pad.gd`: stick-up tapjump from any prior stick (run included), needs fresh upward push over TAP_Y; rstick tracked.
- `qa.gd`: new `_feel2(L)` (sweet/sour hitlag drift, aerial chain + whiff helpless, wavedash grab no friction + miss lockout, stick-up jump out of run, hold shield after roll, smash buffered out of spot dodge); ground down-throw bounce/hop/tech and horizontal percent growth in `_close_up`.

## Next step
- Wait for tech/glitch/edge QA to finish; fix any fails. Then update docs/FINDINGS.md and commit locally (do not push without user go-ahead).
