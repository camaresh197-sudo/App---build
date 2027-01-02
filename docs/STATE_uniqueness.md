# STATE_uniqueness — make the cast play differently (MOVE_UNIQUENESS items 2,3,4,5)

User request (2027-01-01, verbatim): "Vanquero: the all rounder / Jake: the poker. High risk, high reward. Baits people but can also be punished if mistimed / Jeff: the rangely diva. Quick, agile. Can do a lot of damage fast, lower ko potential / Cam: the eratic one. Throws off others timing by being hard to predict / Mama: keep your idea / Cannon: keep your idea / Freshtoast2: keep your idea / Patrick:keep your idea / Do 2,3,4,5"

Worktree: E:\wt_autori_push, branch greg-autori-smash (base 536287bf).
Baseline before edits: play 133 pass / 0 fail; party 115 pass / 1 fail (pre-existing: freshtoast2 down B test drives a pad-owned cmd).

## What is built (reuses existing hooks; no new files except 1 .tres)
- **Shared status (fighter.gd)**: `tar` 0..1 (slow: spd() x(1-.40*tar)), `spot` (Jeff inside his own spotlight: spd() x1.15), `goo`/slow decays in step(). `gut_stage()` 0..3 (Jake). `armor_kb()`: hitstun armor threshold while in an attack with `mv.armor` (Mama dspec) or Jake smash at gut stage >= 2.
- **Hero (all-rounder)**: puddle is a lasting zone: `uses` 2 slips, 9 s, coated foe gets `tar = 1.0` (slow after getting up). (`puke.gd`)
- **Jake (the poker)**: gut stages 0..3: reach +8%/stage on his hitboxes (`level._hits`), armor on smashes at stage >= 2 (kb <= 25+15*stage does no stun), whiffed smashes owe +7 frames (`whiff_frames`), and a smash that catches a foe already in endlag/stun is a "READ": x1.25 damage, x1.2 growth (`weigh`, returns `read`).
- **Jeff (ranged glass cannon)**: turd leaves a **stink** zone (slow, 4 s); dash attack (Runway Strut) leaves a **spotlight** zone (his own spd x1.15 inside, 5 s). Stats: lighter, faster, less power (`STATS`), rainbow beam damage 8->10 in `attacks/jeff/rainbow_beam.tres` so hit still lands >= 8%.
- **Cam (erratic)**: hairball hits stack `hair` 0..3 (5 s), at 3 the cat pounces after a RANDOM 4..18 frame delay (homing bullet, `attacks/cam/cat_pounce.tres`); landing a grab also schedules a cat pounce (random 8..22 frames). `L.cats`, `L._cat_step()`, `L.cat_pounce()`.
- **Mama (puppeteer)**: born form (`STATS_BORN`) throws x1.45 (`"throw"`), pregnant down-B has `"armor": 45`; born form loses it (dspec -> twerk). `_reset_mama` / `baby_entered_crib` use `m.moves_script` stats.
- **Cannon (artillery)**: own `STATS` (lower jumps), neutral-B recoil x7 on ground and a +5.5 upward kick in the air (recoil recovery), `baby.gd` CANNON branch.
- **FreshToast2 (pinball)**: glide cancels into an aerial on attack/smash (`states/glide.gd`), butter slam leaves a **butter** zone; a foe running/dashing over it slips.
- **Patrick (walking armory)**: 3 shirts (`shirts`), reload 150 steps each, empty side-B just clicks; mud geyser and fully-charged turd ground hit leave a **mud** zone (slow).
- **Zones (level.gd)**: `zones` [{kind,x,y,r,t,by,cd}] kinds stink/mud/butter/spot; `zone()`, `_zone_step()` run in `_step()` after `puke.step()`. `_bullets` ground landing spawns `q.zone`; homing bullets steer to nearest foe; hairball hit calls `hairball_hit`.
- **Stats (item 4)**: Jeff weight stays 90 (user, 2027-01-02), power .94->.84, run 11.7->12.8, dash 13.1->14.2, air 7.1->7.7, jump 18.8->19.4. Cam power 1.0->.94, run 12.4->11.8, air 7.3->7.9 (weight stays 100, qa_cam). Jake jump 18.4->17.6, hop 12.6->12.2. Mama jump 17.9->17.2, hop 12.2->11.8, djump 17.1->16.5. Cannon own STATS (jump 17.9->16.6, djump 17.1->15.8, power 1.08->1.14). FreshToast2 weight 68->62, power .94->.88, run 13.0->14.2, air 8.4->9.0, jump 19.6->20.2. Patrick weight 124->134, run 10.0->9.4, jump 17.6->16.8 (power stays 1.12: 1.18 pushed 10 of his moves below their KO tier in nonsmash). Hero unchanged (all-rounder).
- **QA (item 5)**: `qa.gd` mode `identity` (`_identity(L)`), also called at the end of `_party`; one check block per fighter identity. 35 checks.

## Status
- [x] code edits
- [x] identity mode passes (35 pass / 0 fail; log `%TEMP%\opencode\uni_identity.log`)
- [x] play suite 133/0 (log `%TEMP%\opencode\uni_play.log`)
- [x] party suite 150 pass / 1 fail (the pre-existing freshtoast2 down B test; log `%TEMP%\opencode\uni_party.log`)
- [x] other suites: jakejab 11/0, cam 8/0, mamababy 18/0, cannon 6/0, nonsmash 9/0, smoke rc0
- [x] docs (MOVE_UNIQUENESS status, STATE_open, FINDINGS)

## Fixes made during QA
- `qa.gd _ident_reset`: kept the pair's `foe` pointers (clearing them crashed `rig_jake.dress`) and reset `cmd.aim`.
- `qa.gd` READ check: weak probe attack keeps `knockback_growth = 60` (was 0 so the x1.2 growth ratio could not be measured).
- `qa.gd` glide-cancel check: sets `cmd.aim = (0, 1)` for the smash (the pad feed zeroes `cmd.stick`).
- `qa.gd` lace check: sets `jk.ground = true` before `_special()` (after the 2-slip puddle Jake can be left tumbling at that point).
- `level.gd _zone_step`: butter slip burst uses a Vector2 (was Vector3).
- `moves_patrick.gd`: power back to 1.12 (kept 134 weight / 9.4 run / 16.8 jump).
