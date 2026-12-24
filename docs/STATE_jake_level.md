# STATE: Jake Techno Rave Disco Jungle Runner Level (Handover Log)

**Handover written:** 2026-12-24 06:18 UTC (`Greg v15`)
**Time already spent (discovery, repo clone, song decode & inspection):** ~54 minutes (`05:24Z -> 06:18Z`)
**TIME BUDGET REMAINING FOR NEXT AGENT: ~3 hours 5 minutes (185 minutes)** of the user's 4-hour autonomous mandate.
> **AUTONOMOUS MANDATE (user, verbatim):** *"Work and tune this level for four hours. I want you to cook without my intervention because I will be a away."* / *"Four hours"*

---

## 1. Verbatim User Specification (Every Requirement)
1. **Song:** *"Use the new song as a base for a new level."* + uploaded final audio + *"Use that one"*
   - Saved in repo: `stems/jake_chili_dogs_final.mp3` (3,818,519 B, SHA-256 `85cde36924caf9bb718cebe8fbdacf93c865bb418b18d4e46450244f70f67faf`)
   - Audio specs (decoded/measured): `44100 Hz`, stereo, `119.250 s`, `~128 BPM` (beat `0.469 s`), key **G minor**.
   - **Action needed:** convert `stems/jake_chili_dogs_final.mp3` to Ogg Vorbis (`godot/hula/audio/jake/jake_song.ogg`) via `ffmpeg` and run `godot --headless --import`.
2. **Setting & Genre:** *"You are moving through a Techno rave disco jungle. You have to keep up with Jake by dodging obstacles. To the style of temple run. Medium hard difficulty."*
3. **Camera / View:** *"Jake will need to be in side view"* + follow-up override: ***"Maybe use a 3/4ths side view for the level"*** -> Use a crisp **3/4 side-view camera** where both Jake (ahead) and the hero (chasing behind) read clearly in profile/3-quarter view with lane depth clearly visible for Temple Run dodging.
4. **Core Loop & Fail/Win Conditions:**
   - *"Hitting an obstacle makes you lose ground on Jake."*
   - *"3 fails without gaining ground (through sparsely placed boosters that gain you one step. Think of it like hearts but don't show it that way.)"*
   - **No heart icons / HP hearts!** Represent ground/distance diegetically (actual 3D spacing between hero & Jake on the track, subtle screen edge/danger glow or distance indicator—NOT hearts).
   - *"you can't catch up to him, but you can survive by lasting the song."*
   - *"You also lose one step if He manages to shoot you."*
5. **Jake (Asset Rename + Eating + Weight Gain + Explosion):**
   - *"Use the chili dog man 3d model for jake. Rename that asset to Jake."*
     - Current files: `godot/hula/art/chili_dog_guy.glb` (19 MB, v5.1, ~126k tris, 87 bones, 34 blendshapes, 10 clips) and `tools/pillar_dancers/chili_dog_guy/`.
     - Check `.github/workflows/build-chili-dog-guy.yml` and all grep refs to `chili_dog_guy` before renaming to `jake.glb` / `tools/pillar_dancers/jake/` (keep alias/compat or update every ref cleanly).
   - *"He will be eating chili dogs the entire song and getting fatter and fatter."*
     - Drive progressive belly/torso expansion across song time `0..119.25 s` (blendshape or `spine_01`/`spine_02`/`pelvis` scale + subtle hip waddle slowdown/heaviness as he swells; keep coat/props coherent).
   - *"He explodes at the end and his guts go everywhere."*
     - Trigger right at the song finale (~`116.8–119.0 s`): big swell peak, pop/burst VFX, 3D guts/chili/chunk physics particles spraying across the disco jungle track, Jake hidden/ragdolled, then level-clear celebration.
   - *"Jake will need to be in side view and will need running, eating, and shooting animations."*
     - Existing clips in `chili_dog_guy.glb` (`tools/pillar_dancers/chili_dog_guy/moves.py`): `chili_idle`, `chili_eat`, `chili_gaming`, `chili_phonecheck`, `chili_walk`, `chili_run`, `chili_groove`, `chili_showoff`, `chili_shock`, `chili_celebrate`.
     - **Note:** `chili_run` and `chili_eat` exist separately; there is **NO `shooting` clip yet**. Add a dedicated running-while-eating blend/clip and a `jake_shoot` (or `chili_shoot`) clip firing the chest chili-dog pistol (`prop_chest_pistol` / right/left aim) backward toward the chasing hero, with clear telegraphing before each shot.
     - Note OpenGL3 constraint from commit `3aa3ca6`: `Head` material MUST stay NormalMap-free and export with `export_morph_normal=False` (Godot 4.6.3 OpenGL3 blendshape tangent crash at `mesh_storage.cpp:1441`).
