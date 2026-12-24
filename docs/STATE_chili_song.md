# STATE: chili dog guy's song (user, 2026-12-24: "This will be a techno upbeat song ... Come up with the beat and instruments")
- Backing track: `python3 tools/chili_song/build_beat.py OUTDIR [WORK]` (~30 s). `STEMS=1` writes every bus. 128 BPM, G minor, 62 bars, 119 s. Two files: the beat, and the sung song.
- The hook is the user's own recording (not in the repo): CHI jumps to about Bb4, "-li dogs" falls to about F3; beats 0 and 2, "cha cha cha CHILI dogs" on 3.5 4 4.5 5, a low "chili dogs" on 7. 0.94 s between CHIs = two beats at 128.
- Sections (bars): intro 4, chorus 8, verse 8, Pokemon part 8, drop 8, piano ballad ("It's okay that Jeffs gay") 8, awkward silence 2, build 4, final chorus 8, outro 4. Two bars per lyric line. "Pokemon" part has its own melody, never the real theme.
- USER RULES (2026-12-24): "Don't use my voice" = their recording is never in the song and never a voice reference; it only gave the rhythm and pitch shape. They picked option "1": a made-up voice sings all their lyrics. Do not change the words.
- Voice: SoulX-Singer with VocalSet m4 `row_straight` as reference (CC BY 4.0, fetch with tools/remotezip.py, alignment tools/scratch/soulx/m4_row_straight_align.json). Jeff and the vaquero are m9. It sings the written notes within half a semitone, even Bb4 -> Bb3 in a third of a second.
- "dogs" must be written D AO1 G S: with G Z it is heard as "dolls", with AA1 as "darts".
- Steps: `soulx_meta_chili.py WORK m4.wav ALIGN` -> `soulx_run.py` (25 s a line, seeds into WORK/s1, s2) -> `singer.py WORK` (picks takes) -> `build_beat.py OUT WORK` -> chili_song.wav. Work dir now: /tmp/pw/cds/w.
- Next: the user's verdict on the sung version. Nothing is in the game.
- Sung version made 2026-12-24: 119 s, -9.3 LUFS, every take word-perfect alone. In the full mix "aren't gay" is the weakest line (the speech check misheard it three times); re-record it first if the user can't make it out.
- The chosen takes are kept as `tools/chili_song/takes/{sing,dbl}.NAME.flac`; to remix without the singer turn them back into WORK/sing/NAME.wav and WORK/dbl/NAME.wav.
- A long rest at the end of a target makes SoulX hold the last word ("every dooooo"): cut it to 0.4 beat (done in target()).
- v2 (user, 2026-12-24, verbatim): "Let's try a deeper and dumber voice also a few lyric changes change the first line to "Hey It's Jake and I want to say!" and the line about Patrick to "Patrick's butt is m'kay"" and "Clean up anyrhing that can be improved too".
  Voice now VocalSet m6 `row_straight` (tools/chili_song/m6_align.json), sung an octave down (OCT=-12), throat FORM=.88 and slouched notes DUMB=1 in singer.py. m4 high version = OCT=0 FORM=1 DUMB=0 with the takes of commit 65a6cb51.
  Clean-up: conga fills at phrase ends, chopped syllables in the drop, de-esser, "chili dogs" that fits the F chord (72 60 57), band drops out on "aren't". Work dir /tmp/pw/cds/w6.
- v2 mixed and sent 2026-12-24 (chili_song_v2.mp3, -8.9 LUFS). Weakest words in the mix by speech check: "butt holes" in the first chorus, "um". Next: the user's verdict on the deep voice.
