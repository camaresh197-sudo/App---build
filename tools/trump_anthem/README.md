# Trump anthem pre-boss test level (2026-12-16, Greg)

A level before the Jeff & Patrick boss fight (`a3_4`), reusing the boss fight's hall, floating stage and giant screen
(`scripts/boss_hall.gd`, unchanged) with Trump singing the national anthem on the platform. No transition into the
boss song yet: the level ends when the helicopter disappears (survive branch) or when Trump is shot in the face.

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
- `godot/hula/art/trump_anthem.glb` — 18.45 MB after `prune_trump_glb.py` (63 meshes, split primitives, 26 kept ARKit
  shape keys on the head primitives, 55-bone rig, 6 clips: `stand`, `sing` 78.83 s, `thanks`, `wave` 5.46 s,
  `stumble` 3.83 s, `death` 2.79 s). Skinned ear/neck blobs: `EarWound`, `EarClot`, `EarStreak1..4`,
  `EarSuitStain(2)` (head bone; hidden until the ear shot) and `NeckStump`, `NeckCore`, `NeckChunk_0..5` (chest bone;
  shown only on the face shot). No morph-weight tracks in the GLB.
- `godot/hula/data/data_anthem_face.json` — 303 KB face animation: per clip, 24 fps dense rows of 26 blend-shape weights
  (mouth visemes + jawOpen, brows, eye squints/blinks, cheek squints, nose sneer, smile/frown), applied in
  `anthem.gd _apply_face` only when a weight changes by > 0.003.
- `godot/hula/audio/anthem/{announce,thanks,song,gunshot,prelude}.wav` — 24 kHz mono. `prelude.wav` (14.4 s) is a
  synthesized instrumental of the anthem's opening phrases played under the timer + announcer (now at -2 dB, was
  inaudible at -13 dB); stopped when Trump starts singing.
- `godot/hula/audio/anthem/anthem_bed.ogg` — full 78.74 s instrumental of the Star-Spangled Banner (44.1 kHz stereo
  OGG, 0.61 MB) built from the sung take's own target note pitches/timings (`tools/trump_anthem/gen_anthem_bed.py`):
  music-box/flute lead + celesta octave, warm detuned string pad chords, upright bass, soft 3/4 march snare +
  bass drum, cymbal swells into the resumed phrases. Plays under Trump's singing, cuts at the ear gunshot (17.43 s)
  and comes back with a swell on "Whose broad stripes" (22.06 s), like the song's interlude.
- `godot/hula/audio/anthem/cheerboo.ogg` — 9.6 s stereo arena crowd for the introduction (`gen_crowd.py`):
  murmur bed, 46 cheering vowel voices ("yeah/whoo") + 5 finger whistles + ~520 claps, 39 low booing voices
  ("booo", falling male f0) + rumble; the swell starts at 4.0-4.6 s right on "Donald Trump!" and fades before the
  song starts.
- `godot/hula/scripts/chopper.gd` — the helicopter, built at runtime from primitives plus a lofted, open-rear
  fuselage. Reference: Sikorsky VH-3D Sea King "White Top" Marine One (white upper hull, dark green lower, gold
  cheatline, boat-hull nose, 5-blade main rotor with yellow tips, swept tail pylon with 5-blade tail rotor on the
  starboard side the audience sees, wheeled sponsons) crossed with a CH-53-style rear cargo cabin. Local axes: +Z
  nose, +X port, origin at cabin floor centre, rear opening at z=-2.2, hull roof 4.1 m (interior top ~3.97 m), dark
  cabin interior with ceiling/amber strips and a bench. Children `Rotor` (spins around Y) and `TailRotor` (spins
  around X). In the anthem level it hovers 1.35 m above the deck (see stumble).