6. **Hero:**
   - *"The hero also needs new running animations."*
   - Current hero is built by `godot/hula/scripts/hero3d.gd` (uses `res://art/character_skinned.glb` + `res://art/hero_outfit.glb`; see `pillar.gd:829-869` for how `hero3d.gd` can be mounted into a 3D scene instead of raw `character_skinned.glb`).
   - Author clean procedural or baked running, jump, slide/duck, lane-dash, stumble/hit-recover, and booster-surge animations on `hero3d.gd` (no raw old hero model).
7. **Audio Rule:**
   - *"Keep sound effects from the level minimum because I really want to highlight the song."*
   - Song plays clean on `AnthemMusic` bus (no compressor/reverb mud). Use only subtle, quiet feedback SFX (e.g., muted hit thud, soft booster chime, quiet shot cue, single end explosion pop) so the song dominates.

---

## 2. Repo Architecture & Key Findings (Already Verified)
- **Branch:** `godot` on `camaresh197-sudo/App---build` (HEAD before this log commit: `6eef9db`).
- **Node Registration (`godot/hula/data/data_map.json` + `map.gd` + `main.gd`):**
  - Special 3D levels hook in `main.gd:146-164` (`anthem`, `boss`, `pillar`). Add a new flag (e.g. `"jake": true`, node id `a3_4c` or Act 4 node, `"open": true` for immediate play/testing).
  - Follow the `pillar.gd` / `boss.gd` duck-type interface (`first_person`, `tick(dt)`, `draw_bg(R)`, `draw_field(R)`, `draw_hud(R)`, `handle_touch(e, pos)`, `hud_hidden()`, `set_viewports_frozen(on)`, `on_finish()`, `tap(pos)`, `look_by(rel)`).
- **Android / CI Constraints:**
  - Any commit touching `godot/**` or `.github/workflows/**` triggers `godot-apk.yml` (runs headless import -> smoke test -> APK + update pack publish).
  - `godot-apk.yml` smoke test: `timeout 240 godot --headless --quit-after 120 -- --smoke` (must have zero `SCRIPT ERROR` / `Parse Error`).
  - Never commit `*.import` churn or `*.uid` churn without care; rerun `--import` before smoke/render tests.
  - Note: in this Android environment, `blender` and `godot` binaries are NOT installed locally; CI workflows (`build-chili-dog-guy.yml`, `render-pillar.yml`, `godot-apk.yml`) run on GitHub Actions (`ubuntu-latest`) with Godot `4.6.3`, `bpy==5.3.0`, `xvfb`, and `ffmpeg`.
- **Existing song reference in repo:** `docs/STATE_chili_song.md` documents Wren's separate `tools/chili_song/` synthesis work, but the **user explicitly chose their uploaded file `stems/jake_chili_dogs_final.mp3`** (`"Use that one"`). Do NOT substitute `tools/chili_song/`.

---

