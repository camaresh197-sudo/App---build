# wb: Wren's lean Blender (Wren v25, 2026-12-03)

Blender cut down to what Wren actually uses in the sandbox: open and save `.blend`, bmesh and mathutils,
Cycles CPU and Workbench renders, and glTF export. One setup script and one CLI, so the same jobs stop
being rewritten each session (`tools/hero_rig/` holds 120+ one-off scripts).

## Setup (once per sandbox, about 30 s)
    bash tools/wb/setup.sh
Installs `bpy==5.3.0` on Python 3.13 (the same build CI uses), strips the parts below, then runs a self-test
(render plus GLB export). Measured 2026-12-03: 918 MB down to 802 MB; self-test 0.4 s.

Removed: every built-in add-on except Cycles and glTF (FBX, BVH, SVG, Rigify, pose library, node wrangler,
VR, Hydra, extensions), the USD, MaterialX, OpenVDB and OSL Python bindings, the brush and node asset library,
script templates, and the CUDA, HIP and SYCL denoisers. Kept on purpose: the oneAPI, HIP-RT and SYCL Cycles
libraries (linked into bpy itself; removing them breaks `import bpy`), fonts, colour management, studio lights.

## Use
    W="python3.13 -I tools/wb/wb.py"
    $W info    blender/character_rigged.blend     # one-line totals + only what needs a look (~320 chars); --full lists every object (~9,000)
    $W render  blender/character_rigged.blend     # game, portrait, side, back + one sheet PNG, Cycles 16 spp, 600 px
    $W measure blender/character_rigged.blend --bones uarm_l,uarm_r   # mm; L/R pairs show dy, dz and their mid-x
    $W export  blender/character_rigged.blend out.glb                 # byte-identical to tools/blend_to_glb.py
    $W pen     blender/character_rigged.blend INNER OUTER             # BVH ray-parity penetration count
    $W edit move IN.blend OUT.blend head_12 --region=-200,200,-300,0,1650,1800 --falloff 20 --by 0,-3,0
        # one change per call, saved to a new file; ops: move, push (mm along normals), scale, smooth,
        # mirror (--axis, --side, --center), shrinkwrap (--target, --offset), decimate (--by ratio), weights (--target)
        # region is a world box in mm; Basis and every shape key move together (checked: key offsets unchanged)

Lighting is the game's, copied from `scripts/hero3d.gd` `_world()`: sun 1.25, warm fill 0.38, blue ambient 0.55,
no shadows, linear tonemap (Blender "Standard"), direct light only. `game` and `portrait` use the game's two cameras.
Checked against a Godot 4.6.3 render (`images` in the v25 log): suit, skin and hat colours match. The face does NOT:
the game draws eyes, brows, mustache and lips in code and hides the hat and hair in the portrait, so judge faces in Godot.
(v25 first used an invented studio rig with AgX; it washed the colours out. Don't reintroduce one.)
Render defaults come from `blender/AGENTS.md`: shape keys zeroed (`--keep-keys` to keep), the file's own lights
hidden and a fixed three-light rig added (`--keep-lights`), every prop rendered and anything hidden named in a
`NOT RENDERED` line (v24 missed the hat clip because renders hid the hat). `close` frames the `head` bone.
Views are 300 px by default (a 4-view sheet costs about 500 tokens to look at); `--big` gives 600 px for pictures sent to the user. Eevee works but takes about 60 s per frame (software GL): skip it.

`info`'s inward-normal share is a centre test: trust it on closed, roughly convex parts only (hat brims read high).
Blender's own log lines (Read blend, Saved as) are silenced. The Draco and MeshOptimizer "not available" errors on export are from the pip build and harmless (not used).

## Checks that cut wrong attempts (Wren v25)
    $W compare FILE REF.png --view front --frame head --crop-mm 1480,1800   # outline vs a reference picture
        # prints overlap and the worst 10 mm height bands: how far each edge sticks out or falls short, in mm;
        # writes an overlay (red model only, green reference only). Self-test: 99%; a 6% wider reference reads
        # as 8-9 mm per side at the cheeks. Crop both to the same span (chin to crown) or bands at the frame edge mislead.
    $W edit ...            # now also writes a before/after sheet of the edited area (front and side); --no-pics skips it
    $W sweep FILE poses.json [--a 'suit_jacket,hand_*'] [--b 'hat_*'] [--render | --show g:k]
        # the game's dance poses (from posedump.gd) on the Blender rig; pose transfer checked at 0.0 mm per bone;
        # counts frames where the meshes cross, per dance

## The game's face in the master (Wren v25)
The game draws the head, eyes, brows, mustache and mouth from code (`hero3d.gd`, `HEAD_FROM_CODE`), so the old face
parts in the .blend were never what the phone showed. To refresh the Blender copy after a face change in code:

    GAMEFACE=/tmp/gameface.glb xvfb-run -a godot --path godot/hula --rendering-driver opengl3 -s $PWD/tools/wb/gameface.gd
    python3.13 -I tools/wb/gameface_merge.py -- blender/character_rigged.blend /tmp/gameface.glb OUT.blend

`game_face_ref` is view-only (left out of every export); `archive_unused_in_game` is hidden but exported. Checked:
the master's export is byte-identical before and after the merge, so the phone build does not change.
Dance poses for `sweep` come from `tools/wb/posedump.gd` (args in the POSEDUMP environment variable; step at 60 Hz,
the face springs blow up at 1/12 s steps).
