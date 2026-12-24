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
- `godot/hula/audio/jake/jake_song.ogg` (converted from `stems/jake_chili_dogs_final.mp3`)
- `godot/hula/scripts/jake_level.gd` (new 3/4 side-view disco jungle runner level)
- `godot/hula/scripts/hero3d.gd` (`pose_runner` runner anims)
- `godot/hula/data/data_map.json` (Act 3 node `a3_4c` `"JAKE'S CHILI RUN"`, `"jake": true`, `"open": true`)
- `godot/hula/scripts/map.gd` (`"RUN: DISCO JUNGLE CHASE"`, `"stars: 3 close, 2 slipping, 1 survived"`)
- `godot/hula/scripts/main.gd` (`--jake` CLI flag, `JAKE_AUDIO_ONLY`/`JAKE_SKIP_HERO`, `nd.has("jake")` branch)
- `godot/hula/scripts/shotter.gd` (`_jake_run` supporting `stills`, `fail`, `bot`)
- `tools/pillar_dancers/jake/**` (renamed from `tools/pillar_dancers/chili_dog_guy/**`, v5.2 belly/face/pistol/clips)
- Note: `.github/workflows/build-chili-dog-guy.yml` intentionally untouched per CI edit rule (still points to old `chili_dog_guy` path until user asks to update CI).

---

## 3. Verification (Pass 3 — All Green)
- **Clean-tree `--import` + `--smoke`:** 0 `SCRIPT ERROR`, 0 `Parse Error`.
- **Touch & 3-fail/booster QA (`shotter jake fail`):** `touchtest press=true lane_l=0 jumped=true slid=true`, `failtest g1=1 after_boost=0 final_gap=3 state=2 won=false`.
- **Full 119.25 s playthrough (`shotter jake bot`):** `bot end state=2 won=true stars=3 t=119.25 x=1833.8 gap=0 fat=1.37 boosts=4 hits=2 shots=0`.
- **OpenGL3 Visual QA Sheets:**
  - `jake_closeup_v2.png` (9 close-ups: Jake `fat=0/0.6/1.2`, `shoot_aim`, `shoot_recoil`, `swell_fat13`; Hero `run/jump/slide` — round belly, clean pistol grip, zero OpenGL3 artifacts).
  - `jake_stills_v3.png` (9 gameplay shots: intro, jump, slide, shoot telegraph, ballad, blackout silence, 2-fail danger, swell peak, guts explosion — **158–227 draw calls**, **216k–259k tris**).
  - `jake_map_v3.png` (Act 3 map node `JAKE'S CHILI RUN` with 3 stars & non-HP star rule, zero text overlap).
- **Audio QA (`/tmp/jake_audio_qa.gd`):** `PRE rms=-18.55 dB peak=-8.39 dB | POST rms=-12.56 dB peak=-2.39 dB` (clean headroom, zero clipping).
- **Remaining / Unverified:** Real phone playtest (touch feel + Android GPU framerate) awaits user's word to merge `greg-jake-level` -> `godot` and trigger `godot-apk`.

