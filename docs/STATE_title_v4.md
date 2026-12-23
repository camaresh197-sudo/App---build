# STATE: title screen quality pass (Wren, user 2026-12-23)
User, exact words: "Work on the quality of the title screen. The characters in the pictures are super low poly, the buildings are low poly, add another 30 seconds to it with new visuals. I want very high quality visuals. add detail and definition to the hero model to make it look better do that too" / "Add more complexity in the song too" / "More complicated melody, very high quality instruments"
Rules that still hold: song and card crude, sweary, violent, NOT sexual, never mention the enemies; user approved the words of verse 1 and the chorus (docs/STATE_title.md). Push only on the user's go-ahead.
## Plan
1. Song: 60 bars = 96 s = 240 beats at 150 bpm (was 40 / 64 s). intro 4 | verse 8 | chorus 8 | break 4 | verse2 8 | chorus2 8 | bridge 8 (slow, minor, dead serious) | solo 4 (trumpets against guitar) | chorus3 8 (up a tone, everything). Sampled instruments (CC0) instead of FluidR3, more chords, countermelodies.
   Bridge words: "My mama cried when I came back home / So I sold her teeth and I stole her phone / I shit my pants at my father's grave / The priest said son, you can not be saved". Last chorus line 2: "They locked me up and I ate the key".
2. Paintings: rebuild with MakeHuman people (CC0 clothes, hair, skins: files.makehumancommunity.org) and Poly Haven models/textures (CC0), Cycles, 1280x960+, town 2560+, lighter paint filter.
3. New scenes for beats 160..240 in title_card.gd (LOOP 160 -> 240).
4. Hero: finer detail in tools/hero_outfit (glb) + face maps.
## Tools here
Scratch /tmp/pw/ti (w3 = song work dir with chosen takes, sx.sh = singer, st.sh = title stills), /tmp/pw/sfz = samples, /tmp/pw/mh = people assets. Other GitHub repos can only be read by plain `git clone` (add_repo read), release zips not tried.
## Facts (2026-12-23)
- Song: `JOBS=2 python3 tools/title/build_title_song.py /tmp/pw/ti/w4 [--dry]` (~1 min with cached parts, run in the background; without `--dry` it writes piece_of_shit.ogg + data_title.json and masters). Takes: `sx.sh` seeds -> `pick_takes.py W` -> W/sing (best) + W/dbl (second best, gang + harmony). Dry mix levels checked: choruses lift 3 dB over the verses.
- Git's crlf conversion corrupts sample repos: clone with `.git/info/attributes` = `* -text -eol`. Snare folders are center/rimshot/sidestick. VSCO timpani hits are at fixed pitches 41.5/46.8/49.5/52.4/54.6.
- Paintings: `scenes.py` (kit.py = materials/props/camera, people.py = MakeHuman people through MPFB, fx.py = real fire simulation -> flame_0..6.png). All 15 scenes + town written and previewed. Previews `/tmp/pw/t4/q.sh .5 12 NAME`, finals `/tmp/pw/t4/fin.sh .85 32 NAME` -> /tmp/pw/t4/F, then `paint_poster.py /tmp/pw/t4/F`.
- fx.py leaves `waveletNoiseTile.bin` in the folder it is started from: delete it, never commit it.
- Fire: render it on BLACK and add it as light; a transparent PNG loses the glow. Colour comes from a ramp over brightness (end of fx.py).
- The hero in the paintings is a GLB exported from the game (`export_hero.gd`, needs xvfb + opengl3): re-export after every change of the hero, or the pictures show the old one.
- Hero: `_sculpt()` in hero3d.gd = `sculpt()` in tools/hero_outfit/face.py (keep both the same): cheekbones, hollows, jaw taper, chin, brow. New gestures mourn, brawl, glory. Outfit: folds, welt pockets, creases baked in (build.py cloth, f_slv).
- title_card.gd: LOOP 240, sections BRIDGE 160, SOLO 192, C3 208; scenes mamahome, teeth, grave, church, saloon, jail, xmas2.
## Left
The user looks at the clip; push to godot only on their go-ahead. Optional: second singer takes for b2-b4, d1-d4 (they use the main take twice).
- Vocal clarity: `/tmp/pw/ti/bal.py FILE` lets Whisper listen to each section of the finished mix (old song v1 = .76, new mix first try .60, now .85). `--stems` writes W/stems/*.flac so balances can be tried without a rebuild. Pause the renders (SIGSTOP blender) while measuring.
- Licence traps: the pack index says CC0 but 27 .mhclo headers say AGPL3 (frankyaye glasses, rehmanpolanski hair bun, kwnet glasses): not used. `grep -i licen FILE.mhclo` before using one.
- Export faults found and fixed: lids were painted with the look-up map (purple), irises and lower lids black (the game's normals disagree with the winding: hero() clears them).
- `skirt()` / `ankle()` in scenes.py: clothes that poke through each other (a dress under a jumper, boot shafts under trousers).
- Town = two files: `town.webp` (rendered with NOFLAME=1 into F/noflame) and `town_fire.webp` (the difference, added and moved by TOWN's shader). `/tmp/pw/t4/nf.sh` does both.
- Final song (measured on the shipped ogg after the last balance change): -12.7 LUFS, peak -0.6 dBFS (old song -13.6 LUFS), words 83 % by bal.py.
