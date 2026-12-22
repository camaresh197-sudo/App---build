# pillar_audio — audio for "The Pillar of Jeff" (revision 6: user lyric sheet 2026-12-21; below: revision 5: user lyric sheet + Jeff pace pass; rev-4 hero SUIT lines, 4-line choruses, REDLINE ROCKET)

All audio is synthesized by the scripts in this folder (numpy/scipy synth; SoulX-Singer for Jeff's lines;
Piper TTS + robot chain for the hero SUIT's voiced lines and clips). Kept from earlier revisions: 134.4 BPM
(beat 0.446428571 s, bar 1.785714 s, 8-bar section 14.2857 s), 150.5714 s intro (6,640,200 samples, stereo 44.1 kHz
Vorbis), soft vocal-forward bed, same 18 intro marks, 28 captions. Gameplay loop, duets, barks and sfx unchanged.

## Voice split (revision 4, still current)

- **Jeff = SoulX-Singer "Jeff" voice**: Act 1, s1, s2, s3 tower taunts, s4 "GO! GO! GO!" cards, s9 first two GO! cards,
  plus the gameplay taunts / `shit_call` / duets.
- **HERO = SUIT robot voice** (`en_US-ryan-high` + `robotize` chain in `build_vox_piper.py`, same chain as the shipped
  `vox_suit_duet_*` / `vox_suit_bark_*`): **every first-person hero line** — s5 (2 lines), s6 (4-line chorus), s7 (2 lines,
  incl. the catchphrase), s8 (4-line chorus) and the three s9 "REDLINE ROCKET!" hits. Rendered as WAVs in
  `WORK/suit_song/*.wav` and mixed straight into the intro; they are not separate installed oggs. Captions: `who:"suit"`.
- The old punch catchphrase is retired; the new catchphrase is **"REDLINE ROCKET!"** (display text; hero/Suit voice).
  For Piper TTS it is spelled "RED LINE ROCKET" (Piper hears "REDLINE" as "relay").

## Revision 8 — 2026-12-22 (cutscene restaging; 30 cards, same marks)

- S7 line 2 is "Power to the max, up through the roof!" (`s4b`; "Thrusters on" was said twice). New: Jeff "Get off my stage, bitch!"
  (SoulX `off_stage`, `OFF_STAGE_AT` 24.0 beats after s9) and suit "Ow! My ass!" (`my_ass`, `MY_ASS_AT` 28.7).
- `build_vox_piper.py --suit-song --ids=a,b WORK` renders only the named lines. SoulX needs its own Python
  (`/root/.cache/hula-render/soulx/venv/bin/python soulx_run.py ...`).
- After any vocal change: `build_songs.py --work WORK --only intro`, then `lips.py --work WORK` (mouth data), then `qa_captions.py --work WORK`;
  copy WORK/intro_captions.json into `data_pillar_audio.json` and `FALL_CAPS`.

## Revision 7 — 2026-12-21 follow-up (no more REDLINE ROCKET; "Die you idol!" is the robot)

- Every "red line rocket" is gone: S7 line 2 "Power to the max, Thrusters on!", S8 line 4 "Thrusters on, take the crown!" (`s6d`),
  the S7 banner reads "THRUSTERS ON!", gameplay `vox_suit_duet_4` = "THRUSTERS ON! FULL THRUSTERS! COMING IN HOT!" and
  `vox_suit_bark_punch` = "THRUSTERS ON!" (re-rendered with `build_vox_piper.py --clips=duet_4,punch`, installed by hand).
- "Die you idol!" (finale card 3, bar 68 + 1.55 s) is now the SUIT robot voice (`suit_song/die_idol`), caption `who: "suit"`;
  the SoulX `die_idol` target in `soulx_meta8.py` is no longer used.
- The stage speaker stacks and the "JEFF LIVE!" sign are not built (`SHOW_STAGE_PROPS = false` in pillar.gd).

## Revision 6 — user lyric sheet 2026-12-21 (Linux/CPU rebuild; same 28 cards/times)

The earlier WORK dir (soulx1..5, suit_song) lived on another PC, so **every Jeff intro line was re-rendered** into
`WORK/soulx8` (`soulx_meta8.py` -> `soulx_run.py`, SoulX CPU, ~12 s/line at 10 steps, prompt = `audio/vox/C4.ogg`) and
`build_vox_piper.py --suit-song` re-rendered the hero SUIT WAVs (needs `tools/models/en_US-ryan-high.onnx*`, git-ignored).
`soulx_run.py` now defaults to the `tools/fetch_banks.sh soulx` cache (`~/.cache/hula-render/soulx/{repo,model}`).
Rebuild: `python3 soulx_meta8.py W; python3 soulx_run.py --prompt_wav W/soulx8/prompt.wav --prompt_meta W/soulx8/prompt.json
--targets W/soulx8/index.json --target_dir W/soulx8/targets --out_dir W/soulx8/out --n_steps 10` (venv python);
`python3 build_vox_piper.py --suit-song W; python3 build_songs.py --work W --only intro; python3 qa_captions.py --work W`.

| t (s) | Voice | New lyric | Take |
|---|---|---|---|
| 29.143 | Jeff | Gayness trumps all, I'm a fucking fag! | `intro_s5_b` |
| 43.429 | Jeff | I am the Fag, and I'm ten feet tall! | `s2b_v6` |
| 54.143 | Jeff | Eat my robot anus! | `ts3_2` |
| 57.714 | Jeff | Try to climb, I'll shit you right down! | `ts3_3` |
| 61.286 | Jeff | I could shit a rainbow, bow down! (comma, not a dash) | `ts3_4` |
| 93.429 | SUIT | Suit up, suit up, here I come! | `s3a` |
| 97.000 | SUIT | My cock throbbing, watch it grow! | `s3c` |
| 100.571 | SUIT | I'm so hard, but not for this idol! | `s3b` |
| 104.143 | SUIT | I'm so horny, these powerful guns! | `s3d` |
| 107.714 | SUIT | Hand on my dick, up the pillar! | `s4a` |
| 114.857 | SUIT | Power to the max, Thrusters on! | `s4b` |
| 129.143 | SUIT | One tall pillar, one annoying fag! | `s6b` |
| 143.429 | Jeff | GO! GO! GO! Die you idol! (`go3` at bar 68, `die_idol` at +1.55 s; the three suit REDLINE ROCKET hits are gone) | `die_idol` |

Unchanged text (re-rendered, so the takes differ slightly from rev 5): 14.6 a1_v5, 22.0 intro_s5_a, 36.286 a1, 50.571 ts3_1, GO cards go1/go3,
SUIT s2a/s2b/s6a/s6c/s6d. Gameplay taunts, duets, barks and the fight loop are untouched. `pillar.gd` `INTRO_CAPS` and
`data_pillar_audio.json` captions carry the new text. The S7 `REDLINE ROCKET!` banner in pillar.gd is a visual, still on screen.
QA: `qa_captions.py` 0 hard collisions, caption vocal check OK. Unheard by the user at write.

## Revision 5 — user lyric sheet (changed intro lines; everything else unchanged, same 28 cards/times)

| t (s) | Voice | New lyric (caption + sung) | Take / WAV | Was |
|---|---|---|---|---|
| 14.600 | Jeff (SoulX) | I'm not dead mother fucker. I'm gayest of all! | `a1_v5` (3.64 s) | "Gayness is the best trait of all!" (`a1`) |
| 29.143 | Jeff | Gayness trumps all, I'm a fucking show! | `intro_s5_b` (2.48 s) | "Gayness trumps all, and I'm not letting go!" |
| 43.429 | Jeff | I am the king — and I'm ten feet tall! | `s2b_v5` (2.56 s) | "Jeff is the king — and I'm ten feet tall!" (`s8b`) |
| 50.571 | Jeff | I am ten feet tall tall tall! | `ts3_1` (2.64 s) | "Listen up, little suit — Jeff's ten feet of gay steel!" |
| 54.143 | Jeff | Eat my giant robot ass! | `ts3_2` (2.36 s) | "Gayness trumps all, bitch — now eat my giant robot ass!" |
| 57.714 | Jeff | Climb tin can — I'll shit from the top! | `ts3_3` (2.66 s, soulx7 candidate) | "Keep climbing, tin can — I'll shit on you from the top!" |
| 61.286 | Jeff | I could shit a rainbow — bow down! | `ts3_4` (2.60 s) | "Mmm, Jeff's so gay I could shit a rainbow — bow down!" |
| 79.143 | SUIT | Where did I get this suit? Oh well, let's climb! | `s2a` (2.55 s) | "Steel on my back, sun in my eyes" |
| 86.286 | SUIT | Up the tall pillar, a gay fucking guy! | `s2b` (2.01 s) | "One tall pillar, one big surprise!" |
| 97.000 | SUIT | My cock throbbing, feel it squirt! | `s3c` (1.98 s) | "Chrome heart pumping, feel the hum!" |
|100.571 | SUIT | I'm so hard, not for this idol! | `s3b` (1.86 s) | "Built like thunder, beating like a drum!" |

Unchanged in the intro: 22.00, 36.29 ("Gayness is the best trait of all!"), 93.43, 104.14, GO cards, 107.71, 114.86,
122.00, 125.57, 129.14, 132.71, 136.29, 139.86, 143.43. `soulx_meta5.py` defines the 7 Jeff targets
(`WORK/soulx5`), `build_vox_piper.py` `SUIT_SONG` the 4 re-voiced SUIT lines. Every Jeff line is well below the
taunt_8 pace reference (e.g. Act 1 2.47 w/s gross / 2.73 active, tower taunts 2.1-3.0 w/s gross; ref 4.95 gross / 5.17-5.36 active).
"fucking"/"fucker" have explicit CMU entries (F AH1 K IH0 NG / F AH1 K ER0). `soulx_meta7.py` only holds tested
candidates for a1_v5 / ts3_2 / ts3_3; the better take per line was chosen (ts3_3 came from soulx7, the rest soulx5).

## Revision 5 — Jeff pace pass (gameplay taunts + shit_call; reference = taunt_8, untouched)

User feedback: Jeff talks too fast; his pace should be about the same as taunt_8 ("Hurry up before I shit on your
whole family!", 1.819 s, 9 words / 13 syls). Reference pace measured on the installed clip: **gross 4.95 words/s,
7.15 syl/s; VAD-trimmed span 5.17 w/s, 7.47 syl/s; active frames 5.36 w/s, 7.74 syl/s** (30 ms RMS frames > peak −35 dB).
Every Jeff-voiced line was measured (12 taunts, shit_call, 4 Jeff duet calls, intro Jeff lines; duets/GO hooks/intro a1/s1
were already slower). The 9 lines faster than taunt_8 were re-rendered in SoulX with ~0.20 s/word targets
(`soulx_meta4.py` → `WORK/soulx4`, 9 takes, 507 s at 10 steps); the wordiest got shorter lyrics (same crude joke):

| id | Old (s) | New (s) | Lyrics | Source | New pace (gross / span / active w/s) |
|---|---|---|---|---|---|
| taunt_1 | 1.994 | 2.418 | NEW "Climb like a bitch, tin can — Jeff's up here getting gay!" (dropped "You") | soulx4 | 4.55 / 4.70 / 4.95 |
| taunt_2 | 2.203 | 2.478 | same text | soulx4 | 4.84 / 5.00 / 5.19 |
| taunt_5 | 2.059 | 2.383 | same text | soulx4 | 4.62 / 4.76 / 4.95 |
| taunt_7 | 1.854 | 2.078 | same text | soulx4 | 4.81 / 5.05 / 5.05 |
| taunt_9 | 1.904 | 2.228 | same text | soulx6 (margin) | 4.49 / 4.63 / 4.98 |
| taunt_10 | 1.814 | 2.273 | NEW "Gayest thing on this tower — you're a tin dick!" (was 13-word "I'm the gayest thing on this tower and you're just a tin dick!") | soulx6 (margin) | 3.96 / 4.11 / 4.35 |
| taunt_11 | 2.253 | 2.527 | NEW "Gayness is the best trait of all — you ain't got it, suit!" (dropped "and") | soulx4 | 4.75 / 4.88 / 5.06 |
| taunt_12 | 2.044 | 2.388 | same text | soulx4 | 4.61 / 4.82 / 4.95 |
| shit_call | 1.849 | 2.258 | NEW "Uh-oh! Jeff's gonna blow! Take cover, tin can — shit storm!" (was "... it's a shit storm!") | soulx4 | 4.43 / 4.63 / 4.76 |

taunt_3/4/6/8 were already at/below reference and are **byte-identical** (not re-encoded). `soulx_meta6.py` re-rendered
taunt_9/taunt_10 one touch slower (pace-audit margin: active ≥1.95 s / ≥2.0 s; now 2.010 s / 2.070 s active).
All 28 Jeff-voiced lines (installed clips + intro takes) now measure ≤ taunt_8 on active-frame, span and gross words/s and syls/s.
Installed clips: mono 44.1 kHz Vorbis q4, 8 ms lead, +80 ms tail, RMS −16 dB, decoded peak ≤ 0.865 (max 0.858).

## Deliverables

| File | What |
|---|---|
| `godot/hula/audio/pillar/pillar_intro.ogg` | 150.5714 s (6,640,200 samples, stereo 44.1 kHz Vorbis), rev-5 decoded peak 0.820 (≤0.855), RMS −19.87 dBFS (−19.01 pre-encode), 0 clipped. 0–22 s Act 1 + 9 × 8-bar sections at 134.4 BPM; sections −17.8 … −21.2 dBFS |
| `godot/hula/audio/pillar/pillar_fight_loop.ogg` | Unchanged: 16 bars, 1,260,000 samples = 28.571428571 s, seamless wrap, peak ≤0.70 (0.653), RMS −21.44 dBFS |
| `godot/hula/audio/pillar/vox_jeff_taunt_1..12.ogg`, `vox_jeff_shit_call.ogg` | 13 gameplay taunts, SoulX Jeff voice; rev 5: taunts 1,2,5,7,9,10,11,12 + shit_call re-rendered at taunt_8 pace (taunt_3/4/6/8 untouched bytes) |
| `godot/hula/audio/pillar/vox_jeff_duet_1..4.ogg` | SoulX duet calls (unchanged; already at/below ref pace) |
| `godot/hula/audio/pillar/vox_suit_duet_1..3.ogg`, `vox_suit_bark_{redline,hurt,win}.ogg` | Hero SUIT vocoder clips (unchanged) |
| `godot/hula/audio/pillar/vox_suit_duet_4.ogg`, `vox_suit_bark_punch.ogg` | Re-voiced rev 4: "RED LINE! RED LINE ROCKET! COMING IN HOT!" (2.156 s, peak 0.823) / "RED LINE ROCKET!" (1.060 s, peak 0.835) |
| `godot/hula/audio/pillar/*.ogg.import` | Godot import sidecars (do not hand-edit) |
| `godot/hula/audio/sfx_*.ogg` (10) | Unchanged |
| `godot/hula/data/data_pillar_audio.json` | `intro {len 150.5714, bpm 134.4, song_start 22.0, marks (same 18 keys/values), 28 captions}`, `fight_loop`, `jeff_vox` (13, updated durations/texts), `duets`, `barks` |

## Story order (marks unchanged; slots s1..s9 = bars 0,8,...,64; rev-5 lyrics)

| Slot | Time | Arrangement (old id) | Vocal content (voice) |
|---|---|---|---|
| — | 0–22 | Act 1 bed | 14.6 Jeff: "I'm not dead mother fucker. I'm gayest of all!" (`a1_v5`, slow) |
| s1 | 22.000–36.286 | old S5 Jeff feature (`C#m A E B`×2) | Jeff: "Jeff is gay, so gay — I'm the king of the show!" (`intro_s5_a`) / "Gayness trumps all, I'm a fucking show!" (`intro_s5_b`, rev 5) |
| s2 | 36.286–50.571 | old S8 reprise (`E B C#m A E B A B`) | Jeff: "Gayness is the best trait of all!" (`a1`) / "I am the king — and I'm ten feet tall!" (`s2b_v5`) — he grows into Giant Robot Jeff |
| s3 | 50.571–64.857 | old S7 groove + break (`E E E E E E D B`; bars +4..+7 lead-synth break) | 4 Jeff tower taunts at bars 16, 18, 20, 22 (50.571, 54.143, 57.714, 61.286; 3.57 s apart, tower echo): "I am ten feet tall tall tall!" / "Eat my giant robot ass!" / "Climb tin can — I'll shit from the top!" / "I could shit a rainbow — bow down!" (`ts3_1..4`, rev 5) |
| s4 | 64.857–79.143 | old S1 hook (`E E E E E E D E`) | HERO TRANSFORMATION, 4 Jeff GO cards at bars 24, 26, 28, 30 (64.857, 68.429, 72.000, 75.571; 4th "GO! GO! GO! — GO!" adds `go1` at +1.30 s), crash + riser at 64.857 |
| s5 | 79.143–93.429 | old S2 verse (`E B C#m A`×2) | HERO (SUIT): "Where did I get this suit? Oh well, let's climb!" (`s2a`) / "Up the tall pillar, a gay fucking guy!" (`s2b`) at bars 32, 36 |
| s6 | 93.429–107.714 | old S3 pre-chorus (`A B C#m B`×2) | HERO (SUIT) **4-line chorus**, bars 40, 42, 44, 46 (3.571 s each): "Suit up, suit up, here we come!" (`s3a`) / "My cock throbbing, feel it squirt!" (`s3c`) / "I'm so hard, not for this idol!" (`s3b`) / "Redline ready, watch me run!" (`s3d`) |
| s7 | 107.714–122.000 | old S4 chorus (`E B C#m A`×2) | HERO (SUIT): "Hand over hand, up the redline!" (`s4a`) / "Power to the max — REDLINE ROCKET!" (`s4b`) at bars 48, 52 |
| s8 | 122.000–136.286 | old S6 chorus 2 (`E B C#m A`×2) | HERO (SUIT) **4-line chorus**, bars 56, 58, 60, 62 (3.571 s each): "I'm the best — yes, I'm coming for Jeff!" (`s6a`) / "Ten feet tall? I'm not impressed!" (`s6c`) / "One tall pillar, one giant step!" (`s6b`) / "Redline rocket, take the crown!" (`s6d`) |
| s9 | 136.286–150.571 | old S9 finale (`E E E E E D E E`) | GO cards: Jeff `go3` at bars 64, 66, 68; SUIT "REDLINE ROCKET!" (`rocket`) hits at bar 68+1.55 s (144.979, inside card 3 "GO! GO! GO! — REDLINE ROCKET!"), +3.55 s (146.979, bar 70) and +5.33 s (148.759, final downbeat / chain crash 148.7857); ring-out to 150.5714; crash + riser at 136.286 |

`build_songs.py`: `ARR = [4, 7, 6, 0, 1, 2, 3, 5, 8]` (slot → old arrangement id), `LINES` (Jeff SoulX lines slots 0/1:
intro_s5_a, intro_s5_b, a1, s2b_v5), `HERO_LINES` (bar, suit WAV id, display text, caption duration) and `TOWER_TEXT`.
Each HERO line starts on its bar (`tb(bar) - 0.004 s`), has a light arena echo halo (0.29 s −15 dB, 0.58 s −23 dB).
Late-echo copies end at start + 0.58 + WAV length: all hero lines and tower taunts finish before the next line/slot
(tightest: ts3_3 2.66 s → echo copy ends 3.24 s < 3.571 s slot; s3c 1.98 s → 2.56 s < 3.571 s slot).

## Hero lines (SUIT voice, `SUIT_SONG` in `build_vox_piper.py` → `WORK/suit_song/*.wav`, rev-5 WAVs 0.96–2.55 s)

| WAV id | Bars / time | Display text (captions) | Piper TTS phrases (semi, length scale) | WAV dur |
|---|---|---|---|---|
| `s2a` | 32 / 79.143 | Where did I get this suit? Oh well, let's climb! | "WHERE DID I GET THIS SUIT? OH WELL, LET'S CLIMB!" (0.5, .86) | 2.55 s |
| `s2b` | 36 / 86.286 | Up the tall pillar, a gay fucking guy! | "UP THE TALL PILLAR, A GAY FUCKING GUY!" (0.5, .86) | 2.01 s |
| `s3a` | 40 / 93.429 | Suit up, suit up, here we come! | "SUIT UP!" (0.0, .78) ×2 + "HERE WE COME!" (2.5, .84) | 1.44 s |
| `s3c` | 42 / 97.000 | My cock throbbing, feel it squirt! | "MY COCK THROBBING, FEEL IT SQUIRT!" (0.5, .80) | 1.98 s |
| `s3b` | 44 / 100.571 | I'm so hard, not for this idol! | "I'M SO HARD, NOT FOR THIS IDOL!" (1.0, .92) | 1.86 s |
| `s3d` | 46 / 104.143 | Redline ready, watch me run! | "RED LINE READY," (0.5, .86) + "WATCH ME RUN!" (2.5, .86) | 1.62 s |
| `s4a` | 48 / 107.714 | Hand over hand, up the redline! | "HAND OVER HAND," (0.5, .86) + "UP THE RED LINE!" (2.5, .86) | 1.61 s |
| `s4b` | 52 / 114.857 | Power to the max — REDLINE ROCKET! | "POWER TO THE MAX," (0.5, .84) + "RED LINE ROCKET!" (3.0, .90) | 1.84 s |
| `s6a` | 56 / 122.000 | I'm the best — yes, I'm coming for Jeff! | "I'M THE BEST!" (1.5, .78) + "YES, I'M COMING FOR JEFF!" (2.5, .82) | 1.96 s |
| `s6c` | 58 / 125.571 | Ten feet tall? I'm not impressed! | "TEN FEET TALL?" (1.0, .86) + "I'M NOT IMPRESSED!" (2.5, .86) | 1.64 s |
| `s6b` | 60 / 129.143 | One tall pillar, one giant step! | "ONE TALL PILLAR," (1.0, .86) + "ONE GIANT STEP!" (2.5, .84) | 1.98 s |
| `s6d` | 62 / 132.714 | Redline rocket, take the crown! | "RED LINE ROCKET," (1.0, .86) + "TAKE THE CROWN!" (2.5, .84) | 1.63 s |
| `rocket` | s9 hits (144.979, 146.979, 148.759) | REDLINE ROCKET! | "RED LINE ROCKET!" (3.0, .92) | 0.96 s |

`finish_suit`: 6 ms lead, RMS −15 dB over active samples, peak ≤0.87; in the mix they are level-matched like the SoulX
takes (`level_vox` RMS −15 dB). ASR on the rev-5 WAVs (faster-whisper base.en): s2a, s2b, s3b, s3c recognised clean;
s3a/s3d/s4b/s6a/s6b/s6c/s6d/rocket as before (s6c "I'm not impressed" stays ASR-fuzzy as in rev 4).

## Captions (28; `WORK/intro_captions.json` → `data_pillar_audio.json intro.captions`; no overlaps; rev-5 texts)

| t | d | who | text |
|---|---|---|---|
| 14.600 | 5.60 | jeff | I'm not dead mother fucker. I'm gayest of all! |
| 22.000 | 5.90 | jeff | Jeff is gay, so gay — I'm the king of the show! |
| 29.143 | 5.90 | jeff | Gayness trumps all, I'm a fucking show! |
| 36.286 | 5.90 | jeff | Gayness is the best trait of all! |
| 43.429 | 5.90 | jeff | I am the king — and I'm ten feet tall! |
| 50.571 | 3.40 | jeff | I am ten feet tall tall tall! |
| 54.143 | 3.40 | jeff | Eat my giant robot ass! |
| 57.714 | 3.40 | jeff | Climb tin can — I'll shit from the top! |
| 61.286 | 3.40 | jeff | I could shit a rainbow — bow down! |
| 64.857 | 3.40 | jeff | GO! GO! GO! |
| 68.429 | 3.40 | jeff | GO! GO! GO! |
| 72.000 | 3.40 | jeff | GO! GO! GO! |
| 75.571 | 3.50 | jeff | GO! GO! GO! — GO! |
| 79.143 | 5.90 | suit | Where did I get this suit? Oh well, let's climb! |
| 86.286 | 5.90 | suit | Up the tall pillar, a gay fucking guy! |
| 93.429 | 3.40 | suit | Suit up, suit up, here we come! |
| 97.000 | 3.40 | suit | My cock throbbing, feel it squirt! |
| 100.571 | 3.40 | suit | I'm so hard, not for this idol! |
| 104.143 | 3.40 | suit | Redline ready, watch me run! |
| 107.714 | 5.90 | suit | Hand over hand, up the redline! |
| 114.857 | 5.90 | suit | Power to the max — REDLINE ROCKET! |
| 122.000 | 3.40 | suit | I'm the best — yes, I'm coming for Jeff! |
| 125.571 | 3.40 | suit | Ten feet tall? I'm not impressed! |
| 129.143 | 3.40 | suit | One tall pillar, one giant step! |
| 132.714 | 3.40 | suit | Redline rocket, take the crown! |
| 136.286 | 3.45 | jeff | GO! GO! GO! |
| 139.857 | 3.45 | jeff | GO! GO! GO! |
| 143.429 | 5.30 | suit | GO! GO! GO! — REDLINE ROCKET! |

(GO cards ignore `who` in `pillar.gd`; the last card is tagged `suit` because its content is the hero catchphrase.
The 4-line choruses s6/s8 use a 3.4 s caption every 3.5714 s bar-pair, leaving a 0.17 s gap.)

## Gameplay text notes

- Rev 5 taunt texts live in `assemble.py` `TEXT["jeff"]` (taunt_1/10/11 + shit_call shortened, see table above).
- `assemble.py` `TEXT["duets"]` / `TEXT["barks"]` carry the catchphrase in their text fields (`duet_4`:
  "REDLINE! REDLINE ROCKET! COMING IN HOT!", bark `punch`: "REDLINE ROCKET!"); the installed `vox_suit_duet_4.ogg`
  + `vox_suit_bark_punch.ogg` were re-voiced to match in rev 4 (`build_vox_piper.py --clips=duet_4,punch`, copied in by hand;
  2.156 s peak 0.823 / 1.060 s peak 0.835).

## Regenerate (work dir `%TEMP%\opencode\pillar_work`; Piper is light, SoulX is 2.8 GB — ONE SoulX process at a time)

1. SUIT hero WAVs: `python tools/pillar_audio/build_vox_piper.py --suit-song` → `WORK/suit_song/{s2a,s2b,s3a,s3c,s3b,s3d,s4a,s4b,s6a,s6c,s6b,s6d,rocket}.wav`
   + `WORK/vox_manifest.json` (installed oggs and `vox_jeff_*` untouched; Piper is stochastic, so all 13 WAVs are redrawn
   each run — durations may shift ~±0.1 s, still inside their slots).
   For the two rev-4 gameplay clips only: `--clips=duet_4,punch` → `WORK/suit_clips/*.ogg` (QA then copy by hand).
2. SoulX takes are already on disk (re-render only if missing): `WORK/soulx5/out/{a1_v5,intro_s5_b,s2b_v5,ts3_1..4}.wav`
   (rev-5 intro sheet, `soulx_meta5.py`; ts3_3 came from the `soulx_meta7.py` candidate run), `WORK/soulx2/out/{a1,go1,go3}.wav`,
   `%TEMP%\opencode\pillar_soulx\out\intro_s5_a.wav`; gameplay `WORK/soulx4/out/*` (`soulx_meta4.py`, 9 pace re-renders),
   `WORK/soulx6/out/{taunt_9,taunt_10}.wav` (`soulx_meta6.py`), `WORK/soulx3/out/{taunt_3,4,6,8}.wav`.
   Render command: `"%TEMP%\opencode\soulx_venv\Scripts\python.exe" tools/pillar_audio/soulx_run.py --prompt_wav WORK/soulxN/prompt.wav
   --prompt_meta WORK/soulxN/prompt.json --targets WORK/soulxN/index.json --target_dir WORK/soulxN/targets --out_dir WORK/soulxN/out --n_steps 10`.
3. `python tools/pillar_audio/build_songs.py --only intro` → `pillar_intro.ogg` + `WORK/intro_captions.json` (28 cards) +
   `WORK/intro_marks.json`. Vocal bus auto-balanced to bed +5.5 dB over active sung frames; master target RMS −19 dBFS,
   high shelf +7 dB, mud cut 0.22; encode→decode→trim to decoded peak ≤0.855 (rev 5: 2 passes → 0.820, RMS −19.87 dBFS).
   `--only loop` rebuilds the (unchanged) loop; without `--only` both are rebuilt.
4. `python tools/pillar_audio/assemble.py --no-duet` (re-encodes the rev-5/rev-6 taunt takes from `soulx6`/`soulx4`, leaves
   already-installed rev-3 takes taunt_3/4/6/8 byte-identical, then writes `WORK/data_pillar_audio.json`) → copy to
   `godot/hula/data/data_pillar_audio.json`. Add `--no-install` to only re-measure + write the JSON.
   The single `CHECK` row for `vox_suit_bark_redline` is the pre-existing slapback tail of that untouched clip.
5. QA: `python tools/pillar_audio/qa2.py` (length, peaks, RMS per Act-1 part / section, bands, loop seam);
   `python tools/pillar_audio/qa_captions.py` (decoded length/peak/clipping/section RMS, caption overlap, vocal-source
   collisions, per-caption vocal-bus presence from the soulx5/soulx4/soulx3/soulx2/soulx1 + suit_song sources).
   Pace table + ASR helpers from rev 5 live in `WORK/pace_measure.py`, `WORK/asr_intro_v5.py` (WORK is temp).