## Flow (constants at the top of `anthem.gd`)
- `intro` 5.0 s: big screen shows the single centered title card `DONALD TRUMP` / `THE STAR-SPANGLED BANNER` and,
  in the lower strip, `GET READY` + the red seven-segment digital clock readout `0:05` .. `0:00`
  (`ScreenDraw._clock`/`_seg7`, blinking colon) over the 5 s (`T_INTRO`) with no ticking sfx (user: "a digital clock
  not a real clock lol"); `prelude.wav` plays (-2 dB, clearly audible).
- `announce`: `announce.wav` (9.51 s XTTS announcer, 4 phrases + PA slap echo; last phrase "singing the
  Star-Spangled Banner!"). The same single title card stays centered on the big screen (not repeated in the lower
  strip: only `LIVE TONIGHT` there); `cheerboo.ogg` starts with the announcer and swells into combined cheering and
  booing on "Donald Trump!" (4.0-4.6 s), fading out before the song. Prelude continues at -2 dB until the song begins.
- `sing`: `song.wav` = full 78.74 s SoulX anthem render (`preview/trump_full_anthem.wav`, already contains the ear
  gunshot at 17.443 s and the "Fuck you! You missed!" interlude), improved by `improve_anthem_song.py` (see Vocal
  improvement below), + `anthem_bed.ogg` (the national anthem played as a full instrumental behind his singing, 0 dB,
  cuts at the gunshot and resumes with the song's L3 at 22.06 s).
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
giant screen by default (canvas y 236..360 of 640x360). The title card (`DONALD TRUMP` at y 176, `THE STAR-SPANGLED
BANNER` at y 222, centered around the full canvas centre y 180) is printed **once** there (it used to be drawn top
and again in the lower strip); it is seen when the player drags the view up (`02b_announce_up` QA shot, look 17 deg).
The lower strip (what the seat sees without looking up) carries only the countdown + `GET READY` during intro and
`LIVE TONIGHT` during announce (no repeated title); the close-up camera aims at head + 0.46 m so the face sits in the
lower part of the picture from the seats.

## Rebuilding the assets (pipeline)
1. `preview/trump_char/build_trump.py` -> aged 80-year-old, fat-gutted `trump_character.blend` (Blender 5.3 headless).
2. `blender --background --factory-startup --python tools/trump_anthem/bake_trump_anthem.py -- <trump_character.blend> <trump_anthem.glb> <anthem_face.json>`
   - smooth-shades the head (the base head mesh was flat-shaded -> 258k verts vs 65k!),
   - skinned blood/neck blobs, 26-shape face track JSON (24 fps dense rows), rig clips pushed to NLA tracks named
     `stand/sing/thanks/wave/stumble/death` (rig object + bones only, no shape-key action; `export_animation_mode="NLA_TRACKS"`,
     `export_morph_normal=False`, `export_optimize_animation_size=True`).
3. `python tools/trump_anthem/prune_trump_glb.py <trump_anthem.glb>` — drops the 26 never-driven shapes and every
   zero per-primitive target, splits each material primitive into its own mesh/node (names become
   `<object>_<prim>_<material>`, e.g. `head_0_skin`, `EarWound_0_anthem_blood_bright`), compacts the BIN.
   3.52M -> 1.68M shape-vertex work; 18.45 MB.
   Then `python tools/trump_anthem/split_head_morphs.py <trump_anthem.glb>` — splits the 59,787-vert `head_0_skin`
   surface into 13 vertex/triangle buckets (`head_0_skin_b1..b12`), each carrying only the ARKit shapes that actually
   move its vertices: static skull/hairline 32k verts with 0 targets, mouth 8-9 shapes, eyes 3, brows 2-5, cheeks 2 ...
   (1.55M -> 212k morph vertex evaluations, 7.3x less; GLB 19.59 MB; face keys unchanged, `_load_face` picks all 75
   mesh nodes up by blend-shape name).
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

## Performance (why the GLB looks like this)
Godot's GL Compatibility renderer walks every morph target of a surface in the vertex shader, and skinning cost scales
with vertex count (bank S080). With the first animated export (flat-shaded head, 52 shapes x 5 primitives) singing ran
at **9 fps** on the RX 580 / i5-3570K QA machine while `announce` ran at 24. Isolated by hiding nodes: hall+all else
~590 fps, body+hair (head hidden) ~217 fps, head visible with frozen pose ~20 fps. Fixes: smooth shading of the head,
26 driven shapes only, per-primitive pruning + splitting, and face weights driven from JSON in GDScript instead of GLB
morph tracks. Result (QA, vsync off): intro/announce 80-88 fps, singing 39-52 fps, thanks/wave/stumble/lift 51-82 fps;
full real-time run 108 s wall. `face_vp` is 480x270 and only renders during sing/thanks/wave; viewport MSAA is off.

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
