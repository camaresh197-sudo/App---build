# measure/: vocal measuring scripts (Wren v34)

Saved from the session scratchpad on 2026-12-09. They print numbers, never lyric text.

- `vocmix.py VOCAL.wav OUT.wav plain|clear [TARGET_dB]`: mix a vocal over the backing track (`BACKING=`, made with `gd.py listen victory 90 backing.ogg --novox`); `clear` sets the voice by its 1-4 kHz margin over the music (W218).
- `asr_lines.py DIR CLIP...`: Whisper words recognised per line wav, with the lyric's names as a hint.
- `liveliness.py name=file ...`: pitch motion, vibrato (wobble inside voiced runs) and loudness spread (W222).
- `notecover.py RENDER.wav SHIFT CLIP...`: per-note sung share and line start/end against the game clips (W217).
- `bends.py`, `voicemeas.py`: pitch bends off the notes (W216) and pitch/formant summaries (W215).
