# Wacky Chili Dog Guy (`chili_dog_guy`)

Hero-tier 3D character pipeline for Blender (`bpy 5.3.0`) + MPFB2 MakeHuman HM08 + Godot 4.6.3 GLB export.

## Spec
- **Budget:** ~100k tris, 2048px PBR maps (`body`, `head`, `coat`, `acc` + emission, `glass`, `lash`).
- **Rig (`ChiliRig`):** 87-bone Jeff/Hero-comparable skeleton (`game_engine` core + `ball_l/r` toe roll + 8 limb twist bones + hybrid `jaw`/`tongue_1..3`/`eye_l/r`/`hair_front` + `chest_up`/`pec_l/r`/`glute_l/r` + 6-bone Verlet coat tails + dedicated `prop_chili_dog`, `prop_pocket_dog`, `prop_chest_pistol`, `prop_phones`, `prop_fanny_pack`, `prop_console`, `lanyard_1/2`).
- **Facial Expressions:** 34 FACS/ARKit + lip-sync viseme blendshapes on `Head` & `Lashes`.
- **Animations (10 baked IK clips):** `chili_idle`, `chili_eat`, `chili_gaming`, `chili_phonecheck`, `chili_walk`, `chili_run`, `chili_groove`, `chili_showoff`, `chili_shock`, `chili_celebrate`.
- **Concept Notes:** Keeps the chest pocket chili-dog mini-pistol, giant held chili dog, and right-pocket chili dog; **no side pocket gun**.

## Pipeline
1. `geo.py <out.blend>` — HM08 morphs (`shape.py`), 34 face shapes (`face.py`), 87-bone rig, surface-cut jeans/tee/flannel, 3D hair/coat/props/sneakers (`parts.py`), vertex AO & `.npz` export.
2. `tex.py <geo.npz> <tex_dir> 2` — 2048px body/head/coat/acc PBR + emission + glass + lash textures.
3. `build.py <geo.blend> <tex_dir> <out.blend> <out.glb>` — material assignment, seamless `Head`/`Body` split, 10-clip IK & Verlet bake (`moves.py`), pack & GLB export.
