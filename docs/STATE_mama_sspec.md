# STATE mama side B (Upchuck Bundle)

Task: Trashy Mama's left/right special (side B, `sspec`) is the non-graphic swaddled baby-doll projectile (user picked this alternative to the declined fetus requests).

Confirmed:
- `godot/hula/scripts/fight/moves_mama.gd` `o.sspec`: end 40, any/land 10, `"proj": [14, "swaddle"]`, heave keys f7/f11, mouth-open release f15 ("x"), settle f23/f32, sfx birth_push f5 / whoosh_h f13 / birth_pop f14.
- `godot/hula/scripts/fight/level.gd` `fire_proj` kind `"swaddle"`: spawn at rig point `MO` (fallback HD) + face*.22; a cartoon swaddled baby DOLL: blue blanket bundle (SphereMesh scaled), two white swaddle bands, white collar (TorusMesh), skin head with hair tuft, pink bow, big dark eyes + glints, rosy cheeks, yellow pacifier + ring. v=(face*14, 2.0), g=13, life 1.7, `_proj_atk(10, 40, 62, 42, .36, "m")`, hit_sfx bonk. Bullet is `upright` + `vscale` 1.55: `_bullets` keeps rotation 0 and mirrors X to lead the flight (no fast X-spin), so the face always faces the camera.
- Video: `E:\autori_work\mama_side_b.mp4` (3.6 s, 1544x720, 3 throws with sound; staged with both fighters' cmd zeroed because setting only `brain.off` left a stale stick input on Jake).
- Obsolete melee hit resource `godot/hula/scripts/fight/attacks/mama/sspec.tres` removed (frames.py rejects hits with no `hb` window).
- Cannon Mama (`moves_cannon.gd`) inherits `M.clips()`, so she shares the same side B; `frames_mama.tres` and `frames_cannon.tres` rebuilt with `tools/quickrig/frames.py`.

QA (headless Godot 4.6.3):
- `--import` exit 0, `--smoke` exit 0, 0 SCRIPT ERROR.
- `qa fight mamababy` 18 PASS / 0 FAIL (adds side-B input + hit checks: `attack/sspec`, 1 bullet, target pct 10.0).
- `qa fight cannon` 6/0; `tech` 140/0; `play` 133/0.

Next: commit; pushing to `godot` waits for the user's go-ahead.
