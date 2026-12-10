# Modeling (Blender, rig, hero): short rules. Read before touching the hero.
Full notes, with the reason behind each rule: `blender/AGENTS_DETAIL.md` (open the section for your subject). New mistake: add one line to the detail file (symptom, cause, rule) and, if it is a rule, one line here.

**Tools**
- New sandbox: `bash tools/wb/setup.sh`, then `python3.13 -I tools/wb/wb.py` (README in `tools/wb/`). Use `wb.py` before writing a bpy script: `info`, `render` (game lights and cameras; 300 px for checks, `--big` to send), `measure`, `edit` (move, push, scale, smooth, mirror, shrinkwrap, decimate, weights; shape-key safe, saves a new file), `export`, `pen`.
- The master has two special collections (Wren v25): `game_face_ref` is the face the game draws from code, captured by `tools/wb/gameface.gd` and merged by `tools/wb/gameface_merge.py`; it is for viewing only, never exported, and edits to it do not reach the phone (change the face in `hero3d.gd`, then re-capture). `archive_unused_in_game` holds the 33 parts the game hides (old head, eyes, brows, mustache, hair, teeth, neck); hidden in Blender but still exported, because the game reads some of them. Faces: judge in Godot. Godot runs here through `python3 tools/gd/gd.py` (setup, import, smoke, views, portrait, face, poses, gameface; README in `tools/gd/`).
- Ask which build the user means (phone game, `godot` master, or WIP) before editing.

**Prove it**
- Render before saying fixed; render every prop (the hat hid an arm clip in v24). Test poses, not only rest.
- Measure, don't eyeball: "attached", "centred", "symmetric" means printed numbers (`wb.py measure`). After any move, diff bone heads and mesh bounds.
- Penetration: BVH ray parity (`wb.py pen`), not normals.

**Gotchas**
- Work in copies, one saved file per step; edit `blender/character_rigged.blend` only after the copy works. Never put a .blend under `godot/hula/`.
- Zero expression shape keys before judging (the master has `head_12` and teeth keys on). Write Basis and keys together; never subdivide or decimate a mesh with keys.
- Meshes have non-identity `matrix_world`: convert deltas per object. Move bones and meshes together.
- Rolls: bake the pose into rest before setting rolls; one roll rule both sides. `LIMIT_ROTATION` is local; elbow cap 110 deg.
- Imported meshes carry custom normals: clear them after scaling or flipping a part, and count inward normals before export (the game culls back faces).
- WIP files carry 14 old lights and hidden leftovers (`head_12_OLD`, `chest_3-6`): list lights, cameras and hidden objects first (`wb.py info`).

**Anatomy (the user's rules)**
- Hips are the centre of movement: root > hips > pelvis > spine and legs; head over hips; legs straight and centred.
- Torso touches the hips and runs into the shoulders. Every joint has limits.

**Game side**
- A bone, rest or limit change needs `hero3d.gd` updated, `rigref` re-run for `data/character_rig.json`, then export, import and smoke before any push. CI exports the GLB from the master but does not run `rigref`.
- Code-driven joints (eyes, lids, lips, mustache) ignore `character_offsets.json`: set the constants and put the bones on the same points.

**With the user**
- Short instructions, many rounds; answer with the fix and new images. Ask only when a choice changes the look; one question for ambiguous words.
- **Lesson (Wren v35, headless bpy):** call `bpy.context.view_layer.update()` before any `matrix_world` math on objects you just placed (a stale identity turned Jeff's plume and gems into unit spheres at the origin), and zero every new shape key: `shape_key_add` creates them at value 1.0 in bpy 5.3.
- **Patrick rig (Wren v36, bank W242-W245):** a Blender ray_cast takes object-space coordinates, so convert the ray in and the hit out with matrix_world; keep a ball at every joint of a tube limb, weighted to both bones, or bends open a gap; key every bone in every action and run a ground pass.
