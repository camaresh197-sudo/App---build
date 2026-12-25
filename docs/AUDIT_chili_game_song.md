# Audit: the Chili Dogs song in the game vs preview/chili_dogs (2026-12-25)

## What is in the game
- `godot/hula/audio/jake/jake_song.ogg` (Jake's Chili Run level, played on AnthemMusic bus at -3.0 dB).
- Source: `stems/jake_chili_dogs_final.mp3` = the user's chosen final song (commit 57451f5, "Saves user-chosen final song"). It is a finished external production, not built by repo tools.
- Only on `origin/godot` (and the deployed game); not in the local `greg-boss-fps` working tree.
- File: 119.25 s, 44.1 kHz stereo Vorbis ~237 kbps (3.53 MB). 128 BPM, G minor, 62 bars (bar = 1.875 s).

## Song map (from STATE_jake_level.md, confirmed by the audio)
| bars | time | section | RMS |
|---|---|---|---|
| 0-3 | 0.0-7.5 | intro ("Hey! It's Jake! And I want to say...") | -14.4 |
| 4-11 | 7.5-22.5 | chorus | -12.7 |
| 12-19 | 22.5-37.5 | verse | -12.7 |
| 20-27 | 37.5-52.5 | Pokemon part (own melody) | -12.0 |
| 28-35 | 52.5-67.5 | drop (width 0.63) | -11.9 |
| 36-43 | 67.5-82.5 | piano ballad | -12.9 |
| 44-45 | 82.5-86.25 | "Oh wait, um..." + awkward silence | -15.9 |
| 46-49 | 86.25-93.75 | build | -14.6 |
| 50-57 | 93.75-108.75 | final chorus | -11.9 |
| 58-61 | 108.75-119.25 | outro ("...DOGS!") | -11.8 |

Lyrics (Whisper base.en on the mix): same lyric sheet as our song, with the v2 changes ("Hey! It's Jake! And I want to say...", "Patrick's butt is m'kay"). Hook is repeated constantly ("Chili dogs! Chili dogs! Chili dogs! / Cha cha cha! Chili dogs! I love chili dogs!").

## Measured (game song vs my preview)
| metric | game `jake_song.ogg` | my `preview/chili_dogs/chili_dogs.ogg` |
|---|---|---|
| duration | 119.25 s (62 bars, 128 BPM) | 89.14 s (52 bars, 140 BPM, seamless loop) |
| integrated loudness | **-8.1 LUFS** | -13.3 LUFS |
| true peak / sample peak | +0.9 dBFS / 1.076 | -1.2 dBFS / 0.794 |
| LRA | 4.2 LU | 5.9 LU |
| overall RMS / crest | -12.7 dB / 13.3 dB | -16.3 dB / 15.0 dB |
| 0.4 s frame min..max (body) | -38.7 .. -8.9 (p10 -16.8, p90 -10.7) | -29.7 .. -11.7 (p10 -20.7, p90 -14.4) |
| sub 30-60 Hz | **-19.8 dB** | -31.7 dB |
| bass 60-120 | -23.4 | -21.4 |
| lowmid 120-400 | -23.9 | -21.3 |
| mid 400-2k | **-17.0** | -22.2 |
| hi 2k-8k | **-18.9** | -27.5 |
| air 8k-16k | -26.8 | -32.4 |
| spectral centroid median | 4847 Hz | 4722 Hz |
| L/R corr / side-mid | 0.76 / 0.37 | 0.86 / 0.27 |
| encoder | Vorbis q7 237 kbps | Vorbis q5 ~152 kbps |

## What the audit says the game version does that mine does not
1. **Loud and full-range**: -8.1 LUFS with +0.9 dB true peak (hot clipper/limiter), sub 12 dB louder, mids 5 dB louder, highs 8.6 dB louder, air 5.6 dB louder. Mine is quiet, thin in sub and dull in presence.
2. **Big section dynamics**: p10..p90 spread 6.1 dB (mine 6.3 dB but everything shifted down 4 dB) with real structural events: piano ballad band-out, 2-bar near-silence gag, build, drop widened to side/mid 0.63.
3. **Wide drop, tight verses**: side/mid 0.24-0.26 in intro/verse, 0.63 in drop.
4. **Hook is the song**: "Chili dogs" hook repeated in almost every section, chorused vocals up front in the 400 Hz-8 kHz band; Whisper reads nearly every line from the mixed track.
5. **Melody from a real sung reference**: hook contour Bb4 falling to F3 (the user's recording's shape), 128 BPM (not 140).
6. **Longer 62-bar form** (10 sections) vs my 52-bar form.

## If we rebuild preview/chili_dogs to match
- Master to about -8 LUFS (hot limiter/clipper, allow true peak near 0 dBFS), not -13.3.
- Add sub layer (kick + bass below 60 Hz) and lift 400 Hz-8 kHz (vocals, stabs, hats, snare/clap) by 5-8 dB relative to current.
- Widen stereo in chorus/drop (side/mid ~0.5-0.6), keep verses tight.
- Move to 128 BPM, use the piano/band-out + silence + build + final chorus map, and repeat the hook.
