# Audit request: "Chili Dogs" Greg v4 — make it better than the in-game song (2026-12-25)

For a stronger reviewer agent. Do not modify or upload the in-game song/audio; this is a listening + technical audit of `preview/chili_dogs/chili_dogs_greg_v4.*`.

## What is where
| Item | Path |
|---|---|
| **Audition file (v4)** | `preview/chili_dogs/chili_dogs_greg_v4.mp3` (320k; also `.ogg` q7, `.wav` 16-bit 44.1k stereo, 119.3 s) |
| In-game song (reference only) | `origin/godot:godot/hula/audio/jake/jake_song.ogg` (from `origin/godot:stems/jake_chili_dogs_final.mp3`, the user's chosen final song) |
| Build scripts (v4) | `tools/chili_song/build_mine.py`, `singer_mine.py`, `master_mine.py` |
| Original pipeline (copied from origin/godot) | `tools/chili_song/build_beat.py`, `singer.py`, `soulx_meta_chili.py`, `clean.py`, `patch_remaster.py`, `words.py`, `takes/{sing,dbl}.*.flac` |
| Sampler (VSCO 2 CE, CC0) | `tools/title/sampler.py` — local patch: missing optional libs return [] (`find`) and `Inst.L` default 0; used libs loaded |
| Samples needed to rebuild | `python3 tools/chili_song/fetch_vsco.py` -> `tools/.cache/vsco` (240 wavs, 410 MB); then `VSCO=<that dir>` |
| Song state / history | `docs/STATE_chili_song.md` |
| Audit of the in-game song | `docs/AUDIT_chili_game_song.md` |
| Findings bank | `docs/FINDINGS.md` S161-S167 |

## How to rebuild (on the user's PC)
```
py tools/chili_song/fetch_vsco.py
# takes -> wav: tools/chili_song/takes/{sing,dbl}.*.flac -> tools/.cache/chili_work/{sing,dbl}/<name>.wav (PCM_16)
$env:VSCO="tools/.cache/vsco"; py tools/chili_song/build_mine.py tools/.cache/chili_mine tools/.cache/chili_work
py tools/chili_song/master_mine.py tools/.cache/chili_mine/chili_song.wav preview/chili_dogs chili_dogs_greg_v4
```
(`build_mine.py` is a copy of the in-game pipeline `build_beat.py` + edits; `singer_mine.py` = `singer.py` with low-answer gain .55 -> .9; `build_beat.py`/`singer.py` themselves are unchanged from origin/godot.)

## Method: same pipeline as the in-game song, then my own changes
- 128 BPM, G minor, 62 bars, 119.25 s. Sections: intro 4, chorus 8, verse 8, poke 8, drop 8, ballad 8, awkward 2, build 4, final 8, outro 4.
- Same SoulX takes (chosen takes from origin/godot `tools/chili_song/takes/`, tuned/WORLD-formed in `singer.py`), same score/lyrics (`soulx_meta_chili.py`), same VSCO 2 CE percussion/congas/piano/strings via `tools/title/sampler.py`.
- My edits in `build_mine.py`:
  - `mk_clap`: added 120-250 Hz body thump to the clap.
  - `RIDE`: 8th-note metallic ride synth in lvl-3 grooves (chorus/drop/final/outro).
  - `fill()`: 1-beat conga run + clap roll at section ends (chorus b15, verse b15, poke b15/b+6:15, drop b15,b31, build b15, final b31, outro b15).
  - `subnote()`: sine sub-bass layer on each chord root (with drive in mix) added in `bassline()`.
  - `supers()`: wider voicing (adds octave 5th and 2-octave 3rd).
  - `arp()`: 16th-note stereo saw/pulse pluck arpeggio (new `arp` bus, sidechained, wanted -23.5 dB) in chorus, final (+octave), drop (lighter), build last 2 bars, outro.
  - `hooklead()`: supersaw/pulse lead playing the "chi-li DOGS" D-D-Bb hook (74-74-70) in chorus and outro (gains .26-.32 after ASR tuning).
  - `dropmel()`: original supersaw riff over PROG per bar in the drop.
  - Intro and build drums pulled down for dynamics; outro hook beats reordered (0/2/8 C, 3.5 h3, 5 C, 7 L, 10 C, 11.5 h3, 13 C, 15 L).
- My master (`master_mine.py`): M/S side width +0.40*hp450; low shelf +0.20*lp60; mud cut -0.16*bp(180-420); presence +0.28*bp(2.2-4.8k); air +0.52*hp7500; tanh(1.35) saturation; ffmpeg `loudnorm I=-8.5 TP=-0.6 LRA=7`; mp3 320 / ogg q7.

## Measured (audio taken from the files on disk)
| Metric | game `jake_song.ogg` | my v4 |
|---|---|---|
| Length / tempo / key / bars | 119.25 s, 128 BPM, G minor, 62 bars | same |
| Integrated loudness / true peak | -8.1 LUFS / +0.9 dBFS (clips: sample peak 1.076) | **-8.5 LUFS / -0.4 dBFS** (peak 0.948, no clip) |
| LRA | 4.2 LU | 4.1 LU |
| Overall RMS / width (side/mid) | -12.2 dB / 0.37 | -11.9 dB / 0.37 |
| Bands dB: sub 30-60 / bass 60-120 / lowmid 120-400 / mid 400-2k / hi 2k-8k / air 8k-16k | -19.8 / -23.4 / -23.9 / -17.0 / -18.9 / -26.8 | **-17.9** / -24.2 / -23.9 / -17.0 / -19.4 / -28.6 |
| Section RMS: intro/chorus/verse/poke/drop/ballad/awkward/build/final/outro | -14.4/-12.7/-12.7/-12.0/-11.9/-12.9/-15.9/-14.6/-11.9/-11.8 | -12.7/-12.7/-12.5/-11.8/-11.4/-13.2/-16.5/-13.9/-11.9/-11.7 |
| Section width: intro/chorus/verse/drop/ballad/awkward/build/final | .24/.32/.24/.63/.26/.16/.52/.33 | .34/.35/.24/.58/.34/.32/.45/.35 |

ASR (`faster_whisper base.en` on the mixed mp3/wav) reads all lines; drop answers read "Chili dogs! Chili dogs! Chili dogs!" (plain pipeline build read "Jealous dogs!" there — fixed by raising the low answer to .9 and the master EQ); "The game's ruined my love for a slimy starfish!" reads whole (in-game file: "The game's ruined my long forest slide, we starfish!").

## What the auditor should do
1. **Listen** to v4 and to the in-game `jake_song.ogg` (extract with `git show origin/godot:godot/hula/audio/jake/jake_song.ogg > /tmp/jake_song.ogg`). Judge: is v4 actually better musically? Where does it still lose?
2. **Check the risky spots I cannot hear:**
   - Is the new supersaw arp / hooklead / dropmel musically in key and not cheesy or clashing with the talk-box hook or vocals (amplitudes: arp wanted -23.5 dB, hooklead in `lead`; after lowering hooklead from .42 to .32/.26 the ASR of the first "Chili dogs! x3" went clean again)?
   - `dropmel()` riff: shape `(0,0,.45),(.5,0,.2),(.75,-3,.9),(1.75,-5,.25),(2,-3,.4),(2.5,0,.4),(3,5,.4),(3.5,2,.4)` against root 67/63/65 for Gm/Eb/F — check it sits in the chords (esp. Eb/F bars, where offsets -3/-5/+5 may clash with Eb/F harmony).
   - Does the sub layer (Gm root 49 Hz, Eb 38.9, F 43.6) make the mix muddy on small speakers, or uneven by chord?
   - Clap body thump + RIDE + fills: punchier or cluttered?
   - Master: air band still 2 dB below game (-28.6 vs -26.8); intro still 1.7 dB hotter than game (-12.7 vs -14.4); awkward-section width .32 vs .16 (my side-width hp450 touched the cricket/sizzle bed). Fix?
   - Loudnorm is dynamic, not linear: check for pumping or crushed transients vs a two-pass linear loudnorm or own limiter.
3. **Known weaknesses / ideas not done:** original takes are the same SoulX takes (some slurred words: "Video games butt holes" reads as "for hosts", same as game); no clean-lyric version built (clean.py path exists on origin/godot but clean takes are not in `takes/`); ballad solo violin is the only melodic voice there; no re-render of vocals with new SoulX passes (GPU/sandbox needed).
4. **Deliver:** an audit report (`docs/AUDIT_v4_REVIEW.md` on a non-building branch e.g. `greg-chili-v4-audit-notes`), a ranked fix list, and if fixing, a new `preview/chili_dogs/chili_dogs_greg_v5.*`. Never touch `godot/hula/audio/jake/jake_song.ogg` or push to `godot`/`main`/`ccr-*` (triggers APK build); keep changes to `tools/chili_song/*_mine.py`, `master_mine.py`, docs, preview only until the user approves.
