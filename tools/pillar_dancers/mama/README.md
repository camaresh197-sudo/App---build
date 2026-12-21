# Pregnant mama (pillar dancer slot 4)
36,494 tris (limit 40k), 67 bones, 18 face shapes, 11 eight-beat clips. `mama.blend` is the finished model.
Body: MakeHuman HM08 base mesh, targets and rig weights (CC0 1.0, makehumancommunity/mpfb2 `src/mpfb/data`; set `MPFB_DATA`).

1. `blender -b --factory-startup -P geo.py -- g.blend` : shape, clothes, hair, jewellery, rig, weights, face shapes (+ `g.npz` paint data)
2. `python3 tex.py g.npz TEX 1` : paints all textures (needs numpy, scipy, PIL)
3. `blender -b --factory-startup -P build.py -- g.blend TEX out.blend out.glb` : materials, clips (`moves.py`), export
4. copy the glb to `godot/hula/art/pillar_mama.glb`, run `godot --headless --path godot/hula --import`
5. `python3 lipsync.py` : mouth events for the GO! GO! GO! shouts

`view.py` renders contact sheets (`--views`, `--keys v_AA=1`, `--action mama_twerk --frames 0,13`). In game: `scripts/pillar_mama.gd`.
