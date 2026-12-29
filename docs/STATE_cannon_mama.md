# STATE cannon mama

Confirmed base (worktree greg-custom-levels, 2026-12-28): Trashy Mama clone "cannon" (roster key `cannon`, display name CANNON) using the same pillar_mama.glb rig/moves/frames with an alternate violet/cyan palette and a cannonball baby.

Roster and UI:
- `scripts/fight/roster.gd`: `LIST["cannon"]` = same stats/size/gap/tube/coop as mama, name "CANNON".
- `scripts/fight/lobby.gd`: `TILE_COL["cannon"] = Color("a035f2")` (violet).
- `art/fight/portraits/cannon.png` rendered with `qa fight portraits cannon` (optional 5th arg filters `_portraits(a)` to one key), then `--import`.

Palette:
- `art/fight/palettes/make_cannon.py` recolours `art/pillar_mama_{body,head,acc}_albedo.png` -> `cannon_{body,head,acc}_albedo.png` (pink -> violet, green -> cyan, brown hair -> midnight indigo, blue irises -> amber; skin/gold/white/lash sheet unchanged, lips stay pink). Run: `python godot/hula/art/fight/palettes/make_cannon.py`; then Godot `--import` (creates .import).
- `scripts/fight/rig_cannon.gd` extends `rig_mama.gd`, overrides `_init` (keeps who="cannon", same MODEL/SCHEME/MID/K/SWAY), `build(level)` calls `super.build(level)` then `_paint()` which duplicates materials named `mama_body`/`mama_head`/`mama_acc` (falls back to texture path body/head/acc_albedo) and swaps albedo_texture to the cannon sheets via surface override.
- Baby mesh colours: `baby.gd` `PAL_CANNON` remaps the `_mat()` albedo colours (hair `5f2e14`->`2d3880`, pink `ef2a8b`->`a035f2`, hot `e21e75`->`9531e0`, green `47eb55`->`30d8f2`, eye `1a89b2`->`f2a724`, glint `34cbe6`->`ffe6a0`). `_paint(cannon)` runs on `spawn()` and restores base colours when Mama spawns next (base stored in material meta "base").

Cannonball baby (neutral X):
- `moves_cannon.gd` reuses `moves_mama.gd` STATS/STATS_BORN/ALT_BORN and `clips()`, then overrides `neutral`: own clip (using `Jm.stance()` and `A.clip`) where she sits down on the floor leaning back on her hands, spreads her legs wide and launches at frame 24 (same `baby: 24`, `end: 44`, push SFX at 8/16/22 + pop at 24), gets back to stance by 44. `frames_cannon.tres` is a copy of `frames_mama.tres`. `roster.gd` resolves rig/moves/frames/attacks by key automatically.
- `baby.gd`: `cannon = b.who == "cannon"` in `spawn()`. For cannon: stage `CANNON = 9`, no cord/clip, spawns low at her cooch via `_anchor()` (+ `face*.2`, `y0 = max(anchor.y+.02, floor+CANNON_R+.02)`), `L.fx.goo_shot(p, face, floor)` thick cream/pink discharge as real 3D blobs (fx.gd `Goo` spheres, not particles) that squeeze out, fall and flatten into pooled puddles on the floor for ~8-11 s, `vel = (face*CANNON_SPEED 17.0, CANNON_LIFT 0.0)`, `belly_flat` stays 1.0 while out. Flight: `_cannon_step()` flies dead straight for `CANNON_STRAIGHT = 15` frames (no gravity), then gravity 16.0 pulls it down; checks foe hurtboxes (`hurtbox.touch(a, c, CANNON_HIT_R .42)`; invulnerable foes are passed through), then platform tops only while falling (`vel.y < 0`, `PLATS` top + `CANNON_R .32`); on hit calls `_explode(at, dirx)`; leaves arena without a blast if outside `L.BLAST` or after `CANNON_LIFE = 200` frames. `_anchor()` y tolerance widened to .85 so a seated pelvis counts.
- Baby death sound: `audio/sfx_baby_die.ogg` (0.85 s synthesized dying baby wail choking into a wet gurgle + squash/thump, peak .82), registered in `level.gd` `_audio()` extra as `baby_die`, played in `_explode`.
- `_explode`: `L.fx.gibs(at, dirx, _floor(at.x, at.y))` (said body bursts: blood mist, spray droplets, lumps of meat/cloth, ropes of gut, and a persistent puddle splat on the floor; new fx shapes 5 chunk, 6 gut rope, 7 splat), red/white ring + star + small violet burst, SFX cannon/birth_pop/thud/quake, cam_kick, red flash; every foe within `CANNON_RADIUS 2.35` of the blast (and not inv) gets `strike(mom, o, attacks/cannon/baby_blast.tres, dir away, o._mid(), "", false)`: damage 13, base 48, growth 84, angle 44, radius 1.9, effect "h". `blasts` counter increments; `say_at "BOOM!"`; then `stop()` -> baby back inside her, `belly_flat = 0.0`. She never enters the crib/born form, so down-B stays her normal down special and neutral X stays the shot.
- `_cannon_anim()`: curled ball spin (`root.rotation.x = f * .62`, same sign for both facing directions; facing.y rotates local X into world Z), tucked arms/legs, crying face.
- `brain.gd`: cannon AI fires neutral special at mid range (2..10 m, dy < 1.8) when no shot of hers is active, `gun_cd = 45; wait = 46`.
- `qa.gd`: new mode `cannon` (`_cannon`): roster pick + tile count, 3 palette sheets on rig, neutral X starts neutral, baby spawns violet stage 9 with belly down, hitting Jake explodes and deals 13% + she is pregnant again, a shot with everybody on platforms lands on the floor and explodes without hurting them. `Lobby_.quick` excludes "cannon".

Verified (Godot 4.7.2 stable, worktree):
- `--headless --import` exit 0; smoke (`--headless --quit-after 180 -- --smoke`) exit 0, 0 script errors.
- `qa fight cannon`: 6/6 PASS headless and windowed (screenshots `%TEMP%\opencode\qa_cannon\cannon_shot.jpg`, `cannon_boom.jpg`, `cannon_floor.jpg`).
- `qa fight mamababy`: 14/14 PASS; `play`: 130 PASS 0 FAIL; `fit` 8/0; `hands` 12/0; `airhands` 10/0; `tech` rerun 140/0 (first run 139/1 flake on "a wrong read does not help", did not reproduce).
- portrait `art/fight/portraits/cannon.png` 320x320 rendered windowed with `portraits cannon`, then imported.
- Pre-existing, not cannon code: `party` 63/1 fails "each controller moves its own fighter and nobody else" (F2 walks right into F3 after Melee ground pace; default seats/positions unchanged); `brawl 1` never leaves the lobby because `_brawl` taps A only and the lobby now needs START (test unchanged since 208de1ac); `spec`/`grabs` screenshot modes await frames and hang headless.

Next: committed in worktree greg-custom-levels; push only with user go-ahead.
