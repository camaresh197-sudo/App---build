# State: boss-work — 2026-12-21 (fd628a3 committed on branch; origin/godot +7 pillar commits; timer + blow hands/wrists/spit uncommitted)

## Patrick flicker (done, committed fd628a3)
- Cause: `boss.gd` left Patrick on transparent override materials during the intro (`_set_alpha`), see FINDINGS S164.
- Fix in `fd628a3` (tree clean in boss-work): `_clear_alpha(P)` in `_ready`/`_intro_timeline`, `cam.near=0.3`, `close_cam.near=0.3 far=30`; `tools/render_boss.py` ffmpeg 9 `-fps_mode passthrough`.
- Verified on desktop frames (`cmp\fixA/C/D`, `song1_*.png`); smoke test still pending; phone stills pending.
- Ruled out: textures, animation data, desktop depth buffer, primary geometry layer issue.

## Full-song render audit (done, S165)
- No saved boss/duet video renders exist on disk (sweep of project, `%TEMP%\opencode\cmp`, user folders, git since 2026-12-01). Fresh silent headless render used: `%TEMP%\opencode\cmp\blowcheck\clip.mp4` (4 identical 118.25 s loops, 772x360 stills at 4 fps in `blowcheck\st\`, 1892 stills).
- Sheets in `%TEMP%\opencode\cmp\audit_probe\`: `s000`, `pre1-3`, `s038..s108`, `bar_0..5` (bottom bar strips, 0.5 s), `fin1-3`, `mid1`.
- Result: all 25 lyric lines in order, 2 bars each; 16 callouts/moves fire on their lines; finale GROIN PUNCH 112-113 → Jeff doubled 114-115 → Patrick falls 115.5-116.5 → empty 117.
- UNVERIFIED: audio (clip has no audio track); phone-level look.

## 5 s timer + anthem announcer (done, uncommitted, S166)
- User: "Timer only needs to be 5 seconds long. Use the same announcer we had for the trump level."
- `boss.gd`: `CD_SECS := 5.0`, `INTRO := 22.97` (was 27.97), `LID_T0 := CD_T0 + CD_SECS`; everything from the lid on stays at its old song-relative time; 5 hit clicks; card 0:05..0:01 then 0:00 blink.
- `announcer.ogg` rebuilt with the anthem's XTTS-v2 voice "Damien Black" speed 0.82 (`tools/boss_intro/gen_announcer_xtts.py` -> `%TEMP%\opencode\boss_intro_voice`, then `make_intro_audio.py --announcer`, PA chain copied from `tools/trump_anthem/prep_anthem_audio.py`): 5.46 s, active RMS -12.8 dB (anthem announce.wav -12.4 dB).
- Verified: `--import` rc0, `--smoke` rc0 no SCRIPT ERROR; renders `cmp\timer5` (12 s stills), `cmp\timer5b` (24 fps 1.5-5.5 s), `cmp\audit_probe\timer5b.png`, audio-only wav `cmp\timer5\a.wav` (announcer starts 5.0 s). Gotcha: blank single frames at parallel-segment starts are a render_boss artifact, not the game.
- Not committed / not pushed; phone still unverified.

## Blow hands on Jeff's head, push/pull, aggressive end (done, uncommitted, S167)
- User: "Patrick should be gripping the side of Jeff's head during the blow and pushing his head down" / "Pushing his head closer to him" / "Pulling I guess" / "keep the push and pull in rhythm with Jeff" / "More agressive toward the end".
- Root cause hands were never on head: `p_arms` called `_arm_mix(p_arms_down, q, 'L')` then again for 'R', resetting to arms-down; IK targets were fine.
- Fix in `tools/boss_duet/intro_blow.py`: single base + per-side slerp; explicit 3x3 `_hand_delta` keeps palms on the head (inward 0.99) with fingers wrapping cheek; inward palm press on in-strokes scaled by `aggr=sstep(3.0,BOB_END,t)`; `BOB_AMPS` ramps 0.70→1.52 (was 0.76→1.14) so push/pull deepens in rhythm toward the end. Re-baked `jeff_boss.glb` + `patrick.glb`.
- Verified: `dev.py verify` ok (52/39 anims, boss.gd check-only rc0); 24 fps renders `cmp\pushblow2` + sheets `cmp\audit_probe\pb2_last.png`, `pb2_deep.png` show hand gripping side of head and deep aggressive strokes 11.7-13 s. Not phone-tested.
- Gotcha: blank single frames in render stills are parallel-segment starts in `render_boss.py`, not game.

## Blow wrists + saliva leak (done, uncommitted, S168/S169)
- Wrists: fingers now wrap the back of the skull `[±0.12,-0.42,-0.90]`, poles `[0.50,-0.35,±0.75]`; wrist flex 23-40° (was 90-112°), `P_miss` 0. Sheet `cmp\audit_probe\ws3_wrist2.png`. Re-baked both GLBs.
- Spit: `boss.gd` 3D droplets (`_spit_build` Spit root + head-bone `SpitBead`; `_spit_tick` with `_blow_depth` copy of intro_blow `j_depth`): emits u 3.82-8.92, rate `(1.5+42*deep^1.4)/s`, radius 0.018-0.030+0.014*deep, wet bead grows (0.25+2.4*deep)/s; more at full push-in / held deep 7.7-8.6 s. Sheet `cmp\audit_probe\ws3_deep.png`, `ws3_out.png` (render `cmp\wrists_spit\clip3.mp4`). 2D props drops did NOT show in close-up (layer-1 meshes only) — used meshes.
- Verified: dev.py verify ok (52/39 anims, check-only rc0), headless --boss 1300 frames rc0 no SCRIPT ERROR. Constants duplicated in boss.gd — sync if BOB_* change.

## Next
- Done: c0abe12 pushed to `godot` (rebased onto 9559f62; verify + import + smoke + 1300-frame headless --boss clean). Phone check flicker + timer/voice + blow hands/wrists/spit.

## duo_shit v55 (done 2026-12-22, S176)
- v48 hold-cheeks/slap/kiss clip restored on v3/v2 rigs via tools/boss_duet/rebuild_shit.py (pair +26deg rigid yaw: J -90 side-on butt at Patrick, both turn to front f78-96; glute spread +-0.032m).
- boss.gd E1 back to BOOTY SLAP / BUTT KISS; _pick only picks logs <=0.16m from hand (else spawn at hand) -> no poo warp.
- Verified: import rc0, smoke rc0, renders %TEMP%/opencode/shit_new.mp4, shit_pair.png, toss_pick.mp4. Phone check pending.

## clipping pass S177 (2026-12-22/23)
- Fixed duo_groove: Patrick right hand was buried in Jeff left thigh/hip/chain every loop (1038 tris, f10-18/30-38). tools/boss_duet/fix_groove_arm.py rotates P upperarm.R +25deg outward on duo_groove keys from base c80d82a -> patrick.glb 22088292 bytes; re-audit 0 overlap; import+smoke rc0.
- Audit script: %TEMP%/opencode/clip_audit.py (Blender BVH). Remaining candidates: duo_pat_pj fingers in J thigh; duo_spank_pj f45 hand in J thigh; duo_grope_jp forearm through P hips; duo_grope_pj f32 arm through P head; duo_makeout unused; duo_blow intended.
