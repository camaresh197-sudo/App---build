# Jake's model
`python3 tools/jake_model/build.py /dev/shm/jb` builds `godot/hula/art/jake_model.glb` from the two models in `src/` (about 4 minutes), then
`godot --headless --path godot/hula --import` and `python3 tools/jake_fight/dye.py jake`. `sounds.py` builds his sounds (`godot/hula/audio/jake/`).

| | first Jake | 2-5 scan | now |
|---|---|---|---|
| triangles | 126 918 | 128 222 | 38 171 |
| draws (surfaces) | 7 | 13 | 5 |
| file | 17.7 MB | 17.4 MB | 12.5 MB |

- **Skeleton and clips:** the first Jake's 88 bones and 13 clips, copied unchanged (`glb.compare` = 0.0); only the resting place of the two eye bones moved (8.5 mm, his eyes sit elsewhere).
- **Head:** the first Jake's working head (lids, eyeballs, teeth, tongue, ears, 35 face shapes) drawn into the scan's face (`head.py`, landmarks read off both faces), the face painted new from the scan's front view (`paint_head.py`). The scan's own smears are not copied.
- **Hair:** its own mesh (5 000 triangles, strands cut out at the fringe; the front and back paintings laid on whole, drawn strands only in the band between them) (`hair.py`). **Body:** jacket, shirt, jeans and shoes of the scan on the old skeleton (`body.py`, 14 000), a lining behind open edges. **Hands, neck:** 1 500 each hand (`skin.py`). **Props:** seated on the new clothes (`props.py`, 6 800).
- Order and what each step hands on: `build.py`; one step alone: `cd WORK; python3 .../steps/NAME.py`.
- After a change of his body's width: `size` and `tube` of "jake" in `scripts/fight/roster.gd`, then `qa hands` (a holding hand may sink 25 mm at most).
