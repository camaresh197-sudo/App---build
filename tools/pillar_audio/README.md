# pillar_audio — audio for "The Pillar of Jeff"

All audio for the level is generated from scratch by the scripts in this folder (numpy/scipy synth, Piper TTS,
SoulX-Singer for Jeff's sung lines). No samples, nothing external to credit beyond the models below.

## Deliverables

| File | What |
|---|---|
| `godot/hula/audio/pillar/pillar_intro.ogg` | Opening cutscene song, 50.0 s stereo, 168 BPM, E major. 0–4.0 intro (wind/drone/bell/riser), 32 bars 4.0–49.714, final crash 49.714, ring-out to 50.0 |
| `godot/hula/audio/pillar/pillar_fight_loop.ogg` | Seamless instrumental loop, 16 bars, 1,008,000 samples (22.857142857 s), stereo, peak ~0.80 |
| `godot/hula/audio/pillar/vox_jeff_taunt_1..6.ogg`, `vox_jeff_shit_call.ogg` | Jeff spoken lines (Piper `en_US-bryce-medium`, same voice as the game's Piper lines) |
| `godot/hula/audio/pillar/vox_jeff_duet_1..4.ogg` | Jeff sung duet calls (SoulX-Singer, same model + timbre as the shipped victory clips A0/C4 etc.) |
| `godot/hula/audio/pillar/vox_suit_duet_1..4.ogg`, `vox_suit_bark_{punch,redline,hurt,win}.ogg` | Hero robot-suit voice: Piper `en_US-ryan-high` through the robot chain (pitch −1.3 st, saturation, 98 Hz ring-mod blend, slapback, vocoder presence) |
| `godot/hula/audio/sfx_{suitup,charge,punchfire,clank,servo,boost,spark,bonk,block,alarm}.ogg` | Ten synthesized one-shots (mono, 44.1 kHz, q5) |
| `godot/hula/data/data_pillar_audio.json` | Timings/captions/paths for the level script (UTF-8, no BOM) |

## Scripts (run from the repo root, `py`/`python` 3.12)

1. `python tools/pillar_audio/soulx_meta.py %TEMP%\opencode\pillar_soulx`
   Builds the SoulX prompt from the shipped SoulX clip `godot/hula/audio/vox/C4.ogg` (the VocalSet m9 WAV was not in
   the offline cache; a shipped m9 clip gives the identical model timbre) and the note/duration targets for
   `intro_jeff_0` ("Gayness is the best trait of all!", 1.9 s, placed at 1.95 s in the intro),
   `intro_s5_a`, `intro_s5_b`, `duet_1_jeff` .. `duet_4_jeff` (melodies in E major, MIDI 64–69 = Jeff's tenor range).
2. `"%TEMP%\opencode\soulx_venv\Scripts\python.exe" tools/pillar_audio/soulx_run.py --prompt_wav %TEMP%\opencode\pillar_soulx\prompt.wav --prompt_meta %TEMP%\opencode\pillar_soulx\prompt.json --targets %TEMP%\opencode\pillar_soulx\targets\index.json --target_dir %TEMP%\opencode\pillar_soulx\targets --out_dir %TEMP%\opencode\pillar_soulx\out --n_steps 16`
   CPU-only SoulX render (~1.5–4 min per line, ~12 min total). Uses `%TEMP%\opencode\soulx_local` (repo + model.pt).
3. `python tools/pillar_audio/build_vox_piper.py %TEMP%\opencode\pillar_work`
   Writes Jeff taunts + shit_call, all SUIT clips (to `godot/hula/audio/pillar/`) and the SUIT song lines / GO! shouts
   as WAVs to the work dir. Piper is stochastic: durations vary by a few 10 ms between runs; re-run step 5 after.
4. `python tools/pillar_audio/make_sfx.py`
   Writes the ten `sfx_*.ogg`. Each OGG is decoded after encoding and gain-trimmed so the decoded peak is ≤ 0.86.
5. `python tools/pillar_audio/build_songs.py`
   Renders the intro and the loop (`synthlib.py`: additive band-limited saw/square, drums, gated-reverb snare,
   ping-pong arp delay, soft-knee master limiter, mud cut + high shelf). Mixes in the SUIT lines, GO! shouts and
   Jeff's intro lines at bar 16/18. Writes `pillar_intro.ogg` / `pillar_fight_loop.ogg` and
   `%TEMP%\opencode\pillar_work\intro_captions.json`. OGGs are decoded after encoding and trimmed until the
   decoded peak is ≤ 0.87 (intro) / 0.80 (loop), because Vorbis overshoots dense HF transients.
   The loop is rendered on a periodically wrapped timeline (events past the end fold onto the start, circular
   reverb/delay), so the seam is continuous: no click, no gap.
6. `python tools/pillar_audio/assemble.py`
   Cuts Jeff's SoulX duet calls into `vox_jeff_duet_N.ogg` (mono 44.1 kHz, 10 ms lead-in, content + 80 ms tail),
   writes `%TEMP%\opencode\pillar_work\data_pillar_audio.json` (copy it to `godot/hula/data/`), and prints the
   verification table (ffprobe vs decoded duration, channels, lead-in, tail, peak, RMS).
7. `python tools/pillar_audio/qa.py songs|vox` — band balance, per-section RMS, Whisper transcripts of the vocal clips.

## Notes

- Intro 0–4 s: wind + drone swell + distant bell, plus Jeff's a cappella SoulX line "Gayness is the best trait of all!"
  at 1.95 s (`intro_jeff_0`, dry with a short stereo reverb; first caption card), riser 3.10–4.0, crash on 4.0.
- Intro timeline: S1 bars 0–3 GO stabs, S2 4–7, S3 8–11, S4 12–15, S5 16–19 (Jeff: C#m A E B),
  S6 20–23, S7 24–27 (hook, full band + riser), S8 28–31 (E B C#m B build), final E crash at 49.7143 s.
- Chords: E major family (`E B C#m A`, pre-chorus `A B C#m B`, Jeff `C#m A E B`, hook `E E D E`).
- Caption texts/times live in `build_songs.py:intro_captions()`; the other texts live in `build_vox_piper.py`
  (`JEFF_TEXT`, `SUIT_TEXT`, `SHIT_CALL_TEXT`, `SUIT_SONG`) and `assemble.py` (`TEXT`). Keep the three in sync.
- TTS spellings sometimes differ from the displayed text for pronunciation only (e.g. "RED LINE!" for "REDLINE!",
  "SUIT WON!" for "SUIT ONE!", "J, E, F, F!" for "J-E-F-F!"); the JSON `text` fields always hold the display text.
