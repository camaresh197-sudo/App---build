# CHARACTER.md — mesh, rig, face, animation

Entry point: `godot/hula/scripts/hero3d.gd` (~26k tokens whole — always read a slice
using `docs/CODEMAP.md`). Master asset: `blender/character_rigged.blend`.

## Pipeline

- `blender/character_rigged.blend` is the **master** for the character's mesh and rig.
  Edit it in Blender; publish with:

  ```powershell
  blender --background --factory-startup --python tools\blend_to_glb.py -- blender\character_rigged.blend godot\hula\art\character_skinned.glb
  ```

- `character_skinned.glb` is what the game loads (`godot/hula/art/`). Never regenerate the
  mesh from code: `shotter.gd`'s GLB export is frozen and would clobber Blender edits.
- `hero3d.gd` builds the runtime skeleton/materials and renders the vaquero into a
  transparent SubViewport that `main.gd` draws as a sprite. The skeleton is a hierarchy of
  `Node3D` joints; `pose()` is procedural (hula/salsa/dance gestures).
- Face expressions are expression shape keys on the merged face mesh, driven by
  `data_expr.json` and `hero3d.gd`'s expression code.

## Tools (Blender's Python, not `py`)

```powershell
blender --background --factory-startup --python tools\face_merge.py   -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_sculpt.py  -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_shapes.py  -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_jaw.py     -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_rebuild.py -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_lips.py    -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_mouth2.py  -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_chin.py    -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\face_jaw2.py    -- <in.blend> <out.blend>
blender --background --factory-startup --python tools\verify_rig.py   -- <in.blend> <out.png>
blender --background --factory-startup --python tools\pose_test.py
```

Pipeline order: `face_merge` → `face_sculpt` → `face_shapes` → `face_jaw` → `face_rebuild` → `face_lips` → `face_mouth2`.
`face_jaw.py` widens the jaw; `face_rebuild.py` joins the jaw into the head mesh
(all seven shape keys expand to the joined verts) and blends the lower face onto the jaw
group; `face_lips.py` squashes the old lip tubes in depth; `face_mouth2.py` replaces those
tubes with lip geometry that is part of the head (upper lip on the head bone, lower lip on
the jaw), restores some lip depth, colours it `lip_mouth`, adds lip-corner motion to the
smile/frown/pucker keys and a `lip_up` key for talk. `face_sculpt.py`'s chin step runs
before the rebuild on `jaw_0`, so it never reaches the master; `face_chin.py` is the
one-off post-pass for the merged mesh: it pushes the chin forward/up and carries the same
delta into every shape key. All are **one-off** passes: running one twice compounds the
change; there is no automatic inverse.