## 3. Suggested 185-Minute Execution Plan (Next Agent)
1. **Asset & Audio Prep (~25 min):**
   - Convert `stems/jake_chili_dogs_final.mp3` -> `godot/hula/audio/jake/jake_song.ogg` (preserve full dynamic clarity, target ~128 BPM grid).
   - Map exact song section timestamps (intro `0–7s`, hook 1 `7–36s`, Pokémon `37–52s`, drop 1 `52.5–67.5s`, opera breakdown `68–85s`, dead silence `85–86s`, riser `86–93.7s`, final drop `93.8–116s`, ending `116–119.25s`).
   - Rename `chili_dog_guy` asset to `Jake` (`godot/hula/art/jake.glb`, update `tools/pillar_dancers/chili_dog_guy/` or add `jake` build workflow cleanly keeping `NormalMap`-free `Head` and `export_morph_normal=False`).
2. **Jake & Hero Animations (~45 min):**
   - In `moves.py`: add/tune `jake_run_eat` (running while stuffing chili dogs in mouth), `jake_shoot` (backward aim + recoil on `prop_chest_pistol` while running), and verify `jake_run` / `jake_eat` side-view silhouettes.
   - Add procedural progressive belly/fatness morph or bone scaling curve (`0.0 -> 1.0` across `119 s`, bulging hard before the `117 s` explosion).
   - In `hero3d.gd` (or a dedicated runner pose helper): add crisp 3/4 side-view `run`, `jump`, `slide`, `lane_switch`, `stumble`, and `boost` animations.
3. **Level Scene & Temple Run Gameplay (`godot/hula/scripts/jake_level.gd`) (~55 min):**
   - Techno rave disco jungle track: 3 lanes, neon palms/ferns/vines, disco balls, laser beams & floor equalizer strips pulsing on the 128 BPM beat (`0.469 s`), dynamic color shifts matching song sections (drop flash, intimate spotlight during opera breakdown, blackout on `85–86s` awkward silence, explosive strobes on `93.8s` final drop).
   - 3/4 side-view camera showing Jake running ahead on the right/front-mid and the hero chasing from the left/rear-mid with crystal-clear obstacle lane telegraphing.
   - Medium-hard obstacle pacing synced to song beats (low jump barriers, overhead hanging vines/laser bars to slide under, lane-block disco crates/totems, beat-timed Jake shots with clear telegraph flash/reticle).
   - **3-step fail/distance system (no hearts!):** start at gap step `0` (closest); each obstacle hit or Jake shot loses 1 step (`gap += 1`); `3` unrecovered fails -> caught/fallen behind (`_finish(false)`). Sparse glowing chili/disco boosters pull the hero forward by 1 step (`gap = max(0, gap - 1)`).
   - Touch controls: swipe left/right (lanes), swipe up (jump), swipe down (slide), plus optional keyboard arrows/WASD for desktop testing.
   - **Finale explosion (~116.8–119.25s):** Jake swells to absurd size, pops into 3D chili/guts/confetti chunks flying across the jungle, minimal subtle pop SFX, level clear (`_finish(true)`).
4. **Minimal Audio Mix & Level Integration (~15 min):**
   - Wire `jake` node into `godot/hula/data/data_map.json`, `map.gd`, `main.gd` (plus `--jake` CLI launch flag for headless/render QA).
   - Keep SFX minimal and tucked well below the song (`AnthemMusic` clean bus).
5. **CI Build, Smoke Test, Visual QA & Tuning (~45 min):**
   - Add a `shotter.gd` `jake` mode (like `pillar`) + GitHub Actions render check if running in a headless sandbox.
   - Verify `--import`, `--smoke` (zero `SCRIPT ERROR`/`Parse Error`), inspect key rendered frames (intro, run/eat, shot telegraph, breakdown lighting, booster, 3-step fail state, end explosion).
   - Tune medium-hard obstacle density, shot frequency, jump/slide windows, belly growth curve, and camera framing.
   - Run `docs/END_OF_SESSION.md` checklist when finished.
