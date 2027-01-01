# STATE Jake rapid jab

Task (user 2026-12-31, msg @49214): "Jake should have a rapid jab   Jab 1 startup: frame 2 Flurry loop interval: every 3 frames, finisher startup: frame 3, finisher total frames: 35, finisher on shield: - 22"
Scope (user @51583): "I'm confused. I just wanted you to rework jakes jab NOT work on Cam" -> ONLY Jake's jab changes. Cam is untouched. Patrick/Mama share Jake's old jab clips via Jm.clips(); they must keep them.

## Status: DONE (verified 2026-12-31, not pushed)
## Confirmed
- Worktree `E:\wt_autori_push`, base `dfa93846` (branch greg-chili-v4-audit). Godot exe `C:\Users\Camden\Documents\Default Project\sandbox\godot\Godot_v4.6.3-stable_win64_console.exe`.
- Engine: `moves_<who>.gd` owns timing; `python tools/quickrig/frames.py <who>` rebuilds `frames_<who>.tres` (never hand-edit it).
- `AttackData.of(who, move)`: uses `<move>.tres` if present else `<move>_1.tres, _2.tres...`; each hit window in `"hb"` needs its own `.tres`; `did[[slot, id]]` dedupes by `AttackData.id` per move (attack() resets did). Hits in one move MUST have distinct `id` (default 0) or the second never lands.
- `attack.gd` state: hitbox/move_over follow `frames.seek((int(cf)+0.5)/60)` in `_key()`, called after `cf += rate`; a hitbox at `cf = N` is live when `on <= N+0.5 < off`.
- Hitlag `l = max(4, floor(d/3)+3)`, d = atk.damage * ST.power (Jake power 1.08). Flurry 1.2 raw -> 1.296 landed -> lag 4.
- `guard_hit(d, dir, own)` uses `atk.shield_stun` when > 0 (Melee formula otherwise); `level.strike` passes it.
- Old flurry mechanism (attack.gd history 4271f21f) looped with `return` right after resetting `cf` (skips the move_over check that tick; next `_key` seek clears move_over).
- Jake's old jab (kept for Patrick/Mama via `Jm.clips(false)`): jab1 hb[[5,8]] clip 19, jab2 hb[[5,8]] clip 21, jab3 belly bump hb[[9,15]] clip 28.

## Final Design (in tree)
- `moves_jake.gd` `static func clips(rapid := true)`; rapid=false = old jab1/2/3 (moves_patrick.gd, moves_mama.gd call `Jm.clips(false)`).
- jab1: hb [[2,4]], clip 16, sfx f1, trail LH 1..7, vel f1 2.6. `"rapid": ["jab2", 4]`: at n>=4, attack held or freshly pressed -> attack("jab2"). Single tap stays a poke.
- jab2: 6-frame loop, 2 hits: windows [[1,2]] (RH, id 0 -> jab2_1.tres) and [[4,5]] (LH, id 1 -> jab2_2.tres) -> hits every 3 frames. `"flurry": [0, 6]`, `"finish": "jab3"`, `"flurry_gap": 4`; loops while attack held/tapped, `return` after reset; after >4 idle frames the finisher comes out. Each hit 1.2 raw (1.30 landed), bkb 7 kbg 9 ang 65 r .42 min_stun 16 effect l (min_stun holds the victim).
- jab3 finisher (belly bump): hb [[3,5]], belly [2,14], clip 35 frames, `"iasa": 0` (attack.gd jab3 rule reads optional `"iasa"`, default 14 hero / 16 else), `jab3.tres` damage 8 / bkb 44 / kbg 32.35 / ang 40 / BE r .62 / shield_stun 11 -> measured -22 on shield.
- `attack.gd`: `rapid` and `flurry`/`finish`/`flurry_gap` blocks + data-driven jab3 iasa (`0` = none, stays committed). No behaviour change for fighters without those keys.
- `attack_data.gd`: `shield_stun` export. `fighter.gd guard_hit(d, dir, own := 0.0)`. `level.gd` passes `atk.shield_stun`.

## Verification
- `--headless --path godot/hula -- <tmp> 0 fight jakejab` (new mode `_jakejab` in qa.gd): 11 PASS / 0 FAIL (jab1 hit f2; single tap = poke only; flurry hitbox every 3 frames; release -> finisher in 5 ticks; finisher hit f3 / 35 frames; guardhit; -22 shield advantage defender 18 vs attacker 40; string jab1->jab2->finisher 11 hits, victim held, flurry landings every 7 ticks = 3 + 4 hitlag, finisher 8.64%).
- `fight play` headless: 133 PASS / 0 FAIL (includes `_close_up` no shielding out of jake's jabs).
- `fight nonsmash` headless: ATTACK KO 255 moves checked, 0 below tier; jake 31 moves pass.
- `frames.py --check`: jake/patrick/mama/hero/cannon/autori/cam up to date (jeff, freshtoast2 out of date pre-existing, untouched git checked out).
- `--import` rc 0 (reverted fresh-import .import churn), `-- --smoke` rc 0, no SCRIPT ERROR.
- Visual: windowed `fight jakejab` -> 105 shots in `E:\autori_work\qa_jakejab\j00..j104.jpg`; `jake_rapid_jab_halfspeed.mp4` (ffmpeg 30 fps = half speed, 3.5 s); contact sheet `sheet_string.png` (every 3rd frame, 6 cols): pct climbs 3%->24% through the flurry then the belly-bump launches the victim. Reviewed.

## Next
1. Commit locally (no push without user go-ahead); then push branch to `godot` only if user approves.