`face_jaw2.py` is the later jaw pass (2026-11-21). `face_rebuild.py` leaves the jaw shell
as a separate closed lobe whose bottom hangs below the head as a ball on a short neck.
The pass shrink-wraps that lobe's width and height onto the head shell's smooth chin
(keeping the lobe's own forward projection), squares the gonion and gives the chin a
small forward push. It also carries the delta into the Basis and every shape key.

**Shape-key trap:** once a mesh has shape keys, `mesh.vertices[i].co` and the Basis key
block are separate. Writing only the vertices (or only keys 1..N) makes the edit show up
in some renders and not others: the game's rest pose is Basis, while a Blender render
with all key values at 1.0 shows the expressions. Write `key_blocks[0].data[i].co` too.
`face_chin.py` predates this note: it writes `v.co` and keys 1..N, not the Basis block,
so its chin delta is not confirmed in the rest pose. Blender also defaults every shape
key to value 1.0, so zero the expressions before judging a face render.

The master also has two tooth rows, `teeth_u` (bone-parented to `head`) and `teeth_l`
(bone-parented to `jaw`), each with a `hide` shape key. `hero3d.gd` finds them by name on
load and drives `hide` from the same show/hide logic it used for the procedural control
teeth, which stay hidden whenever the file supplies its own.

`rig_to_armature.py` converts the exported node hierarchy into a real Blender armature.
Check each tool's docstring before rerunning it: the `face_*.py` passes rewrite the
master mesh in place, so keep a backup and confirm which stage you are on.

## The rig reference (`data/character_rig.json`)

`hero3d.gd` drives the glb's armature bones every frame by copying each control joint's
pose onto the matching bone (`_rig_sync()`), using a per-bone conversion matrix (`rig_c`)
built from `data/character_rig.json` — a snapshot of every control joint's **world**
transform at the moment the glb was authored. `RIG_REF` must point at wherever that file
actually lives (`res://data/character_rig.json`); it silently stopped doing so for a
while after `data/` was split out, which left the whole glb rig undriven — the file drew
at its raw bind pose, under the still-visible procedural control mesh, which is what the
texture-grid-looking artifact in this era's renders actually was.

**If you change a control joint's own position/scale formula in `_apply_face()` or
`pose()`** — anything that feeds `fr`/`j` node transforms, not just the face's shape
keys — regenerate the reference, or that joint's glb geometry comes out scaled/skewed
relative to the new formula (this is how the mouth cavity plate ended up stretched across
the cheeks: its code-side scale formula changed, but the baked reference still reflected
the old one). Regenerate with the harness, which settles the control rig with no glb
overlay (`rig_skel = null`) and dumps the current joint transforms:

```
godot --headless --path godot/hula -- /tmp/out 0 rigref
```

Pass an expression name as a 4th harness arg (default `neutral`) to bake the reference at
a different pose. Re-import and re-render a few expressions afterward to confirm the
joint in question tracks correctly again.

## Gotchas

- Keep intermediate `.blend` files in `blender/`, never inside `godot/hula/`: Godot's
  import would try (and fail) to open them when Blender isn't configured.
- The `.glb` and albedo PNGs are binary; don't scan or diff them (`AGENTS.md` token hygiene).
- Visual checks are renders, not unit tests: use `pose_test.py` / `verify_rig.py` and the
  harness `face` mode (`-- face.png 1 face 3.2`) rather than guessing from code.
- `tools/blend_to_glb.py` must pass `export_texcoords=True` explicitly: at least one
  Blender version's glTF exporter drops the head's UVs (`TEXCOORD_0`) without it, which
  mis-maps the face albedo into a visible grid.


## Rules (moved from AGENTS.md 2026-12-10, unchanged)

**Character rig**
- **Code face shading (Wren v26):** a height-field feature needs a crisp ridge profile; a flat, round top has no single highlight line, the lit band wanders with light and yaw and the nose reads bent. Widen the base, not the top; for "looks X", compare shading before geometry.
- **Code props (Wren v28):** the rig pass sets `layers = 0` on every procedural mesh (the GLB is the only geometry), so a new prop under a bone draws nothing; set `layers = 1` after that pass, as `_thrust_prop` does.
- `character_rig.json` is the baseline the glb rig is matched against. If you change a control joint's position or scale formula in `hero3d.gd` (`_apply_face`, `pose`), regenerate it with `rigref`. Details: docs/CHARACTER.md.
- `tools/blend_to_glb.py` must keep `export_texcoords=True`, or the face albedo mis-maps.
- `face_*.py` passes are one-off: running one twice compounds it. Back up the master first.
- **Posed drivers beat creation args (Greg v13):** with the GLB rig active, the mouth tubes and nostril/nostril-adjacent pieces are file meshes skinned to bead bones (`_mouth_meshes` returns early when `rig_skel` exists), and `pose()` rewrites `fr.*` positions and scales every frame - placement and scale set at creation time are overridden. Tune the per-frame lines, not the `put()` arguments. The code head skin itself is procedural and always visible: `_face_pt` terms render above the file skin (verified by 8x hash A/B).
- **Lesson (Wren v38):** `hero3d.gd` names suit parts by parent and child count (`spine_<n>`), and the suit file's `spine_2..8` are matched to those names. A `put(spine, ...)` created before the belt and buttons shifts every name, so the belt disappears without an error (W255). Add new meshes after the belt. Compatibility renders only the first 16 blend shapes of a mesh, so split a character's extra keys into a second mesh (W253-W254).
- **Lesson (Wren v27, updated v30):** a gesture runs on `gest_t`, not the time argument. `gd views GESTURE BEAT` and `shotter hands GESTURE BEAT` now set it (the number is the move's beat); before v30 `views` ignored it, so two "different" frames were one. Run scratch shotter modes under `timeout 60` and grep `SCRIPT ERROR` (a parse error never quits, so `gd run` sits to its 600 s timeout).
- **Hands on the body (Wren v30):** solve, don't type. `shotter hipgrip <move> <beat> <l|r>` skins the suit in that frame and searches the arm for a palm-on-hip grip (`eval live` measures the game's own pose). The posed suit is not symmetric, so solve each side; the results are the `GRIP_*` tables in `hero3d.gd`. A grip on something bigger than the hand is a squeeze: palm off (`HG_PALM_OFF`), fingertips and thumb on the cloth. Contact penalties are in metres, so weight them ~2e5; solve arm and thumb together. The hands draw from code (`HANDS_FROM_CODE`): change their shape in `hero3d.gd`, not in Blender (Wren v30).
- **Phone = exported pack (Wren v23):** exports pack only the imported `.scn` of a `.glb`, never the raw file; load it with `ResourceLoader`. Before saying the phone shows a change, render from the pack: `godot --headless --export-pack Android x.pck`, then `godot --main-pack x.pck -- <shotter args>`. After a CI change, read the run result before saying done.
