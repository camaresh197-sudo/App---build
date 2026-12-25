# STATE chili dogs v5 (user 2026-12-25, issue #9: "See if that version is better than the one in the game. Do your own seperate audit and make improvements where you see fit. Anything besides lyrics can be changed")
- v5 IS in the game (user, 2026-12-25: "Put it in the game"): `jake_song.ogg` = `stems/jake_chili_dogs_v5.mp3`. Same words, 119.25 s, 128 BPM, kicks within 1 ms of the game's song, so jake_level.gd needs no change.
- Rebuild (85 s): takes to wav in WORK/{sing,dbl}, `VSCO=<vsco-2-ce> python3 tools/chili_song/build_v5.py OUT WORK` (singer_v5.py, master_v5.py; `VOXDB`, `RIDES`, `LUFS` env). Checks: `tools/chili_song/check/` (cmp = levels, judge = listening model, hearlines = words heard).

| | game | Greg v4 | v5 |
|---|---|---|---|
| Listening model, enjoyment | 6.85 | 6.62 | 7.25 |
| Listening model, quality | 7.71 | 7.73 | 7.96 |
| Words heard in the mix (small.en) | .768 | .838 | .899 |
| True peak dBTP | +0.8 | -0.4 | -1.0 (wav) |
| Median crest, chorus dB | 8.4 | 7.7 | 9.8 |
| LUFS | -8.1 | -8.5 | -9.1 |

The scores were also used to tune v5, so they lean its way; nobody has listened to it but the user.
- Audit of v4: clearer words in places, but it drops the hits the user added to their remaster; intro line garbled ("Hate is jig"); less punch and air (dynamic loudnorm after tanh); dropmel uses one interval shape on every root, so E natural over Gm and Ab over Eb; sustained sub on the same notes as the bass.
- Audit of the game's song: peaks over full scale; "Video games and" in the last chorus is chopped by `gate()`; WORLD resynthesis buzz on every line; verse sits on Gm for 6 bars; last chorus is a copy of the first.
- v5 changes: PSOLA tuning, real doubles and chord harmonies, echo throws; square-wave synths answering the hook; new drop tune, twice; moving verse chords; last chorus and outro up a whole step (build goes to E); cello and violas in the ballad; button ending; the user's hits kept (`takes/user_hits.flac`); lookahead limiter, no loudnorm.
- Weakest words left: "Jeff" in "Not Jeff" (heard "Not yet").
- USER (2026-12-25): "I feel like the horn takes away some of the retro/techno vibe" -> no brass and no strings outside the ballad; the same riffs on retro synths (`synth()`).
- Clean version (user: "a filtered version based on the previous filtered one"): `stems/jake_chili_dogs_v5_clean.mp3`, not in the game. `CLEAN=1` + WORK with `takes/clean.*` over the five lines c3 p3 f4 b3 b4. "Big butts are okay" (final chorus) is the muddiest line.
- Next: the user's verdict in the game.
