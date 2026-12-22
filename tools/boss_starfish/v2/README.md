# Patrick v2 (game file `godot/hula/art/patrick.glb`)
Only the meshes are new. Nodes, skeleton (90 joints), 39 clips and 47 face shapes come from the old GLB, kept in git as `070793ca:godot/hula/art/patrick.glb` (RIG below).

    blender -b --factory-startup -P geo.py -- RIG.glb g.blend          # also writes g.npz
    python3 paint.py g.npz TEX 1 body   (and head, cloth; independent, run in parallel)
    blender -b --factory-startup -P export.py -- g.blend TEX gm.blend mesh.glb
    python3 ../../boss_jeff/v2/splice.py RIG.glb mesh.glb OUT.glb

- `body.py` MakeHuman HM08 (CC0) posed on his bones, `kit.py` helpers, `build_parts.py` mohawk, spikes, boots, belt, piercings, `atlas_p.py` UV layout, `flyer.py` makes the flyer on his tee from a head render.
- `paint.py` imports helpers from `../../boss_jeff/v2/tex.py`.
- New texture files must be imported VRAM-compressed (see `../../boss_jeff/v2/README.md`).
- Keep the skin dark and rough: the stage spots bleach lighter purple to pink.
