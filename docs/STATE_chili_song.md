# STATE: "Chili Dogs" techno song (design, 2026-12-23)
- Ask: "This will be a techno upbeat song. This is close to how chili dogs should be said. Here are the current lyrics. Come up with the beat and instruments"
- Ref clip: `%TEMP%\opencode\uploads\...\chili dogs .mp3` = 9.6 s spoken "chili dogs" x many, ~239 Hz voice; decode w/ librosa (mp3 tail garbage; faster_whisper decoder broken on this PC). Treated as pronunciation stamp only (short chi-li, stressed DOGS).
- Decided: 140 BPM, 4/4, G minor; chords Gm-Eb-Bb-F (chorus/verse groove), breakdown pad Gm-Eb-Cm-D.
- Beat: 909 four-on-the-floor kick + sidechain pump; 909 clap on 2 & 4; offbeat open hat + 16th closed hats; cowbell ("cha cha cha" = 3 rising stabs G-A-Bb); rolling offbeat/16th acid bass on G1; supersaw trance stab arp in chorus; noise risers/reverse crash into each chorus.
- Map (56 bars = 96.0 s, 1 bar = 1.714 s): Intro 4 (Jake tag) | A 12 (8-line setup) | Chorus 8 | Verse 2 8 (Pokemon / jerk off / not Jeff) | Breakdown 12 (deadpan Jeff/Patrick/starfish, "..." = hats+riser) | Final chorus 8 | Outro 4.
- Hook melody: "chi-li DOGS" = D-D-Bb; "CHA-CHA-CHA" = G-A-Bb.
- Not built yet; next = user nod then render instrumental (numpy synth or FluidR3 via cloud sandbox; no fluidsynth/sf2 on this PC) and install.

## Soundfont rebuild (2026-12-25, user: "super low quality. Like a retarded mouse made it")
- Instruments now sampled from SGM-V2.01.sf2 via tinysoundfont (`tools/chili_dogs/sf_render.py`): TECHNO kit (bank 128 preset 11), Synth Bass 1 (38), Synth Brass 1 (62) + Saw (81) stabs, Saw (81) arp, Warm Pad (89). Numpy keeps riser/revcrash/boom/cowbell motif. `GAIN_OVERRIDE={"perc":8.0}`.
- Vox: hook notes dropped 12 semitones (62/58, 55/58, 55/62/58), bobby +12 layer and robot layer removed (those were the mouse squeak).
- Render: -13.3 LUFS, TP -1.2 dBFS, sample peak -2.0 dBFS, L/R 0.86, vox stem ASR clean (S163). Not yet ear-checked.

## Repo singer switch (2026-12-24, user: "Why don't you use piper+world that is in the repo")
- Sung hooks now call `tools/piper_sing.py` (`sing_clip` grid mode) from `build_chili_song.py::repo_sing`; all other lines stay Piper TTS spoken.
- Temp settings in repo_sing: PS.VE=60/140/4 (=S16), FRAME_MS=5, OCTAVE_SHIFT=0; grid row written to %TEMP%/opencode/chili/repo_sing; clip sliced from LEAD_S 0.15 s.
- Cause of garbled "Chili dogs!" (ASR "and surely it acts?"): `tools/pronounce/lexicon.json` IPA is mojibake and puts the stress mark before the first consonant; bypass with `pronounce.engine.attach_lexicon = lambda v: v`. Do not edit lexicon.json for this.
- Re-rendered all: ASR on vox stem hears hooks clean; -13.4 LUFS, TP -1.4 dBFS, sample peak -2.0 dBFS, L/R 0.89, seam 0.010 vs p99.9 0.299 (S162).

## Rendered (2026-12-23, user: "Render it all at once")
- DONE: full song + vocals built by `tools/chili_dogs/build_chili_song.py` (~95 s run: synth 8 s, Piper+WORLD vox 80 s).
- Output: `preview/chili_dogs/chili_dogs.ogg` (1.70 MB), `.mp3` (2.14 MB), `.wav`, `vox_manifest.json`. OGG: 89.143 s (52 bars), -13.5 LUFS, LRA 6.5, true peak -1.0 dBFS, loop seam step 0.015 vs p99.9 0.34, L/R corr 0.89.
- Form: intro 0-3 (radio tag) | A 4-11 | chorus 1 12-19 | verse 2 20-27 | breakdown 28-39 (deadpan, rimshot bar 30, "Oh wait, um." bar 37) | final chorus 40-47 | outro 48-51.
- Vox: ryan-high lead, bryce double, bobby +12 only on WORLD-sung hooks; deadpan single dry ryan. WORLD sing only on "Chili dogs", "every day!", "I love chili dogs!", "and chili dogs!"; others spoken. "Pokemon! Pokemon!", "Chili dogs aren't gay!", "Butt holes, are okay!", "Oh wait, um." are single clips (ASR-clean).
- Not installed in game; preview only. Checked: ASR on full mix (most lines), per-bar RMS (chorus -14.7, verse -16.5, breakdown -20.5, final -14.7), band energy, loop seam. Not ear-checked by the user yet.

