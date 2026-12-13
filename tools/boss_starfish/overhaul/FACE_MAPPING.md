# Patrick: old face names -> ARKit shapes (runtime weights)

The game still asks boss.gd for Patrick's old names; the supervisor maps them to ARKit
weights (face_rig.md 3.3). Every ARKit target below exists on the head mesh as a shape
key; `tongueOut` is on the tongue mesh, `teethDown` on `teeth_low`.

| old name | ARKit weights (1.0 = full) | notes |
|---|---|---|
| open | jawOpen 1.0, mouthLowerDownLeft/Right .30, mouthUpperUpLeft/Right .15 | jaw bone carries the real 28 deg |
| wide | jawOpen .35, mouthStretchLeft/Right .70, mouthSmileLeft/Right .20 | |
| round | jawOpen .60, mouthFunnel .85, mouthPucker .35 | |
| closed | mouthPressLeft/Right .60, mouthRollLower .05 | add mouthClose as a cross term |
| fv | jawOpen .10, mouthRollLower .50, mouthPressLeft/Right .20, teethDown .50 | |
| blink | eyeBlinkLeft/Right 1.0 | lid bones do the arc; the shape is the skin crease |
| look_left | eyeLookOutLeft 1.0, eyeLookInRight 1.0 | yaw +28 deg on the eye bones |
| look_right | eyeLookInLeft 1.0, eyeLookOutRight 1.0 | |
| look_up | eyeLookUpLeft/Right 1.0 | |
| look_down | eyeLookDownLeft/Right 1.0 | |
| smile | mouthSmileLeft/Right 1.0, cheekSquintLeft/Right .40 | |
| frown | mouthFrownLeft/Right 1.0 | |
| surprised | eyeWideLeft/Right 1.0, browInnerUp .60, browOuterUpLeft/Right .50, jawOpen .25, eyePop_L/R .50 | eyePop_* are custom, not ARKit |
| tongue_out | tongueOut 1.0 | tongue mesh |
| derp | eyeLookInLeft/Right .90, eyeBlinkLeft .50, tongueOut 1.0 | |

## Export / import

- Blender glTF: 4 bone influences (default), morph targets on the skinned head mesh,
  `export_deform_bones_only=True`, `export_morph=True`, `export_morph_normal=True`.
- Godot 4.6: no morph-target count cap. Verified locally 2026-12-13 with
  `overhaul/make_gate.py`: a GLB with 40 shape keys imports as 40 blend shapes
  (`blend_shapes=40`, last `s39`) — finding W253's "only the first 16 apply" is dead.
  A rendered >=16 application check is still open (headless dummy renderer does not
  evaluate morphs into the AABB).
