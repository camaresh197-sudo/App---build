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
