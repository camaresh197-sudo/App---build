# Trump anthem pre-boss test level (2026-12-16, Greg)

A level before the Jeff & Patrick boss fight (`a3_4`), reusing the boss fight's hall, floating stage and giant screen
(`scripts/boss_hall.gd`) with Trump singing the national anthem on the platform. No transition into the
boss song yet: the level ends when the helicopter disappears (survive branch) or when Trump is shot in the face.
Crowd cost (2026-12-18): the shared hall already has S124's 16x4 = 64-cell culling / 8x4-head fans from the Jeff &
Patrick level; the anthem sets `hall.crowd_lite = true` before `build()`, which swaps to a 60-tri fan (one 6x3 head
sphere + torso box, no neck/lap boxes) and drops the separate arm MultiMesh batch — 60 vs 116 tris/fan (-48%, ~252k
tris over the 4,438 fans), 6 -> 5 fan/seat batches per cell. `pillar_mode`, `boss.gd` and `crowd_lite=false` are
unchanged.

## Play / test
- Map: Act 3 ("The Reckoning"), node **THE NATIONAL ANTHEM** (`a3_3b`, `open: true`, right before `JEFF & PATRICK`).
- CLI straight in: `godot --path godot/hula -- --anthem`
- QA harness (`scripts/shotter.gd`, mode `anthem`):
  `godot --path godot/hula -- <out_dir> 0 anthem <kill|fail> [speed] [kill_delay] [short]`
  Saves frames at every stage (`01_intro` ... `16_fell`), prints fps every 1.5 s of wall time, aims the camera at the
  shooter and taps him in `kill` mode (`find_t >= 1.75`, tap when `find_t >= kill_delay`), lets the 12 s find timer
  expire in `fail` mode. Extra perf flags: `noface`, `hide`, `hidehead`, `hidehair`, `noap`, `animtest`, `short`.
  (QA disables vsync.)

## Files
- `godot/hula/scripts/anthem.gd` — the level (same interface as `boss.gd` for `main.gd`: `first_person`, `tick`,
  `draw_bg`, `draw_field`, `draw_hud`, `tap`, `look_by`, `set_viewports_frozen`). Reuses `boss_hall.gd` by exposing
  the `B.*` constants it reads plus `J`/`P` (both point at the Trump node so the follow spots track him; the hall's
  boss follow spots and their cone shafts are switched off in the anthem level because together they blew out the
  single singer and washed the screen). Adds the shooter (red cap, rifle, no glint; random crowd seat each run via
  `_pick_shooter_spot` -> `shooter_pos`, hidden until the ear shot), the gore burst + ear blood flow/pool/splash, and
  the 2D `ScreenDraw` canvas that feeds the stage screen (digital clock countdown, centered title card, live face
  close-up, FIND THE SHOOTER message). The helicopter
  lives in `godot/hula/scripts/chopper.gd` (see below).
- `godot/hula/art/trump_anthem.glb` ? **22.32 MB / 367,467 tris / 213,329 verts / 230 meshes / 99-bone rig**
  (2026-12-18 v3 final: 183,163 faces / 366,607 tris baked + blood blobs; 46.93 MB raw build GLB). Real-Trump
  face/hair/body rebuild + 99-bone rig (research dossier + 4 agents, v3 face pass after in-game feedback); 6 clips
  `stand` (2 s loop), `sing` 78.83 s, `thanks`, `wave` 5.46 s, `stumble` 3.83 s, `death` 2.79 s; 26 kept ARKit shape
  keys on the head primitives; `split_head_morphs.py` K=32 + adaptive buckets (`MIN_WORK=3000`): morph vertex work
  472,451 (head skin 3.24M -> ~302k). Skinned ear/neck blobs: `EarWound`, `EarClot`, `EarStreak1..4`,
  `EarSuitStain(2)` (head bone; hidden until the ear shot) and `NeckStump`, `NeckCore`, `NeckChunk_0..5` (chest bone;
  shown only on the face shot). No morph-weight tracks in the GLB.
- `godot/hula/data/data_anthem_face.json` — 303 KB face animation: per clip, 24 fps dense rows of 26 blend-shape weights
  (mouth visemes + jawOpen, brows, eye squints/blinks, cheek squints, nose sneer, smile/frown), applied in
  `anthem.gd _apply_face` only when a weight changes by > 0.003.
- `godot/hula/audio/anthem/{announce,thanks,song,gunshot,prelude}.wav` — 24 kHz mono. `prelude.wav` (14.4 s) is no
  longer played: the anthem instruments play only while Trump sings (the old prelude put the anthem tune before the
  song; user, 2026-12-17), so the 5 s countdown is silent
- `godot/hula/audio/anthem/anthem_bed.ogg` — full 78.74 s instrumental of the Star-Spangled Banner (44.1 kHz stereo
  OGG, 0.61 MB) built from the sung take's own target note pitches/timings (`tools/trump_anthem/gen_anthem_bed.py`):
  music-box/flute lead + celesta octave, warm detuned string pad chords, upright bass, soft 3/4 march snare +
  bass drum, cymbal swells into the resumed phrases. Plays under Trump's singing, cuts at the ear gunshot (17.43 s)
  and comes back with a swell on "Whose broad stripes" (22.06 s), like the song's interlude.
- `godot/hula/audio/anthem/cheerboo.ogg` — 9.6 s 48 kHz stereo real-recorded crowd reaction (`gen_crowd.py`), not
  synthesized: CC0 Freesound 829453 (itmightgetloud, live Millerntor stadium roar, cut 33.60-43.60 s) + CC0 Freesound
  264378 (HowardV, ~20 adults loudly booing, cut 0-10 s, 90 Hz high-pass, -4 dB below the cheer RMS). The old
  synthesized white-noise/clap/vowel crowd sounded like static and was replaced (user, 2026-12-17). Envelope: quiet
  murmur 0.16 -> swell 4.10-4.75 s on "Donald J. Trump!" (10.57 s announce timeline, 2026-12-18) -> hold -> fade
  9.55-10.45 s before the song; 10.55 s OGG, peak 0.60, hold RMS 0.0912. `gen_crowd.py` reads the source MP3s from
  `<temp>/opencode/crowd_src/` (downloaded CC0 previews, not committed) and writes the OGG.
- `godot/hula/scripts/chopper.gd` — the helicopter, built at runtime from primitives plus a lofted, open-rear
  fuselage. Reference: Sikorsky VH-3D Sea King "White Top" Marine One (white upper hull, dark green lower, gold
  cheatline, boat-hull nose, 5-blade main rotor with yellow tips, swept tail pylon with 5-blade tail rotor on the
  starboard side the audience sees, wheeled sponsons) crossed with a CH-53-style rear cargo cabin. Local axes: +Z
  nose, +X port, origin at cabin floor centre, rear opening at z=-2.2, hull roof 4.1 m (interior top ~3.97 m), dark
  cabin interior with ceiling/amber strips and a bench. Children `Rotor` (spins around Y) and `TailRotor` (spins
  around X). In the anthem level it hovers 1.35 m above the deck (see stumble).

