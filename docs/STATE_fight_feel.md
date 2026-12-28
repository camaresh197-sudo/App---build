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

