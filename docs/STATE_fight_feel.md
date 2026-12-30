# STATE: Fight feel pass (parry, whiff lag, momentum jumps)

## Confirmed (headless QA in levels_wt, Godot 4.7.2 console)
- Results: play 117 PASS / 0 FAIL, tech 131 PASS / 0 FAIL, glitch 23 PASS / 0 FAIL.
- QA command: `godot --headless --path $wt\godot\hula -- <out> 0 fight <play|tech|glitch>`
- Worktree: `%TEMP%\opencode\levels_wt` (branch `greg-custom-levels`, sparse: docs + godot/hula).

## Key numbers/paths
- Momentum jump: `states/jump.gd` carry = max(air*1.15, |vel.x|); double jump keeps carried vel.x (`fighter.gd _air_actions`); `_drift`: CARRY_FRIC 2.5 same-direction above air speed, AIR_FRIC 4.0 with no stick.
- Parry: PS_WINDOW 6 on shield raise AND release; release parry snaps back to guard; PARRY_WHIFF 5 frames open in gdrop; powershield gives attacker lag >= 12, defender lag 2, +10 meter; guard not dropped while psc > 0 (`states/shield.gd`).
- Whiff lag: `fighter.gd strong()` = smashes + nair/fair/bair/uair/dair/dashatk; WHIFF_LAG 4 (smashes 8, fair/bair/dair 6); starts after last active hitbox read from `frames_*.tres` `Hitbox/HitN:disabled` keys when not `move_connected`; grounded smash iasa += extra and extra cleared at iasa (not served twice); landing aerial adds extra before L-cancel halves total.
- Hitlag fast-fall: stick down during aerial attack hitlag queues fast-fall applied when lag ends (`fighter.gd step/_hit_fall`).
- Planted ground smashes: `momentum()` zeroes v.x (no lunge key needed).
- QA `_feel` tests cover dash-jump carry, djump carry, whiffed smash commit, release parry, mistimed release open.

## Ruled out
- The failing tech tests after whiff-lag changes were (a) L-cancel halving order (whiff lag must be added before halving) and (b) planted-smash momentum leak; both fixed.
- Hero nair/fsmash hitboxes: QA play hitbox coverage passes; no wiring bug found.

## Next step
- User review of feel numbers; pushing `greg-custom-levels` needs explicit go-ahead.

## Melee parity pass (in worktree, uncommitted)
- fighter.gd: DODGE_CD 12->0, PARRY_WHIFF 5->0 (melee parity: no release lockout), WHIFF_LAG 4->0, shieldstun = max(1, floor((d+4.45)/2.235)), hard landing 6->4.
- level.gd strike: hitlag l = max(4, floor(d/3)+3) for both attacker and defender (no +5 launch bonus, no defender +1); shield hit uses same l (was fixed 5).
- dodge.gd: spot dodge total 23->22 frames. attack.gd: mv.end sets move_over at frame n>=end.
- moves_jake: end frames (dashatk 38, rocket 46, gun 34, gunair 28, guns2 48), jake aerials land 8/12/10/16, rise 18, rocket 12, gun shots retimed 14/24, gunair 12, guns2 14..38. hero puke end 48; mama neutral end 44; patrick dspec end 40; jeff/mama/patrick jab3 end 28.
- qa.gd tests updated for no dodge cooldown, IASA on hit+whiff alike, mistimed release can jump out at once.
- QA re-run (Godot 4.7.2 headless, play/tech/glitch): 117 PASS/0 FAIL, 131 PASS/0 FAIL, 23 PASS/0 FAIL.

## Throw scaling + Melee blast lines (2026-12-28)
- Ground throws now scale distance with victim damage like Melee: fighter.gd hurt() uses weight 100 for all throws (from.st == "throw"), and the 5 moves_* ground throw data have high growth (hero f42/75 b42/75 u42/80 d32/75; others keep their old per-character ratios to hero). Measured hero->Jake dx 0/50/100/150/200%: f 3.4/5.6/10.6/20.2/32.7 m, b 4.3/7.6/15.6 m (then offstage), u height 2.1/3.3/5.4/10.3/19.5, d 1.4/2.1/3.1/4.1/6.6.
- QA added: "ground throw f|b|u|d grows with percent" (launch push at 0/60/120% rises >1.4x then >1.3x).
- level.gd BLAST set to Melee Battlefield blast lines scaled by our stage width (17.2 / 136.8): Rect2(-19.56, -13.68, 39.12, 38.83) = side +-19.56, top 25.15, bottom -13.68. Was guessed Rect2(-32, -22, 64, 50). QA `_edge` checks the ratios (headless skips its screenshots).
- QA final (Godot 4.7.2 headless): play 121/0, tech 131/0, glitch 23/0, edge 1/0. QA `_reset` now restores stocks/hidden/phase/inv between tests because the closer Melee blast lines KO test fighters sooner; `_air_up` also restores both fighters.


## Melee reference check (2026-12-28, after push 6ba14d8a)
- SmashWiki Melee run speeds: 1.1 (Zelda/Jiggs) .. 2.3 (CF); Mario/Marth 1.5-1.8; dash 1.5-2.0 typical. Falling speed 1.3 (Jiggs) .. 3.1 (Falco); Marth 2.2, Mario 1.7, Sheik 2.13.
- Converted at our scale 17.2 m / 136.8 units = 0.12573 m/unit (1 u/f = 7.544 m/s): hero run 9.4 -> 1.25 u/f, jake 1.03, jeff 1.11, mama 1.06, patrick 0.98 (roster is slow-mid vs Melee); dash 10.2 -> 1.35. Air 7.4 -> 0.98 (Melee mid-high), air_acc 46 -> 0.102 u/f2 (top of Melee range), grav 44 -> 0.097 u/f2 (Marth 0.085), fall 13.5 -> 1.79 u/f (Mario 1.7), ffall 21 -> 2.78, jump 18.6 -> 2.47 u/f = ~31 u apex (Marth ~38), squat 3-4 f = Melee.
- BLAST ratios match Melee Battlefield: side 19.56 = 2.275x half-width (155.6/68.4), bottom 13.68 = 1.59x half-width (108.8/68.4), top 25.15.
- Open question for user: raise ground run/dash ~25-40% to match Melee's ground pace (air/gravity already in range)?

## Ground pace boost (2026-12-28)
- User approved raising run/dash to Melee ground pace. moves_*.gd STATS: hero 13.2/14.3, jeff 11.7/13.1, mama 11.0/12.1, jake 10.6/11.7, patrick 10.0/11.4 (was 9.4/10.2, 8.4/9.4, 8.0/8.8, 7.8/8.6, 7.4/8.4); = 1.33-1.90 Melee u/f run (CF 2.3, Marth 1.8, Mario 1.5, Zelda 1.1). Dash keeps old dash/run ratio (~1.08-1.14x).
- Side effect: full-speed jump carries ~10-11 m (air time 51 f, CARRY_FRIC 2.5); dash attack clamped to stage. qa.gd play test moves hero to x=5.0 before the run-jump check so it lands with runway.
- QA (Godot 4.6.3 headless): play 121/0, tech 131/0, glitch 23/0, edge 1/0. Note: tech '\_riser' wrong-read case is flaky between 3 and 4 hits run-to-run (also seen at baseline); rerun passed 131/0.
- Committed locally, not pushed yet (needs user go-ahead).
