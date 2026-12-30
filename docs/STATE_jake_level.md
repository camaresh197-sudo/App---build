# STATE: Jake Techno Rave Disco Jungle Runner Level

**Status:** **BUILT, TUNED & VERIFIED (Greg v16, 2026-12-24)** — ready on branch `greg-jake-level` (pending user word to merge/push to `godot` for phone APK build).
**Handover base:** `57451f5` (Greg v15, ~185 min budget handed over from user's 4-hour autonomous mandate).
> **AUTONOMOUS MANDATE (user, verbatim):** *"Work and tune this level for four hours. I want you to cook without my intervention because I will be a away."* / *"Four hours"*

---

## 1. Verbatim User Specification — Implementation Status
1. **Song:** `stems/jake_chili_dogs_final.mp3` -> converted to `godot/hula/audio/jake/jake_song.ogg` (`3.4 MB`, `-c:a libvorbis -q:a 7`, `44.1 kHz` stereo, `119.250 s`, `128 BPM`, G minor; RMS parity `0.3233` vs `0.3234`). Played clean on `AnthemMusic` bus at `-3.0 dB` (`PRE rms=-18.55 dB peak=-8.39 dB`, `POST rms=-12.56 dB peak=-2.39 dB` at default `music=8`).
2. **Setting & Genre:** Techno rave disco jungle, Temple Run style, medium-hard beat-paced 3-lane runner (`godot/hula/scripts/jake_level.gd`).
   - MultiMesh-batched neon-ringed curved palms, arched fronds, glowing ferns, giant disco mushrooms, shimmering disco tile track, animated MultiMesh beat equalizer bars, swaying neon vines, faceted mirror disco balls (`emission_texture`), rotating MultiMesh disco floor dots, 6 sweeping rave lasers, and song-section lighting choreography (including pitch-black `85.0–86.25 s` dead-silence blackout + `"(awkward silence... munch munch)"`).
   - 3 obstacle types (`low` jump bass-log, `high` slide laser-vine gate, `full` obsidian Mayan disco bass-tower totem), sparse glowing turbo boosters (`gap_step = max(0, gap_step - 1)`), fair beat-synced medium-hard wave spacing.
3. **Camera / View:** Crisp **3/4 side view** (`fov=42`) showing Hero chasing left-mid (`1.10x`) and Jake ahead right-mid (`1.18x`) with 3 lanes clearly readable along Z.
4. **Core Loop & Fail/Win (NO HEARTS):**
   - `gap_step` `0..3`: obstacle hit or Jake shot adds `+1`; `gap_step >= 3` loses; sparse boosters recover `-1`.
   - Diegetic 3D chase spacing + silhouette progress strip HUD (zero heart icons or HP bars anywhere; World Map star hint updated to `"stars: 3 close, 2 slipping, 1 survived"`).
   - Survive the `119.25 s` song to win (`gap_step=0 -> 3 stars`, `1 -> 2 stars`, `2 -> 1 star`).
5. **Jake (Asset Rename + Eat/Fatten + Shoot + Explode):**
   - Renamed `chili_dog_guy` -> `Jake`: `godot/hula/art/jake.glb` (`17.7 MB`, 7 meshes, 88 bones, 35 blendshapes, 13 clips, 126,918 tris) and `tools/pillar_dancers/jake/`.
   - Added dedicated trunk-only leaf bone `belly` (`BELLY_IDX=16`) in `base.py` + `fat_face` blendshape in `face.py` + pistol grip metadata in `props.py`/`geo.py` + 3 new clips in `moves.py`: `jake_run_eat`, `jake_shoot`, `jake_swell` (all alongside the 10 existing `chili_*` clips). Kept `Head` NormalMap-free and `export_morph_normal=False`.
   - Runtime progressive fatness (`belly` spherical scale + `fat_face` + heavy waddle) applied after manual `jake_ap.advance()`, smart obstacle weaving/hopping, eating crumbs, backward laser-telegraphed chili-mustard pistol shots, and finale explosion at `116.75 s` into 84 bouncing/splatting 3D guts/sausage/chili/mustard/bun chunks + flash + crimson splat decal.
6. **Hero Runner Animations:**
   - Added `pose_runner(run_phase, act, act_t, lane_bank, speed_k)` in `godot/hula/scripts/hero3d.gd` (`run`, `jump`, `slide`, `stumble`, `boost`, `celebrate`, hula hoop hidden), mounted via `hero3d.gd` inside `jake_level.gd`.
7. **Minimal SFX:**
   - Subtle procedural SFX tucked at `-16.5..-17.5 dB` (`thud`, `chime`, `pew`) plus `-11 dB` explosion pop during outro silence so the song dominates cleanly.

---

## 2. Files Changed & Integration
- `godot/hula/art/jake.glb` (renamed from `chili_dog_guy.glb`, rebuilt v5.2)
- `godot/hula/art/jake_jungle_kit.glb` (5.67 MB, 20 sculpted triangulated PBR meshes with 512px–1024px albedo/normal/ORM/emission textures built by `tools/jake_level/build_jungle_kit.py`)
- `godot/hula/audio/jake/jake_song.ogg` (converted from `stems/jake_chili_dogs_final.mp3`)
- `godot/hula/scripts/jake_level.gd` (Full-HD 2x `1544x720`–`1920x1080` + `MSAA_4X` + directional shadows + starry aurora sky, Fresnel volumetric lasers, holographic slide gate, sculpted PBR MultiMesh disco jungle, Anton HUD)
- `godot/hula/scripts/hero3d.gd` (`pose_runner` runner anims)
- `godot/hula/data/data_map.json` (Act 3 node `a3_4c` `"JAKE'S CHILI RUN"`, `"jake": true`, `"open": true`)
- `godot/hula/scripts/map.gd` (`"RUN: DISCO JUNGLE CHASE"`, `"stars: 3 close, 2 slipping, 1 survived"`)
- `godot/hula/scripts/main.gd` (`--jake` CLI flag, `JAKE_AUDIO_ONLY`/`JAKE_SKIP_HERO`, `nd.has("jake")` branch)
- `godot/hula/scripts/shotter.gd` (`_jake_run` supporting `stills`, `fail`, `bot`)
- `tools/pillar_dancers/jake/**` (renamed from `tools/pillar_dancers/chili_dog_guy/**`, v5.2 belly/face/pistol/clips)
- `tools/jake_level/build_jungle_kit.py` & `README.md` (reproducible Blender HD kit generator)
- Note: `.github/workflows/build-chili-dog-guy.yml` intentionally untouched per CI edit rule (still points to old `chili_dog_guy` path until user asks to update CI).

---

## 3. Verification (HD Pass 2 — All Green)
- **Clean-tree `--import` + `--smoke`:** 0 `SCRIPT ERROR`, 0 `Parse Error`.
- **Touch & 3-fail/booster QA (`shotter jake fail`):** `touchtest press=true lane_l=0 jumped=true slid=true`, `failtest g1=1 after_boost=0 final_gap=3 state=2 won=false`.
- **Full 119.25 s playthrough (`shotter jake bot`):** `bot end state=2 won=true stars=2 t=119.26 x=1832.7 gap=1 fat=1.37 boosts=4 hits=2 shots=0`.
- **Full-HD OpenGL3 Visual QA:** `1544x720` native (`MSAA_4X` + shadows), `360–383` draws, `609k–673k` tris; verified full-res frames (`jake_hd_intro`, `jake_hd_slide`, `jake_hd_shoot`, `jake_hd_explosion`), 9-frame HD sheet, `jake_closeup_v2.png`, and `jake_map_v3.png`.
- **Audio QA (`/tmp/jake_audio_qa.gd`):** `PRE rms=-18.55 dB peak=-8.39 dB | POST rms=-12.56 dB peak=-2.39 dB` (clean headroom, zero clipping).
- **Remaining / Unverified:** Real phone playtest (touch feel + Android GPU framerate) awaits user's word to merge `greg-jake-level` -> `godot` and trigger `godot-apk`.


---

## 4. Wren pass (2026-12-24): random course, new props, real jump
- **User request:** random course with the same difficulty every run; speakers in vines; electric tree stumps; a jump-then-slide-in-mid-air setup; swipe down slides on mobile; jump + another button on controller.
- **Course:** `build_course(seed)` in `jake_level.gd` (new seed each run; `set_meta("seed", n)` fixes it). Every seed has 115 rows, 7 boosters and the same count of each row type per song section; only order and lanes change. Shot gaps are fixed (`SHOT_GAPS`).
- **Jump:** physics (`JUMP_V 10`, `GRAVITY 27`); sliding in the air keeps the arc; a swipe during a slide extends it; one finger up-then-down works.
- **Gate (`window`):** hit boxes `[0,1.0]` + `[2.75,9]`; only jump then slide clears it. All 3 lanes, 11 per run.
- **Controller:** A / d-pad up jump, B / X / d-pad down slide, d-pad or left stick lanes, Start pauses.
- **Props:** `scripts/jake_props.gd` (vines, stumps + arcs, gate), procedural, no new assets.
- **Checks:** `jake bot <seed>` 8 seeds, 0 hits, all 3 stars; `jake fail` touch / up-down / gate / pad / 3-fail all pass; 13 stills rendered (359-455 draws). Not played on a phone or a real controller.

## 5. Audit (2026-12-27, user: "Audit Jake's chili run"), nothing changed in the game
- Pass: `jake bot` seeds 1-6 win, 0 hits, 3 stars; `jake fail` (touch, up-down, gate, pad, 3 fails) passes; no script errors; 327-455 draws. No phone test.
- Jake's fattening barely shows: the camera sees his back and he reads small and tan against the background.
- `BEAT_PHASE` .376 is wrong for the game's song (kicks sit on the 60/128 grid from 0): beat lights fire ~93 ms early.
- Lime equalizer bars read like obstacles/pickups; background competes with Jake.
- Minor: a new material per footstep spark; `chunks[].vines` is never filled.
- FIXED (user: "Fix 1-3"): Jake turns his side to the camera; his gut is a load-time blend shape (scripts/jake_gut.gd, one field through body, clothes and props; replaces belly-bone scaling, which tore the coat), slight glow; BEAT_PHASE 0; edge equalizer is a low dim violet strip. Bots, smoke, stills pass. Next: push on the user's word.

## 2026-12-30: old Jake replaced everywhere by the 2-5 Jake
- jake_level.gd default `JAKE_GLB` is now `res://art/jake_i2m_apose.glb`, so a2_4 (JAKE'S CHILI RUN) and a2_5 both run the new model (a2_5's data_map jake_glb override still works and points to the same file); old-model `jake_glb != JAKE_GLB` branches removed (always stride phase + `_run_jake_legs`).
- `qa jake stills` (13 stills in E:/autori_work/jake_run_new1, sheet jake_run_new1_sheet.jpg / zoom jake_run_new1_zoom.jpg): new Jake runs/jumps/shoots/swells/fattens/explodes in the runner; 13 clips, 13 bones, fat_face blend shape idx 8 on Jake_APose, JakeGut adds gut/sag/sway after the 9 own shapes.
- `qa jake bot` full song: `state=2 won=true stars=3 t=119.25 fat=1.38`, no errors.
- rig_jake.gd no longer loads art/jake.glb: old rest skeleton baked into `godot/hula/scripts/fight/jake_rest_old.gd` (88 bones, names/parents/pos/basis from jake.glb) so the fight clip maths is unchanged and old jake.glb is referenced by no runtime script (file still in art/, not deleted). Fight QA after the change: play all pass (56 PASS, 0 FAIL at the point the log was checked), cut stills render the new Jake correctly (cut_restchk).

## 2026-12-30: Jake rebuilt (Wren 40, user: "Audit and Improve the new jake character")
- `res://art/jake_model.glb` in a2_4, a2_5 and the fight; built by `tools/jake_model/build.py` (its README has the numbers). The three earlier models are in `tools/jake_model/src/`, out of the game.
- Moves exactly like the first Jake: his skeleton and 13 clips bone for bone (difference 0.0), 35 face shapes. Gut (`jake_gut.gd`) and legs-at-speed (`_run_jake_legs`) unchanged.
- Sounds: `audio/jake/*.ogg` from `tools/jake_model/sounds.py`; `_jsfx` / `_jake_noises` in jake_level.gd. Bites, chews and gulps follow the clip's jaw (`JAKE_BITES`), footfalls follow `jake_stride` and turn into stomps with slosh as he fattens, burps every 9-14 s, aim whine for the .88 s of the beam, squirt, splash on a hit, 2.55 s swell, burst. `SND=1` prints what is heard when. Measured over the song: feet and chews 16-25 dB under it, burps and shots about 13 under, the burst 2 over.
- Checks: `jake bot` 3 stars, 0 hits; `jake fail` passes; 13 stills. Not played on a phone.
