# El-Taquito Hombre (taquito.glb)
Built from the user's pencil drawing (2026-12-26): a rolled taquito with googly eyes, a big curled moustache, bow tie, open vest, belt with a pouch/holster on his right, noodle limbs, gloves, turned-out boots. The sombrero is the one drawn beside his name; the colours are ours (the drawing is pencil).
133,806 triangles, 75 bones, 3 meshes (5 surfaces), 31 face shapes, 2 texture sets of 2048 px, 15.7 MB. **No animations** (user: "Not with Jeff's moves. Just rigged and modeled in a similar fashion"). Not in the game yet: copy it to `godot/hula/art/` when a level needs him.
- Build (about 30 s): `sh build.sh WORKDIR OUT.glb` = rig.py (joints, atlas layout) -> geo.py (mesh, weights, face shapes) + tex.py (painted textures) -> ao.py (shading into vertex colours, needs Blender) -> export.py. Needs numpy, scipy, Pillow, scikit-image.
- Check: `python3 check.py taquito.glb`. Pictures: view.gd (usage in its header).
- Bones follow Jeff's names (hips, spine, chest, chest_up, neck, head, jaw, tongue.1-3, eye.L, shoulder/upperarm/forearm/hand + twists, thigh/shin/foot/toe), all axis-aligned at rest. Three fingers + thumb. His own: `tail` (roll below the belt), `lidU/lidL.L/R`, `stache.1-3.L/R`, `vest.L/R/B`, `bow`, `holster`, `filling`, `hat`.
- Face, as on Jeff and Patrick: the `jaw` bone opens the mouth (about 20 deg about x), shapes do lips, cheeks and brows; eyelids are bones (upper: +62 closes, -22 wide; lower: -20 closes), so there are no eyeBlink/eyeLook shapes.
- `Taquito_hat` is its own mesh: hide it for the bare head in the drawing; the roll and filling underneath are modelled.
- Bones without a driver (vest, stache, tail, filling, holster) need springs or keys when he is animated.