## Flow (constants at the top of `anthem.gd`)
- `intro` 5.0 s: big screen shows the single centered title card `DONALD J. TRUMP` / `THE STAR-SPANGLED BANNER` and,
  in the lower strip, `GET READY` + the red seven-segment digital clock readout `0:05` .. `0:00`
  (`ScreenDraw._clock`/`_seg7`, blinking colon) over the 5 s (`T_INTRO`) with no ticking sfx (user: "a digital clock
  not a real clock lol"); no music yet (instruments only while he sings).
- `announce`: `announce.wav` (10.57 s XTTS announcer, 4 phrases + PA slap echo: a1 1.55 / a2 1.61 / a3 "Donald J.
  Trump!" 2.24 / a4 "singing the Star-Spangled Banner!" 2.81; regenerated 2026-12-18 for "Donald J. Trump"). The same
  single title card stays centered on the big screen (not repeated in the lower strip: only `LIVE TONIGHT` there);
  `cheerboo.ogg` (10.55 s) starts with the announcer and swells into combined cheering and booing on
  "Donald J. Trump!" (4.10-4.75 s), fading out 9.55-10.45 s just before the song. No prelude bed (removed: it put
  the anthem tune before he sang). The announcer's final XTTS phrase was regenerated to remove static/noise
  (2026-12-17).
- `sing`: `song.wav` = full 78.74 s SoulX anthem render (`preview/trump_full_anthem.wav`, already contains the ear
  gunshot at 17.443 s and the "Fuck you! You missed!" interlude), improved by `improve_anthem_song.py` (see Vocal
  improvement below), + `anthem_bed.ogg` (the national anthem played as a full instrumental behind his singing on the
  clean `AnthemMusic` bus at -3 dB, ~6.6 dB under the vocal, cuts at the gunshot and resumes with the song's L3 at
  22.06 s). The vocal/announcer/crowd/thanks play on the clean `AnthemVox` bus (see Audio buses).
  `ap.seek(song_t)` each frame; face weights from JSON.
  - ear shot at `EAR_T = 17.443`: ear blood nodes shown, view jolt (`m.shake >= 0.16`), **slight recoil** for ~0.7 s
    (`_apply_sway`: recoil kick added on top of the wobble: x -0.042 rad, y +0.050, z -0.030, dip -0.055 m; peaks near
    0.05-0.08 s, gone by 0.7 s) and he **looks to his right for ~1 s** + **flips the middle finger toward that
    direction**: baked into `sing` (`LOOK_KEYS` 17.46-18.62 -> neck yaw -0.26, head -0.42, eyes -0.24; `FLIP_KEYS`
    17.88-18.30 raise, hold to 21.72, lower 22.04 -> right arm out to (-0.600,-0.200,1.800), hand pointing right-up
    (-1,-0.12,0.35), palm toward camera, `FLIP_FING` keeps the middle finger straight and curls the rest). 12 s find
    timer starts (`FIND_TIME`); the anthem keeps playing straight through (no pause/hold). `FIND THE SHOOTER` /
    `FIND THE SHOOTER` blinks twice (HUD overlay + on the stage screen) at find_t 0.12-0.62 s and 0.94-1.44 s; a small
    top hint `FIND THE SHOOTER - TAP HIM` blinks. The shooter **is invisible until the ear shot** (`shooter.visible =
    false` in `_place_shooter`, revealed in `_ear_event`) and is placed at a **random fan seat every run**
    (`_pick_shooter_spot`: random `hall.fans` seat in front of the hero, bearing ±76 deg, elevation -13..+17.5 deg,
    distance 6.5-46 m of the hero eye; that seat's fan is removed with `hall.kill_fan` so he stands there in the
    crowd). There is **no location marker**: no ring on him, no off-screen arrow, no scope glint/halo. Drag to look
    around (same controls as the boss fight) to search the crowd, tap within 40 field units of his screen position
    to kill him (gunshot, "SHOOTER DOWN!", he keels over in the aisle); the song never stops for the hunt.
  - not found within 12 s (`fail`): the shooter's next shot takes Trump's face off (see below).
  - Ear bleeding: **flows**, it does not spew. No airborne drops: from the ear shot onward (~13 beads/s = half the
    old 26/s flow, r 0.010-0.017 local, 1.8x stretched, MultiMesh `flow_mm`, one draw call) blood oozes out of the
    ear and runs down a fixed path on the front/right of the suit (`BLOOD_PATH`, probed on the suit body: ear -> lobe
    -> collar -> chest -> belly -> jacket hem -> trouser leg -> shoe, 1.35 m/s) to his shoe. Below him a pool of up
    to 64 flattened puddle blobs (`blood_mm`, `pool_progress` grows linearly over 62 s from the ear shot -> radius
    1.8 m, blobs up to ~0.35 m radius, 15 cm thick, centered in front/right of his feet) spreads under him and never
    shrinks; it is what he slips on when the stumble starts (the stream stops when the falling animation bends the
    body; the pool stays full on the deck through stumble/lift/dead). Visible on the close-up feed (ear -> collar ->
    chest) and on the stage view (red line down the suit, pool under him). It no longer stops after 6 s or when the
    shooter dies. QA: `09c_song_late` (song_t >= 58) and `09d_song_end` (>= 74) show the pool, stream and wobble;
    `10_thanks`, `11_wave`, `12c_step1` show the full pool.
  - Blood-loss wobble (`_wobble_angles`/`_apply_sway`): after the ear shot `bleed_t` accumulates and `w =
    smoothstep(1.0, 50.0, bleed_t)` scales a sum of incommensurate slow sines on the root: pitch x ±0.058 rad, yaw y
    ±0.072 rad, side tilt z ±0.091 rad (~5 deg) at w = 1, so he gets progressively wobblier through the song, thanks
    and wave (ear-shot recoil is added on top for its first 0.7 s). His knees also buckle with the same `w`
    (`_knee_buckle`): both legs bend (half-bend `a = w * (0.14 + 0.26*(0.5+0.5*sin(1.15t+0.4)) + 0.22*max(0,
    sin(0.62t+1.3))^2)`, capped at 0.64 rad; thigh -a, shin +2a, foot -a keeps the soles flat) while the hips drop by
    `LEG_LEN*(1-cos a)` (0.8703; up to ~0.45 m) so he visibly crouches/dips as his legs give. AnimationPlayer runs
    `ANIMATION_CALLBACK_MODE_PROCESS_MANUAL` (poses change only on our own seek calls) so the knee poses can be added
    after each seek; the clips don't key the hips translation, so `_reset_hips` restores the base before
    stumble/death/restart. The flow beads are mapped through the bones' current global poses (`_suit_skin`) so the
    stream stays glued to the suit through the wobble, knee bend and hip drop; the close-up camera aims at the
    skinned head point. QA: `09e_knee_dip` (knee_a >= 0.44) shows the crouch.
  - Blood splash (`_spawn_splash`/`_splash_tick`, MultiMesh `splash_mm`, up to 140 droplets, gravity 9.8): in the
    stumble, 12 droplets kick up at each lurching step (tl 0.10, 0.52, 1.00) and 48 at the trip (`STUMBLE_TRIP_T`
    1.50, power 1.25) around his feet from the pool; droplets die when they land back on the deck. Palette matches the
    pool/stream (dark red).
- `thanks`: `thanks.wav` (XTTS Trump clone: "Make America great again and fuck the fake news!", 3.2 s) + `thanks` clip, mouth
  driven by an RMS envelope (`thanks_env.json` from `prep_anthem_audio.py`); face is a proud smirk on "Make America
  great again" and switches to a hard sneer/brow-down for "and fuck the fake news".
- `wave`: two waves with the right arm (5.46 s); the chopper (rear-facing, `rotation.y = PI + STUMBLE_YAW`) descends
  behind-right of Trump to hover 1.35 m above the deck at `CHOP_POS = (1.79, DECK + 1.35 - 0.07, 0.59)` while he
  waves (skids/wheels clear the deck).
- `stumble` (3.83 s clip, no glide/float): he turns ~18 deg to his right (`STUMBLE_YAW = -0.32`) and takes three
  lurching backward steps (root moves 1.35 m along the backward vector with a small body bob/roll; clip does right-left-
  right backward kicks with bent knees, arms flying up into a counter-rotating windmill, head/face panicked). At
  `t = 1.50` his heel catches: he tips backwards under gravity (`ang = -0.40 -> -1.50` with a `u^2.25` curve) and slides
  the last 0.50 m. Because the chopper hovers 1.35 m up, his falling back meets the raised cabin floor lip at ~t=2.10
  (`STUMBLE_CONTACT_T`; 50.7 deg back, crossing point = 1.65 m / tan 50.7 = 1.35 m) and his root rises from DECK to
  DECK + 1.35 over 2.10-2.38 while he lands supine on the cabin floor (feet local `z = -3.85`, head inside at local
  `+1.45`), bounces, legs kick, arms flop, feet/shoes stick out the doorway above the stage. He never passes under the
  3.97 m interior roof edge: the head only clears the door plane once tipped 18.1 deg (height 5.04 m, opening top
  CHOP_Y + 3.97 = 15.25 m vs head 15.14 m), and the old slice-through-the-hull was because the chopper sat on the
  deck with a 3 m roof (2026-12-17 user: "What if you have the chopper hover slightly over the platform? ... He
  doesn't have to go under it if it's not up a ton. It's just can't be higher than his fall trajectory").
- `lift`: 0.55 s beat showing only the feet, then the chopper rises (v = 1.5 + 5.2 t m/s) with Trump inside until it
  is 14 m above its hover point (well off the top of the screen) -> `m._finish(true)`.
- `dead` (fail): gunshot, head nodes hidden, Neck* blobs shown, gore burst (12 clouds / 44 chunks / 60 spray drops as
  3D meshes in the viewport with gravity and floor landing), `death` clip (body topples backward over 0.58 s from
  t > 0.10) -> after 2.9 s `m._finish(false)` ("KNOCKED OUT!" overlay). No chopper in this branch.

## Big-screen layout note
The hero's seat view (boss fight camera, row 17, 3 deg base tilt, 26 deg vfov) only sees the **bottom ~34 %** of the
giant screen by default (canvas y 236..360 of 640x360). The title card (`DONALD J. TRUMP` at y 176, `THE STAR-SPANGLED
BANNER` at y 222, centered around the full canvas centre y 180) is printed **once** there (it used to be drawn top
and again in the lower strip); it is seen when the player drags the view up (`02b_announce_up` QA shot, look 17 deg).
The lower strip (what the seat sees without looking up) carries only the countdown + `GET READY` during intro and
`LIVE TONIGHT` during announce (no repeated title); the close-up camera aims at head + 0.46 m so the face sits in the
lower part of the picture from the seats.

## Rebuilding the assets (pipeline)
**Shipped model since 2026-12-19 is v5 (not the steps 1-3 pipeline below).** `preview/trump_char/build_trump.py` no
longer builds the shipped model: the shipped `godot/hula/art/trump_anthem.glb` comes from the v5 sources in
`sandbox/trump_v5_backup` (not committed; `final/ship/trump_anthem.glb` is the shipped file, with `trump_v5_game`,
`_hair`, `_head`, `_mouth`, `_rig` next to it), built on the CC0 MakeHuman/MPFB2 base mesh and targets
(github.com/makehumancommunity/mpfb2, CC0 1.0). Steps 1-3 below document the old v2/v3 build only.

The old pipeline was:
1. `preview/trump_char/build_trump.py` -> aged 80-year-old, fat-gutted `trump_character.blend` (Blender 5.3 headless).
2. `blender --background --factory-startup --python tools/trump_anthem/bake_trump_anthem.py -- <trump_character.blend> <trump_anthem.glb> <anthem_face.json>`
   - smooth-shades the head (the base head mesh was flat-shaded -> 258k verts vs 65k!),
   - skinned blood/neck blobs, 26-shape face track JSON (24 fps dense rows), rig clips pushed to NLA tracks named
     `stand/sing/thanks/wave/stumble/death` (rig object + bones only, no shape-key action; `export_animation_mode="NLA_TRACKS"`,
     `export_morph_normal=False`, `export_optimize_animation_size=True`).
3. `python tools/trump_anthem/prune_trump_glb.py <trump_anthem.glb>` — drops the 26 never-driven shapes and every
   zero per-primitive target, splits each material primitive into its own mesh/node (names become
   `<object>_<prim>_<material>`, e.g. `head_0_skin`, `EarWound_0_anthem_blood_bright`), compacts the BIN.
   Then `python tools/trump_anthem/split_head_morphs.py <trump_anthem.glb>` — splits the big morph-targeted head
   skin into 32 vertex/triangle buckets (`head_0_skin_b1..b32`, K_BUCKETS=32 for the 2026-12-18 1M-tri model; was 12
   for the 511k model), each carrying only the ARKit shapes that actually move its vertices (static skull/hairline
   bucket 0 targets, mouth 8-9 shapes, eyes 3, brows 2-5, cheeks 2 ...). Same geometry/materials/skin; face keys
   unchanged, `_load_face` picks all 95 mesh nodes up by blend-shape name.
   **2026-12-18 v2 rebuild + v3 face pass (likeness + detail + 99-bone rig, 4 parallel agents):** target 300-500k
   tris with detail where the camera looks (the 1M densified experiment was discarded).
   - Face/hair (v3 final; v2 was reported worse in-game ? pale skin, gaunt folds, hooded eyes, invisible brows,
     receding "bald cap" hair ? and v3 re-opened the hair/skin/eyes/brows/folds while keeping the dense sculpt):
     head 78,792 faces / 158.4k tris (Catmull-Clark -> macro sculpt on dense mesh -> adaptive local refinement -> fine
     sculpt; target front profile, brow ridge, subtle lids/bags, longer nose with bulbous tip z 1.744 / y -0.159 +
     alar/slit nostrils, softened nasolabial/marionette/forehead/glabella/crow's-feet grooves, fuller cheeks/temples,
     thin-upper/fuller-lower lips neutral corners, 2 jowl pads/side + wider jaw, chin pad/double-chin wattle);
     7 head mats: warm tan skin `#D6986A`, ruddy `#CC8959`, crease `#C88C62`, shadow `#BF8766`, age `#C98E66`, lips
     `#BD8372`, mouth_inner; eyes open ~12 mm slit with 13 mm steel-blue iris `#467097` + limbal ring + catchlight;
     sandy-brown brows `#8E7A5C/#9C8763` (4,168 f, 156 tufts/side); full swept-back golden-blond hair (low hairline,
     covered temples/sides over ear tops, quiff top z 1.969 ?0.145 wide, 28,812 f / 57.5k tris, `#C8AD82/#DDD0AC/#A98F6A`
     coherent zones + locks/wisps/nape flip); lash lines scanned from eyelid margins; larger beveled teeth/tongue/bag.
   - Body/clothing (v2): open-front unbuttoned 2-button navy jacket (broad padded shoulders, low gut, hem z 0.775) with
     sculpted drape/fold field + seams + back vent + hem roll + pocket flaps + welt + 2 horn buttons/buttonholes + 4 cuff
     buttons/sleeve; same-cloth notch lapels; smooth shirt + snug spread collar; 88 mm deep-crimson tie `#B62B1F`
     (knot/dimple/folds/tip z 0.9165) + belt/buckle/loops; 18.8x11.2 mm waving flag pin; one-piece sleeve lofts +
     elbow/wrist folds + cuffs + cufflinks; full-cut creased trousers + `TrouserSeat`; cap-toe oxfords (sole/welt/heel/
     laces/eyelets, rough 0.19); tiny 0.224 hands kept per earlier user requirement (base hand subsurf dropped
     26.4k -> 13.2k tris).
   - Rig: **99 bones** (55 existing kept + 44 new deform: `spine.01`, `neck.01`, `belly`, `tie.knot`+`tie.01..03`,
     `lapel.L/R`, `hem.F/B.L/R`, `hair.quiff/side.L/R/back`, `jowl.L/R`, `cheek.L/R`, `eyelid.upper/lower.L/R`,
     `lip.upper/lower.L/R`, `mouth.corner.L/R`, `nose.tip`, `nostril.L/R`, `tongue.01/.02`, `ear.L/R`, `clavicle.L/R`,
     `upper_arm.twist.L/R`, `toe.L/R`). All 35 skinned meshes weighted by coordinate fields (`head_weight_field`,
     `hair_weight_field`, `cloth_weight_field`, ...) with v3 mask nudges (nose tip/nostrils/cheek/hair ellipsoids);
     4 influences max (1/64 quantised), 0 unweighted; blood-stream strip chest-locked. **Tie clip fix:** `Tie` and
     `TieKnot` use the same cloth field as the shirt/belly/jacket (not the tie chain) so the lower tie can never sink
     into the shirt when spine/chest/belly bend (`tie.knot`/`tie.01..03` stay in the skeleton/keyed but carry no
     weights). `tools/trump_anthem/verify_rig.py` audits the rig from a .blend.
   - `bake_trump_anthem.py`: split spine/neck bends, clavicle 38% shoulder lift + protraction, twist 40% elbow, toes
     counter-flex, spring secondary (lapels, hem panels, belly, jowls, hair, ears), face-bone keys (eyelids, lips,
     corners, cheeks, nose, tongue) + blinks/micro-saccades; salute/heart hand clearance fixed (3.8 cm / 5.0 cm);
     `anthem_face.json` byte-identical (SHA256 4A7B05A9...8F0A2).
   - Big screen quality: `screen_vp` 1280x720 with `size_2d_override` 640x360 (crisp title/clock/close-up canvas),
     `face_vp` 1024x576 (was 480x270); `boss_hall._screen_shader` cells 640x360 soft-edged (was 256x144 + 0.86 cell
     mask), faint scanlines, lighter beat pulse + vignette (0.26) ? removes the blocky LED look (boss fight screen
     shares the shader).
   - Tri budget: 367,467 GLB tris = head+face 158.4k + hair 57.5k + brows/lashes/eyes/teeth ~15k + body/clothes
     ~119k + hands 13.2k + blobs (~3.3k). Dossier/audit/refs in `<temp>/opencode/trump_v2/` (not committed).
4. Voices: `tools/trump_anthem/gen_voices.py` (XTTS-v2 in `tts_venv`, announcer + Trump thanks; a4 is "singing the
   Star-Spangled Banner!", existing wavs skipped) then `python tools/trump_anthem/prep_anthem_audio.py`
   (gaps/echo/EQ, thanks mouth envelope, copies song + gunshot). `python tools/trump_anthem/gen_prelude.py` writes
   the 14.4 s intro bed `prelude.wav`; `python tools/trump_anthem/gen_anthem_bed.py` writes the full-song
   instrumental `godot/hula/audio/anthem/anthem_bed.ogg`; `python tools/trump_anthem/gen_crowd.py` writes the
   cheer/boo crowd `godot/hula/audio/anthem/cheerboo.ogg` (both encode with ffmpeg libvorbis and need `--import`).
   Finally `python tools/trump_anthem/improve_anthem_song.py` tunes/polishes the copied `song.wav` in place (reads
   the raw `preview/trump_full_anthem.wav`), then run `godot --headless --path godot/hula --import`.
   Copy `trump_anthem.glb` -> `godot/hula/art/`, `anthem_face.json` -> `godot/hula/data/data_anthem_face.json`,
   `announce/thanks/song/gunshot/prelude.wav` -> `godot/hula/audio/anthem/`, run `godot --headless --path godot/hula --import`.

## Expressive singing performance (bake_trump_anthem.py sing clip, 2026-12-17)
The old sing clip was nearly a statue (0.016 rad spine sway, one arm in a static salute); the `sing` clip now uses
the whole rig in a phrase-by-phrase performance (research: 12 principles applied to singing, contrapposto/weight
shift, overlapping action, anticipation+settle, arm IK arcs, Blender quaternion `rest^-1 * world_axis * rest`):
- **Groove / lower body:** `gp = sin(2*pi*t/1.42)`, `bp = sin(2*pi*t/0.71 + 0.4)`; rhythmic knee bounce
  `ga = dm*(0.045 + 0.085*(0.5+0.5*sin(2*pi*t/1.42+0.25)) + 0.045*(0.5+0.5*sin(2*pi*t/0.71+0.9)))` (max ~0.175 rad,
  thigh -ga, shin +2ga, foot -ga keeps soles flat) with the rig dropped `-0.8703*(1-cos ga)` so feet stay planted;
  weight shift at the feet: rig x +-0.012*sin(2*pi*t/1.42+0.5), roll +-0.016, yaw +-0.022, pitch +-0.008.
- **Torso / shoulders / head:** spine pitch 0.020+0.018*sin(2*pi*t/3.3)+0.010*bp, roll 0.028*gp, twist
  0.030*sin(2*pi*t/4.1)+0.012*gp (dm = 0.35 during the angry interlude, plus +0.045 chest forward lean); chest follows
  with larger rolls/twists; shoulders ride the pulse +-0.022*(0.5+0.5*bp); neck pitch/roll/yaw; head groove nod
  ���0.036 + 0.022*phrase accent + 0.050 roll + 0.085 glance yaw (phase-lagged; research amplitudes 1.5-2x for the
  giant). The existing look-right + recoil keys stay on top.
- **Right-arm gestures** (IK hand targets + hand quaternion + finger sets; 0.5-0.65 s ramps, one readable pose per
  lyric phrase, relaxed arm sway in between): hand on heart for "Oh say can you see" (0.20-4.50), open presenting
  palm "by the dawn's early light" (4.80-8.75), heart "What so proudly" (9.0-13.0), salute "at the twilight's last
  gleaming" (13.15-17.82), ear-shot look-right + middle-finger flip toward his right (17.88-22.04), salute "Whose
  broad stripes" (22.35-26.45), fist pump "through the perilous fight" (26.55-30.80), hand on heart "O'er the
  ramparts" (30.90-35.0), open arm/hand "gallantly streaming" (35.15-39.35, with left arm open), fist pump "rockets'
  red glare" (39.55-43.95, left hand on hip), open arm "bombs bursting in air" (43.95-48.05), hand on heart "Gave
  proof through the night" (48.20-52.45), right arm raised high "that our flag was still there" (52.55-56.75), heart
  "Oh say does that star-spangled" (56.95-61.25), raised waving arm "banner yet wave" (61.42-66.65, +-0.08 side
  swing), both arms open "O'er the land of the free" (66.85-69.90), both arms raised high "home of the brave"
  (69.98-78.15, +0.022 breathing lift). Finger sets: straight/open `SALUTE_FING`, all-curl `FIST_FING`, `FLIP_FING`.
- New poses: heart wrist (0.030,-0.235,1.410), palm back, fingers up; open +-0.56,-0.27,1.68 palm up; fist
  (-0.400,-0.240,1.730); high +-(0.500,-0.170,1.900); left hip (0.360,-0.100,1.150), fingers down/forward.
- Rebuilt GLB 19,870,416 B (+0.79 MB, animation data only; face JSON byte-identical, 55 joints); bake 232 s. QA now
  saves 18 singing-stage frames (`03_sing`, `03a_sing_heart` ... `03q_sing_high3`): all gestures, two-arm poses and
  the knee-bent groove verified in rev24 contact sheets.

## Vocal improvement (`improve_anthem_song.py`, 2026-12-17)
`python tools/trump_anthem/improve_anthem_song.py` reads `preview/trump_full_anthem.wav` and writes
`godot/hula/audio/anthem/song.wav` (24 kHz mono, same 3,779,494 bytes / 78.74 s; run `--import` after):
- **Pitch stabilization** (WORLD harvest/cheaptrick/d4c, 5 ms; only the 8 sung line windows are resynthesised and
  crossfaded; the ear gunshot, tinnitus ring and spoken "Fuck you! You missed!" stay sample-identical): each note's
  pitch error vs the scored note is measured in its middle 8-82% (`full_target` notes are embedded). Stable notes
  (IQR < 130 c, |median| <= 100 c) get a constant correction `-0.88*line_bias - 0.80*(median - line_bias)` (clamp
  +-110 c) so their vibrato is kept; moderately wobbly notes get a center shift + 40% squeeze toward the score;
  extreme runs/wobbles get 80% squeeze toward the score. Corrections are smoothed (30/24 ms) and the resynthesised
  line is RMS-matched to the raw line (+1.04).
- **Tone chain** (sung line windows only; outside events sample-identical): 72 Hz high-pass, -3.0 dB @ 300 Hz Q 0.9
  (mud), +2.5 dB @ 1.6 kHz Q 1.1, +5.2 dB @ 3.1 kHz Q 1.0 (presence), +4.5 dB high shelf @ 5.6 kHz (air), dynamic
  de-esser on 5.5 kHz+ (threshold -31 dB, up to 6 dB, mean 0.4 dB), gentle 2.1:1 compressor (threshold -15 dB, 6 dB
  knee, 8/130 ms, mean -3.3 dB) on the sung lines only; sung-line RMS matched back to raw (0.278), soft-knee limiter
  under 0.95.
- Measured on the vocal: note-median pitch error |median| 17.8 c -> 6.4 c, p90 57.8 c -> 35.2 c, notes within 25 c
  61% -> 84.8%, within 50 c 84.8% -> 92.4% (21 of 105 notes had wobbly runs tamed); spectral balance (20-80 / 80-200
  / 200-500 / 500-1k / 1-2k / 2-4k / 4-8k / 8-12k dB rel): old -43.5/-8.8/-3.0/-5.1/-17.1/-21.8/-22.8/-31.1 ->
  new -40.3/-10.0/-3.7/-4.7/-13.1/-14.7/-17.6/-29.1. The 49 (C#3) notes in L1_2/L3_2/L6_2 are the score's chromatic
  passing tones, not mistakes.

## Audio buses + PA mix fix (sound.gd + anthem.gd, 2026-12-17)
Wren's merged boss-song mix in `sound.gd` put aggressive dynamics on the shared Music/Vox buses. Godot 4.6.3's
`AudioEffectCompressor` uses a peak detector with a hidden x2.081 scale (`overdb = 2.081*linear_to_db(peak/threshold)`,
`gr = -overdb*(ratio-1)/ratio`), so `ratio 3` acts like 5.16:1: the Vox compressor (threshold -22, ratio 3) crushed the
announcer/song by ~22-25 dB, and the Music compressor (threshold -20, ratio 2 -> 3.08) crushed anything music-like by
~14-17 dB. Sidechain ducking and the 2/4 kHz carve made it worse.
Fix: `sound.gd _buses()` adds two clean buses `AnthemVox` and `AnthemMusic` (send Master, no effects; `set_volumes`
follows the music slider with `vol_music*0.7`, -5.04 dB at 8). `anthem.gd _setup_audio` routes: `song_p` AnthemVox
-4.0 dB, `ann_p` AnthemVox -3.0, `thanks_p` AnthemVox -3.0, `crowd_p` AnthemVox -1.5, `anthem_bed_p` AnthemMusic -3.0;
`prelude` (`bed_p`) not played (-60/stopped). Master limiter stays +6 dB pre-gain / -1 dB ceiling.
Movie validation (`anthem_movie6/fail.avi` -> audio_dec.wav): intro 0.5-4.5 s RMS 0.000; announce A (5.5-8.5) RMS
0.169 peak 0.780 hi-band -18.8 dB zcr 0.088; announce B (9.5-13.5) RMS 0.192 peak 0.872 hi -16.7 (no white-noise
static); sing early/mid/late RMS 0.213/0.204/0.152 peaks 0.843/0.885/0.822; 0 samples hit the 0.885 ceiling; song
waveform correlation 0.936 (rms ratio 1.00) at 20-26 s; bed present at raw -9.8 dB under the vocal (regression
corr 0.991, residual 0.132). Final dead-ending video: https://files.catbox.moe/voq6jj.mp4 (0:47, 24 MB).

## Render speed (2026-12-17)
- The QA 140 fps is headroom, not a requirement for rendering (100 fps would be plenty; Movie Maker itself only
  captures ~27 fps at fixed 30 fps). Do not chase 140 for renders.
- Movie Maker: add `--disable-vsync`; full 46.97 s / 1409-frame dead render recorded in 51 s wall (90% real-time)
  vs 52-54 s earlier; the remaining floor is MovieWriter's per-frame capture/JPEG (~28 ms/frame), close to real-time.
- The big waste was the final ffmpeg encode: `libx264 -preset medium -crf 18` took **71.1 s** for the 47 s clip;
  `-preset veryfast -crf 17` took **8.4 s** at slightly higher CRF quality (24.1 MB vs 22.8 MB). Total end-to-end
  drops from ~130 s to ~60 s with no visible quality loss. Command:
  `godot --path godot/hula --write-movie q/fail.avi --fixed-fps 30 --disable-vsync -- q/qa_fail 0 anthem fail 1.0`
  then `ffmpeg -i q/fail.avi -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -ar 48000
  -movflags +faststart q/out.mp4`.
- Wrapper (2026-12-17): `python tools/render_anthem.py fail` (or `kill`) runs both steps with those defaults
  (`--preset veryfast --crf 17 --disable-vsync`) and writes `preview/anthem_<mode>.mp4`; `--preset` / `--crf` can
  override (the old medium preset is no longer the default anywhere).
- Further speed pass (same day), 47 s dead clip:
  - Movie Maker frame count is the only big lever (30 fps floor is 47 s real-time and it captures ~27-28 fps).
    `--fps 24` renders 1127 frames instead of 1409: end-to-end **51.8 s** (Godot 44.8 s + ffmpeg 7.0 s,
    22.0 MB MP4, 24 fps, 46.96 s, 1544x720). `--fps 15` is 36.1 s (Godot 31.4 s + 4.7 s, 17.8 MB, 706 frames)
    for rough previews. `--fps 30` stays available and is still ~60 s. Default is now **24 fps**; 24 fps audio RMS
    (announce/sing/dead segments) is identical to the 30 fps render (same synced mix).
  - MJPEG `editor/movie_writer/video_quality=0.5` gave no render speedup (51.6 s / 94.1 MB AVI vs 51.0 s /
    131.4 MB at 0.75), so JPEG quality is not the bottleneck; left at default.
  - ffmpeg alternatives measured on the same input: at 30 fps `superfast crf18` 6.3 s/39 MB, `ultrafast crf18`
    4.5 s/73 MB, `ultrafast crf20` 4.5 s/62 MB, remux copy 0.9 s/117 MB; hardware `h264_amf` 7.2 s, `h264_mf`
    6.1 s, `h264_qsv` unsupported. At 24 fps `ultrafast crf18` 3.7 s/63 MB and `ultrafast crf20` 3.6 s/54 MB vs
    `veryfast crf17` 7.0 s/22 MB. Keep `veryfast crf17` as default (small upload); `--preset ultrafast` gets ~48 s
    local render at ~3x file size. Not worth switching to hardware/newer presets.

  - **Movie Maker internals (same day):** its bundled scalar libjpeg-turbo is built with WITH_SIMD disabled
    (Godot 4.6.3 through 4.8/master): MJPEG costs 11-13 ms RGB / 14-17 ms RGBA per 1544x720 frame, plus a synchronous
    glGetTexImage readback. Only 3 built-in writers exist (.avi MJPEG, .ogv Theora, .png+WAV); OGV full
    render took 54.4 s / 40 MB (worse quality than H.264; not browser-playable), PNG ~2 min; no newer engine version
    changed MovieWriter. Hardware h264_amf works but is not a win (see below).

## Fast raw-pipe renderer (default `tools/render_anthem.py`, 2026-12-17)
- `python tools/render_anthem.py fail` (or `kill`) defaults to `--method raw`: **19.7 s total** for the 47 s dead
  clip (was 51.8 s at 24 fps; 15.9 MB, 1127 frames, 46.958 s, 1544x720, H.264 veryfast/crf17 + AAC 192k) and
  **45.0 s** for the 112 s kill ending (2676 frames, 111.5 s; 42.7 MB; old MovieMaker path is ~2 min).
  `--method movie` keeps the old single-project MovieMaker AVI + ffmpeg route (~52 s fail).
- Two parallel Godot passes in temp project copies (assets junctioned; `project.godot` window override changed):
  1. **Video pass:** runs uncapped under `--fixed-fps 24 --disable-vsync`; temp autoload `_anthem_raw_recorder.gd`
     connects `RenderingServer.frame_post_draw`, reads the 1544x720 RGBA8 viewport (`get_image`/`get_data`) and
     writes raw RGBA frames into a **blocking** `OS.execute_with_pipe("ffmpeg", ...)` (`-f rawvideo -pix_fmt rgba
     -r 24 -i pipe:0 -c:v libx264 -preset veryfast -crf 17 -pix_fmt yuv420p`). Non-blocking pipes silently drop
     frames (use `blocking=true`, wait for ffmpeg exit). Bypasses MovieWriter JPEG and the MJPEG intermediate.
     On exit waits for ffmpeg, writes `raw_status.json`; wrapper verifies exit/frame count and muxes `-c:v copy`
     + AAC 192k (`-shortest -movflags +faststart`). Video pass 18.7 s fail / 42.9 s kill; mux adds 1.0/2.1 s.
  2. **Audio pass:** same QA run with Movie Maker in a 193x90 temp copy as a frame-locked 48 kHz stereo PCM
     recorder; its video is discarded. Runs with `ANTHEM_AUDIO_ONLY=1` + `ANTHEM_SKIP_HERO=1`, so it skips 3D/
     SubViewport drawing and unused menu/hero/cutscene loading while keeping all audio/timers/state: **3.8 s solo**
     (was 16.8 s; QA loop 1.8 s vs 10.0 s), hidden behind the video pass.
- GDScript changes (same day; env-gated so normal play is untouched):
  - `boss_hall.gd` `tick(t)` uses `var now := t` instead of `Time.get_ticks_msec() * 0.001`, so hover/moving lights
    follow game time and fast offline renders match real-time motion (`hall.tick` already receives `t`/`hall_t`;
    previously lights ran ~2x fast in the raw pass).
  - `shotter.gd` `_anthem_run` honors `ANTHEM_QA_STILLS=0` (skips the three `save_png` stills, keeping QA state/
    flags/prints; saves ~2.1 s solo video capture) and `ANTHEM_AUDIO_ONLY=1` (hides main, disables root 3D and all
    SubViewports).
  - `main.gd` honors `ANTHEM_SKIP_HERO=1` (set for both passes): skips loading `hero3d`, the 37 ship webp menu frames
    and `cutscene`, which the first-person anthem never draws (hero3d was already disabled in `_process`; ~4.5 s
    startup saved). `audio_only` also sets `visible=false`, skips `queue_redraw()`, and keeps two `randf_range(-1,1)`
    draws per frame so the skipped `_draw` shake RNG still gives identical SFX pitch randomization. `hero3d` guards
    cover `start_run`, `_process` and `_finish`.
  - `anthem.gd` honors `ANTHEM_AUDIO_ONLY=1`: disables `vp`/`screen_vp`/`face_vp` SubViewports; skips `_set_clip` and
    all `ap.seek`, `_apply_sway`, `_apply_face`, `_update_face_cam`, `_splash_tick`, `_gore_tick`, `_chopper_tick`,
    `screen_draw.queue_redraw`, `_spawn_gore` and `_update_blood_mm`; replaces `hall.tick` with
    `hall.hover = 0.12 * sin(hall_t * TAU / 4.6)` for `_fp_cam`. Keeps `_resize`, `_fp_cam`, all timers/modes/audio
    players/ear/kill logic, flow-bead RNG draws, `_spawn_splash` RNG calls and chopper y in wave/lift.
  - Wrapper sets these env vars (and still temp-patches older source copies if the old markers exist).
- Validation: audio-only PCM is **bit-identical** to the old fully-drawn pass (2,254,000 stereo 48 kHz s16 samples,
  max abs diff 0, SHA-256 prefix `85ab475a86a826ab`, peak 29205), and matches the old AVI audio at 1.0000
  correlation / 0 ms lag. Deterministic patched raw vs MovieMaker 200-frame check: frames align 1:1, MAD ~1.96-2.08
  / PSNR 36.1-36.8 dB (raw is the cleaner source; difference is MJPEG loss). Normal headless smoke exit 0.
- Other research/options:
  - `--headless --write-movie` crashes in the engine (`texture_2d_get` returns null main viewport; MovieWriter calls
    `get_size` without a null check before audio mix); GDScript exposes no AudioServer offline mix call. An exact
    offline Godot event-mixer prototype was bit-exact for fail in 2-3 s (kill 3.9 s) but needs event logging and
    duplicates bus/mixer logic; unnecessary now that the audio pass is 3.8 s and hidden.
  - CPU affinity/priority tests gave no reliable win (best `audio_high` 27.0 vs 27.25 s baseline noise; pinning
    audio to one core or video+ffmpeg to two hurt); x264 thread caps shift the bottleneck to encode. The video
    capture/x264 pass is now the bound.
  - `--method raw --speed 2.0` was tested: 17.2 s / 564 frames / 23.5 s clip, but `qa_speed` scales only simulation
    dt, not AudioStreamPlayer playback (song/announcer cut/mismatch), and slowing 2x at 24 fps leaves 12 unique fps
    (choppy unless optical-flow interpolated); not used for final renders.
  - AMD `h264_amf` raw pipe + audio pass parallel was 25.8 s vs 27.8 s x264 at 20.6 MB vs 15.9 MB (SSIM 0.9936);
    OBS 26.1 lacks OpenGL game capture/per-app audio; ffmpeg `ddagrab`/`gfxcapture` blank or denied on the GL window;
    external capture is real-time >=47 s; no compiler installed for a GDExtension MovieWriter. Keep x264
    veryfast/crf17 as default.
- Codec/encoder speed at equal quality (2026-12-17; same-quality faster output): H.264 stays best.
  10 s MJPEG-source segment: x264 veryfast/crf17 1.30 s, 3.26 MB, SSIM 0.99544 / PSNR 45.95; x264 superfast/crf21
  0.98 s, 4.33 MB, SSIM 0.99543 / PSNR 46.79; ultrafast/crf21 0.71 s, 9.52 MB, SSIM 0.99578 / PSNR 49.82.
  SVT-AV1 p8/crf30 6.16 s, 2.57 MB, 0.99389/45.47; fast presets p12/13 ~1.9 s, PSNR 43.2-43.7; VP9 cpu-used4/crf32
  12.03 s, 0.99260/45.22; x265 veryfast/crf24 6.02 s, 0.99099/43.30. AMD AMF raw-pipe parallel fail: h264_amf
  qp18/20 25.71 s / 24.5 MB (vs 27.3 s / 15.9 MB x264; SSIM vs x264 ref 0.99430, PSNR 46.13); h264_amf qp20/22
  25.78 s / 20.6 MB; hevc_amf qp18/20 hvc1 25.65 s / 28.1 MB (SSIM 0.99357, PSNR 46.13; browser/HEVC compat worse);
  AV1 AMF unsupported on RX 580. Full pipeline superfast/crf21 = 27.2 s / 20.8 MB (audio pass 26.2 s was the old
  bottleneck; video 23.7 s). No codec switch: keep H.264 x264 veryfast/crf17.

- **Video-pass floor profiling (2026-12-17):** with `ANTHEM_SKIP_HERO=1` and no capture, the fail run takes 8.17 s
  wall (QA loop 6.0 s, ~188 fps). Adding only `get_viewport().get_texture().get_image()` per frame raises it to
  14.45 s wall (QA loop 12.3 s) ? synchronous GL readback costs **~6.3 s (~5.6 ms/frame)**, the largest single
  cost. `get_data` + blocking pipe to an ffmpeg null sink: 15.79 s wall (pipe/copy ~1.3 s more). Current x264
  veryfast/crf17 raw-pipe video pass solo: **17.23 s** (14.91 MB video; encode adds ~1.4 s). Hardware
  `h264_amf` high_quality qp18/20 solo: **16.15 s** / 24.89 MB (+67% size; SSIM 0.9942 vs x264 ref), ~1.1 s saved.
  x264 superfast/crf21 full parallel run: 18.7 s total / 20.75 MB vs 19.7 s / 15.9 MB default (same measured
  SSIM/PSNR, +30% size), so ~1 s is available at a size cost. Vulkan Forward-Mobile readback is much slower
  (32.4 s wall, QA loop 28.6 s); audio-process below-normal priority gave no gain (19.6 vs 19.7 s). No large
  app-code speedup remains: past this needs engine-level async PBO/zero-copy capture (native build) or a
  resolution/frame-rate/quality tradeoff.

## Performance (why the GLB looks like this)
Godot's GL Compatibility renderer walks every morph target of a surface in the vertex shader, and skinning cost scales
with vertex count (bank S080). With the first animated export (flat-shaded head, 52 shapes x 5 primitives) singing ran
at **9 fps** on the RX 580 / i5-3570K QA machine while `announce` ran at 24. Isolated by hiding nodes: hall+all else
~590 fps, body+hair (head hidden) ~217 fps, head visible with frozen pose ~20 fps. Fixes: smooth shading of the head,
26 driven shapes only, per-primitive pruning + splitting, and face weights driven from JSON in GDScript instead of GLB
morph tracks. Result (QA, vsync off): intro/announce 80-88 fps, singing 39-52 fps, thanks/wave/stumble/lift 51-82 fps;
full real-time run 108 s wall. `face_vp` is 480x270 and only renders during sing/thanks/wave; viewport MSAA is off.

## Performance (2026-12-18 v2/v3, 367k tris / 99 bones)
QA vsync-off on the RX 580 box, quiet machine, windowed `anthem fail 2.0 1.6`:
- baseline 511k / 55 bones: intro/announce 540-565 fps (body static), singing 145-159 fps.
- v2 365k / 99 bones: intro/announce 342-359 fps, singing 111-137 fps, dead 127 fps.
  Attribution: with Trump hidden the hall/world runs 526-553 fps; hiding the head* meshes gives intro ~370 /
  sing ~300; `noface` (skip close-up viewport) gives sing 133-155 -> the 480x270 close-up pass costs ~30-40% of
  singing fps. `AnimationPlayer.seek(..., true)` on the 99-bone / 297-track rig costs ~2.5 ms per call: this made
  the intro 160 fps once the 2 s `stand` idle loop was played every frame, so the idle is sampled at ~12 Hz
  (`_idle_seek_t`, `anthem.gd`) -> intro 342-359 fps; singing still seeks every frame. Morph work: head skin
  3.24M -> 302k after K=32 split; `split_head_morphs.py` MIN_WORK 300000 -> 3000 + adaptive K (`nv // 90`, min 3)
  splits all head material prims (crease 253k -> 29k, mouth_inner 78k -> 51k, lips 49k -> 38k, ruddy 442k -> 37k,
  age_spot 31k -> 2k, shadow 17k -> 0.6k), total 768,601 -> 459,805; 140 -> 232 meshes (draw-call cost ~= morph
  saving, fps neutral; kept for lower vertex work).

v3 final (367,467 tris, 230 meshes incl. split head materials, 1024x576 face feed + 1280x720 screen canvas,
tie cloth-field fix): intro ~322 fps, singing 85-113 fps, dead ~105 fps (vs baseline 511k 540-565 / 145-159;
v2 365k 342-359 / 111-137 before the big-screen upgrade). The higher-res close-up feed + 230 draw calls cost
~20-25% of singing fps; all still comfortably above 60.
## Framerate (2026-12-16: why it was bad, and the split fix)
The 160-bone rig logged at startup is `scripts/hero3d.gd`'s `art/character_skinned.glb`; the hero is NOT rendered in
first person (`main.gd` sets `hero3d.vp UPDATE_DISABLED` when `boss.first_person`). Trump's own GLB has **55 skin
joints** (30 of them fingers) and 245k verts. In GL Compatibility the cost is not triangles or bones but the vertex
shader: it evaluated all 26 ARKit morph targets on every vertex of the 59,787-vert head skin each frame (1.55M
morph evaluations even though 32k skull/hairline verts never move and most face verts only use 2-9 targets), on top of
skinning 245k verts and 63 draw calls. Measured QA vsync-off before the split: all Trump hidden ~600 fps, head hidden
~220 fps, hair hidden or face viewport off (noface) or animation frozen (noap) no change, full singing 50-56 fps.
After `split_head_morphs.py`: singing 136-147 fps, intro/announce 153-173 fps, thanks/wave/stumble 128-142 fps (3x).

## Known limits / next steps
- The push of the code+asset commits to `godot` (which builds the APK / publishes to the phone) waits for the user's
  go-ahead; only docs/tools commits were pushed (no build triggered).
- The announcer uses the local XTTS-v2 speech model (no separate "Vox" checkpoint exists in the workspace); the
  announcer line and the thanks line have not been auditioned by ear yet.
- The level stops at the helicopter exit (`_finish(true)`); merging it into the boss fight would start `a3_4`'s boss
  song there instead.
- Shooter hunt: `find_t` timeout is 12 s from the ear shot (song_t ~29.44 s); the song is not paused during the hunt
  (2026-12-16 user: "when it says find the shooter Donald Trump doesn't continue singing. He should be singing the
  entirety of the national anthem"). The earlier guidance arrow/ring, scope glint and fixed aisle seat were removed
  (2026-12-17 user: "the shooters location is random and you shouldn't get a marker showing you exactly where he is.
  You should not be able to even see him until after the ear is shot. The location of him should be different every
  time and can be anywhere in the crowd"). QA `04c_look_flip` captures the look-right + middle finger; `06_shooter`
  shows the random seat with no marker.
- 2026-12-16 second feedback pass: clock-face timer without clicks; sign/title/announcer say Star-Spangled Banner;
  quiet prelude bed under timer/announcer; boss follow spots + cone shafts off so the light behind Trump is not blown
  out; new stumble/backward-fall clip + helicopter (user: "what kind of plane is that? I feel like you need plane
  references", "Use a helicopter").

## v6 GLB: 71c5966 face/hair regression rolled back on the audit mesh (2026-12-25)
User: "The trump 3d model got worse" -> "Roll it back and apply proper fixes". `71c5966` had replaced the MakeHuman
vertex-colour face paint (`COLOR_0` on head/brow/eye) with a flat procedural #D49B7A albedo + ORM, darkened `brow`
to `[0.46,0.35,0.19]`, switched `hair_cards` from `BLEND` to `MASK 0.36` (fuzzy fringe over the forehead) and painted
a blonde sideburn fade onto the skin texture. In-engine Godot 4.6.3 captures on the giant screen showed the flat
mottled orange face, thick greenish brows and stiff fringe against the natural v5 face.

`tools/trump_anthem/restore_v5_look.py OLD.glb NEW.glb OUT.glb` builds the shipped `godot/hula/art/trump_anthem.glb`
from `6e971f0` (v5 look) and `71c5966` (audit mesh):
- transfers v5 `COLOR_0` onto the welded `head_face` / `head_static` / brow / eye primitives by nearest vertex
  (head_face max 0.17 mm; decimated static mean 0.014 mm, max 4.4 mm)
- drops the head albedo/ORM maps and restores `head_skin` white / 0.65; `brow` white / 0.70 / doubleSided
- `hair_cards` back to `BLEND` with the v5 hair texture; `hair_under` v5 colour / 0.72 / doubleSided
- keeps the audit mesh (57 meshes, welded head, 26 morph keys, sparse morph targets), tie spring skinning, jaw/brow
  animation, quaternion fixes, suit/tie PBR maps, smoothed weights and perf trims
- drops the 2 head images, compacts the buffer (remapping sparse morph bufferViews) and declares `extensionsUsed`

Result: 23.37 MB GLB. Compare stills: `preview/trump_compare/{v5,audit71c,v6}_ingame_{sing,heart}.png`.
Rebuild:
`git show 6e971f0:godot/hula/art/trump_anthem.glb > v5.glb`, `git show 71c5966:godot/hula/art/trump_anthem.glb > a.glb`,
`python tools/trump_anthem/restore_v5_look.py v5.glb a.glb godot/hula/art/trump_anthem.glb`.
