# STATE Cam: baked walk/run in the fight + own moveset (2026-12-31)

Task (user): "Yes do the walk/run and make, the moveset using these as inspiration" (4 reference frames: referee dance clip,
indoor overhead-slap sparring clip, mustachioed brawler clip, skipping kid clip).

## Done
- Walk/run: `tools/fighters/export_cam_gait.py` (headless Blender, armature-only GLB of Cam.blend actions) ->
  `tools/fighters/bake_cam_gait.gd` (copied to `godot/hula/_bake_cam_gait.gd` to run, samples every bone rest/pose
  into `art/cam_walk.res` 42 f / `art/cam_run.res` 48 f, scripts/fight/gait_data.gd, cam.glb bone order).
  Temp files (`cam_gait_tmp.glb`, `_bake_cam_gait.gd`) deleted after.
- `rig_cam.gd`: `GAIT` map, `dress()` records `_me`, `apply()` poses the gait instead of rig_glb while `st in [walk, run]`
  (`_pose_gait`: frame = cf, 0.14 s blend-in from last shown local transforms, fills G offsets + `_points()`, cat follows).
- `moves_cam.gd`: own showman stance `stance()`, own idle/face/taunt/win/lose/dash/skid/crouch/squat/jump/djump/fall/land/
  guard/charge/power, all 15 normals/smashes/aerials (open-palm jabs, skipping kicks, overhead fsmash slap, backflip
  usmash, breakspin dsmash, twirl nair, flying slap fair, heel bair, forward-flip uair, tap-dance dair) + the 4 specials.
  `Hero.clips()` only supplies shared hurt/tumble/roll/ledge/tech/getup clips; `Hero.grabs(S, o, 0.0)` for throws.
  STATS stride 2.143 (1.5 m / 0.70 s), run_at 3.334 (2.667 m / 0.80 s), walk/run clips carry frame counters only.
- `attacks/cam/*.tres` untouched (same bones/numbers -> same KO tiers); hb/end windows kept, `frames.py cam` wrote the same
  `frames_cam.tres` (19 moves), `frames.py --check cam` clean.
- `qa_cam.gd` pics shots all 22 poses (idle, walk, run, 15 attacks, 4 specials); contact sheet `E:\opencode_work\out_cam4\sheet_all.png`.

## Verified
- `fight cam pics` windowed: 8/8 PASS, screenshots reviewed (sheet_all.png): every pose reads correctly, cat on walk/run.
- smoke `main.tscn --quit-after 180 -- --smoke`: exit 0, no script errors.
- `cam.glb` patched earlier (COLOR_1->COLOR_0 hair fix, W490); do not re-export cam.glb without rerunning
  `python tools/fighters/patch_cam_glb.py`.

## Open
- None. Committed and pushed to `godot` as `4fe6fd4b`.
- Other fighters' untracked `.import`/extracted textures in the worktree were left alone (not mine).
- Re-run headless (`fight cam` without `pics`): 8/8 PASS (rig_jake prints a headless texture error, harmless).
- Next step if wanted: record video of his moveset (`qa_video_cam.gd` style) with a display for motion review.
