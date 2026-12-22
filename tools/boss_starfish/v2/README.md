# Patrick v2 (game file `godot/hula/art/patrick.glb`)
Source is the old GLB, kept in git as `070793ca:godot/hula/art/patrick.glb` (OLD below): star head, 47 face shapes, 90 joints, 39 clips.
`fluid.py` adds 10 swinging bones and reworks the clips; the meshes are new.

    python3 fluid.py OLD.glb RIG.glb                                  # rig + clips, 5 s
    blender -b --factory-startup -P geo.py -- RIG.glb g.blend          # also writes g.npz
    python3 paint.py g.npz TEX 1 body   (and head, cloth; independent, run in parallel)
    blender -b --factory-startup -P export.py -- g.blend TEX gm.blend mesh.glb
    python3 ../../boss_jeff/v2/splice.py RIG.glb mesh.glb OUT.glb

- `body.py` MakeHuman HM08 (CC0) posed on his bones, `kit.py` helpers, `build_parts.py` mohawk, spikes, boots, belt, piercings, `atlas_p.py` UV layout, `flyer.py` makes the flyer on his tee from a head render.
- `paint.py` imports helpers from `../../boss_jeff/v2/tex.py`.
- New texture files must be imported VRAM-compressed (see `../../boss_jeff/v2/README.md`).
- Keep the skin dark and rough: the stage spots bleach lighter purple to pink.
- `fluid.py`: clips in `TOUCH` keep hips and wrists where they were (they meet Jeff or a prop); add new contact clips there. Feet never move. The game itself springs mohawk, tail and belly rotation (`_springs` in boss.gd), so do not bake those.
- Triangle budget 100k: the two DECIMATE ratios in `geo.py` set body and vest.