## 2026-12-25 switch: use the in-game song pipeline (user: "The way it makes songs is how you should too... try to make yours better")
- The in-game song is built by `tools/chili_song/` on origin/godot: `build_beat.py` (128 BPM, G minor, 62 bars, numpy synths + VSCO 2 CE sampled percussion/congas/piano/strings via `tools/title/sampler.py`) + SoulX takes (`takes/sing.*.flac`, `takes/dbl.*.flac`) through `singer.py` (WORLD tune/formant/gang) + `soulx_meta_chili.py` scores; `patch_remaster.py` swaps lines into the user's remaster.
- Brought into worktree: `tools/chili_song/` + `tools/title/sampler.py` checked out from origin/godot (untracked/staged for now).
- VSCO 2 CE needed files (240 wavs, 410 MB: Percussion, Keys/Upright Piano, Strings/Violin Section, Solo Violin/Arco Vib) downloaded to `tools/.cache/vsco` (raw.githubusercontent, repo HEAD 4403009); `VSCO=tools/.cache/vsco`.
- Local patch in `tools/title/sampler.py` (only for missing optional libs): `find()` returns [] if no samples; `Inst.L` default 0. (Unused nylon/bass/gtr/brass folders absent; disk nearly full 0.6 GB free.)
- Work dir `tools/.cache/chili_work/{sing,dbl}/*.wav` converted from committed takes (24 kHz mono flac -> 44.1k resampled in singer.py).
- Build running: `py tools/chili_song/build_beat.py tools/.cache/chili_out tools/.cache/chili_work`.
- Goal: produce our own build on this pipeline, then beat theirs (audit targets: -8 LUFS / hot master, more sub, brighter 400 Hz-8 kHz, wider drop, hook repeats).
- Done 2026-12-25: built with the in-game pipeline (`tools/chili_song/build_beat.py` + committed SoulX takes) -> `tools/.cache/chili_out/chili_song.wav` (27 s build, peak 0.84, -12.9 dB RMS), then local master (bass +2 dB @55, +1.5 @350, treble +2.5 @5k, loudnorm I=-8.5 TP=-0.5) -> `preview/chili_dogs/chili_dogs_soulx.{wav,mp3,ogg}` (-8.5 LUFS, TP -0.2 dBFS, 119.3 s). Game assets untouched (user: "Don't override the in game song. I just want you to post a version for me to listen to").
- v4 (2026-12-25, my own version; user: "You should make your own changes... free liberty to change and edit whatever you want"): `tools/chili_song/build_mine.py` (copy of build_beat with edits: clap body thump, ride-cymbal synth 8ths lvl3, conga+clap fills `fill()` in chorus/verse/poke/build/drop/final/outro, sub sine layer in bassline + bass drive, richer supers voicing, 16th stereo `arp()` pluck in chorus/drop/final/outro, `hooklead()` supersaw "chi-li DOGS" D-D-Bb in chorus/outro, `dropmel()` supersaw riff over PROG in drop, intro/build pulled down for dynamics, verse1 line order tweak in outro hook; `singer_mine.py` low "chili dogs" answer gain .55->.9; `master_mine.py` M/S high width +0.40 hp450, low shelf +0.2 lp60, mud -0.16 180-420, presence +0.28 2.2-4.8k, air +0.52 hp7500, tanh 1.35, ffmpeg loudnorm -8.5/-0.6 LRA7 -> mp3 320 + ogg q7). Output `preview/chili_dogs/chili_dogs_greg_v4.{wav,mp3,ogg}`: -8.5 LUFS, TP -0.4 dBFS, peak 0.948 (no clipping; game file clips at +0.9 dBFS), RMS -11.9, width 0.37, bands -17.9/-24.2/-23.9/-17.0/-19.4/-28.6 (game: -19.8/-23.4/-23.9/-17.0/-18.9/-26.8). ASR clean incl. drop "Chili dogs!" (was "Jealous dogs!" in plain pipeline master) and "The games ruin my love for a slimy starfish!". Game untouched.
- 2026-12-25: v4 packaged for audit: pushed branch `greg-chili-v4-audit` (commit on top of greg-boss-fps; no build triggered) with tools/chili_song (origin pipeline + build_mine.py/singer_mine.py/master_mine.py/fetch_vsco.py), tools/title/sampler.py, preview/chili_dogs/chili_dogs_greg_v4.{wav,mp3,ogg}, docs/AUDIT_REVIEW_chili_v4.md (+ audit/state/findings). Copy in `..\preview\chili_dogs_v4_audit\`. In-game audio untouched.
