# Credits

## Victory song vocals

The non-Patrick lines (`godot/hula/audio/vox/` A0, A2, E2, E3, E3fin, D0, D4, D6, C4, C6) are sung by
SoulX-Singer (Soul-AILab, Apache-2.0), voiced from a reference recording in VocalSet:

> Julia Wilkins, Prem Seetharaman, Alison Wahl, Bryan Pardo. "VocalSet: A Singing Voice Dataset."
> ISMIR 2018. https://doi.org/10.5281/zenodo.1442513 — licensed CC BY 4.0
> (https://creativecommons.org/licenses/by/4.0/). Used: male9, excerpts/straight, "row" (first 6.45 s),
> as the voice reference only; the game's lines are new performances generated from it.

The other lines (A4, A6, E0, E1, C0, C2, D2) are Piper TTS (en_US-patrick-medium) re-pitched with WORLD.
Scripts: `tools/scratch/soulx/` (make_meta.py, cut_takes.py, install_takes.py).

## Title song and title card

"Piece of Shit" (`godot/hula/audio/title/`) is an original song, built by `tools/title/build_title_song.py`.
Its instruments are recordings played by `tools/title/sampler.py`, all CC0: VSCO 2 Community Edition (Versilian Studios),
Growlybass, Big Rusty Drums and Black and Green Guitars (Karoryfer Samples), Spanish Classical Guitar (FreePats).
The noises are synthesised.
Its vocal is SoulX-Singer (Soul-AILab, Apache-2.0) from the same VocalSet reference as above (CC BY 4.0), shifted with WORLD.
The trailer voice is Piper (en_US-ryan-high).

The poster's pictures are built and rendered by `tools/title/scenes.py` and painted by `paint_poster.py`. Models, materials
and one sky: Poly Haven (CC0). People, clothes and skins: MakeHuman / MPFB with CC0 packs (toigo, namuhekam, mindfront,
culturalibre, onlytheghosts, joepal, spamrakuen, jartur69, the MakeHuman team). Lettering:
Alfa Slab One and Anton (SIL OFL 1.1), Special Elite and Permanent Marker (Apache License 2.0). Licence texts:
`tools/title/fonts/`, and beside the two fonts the game ships in `godot/hula/fonts/`.

## Chili dogs song (not in the game yet)

Built by `tools/chili_song/build_beat.py`: synths made in code; guiro, cowbell, congas, piano, strings and cymbals from VSCO 2
Community Edition (Versilian Studios, CC0). Sung by SoulX-Singer (Apache-2.0) from VocalSet male4, excerpts/straight, "row"
(CC BY 4.0, cited above) as the voice reference only, adjusted with WORLD.

## Boss fight sound effects

`godot/hula/audio/sfx_fart.ogg`, `sfx_plop.ogg` and `sfx_splat.ogg` (Jeff shitting his pants in the boss fight) are
synthesised from scratch by `tools/boss_duet/make_sfx.py` (no samples or recordings used).

## Pillar outro heartbeat

`tools/pillar_audio/heartbeat_cc0.flac` (Jeff's heart in `godot/hula/audio/pillar/pillar_outro.ogg`): "heartbeat single sound" by
Independent.nu, https://opengameart.org/content/heartbeat-single-sound, CC0. Cut into its two beats and re-pitched by `tools/pillar_audio/build_outro.py`.

## Jake fight sound effects

`godot/hula/audio/fight/` is built by `tools/jake_fight/build_sfx.py`: cuts of the recordings below (`tools/jake_fight/rec/`, made by `cut_rec.py`),
layered with synthesis. `godot/hula/audio/jake/` (all but the song) is built from the same recordings by `tools/jake_model/sounds.py`. All from freesound.org (`https://freesound.org/s/<number>/`), all CC0:
"Jump Landing [remix MentalSanityOff's jumping 148796]" by qubodup (172960); "Rubber Shoe Squeak.wav" by baidonovan (187343); "vomit.wav" by arnaump (232540); "Apple Bite" by phatcorns (250106); "body_hit.wav" by insanity54 (276600); "swing.mp3" by GaussTheWizard (367182); "shield guard" by nekoninja (370203); "FX_005_footstep_stone_l.wav" by d00121058 (390764); "Strong Melee Swing" by SypherZent (420670); "Jump end.wav" by BehanSean (422419); "Gagging / Vomit / Throwing up" by Breviceps (446001); "Hitting in a Face" by florianreichelt (460509); "Punch 2 - Heavy.ogg" by steveuk87 (490769); "Jacket/Cloth Rustle 9" by brandondelehoy (494797); "Wet Splat 1.mp3" by nebulasnails (495118); "Swinging axe.mp3" by ZHRØ (514162); "20 Throwing Up.flac" by D.jones (528790); "Vomitus 1" by magnuswaker (530062); "Splats.wav" by jjxmf (551449); "Power Kick, Body Impact, 7x" by Kinoton (586841); "human_vomit_puke_barf.wav" by Vaporpup (587160); "GrabItemCloth.wav" by CJspellsfish (609569); "Foot Skid on Wood 01.m4a" by WhiteFire43 (641386); "Realistic slaps / punches" by soundchad1 (665239); "fight - grab impact with clothing rustle.wav" by vestibule-door (669670); "S03-22 Two body falls on wood.wav" by craigsmith (675927); "quick woosh" by florianreichelt (683101); "357 Magnum Revolver Gunshot" by Shark_Anthony (683186); "Unholster Gun" by qubodup (688765); "Foley, Grab Leather, Soft" by Kinoton (719963); "Medium Stick Whooshes, Multiple Takes 02" by HECKFRICKER (728719); "Whoosh 03" by velcronator (733890); "Hits & Fight - Punching" by Vrymaa (753427); "DSGNImpt_Deep Cinematic Impact 1_ZAZZ" by zazz.sound.design (754420); "DSGNImpt_Deep Cinematic Impact 2_ZAZZ" by zazz.sound.design (754421); "DSGNImpt_Deep Cinematic Impact 4_ZAZZ" by zazz.sound.design (754423); "jump_asphalt_04" by m7med807 (792768); "Glass Bottle Shatter" by decadylan (825803); "Realistic Wet Throw Up" by DanJFilms (845166); "Person Rolling on Floor Clothing Rustle" by KoimeMatsuchiya (872226).
