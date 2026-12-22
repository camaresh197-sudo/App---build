# The hero's outfit, hair and face textures
Built by code; the game draws them over the control rig in `godot/hula/scripts/hero3d.gd` (`_load_outfit`, `_fit_sync`, `OUTFIT` = false goes back to the old suit).
1. `blender -b --factory-startup -P hands.py -- hand.npz` (hand mesh, once; not stored)
2. `python3 build.py hero_outfit.glb hand.npz` (~22 s; build2.py and lib.py are its parts) -> `godot/hula/art/hero_outfit.glb`
3. `python3 face.py DIR` (~11 s) -> `hero_*.png` in `godot/hula/art/`, `hero_lid.json` in `godot/hula/data/`
4. Import once with `[importer_defaults] texture={"compress/mode": 2, "mipmaps/generate": true}` in project.godot, then take that back out.
`rest.json` = joint transforms in the author pose (`dump_rest.gd`), `head.npz` = the head and hair-shell meshes (`dump_head.gd`). Rebuild both if the rig's proportions or the head's shape change.
Metals: metallic about .30 and a bright albedo; the compatibility renderer has no reflections and draws full metal black.
