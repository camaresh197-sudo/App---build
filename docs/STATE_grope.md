# State: grope fix (branch greg-grope-fix in boss-work, from origin/godot c9c1977)

## Task
User: "the grope is way off now" / "Continue now. I pushed new moves so now look to fix the grope".
Fix duo_grope_pj (Patrick right hand cups/squeezes Jeff's crotch x3, Jeff left hand pats Patrick's head).

## Confirmed
- Shipped clips on current bodies: P right hand up to 11.4 cm inside Jeff's shorts (f18), J left hand up to 9.3 cm inside Patrick's head (f34) - pen_out.txt.
- glb_io.py FK now runs parent-first (`Rig.order`) and `clip_pose` fills missing channels from rest.
- tools/boss_duet/grope_pj.py written: resamples shipped body poses, re-solves P right arm against a 1.5 mm HeightField of Jeff's posed shorts, J left arm to a single solved down-pat anchor + normal lift; entry arc fixed (+0.15,+0.10,+0.50 control offset) so clearance stays positive on reach-in.
- Baked into godot/hula/art/jeff_boss.glb + patrick.glb (47 keys, 1.5333 s; hits 14/22/30 match data_boss_moves.json). dev.py full hooks it after intro_blow.
- check_bake.py: P clear -0.011 on hits (intentional 1 cm cloth press), +0.002..+0.006 between; J clear +0.005..+0.019 (never penetrates). Seam diffs 0 vs shipped clip at t=0 and t=DUR.
- Godot render probe (bakeout/renders, same GLB hashes as art): hand cups front of gold shorts / squeezes visible at f23, Jeff's hand lies on the mohawk.
- dev.py verify ok incl. godot check-only rc=0.

## Next
- Committed on greg-grope-fix; awaiting user go-ahead to push to godot (never push without it).
- 2026-12-22 later: grope_jp fixed (tools/boss_duet/grope_jp.py) - Jeff left hand re-solved onto Patrick posed crotch, 3 squeezes; baked in jeff_boss.glb only; import+smoke ok; render grope_jp2_zoom.png confirms contact. Uncommitted.
