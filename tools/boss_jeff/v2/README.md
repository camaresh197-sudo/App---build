# Jeff v2/v3 (art/jeff_boss.glb), 99k triangles, 92 bones, 57 clips
Needs Blender 5.2, numpy/scipy/PIL and the public MPFB2 data (see `../../pillar_dancers/mama/README.md`).
0. `python3 fluid.py RIG.glb rig2.glb` -> the looser rig and eased clips (RIG = `git show 070793ca:godot/hula/art/jeff_boss.glb`, the 63-bone one; never feed it its own output). It also swaps in the hand-written twerk from `twerk.py` (accents on the beat, slap at 2.058 s).
1. `blender -b --factory-startup -P geo.py` -> `g.blend` + `g.npz` (body.py fits MakeHuman's CC0 male to Jeff's bones, build_parts.py makes hat, hair, clothes; `src.blend` = armature, hands, face parts of the first model). Arguments: file header.
2. `python3 tex.py g.npz TEX 1` -> painted atlases.
3. `blender -b --factory-startup -P export.py -- g.blend TEX gm.blend mesh.glb`
3b. `python3 hands.py mesh.glb mesh_h.glb` -> finger weights that match the finger joints fluid.py places (joint table FJ in hands.py). Splice mesh_h.glb.
4. `python3 splice.py rig2.glb mesh.glb OUT.glb`: rig2 from step 0. Its nodes, skin and 57 clips are kept; only meshes, materials and images change. Never round-trip the rig through Blender.
5. `python3 polish.py OUT.glb art/jeff_boss.glb` -> repairs on the finished model (mouth, neck, neckerchief, armpit, cape, wrists, drool, hat tip); then, from the repo root, `python3 tools/boss_jeff/v2/teximg.py godot/hula/art/jeff_boss.glb jeff_boss w` before importing. It refuses a model that already has it: re-run from the pre-polish GLB (`git show c1225a15:godot/hula/art/jeff_boss.glb`).
Textures must import VRAM-compressed (14 MB; 87 MB otherwise). For new texture files, add `[importer_defaults] texture={"compress/mode": 2, "mipmaps/generate": true}` to project.godot for the first import, then remove it.
relief.py = sculpted muscles, corset and shorts folds. The new bones are listed once, in atlas.py (BONES).
**Keep:** his glasses are pink butt cheeks (user request), not hearts; the pride cape stays; no bone may be called `butt.L` unless a `spread` shape comes with it (boss.gd).

Hand-written moves: twerk = twerk.py; vogue, disco_point, duo_hipbump (Jeff and Patrick) = `tools/boss_duet/moves.py`, called by both fluid.py files. It prints LEG TOO SHORT when a foot would float. Dance rules it follows: docs/research/pro_dance.md.
