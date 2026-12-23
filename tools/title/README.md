# The title card: how it is made
`godot/hula/scripts/title_card.gd` shows it; everything here only makes its files. 60 bars = 96 s = 240 beats at 150 bpm.
## Pictures
1. `export_hero.gd` (xvfb + `--rendering-driver opengl3`): the game's hero as GLBs, poses run, sorry, cell, swing, drink.
2. `fx.py` in Blender: one small fire simulation -> `flame_0..6.png` (set `FX` for scenes.py).
3. `scenes.py` in Blender: `blender -b --factory-startup -P scenes.py -- OUT NAME[,NAME] SCALE SAMPLES`. `_run` before `mamahome`. `kit.py` = materials, props, camera; `people.py` = people.
   The town twice: into OUT, and with `NOFLAME=1` into OUT/noflame (the fire becomes a layer of its own that the game moves).
4. `python3 paint_poster.py OUT [names]`: brushwork, printing, torn edge -> `godot/hula/art/title/*.webp`; also draws the lettering, tickets, blood and stains.
## Song
`soulx_meta_title.py` (words and melody) -> SoulX-Singer, one folder per seed -> `pick_takes.py WORK` -> `build_title_song.py WORK [--dry]` (arrangement, `sampler.py` = instruments, gags, mix) -> `master_title_song.py` -> `piece_of_shit.ogg` + `data_title.json`.
Noises sit on beats that title_card.gd also uses: change one, change the other.
## Whose things are in it (all CC0 / public domain)
- Models, materials, one sky: Poly Haven. People, clothes, skins, hair: MakeHuman / MPFB community packs marked CC0 (toigo, namuhekam, mindfront, culturalibre, onlytheghosts, joepal, spamrakuen, jartur69 and the MakeHuman team).
- Instruments: VSCO 2 Community Edition (Versilian Studios); Growlybass, Big Rusty Drums, Black and Green Guitars (Karoryfer Samples); Spanish Classical Guitar (FreePats).
