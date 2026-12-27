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

## v6 draft (user, 2026-12-26: "One more audit on the chili dogs song for any improvements that can be made")
- REVERTED 2026-12-26 (user: "Revert the chili dogs song back to the last one"): the game plays v5 again, the exact file of c14cf2ad; v6 stays as stems/jake_chili_dogs_v6.
- Was in the game from b5be3e04 (user: "put it in the game"; pushed 2026-12-26, phone build passed). build_v5.py now makes v6 (v5 itself = the scripts at commit f8a5f1c4). Same words, length, tempo and kicks, except the punchline stop below. Clean version not redone.
- Found in v5 and fixed:
  - "Not Jeff" heard as "Not yet": the de-esser ate the F, a record scratch sat on it (bar 10), the room echo covered it (bar 26). 5 hearings per line, word match: c4 .40 -> .84, c3 .71 -> .83, f4 "are okay" now heard, p3 .88 -> .82, rest equal.
  - Last chorus: "okay" is a long D over an E flat chord -> G minor bar; the band stops for "are okay" (beats 26-28.6) and slams back, where it was nearly empty for 3.5 beats.
  - "dogs" on B flat over F chords (c2, p2, last line) -> A.
  - Phrases starting 60-140 ms late pulled in (video games, the last "chili dogs" of p3, second one of the outro).
  - Phone speaker: the drop was 3 dB quieter than the chorus (one speaker loses its wide synths, no overtones in the bass) -> up 1-2 dB, narrower. Ballad 2 dB down for contrast. Band up to 2 dB up where he is silent.
  - Last chorus opens with a different take; MP3 peak +0.2 -> -0.4 dB.
- Listening model says the same as v5 (enjoyment 7.25 -> 7.21, quality 7.96 -> 7.96): polish, not a leap. Its noise is about .1 per window.
- Tried and dropped: piano entering late in the ballad (6.77 -> 6.40), brighter consonants everywhere, general hat ducking.
- Quick loop: `CACHE=f.npz` on build_v5.py, then `check/remix.py f.npz OUT WORK`; at most two at once (memory).
- Next: a new clean version if the user wants one (offered, not asked for).

## v7, no dips (user, 2026-12-26: "it seems like you silenced the music to make the words clearer. Render four lines at a time. I'll approve them individually")
- RULE: the music never makes way for the words. Taken out of v6: band stop under "are okay", 2 dB lower band while he sings (GAP), treble cut on consonants (SPOT), quieter ballad. Also filled: older stops under "I want", "Not Jeff", "aren't gay", the last "chili dogs". Kept: tape stop at "Oh wait um".
- Words heard .896 (v6 .901, same run). build_v5.py makes v7 now; `cutlines.py SONG.wav OUT FIRST LAST` cuts the lines. The game still plays v5.
- Approval: lines 1-4 sent, none approved yet. Next: his answer, then lines 5-8 (24 in all).
- Line 1: "kind of crackle sounding" (user). Suspects: the pan sizzle under it (hiss + pops; the voice's raw take has no extra spikes) and the `air` fuzz in lead(). Sent A = `SIZ=0`, B = `SIZ=0 AIR=0`; make the picked one the default.
- A and B did not fix it (user). Sent C = `HP=250`, D = `HP=250 SOLO=1` (no doubles, harmony or octave-down WORLD copy under i1). Sizzle and air left as before.
- C/D: "It just feels like it's breaking the voice" (user). Sent E = `RAW=1 SOLO=1` (take as sung, in the song) and F = the take alone.
- E/F: "very harsh. I don't think the effects had anything to do with it" (user). i1 take: upper mids (2-5k vs .2-2k) +1.0 dB, most lines -6..-13. Sent G = `SOFT=1`, H = `SOFT=2` (soften.py, with RAW=1 SOLO=1). If still harsh: re-sing i1 (SoulX is at /home/user/soul-ailab/soulx-singer).
- Line 1: user picked G (softened). "say" broke up: the TAKE drops from ~470 to 395 Hz at 3.6 s (user: broke before any change). Fixed by hold.py (re-pitch tail); softener also keeps the sung loudness. These are the i1 defaults (raw, soft, solo). Sent 01I, waiting.
- 01I voice is good, "but I want the effects back" (user): i1 has its gang/harm stack again (r held too). Sent 01J.
- Line 1 (01J) APPROVED. Lines 2/3: heard "dog" (user): the second "dogs" had no s in the takes; esses.py adds his own s (also v4, p2, o1). Sent 02B, 03B. Line 4 not judged yet.
- Lines 1-4 ALL APPROVED (user). Sent 5-8, waiting.
- Lines 5-8 APPROVED (user). Sent 9-12, waiting.
- Line 9 "says chili dog": s was faint and gate-clipped; esses v4 louder+earlier. Sent 09B. 10-12 not judged.
- Lines 9 (09B) to 12 APPROVED (user). Sent 13-16, waiting.
- Line 14 "It should be It's okay": b1 trim (.11 s) was not applied in v5 (gate, not gate_new); esses.its does it. Sent 14B. 13,15,16 not judged.
- 14B heard "oots okay" (user): take vowel is wrong. Sent 14C (i1 vowel + take's ts, default) and 14D (ITS=word).
- Line 14 = 14C ("Use the new one", read as C, the new i; default). Lines 1-16 APPROVED. Sent 17-20.
- Line 17: "m'mkay like Mr Mackey" (user; heard "m Kay"): esses.mkay hums b5's m over b4's "em"+gap. Sent 17B. 18-20 not judged.
- 17B "That mm is too long" (user): hum now 1.17-1.31 s of the take. Sent 17C.
- 17C: right length, "not blend in with the Kay" (user): hum now ends on the k burst, glides up, level matched. Sent 17D.
- 17D "pitch of the mm is not correct" (user): sent 17E (mm on kay's note 70, default) and 17F (MM=67).
- User sent a sample clip "Like this" (session uploads, mkay_.mp3; measured only, never used as audio): mm .22 s low and sagging, 60 ms stop, kay +6 semitones. Sent 17G. 18-20 not judged.
- 17G not commented on; user sent umm.mp3 "Line 18 like this" (measured only): spoken, esses.umm. Sent 18B. 19-20 not judged.
- 18B: "You changed the voice" (user). Now only cuts/spaces his processed line (no re-pitching). Sent 18C.
- 18: second clip uhhhh.mp3 "Like this instead" (measured only): slower, long um; his voice spliced/looped, no re-pitch. Sent 18D.
- 18D: "Why is ummm said so weird?" (looped pieces stuttered). um now one smooth WORLD stretch on its own note. Sent 18E.
- Lines 17-20 APPROVED (user: "Those are all good now"). Sent 21-24, waiting. After approval: put v7 in the game only on the user's word.
- ALL 24 LINES APPROVED (user). Full song = stems/jake_chili_dogs_v7.mp3. NOT in the game yet: ask. Phone (origin/godot) still plays v6; local game file is v5 (revert unpushed).
- v7 IS in the game (user: "Put the approved song in the game and push it and push El taquito").
