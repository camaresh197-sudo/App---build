# Hybrid face rig for Jeff + Patrick: bones (jaw, tongue, eyes, lids) + 52 ARKit shapes

Godot 4.6.3 (local binary), Blender 5.2.0 (local), glTF exporter source read from /opt/blender-5.2.0-linux-x64. Repo files read: `tools/boss_jeff/build_jeff.py` (add_visemes, expression, VISEMES, JAW, skin_follow, BONES), `tools/boss_starfish/build_patrick.py` (VISEMES, face_key, add_shapes, eye(), EYES, LID_UP), `tools/boss_duet/build_duet.py` (key_action), both lipsync tools and JSON, `godot/hula/scripts/boss.gd` `_face_update`.

Conventions used below: ARKit **Left = the character's left = +X** in your Blender scenes (Patrick `EYES["L"]` is at x=+0.064; front = -Y; up = +Z). **Verify Jeff's `brow_L`/`cheek_L` are also +X** before mapping `brow_up_L`. Units: **M** = mouth half-width (Jeff 0.05 m, Patrick 0.062 m), **E** = eye radius/half-height (Patrick 0.05-0.058 m), **H** = head height. Magnitudes are for a cartoon (about 1.2x a real face); tune once by eye, they scale with M and E, so they transfer between the two bosses.

---
## 0. Findings that change the plan (read first)

1. **The "16 blend shapes max in Compatibility" rule (WREN W253) did not reproduce.** I built a test ArrayMesh with 52 shapes (each lifts one bar), rendered it on Godot 4.6.3 `gl_compatibility` under xvfb/llvmpipe, skinned and unskinned. Results: all 52 weights at 1.0 gave 52/52 bars lifted. Weight 1 on only index 16, 40 or 51 lifted exactly that bar, including the last shape and the skinned final pass. Counts 8, 16, 17, 20, 40 and 52 all worked. Project: `/tmp/claude-0/s/737407623511/scratchpad/bstest` (`NS=52 SK=1 ONLY=40 xvfb-run -a Godot --path . --rendering-driver opengl3`). Godot master `mesh_storage.cpp` and `skeleton.glsl` contain no blend-shape count cap. **Caveats:** llvmpipe is float32. The GLES shader declares `uniform lowp float blend_shape_count;`, which a GPU that treats lowp as 10-bit fixed point (range about -2..2, older PowerVR/Tegra) would clamp. I could not test a phone, so run the same test project on the target device before committing to 52 shapes on one mesh. The real cause of "stain does nothing" is unproven; re-check it, for example the `HIDE_AT` collapsed vertices or the second primitive of `Jeff_stain` (it has one dense, non-sparse target, so the primitives are not uniform).
2. **`key_action` keys every bone to identity.** `build_duet.py:319` does `for b in C.bones: keyframe_insert("rotation_quaternion")` and `C.bones = all rig bones` (line 57). `build_jeff.py:1580` and `build_patrick.py:869` loop over `BONES`. Any new face bone in those sets is keyed at rest in every action, and the AnimationPlayer then overwrites the script-driven jaw each frame. Fix: keep face bones in a separate `FACE_BONES` list excluded from those loops, **and** drive them from a `SkeletonModifier3D` (section 4), which runs after the AnimationPlayer.
3. **Patrick is one mesh of 18 primitives, about 33k vertices, all carrying all 15 targets** (Jeff body: 20 primitives x 7, `Jeff_face`: 7 primitives x 11). Godot expands every target to dense storage per surface, so cost is (total verts of the mesh) x (shape count). Split heads from bodies and give each part only the shapes it needs (section 4).
4. **Head topology is too coarse for 52 shapes.** Jeff's head is `ico(..., subdiv 4)`, about 2.5k verts, roughly 1 cm spacing, so about 10 verts across the mouth. Patrick's mouth is a separate ellipsoid blob plus `lipring`, 2 teeth and a tongue sitting on the skin. Retopologise the face to about 4-5 mm spacing (section 1.0) before authoring shapes.
5. **`boss.gd` already loops by shape name per mesh**, and the lipsync JSON is `shapes` + frames. The matrices in section 3 convert at load time with no re-analysis and no change to the JSON.

---
## 1. The 52 ARKit shapes, procedurally

### 1.0 Shared build helpers (Blender Python)

Landmarks per character: `MOUTH_C`, `corner_L/R` (= MOUTH_C +/- (M,0,0)), `part_z` (lip parting height), `eye_L/R` centre + E, `brow_L/R` polyline (inner to outer), `nose_tip`, `ala_L/R` (nostril wings), `chin`, `cheek_L/R` (point 1.0 M lateral, 0.8 E below the eye), hinge = jaw pivot. Existing `fw_mouth/fw_up/fw_jaw` vertex groups in Jeff already give "follows lips / upper / jaw"; reuse them.

```python
def sm(t):  t = max(0.0, min(1.0, t)); return t*t*(3-2*t)
def fall(d, r):                       # 1 at the landmark, EXACTLY 0 beyond r
    return 0.0 if d >= r else 1.0 - sm(d / r)
def side(x, s, w):                    # s=+1 left (+X), -1 right; smooth across the midline over +/-w
    return sm(0.5 + s * x / (2.0 * w))
def d_to_seg(p, a, b): ...            # distance to a polyline (brows, lip lines)
# delta[v] = dir * mag * region_mask(v) * fall(d, r) * side(...)   (vectors in head-local axes)
# After building each key: zero any |delta| < 1e-6 (set co = basis.co) so the glTF sparse accessor test
# (np.any(array, axis=1), exact-zero test) sees a short index list. Gaussian tails ruin sparsity: use `fall`.
```
Procedure for every key: `key = ob.shape_key_add(name=ARKIT[i], from_mix=False)`; write `key.data[vi].co = basis[vi] + delta`; set `key.value = 0`; `key.slider_min = 0; key.slider_max = 1`. Do **not** mirror keys by topology (Patrick is deliberately lopsided: bigger left eye, slanted mouth); compute left and right from per-side landmarks instead. Mute keys you do not ship (`key.mute = True`): the exporter skips muted keys and keys whose `relative_key` is themselves (`blender/com/data_path.py: skip_sk`).

Topology targets for the face region: loops around the mouth (3 rings above and below the parting, 28+ verts per ring on the lip loop as Jeff already has), 2 rings around each eyelid margin, brow strips of at least 3 rows, nostril wing loops if a nose exists. Lip, lid and brow parts must be separate vertex groups (Jeff already tags them with `tag_*`).

### 1.1 Table

Directions: Up=+Z, Down=-Z, Fwd=-Y (toward viewer), Back=+Y, Out(side)=away from the midline on that side. `r=` is the `fall` radius. "Drive" is what the hybrid rig does at runtime: **S**=shape only, **B**=bone only (no shipped shape), **B+S**=bone plus corrective shape.

Eyes, brows, cheeks, nose:

| # | ARKit name | FACS | What moves | Build recipe | Drive | Patrick |
|---|---|---|---|---|---|---|
| 1 | browDownLeft | AU4 (outer part) | Outer brow and brow skin down | Left brow + forehead verts within r=1.2E of the brow polyline: Down 0.25E x ramp(outer 0.4..1.0), inner end Down 0.10E, Fwd 0.05E. | S | Needs brow geometry (strip/decal). If none: drive lid-bone tilt instead; skip shape. |
| 2 | browDownRight | AU4 | mirror of 1 | same, right side landmarks | S | same |
| 3 | browInnerUp | AU1 | Inner thirds of both brows up | Both brows: Up 0.45E x (1-t)^1.5 (t=0 inner, 1 outer), Fwd 0.05E, inward 0.1E; skin r=1.0E. Not per side (Apple). | S | as 1 |
| 4 | browOuterUpLeft | AU2 | Outer brow up | Left brow: Up 0.5E x t^1.2 (arch), skin r=1.0E. | S | as 1 |
| 5 | browOuterUpRight | AU2 | | mirror of 4 | S | as 1 |
| 6 | cheekPuff | AU34/33 | Both cheeks balloon outward | Cheek verts r=1.3M around each cheek point: along vertex normal +0.45M x fall; lips Fwd 0.1M and pressed (rows 44-45 at 0.3). | S | Body is a starfish head: use a radial ball falloff on the whole lower face, 0.3M, or skip. |
| 7 | cheekSquintLeft | AU6 | Cheek below/around the eye pushes up | Infraorbital skin centred 0.8E below the eye, r=1.2E: Up 0.3M, Fwd 0.1M; lower-lid margin Up 0.15E. | S | Adapt: scale of the lower eye rim only. |
| 8 | cheekSquintRight | AU6 | | mirror | S | same |
| 9 | eyeBlinkLeft | AU45/43 | Upper lid closes over the eye | Rotate upper-lid verts about the eye centre, X axis, by the closing arc (about 38 deg on a human lid; about 88 deg for Patrick's cap lids, which sit on top), then push 0.02E outward so they clear the ball. Lower lid Up 0.15E. A linear morph cannot do an arc (it cuts through the eyeball), so this is the case for bones. | B (lidU bone) + optional S for the skin crease (r=0.8E around the lid) | Patrick's `lid_*` caps: hinge about eye centre. Jeff: his eyes are 8% vertical squashes today; replace by lid bones. |
| 10 | eyeBlinkRight | | | mirror | B | same |
| 11 | eyeLookDownLeft | Eye AU64 | Lids follow a down gaze | Upper lid Down 0.25E (its own arc, about 0.5x the eye pitch), lower lid Down 0.1E, skin r=0.8E. | B (eye bone pitch + lid follow) | bone only |
| 12 | eyeLookDownRight | | | | B | |
| 13 | eyeLookInLeft | AU62/61 (turn toward nose) | Left eye turns toward the nose (yaw -28 deg) | Eye bone yaw; lid corner shift 0.1E toward the nose (optional). | B | bone only |
| 14 | eyeLookInRight | | | | B | |
| 15 | eyeLookOutLeft | | Left eye turns away from the nose | Eye bone yaw +28 deg | B | |
| 16 | eyeLookOutRight | | | | B | |
| 17 | eyeLookUpLeft | AU63 | Lids follow up gaze | Upper lid Up 0.2E, lower lid Up 0.1E | B | |
| 18 | eyeLookUpRight | | | | B | |
| 19 | eyeSquintLeft | AU7 | Lids tighten, lower lid up | Lower-lid margin Up 0.25E, upper-lid margin Down 0.10E, skin within r=1.2E contracts 0.1E toward the eye centre (crow's feet). Additive with 7. | B (lidL) + S (skin) | lids only |
| 20 | eyeSquintRight | | | | B+S | |
| 21 | eyeWideLeft | AU5 | Upper lid retracts | Upper-lid rotation -8 to -10 deg; lower lid Down 0.08E | B | bone only; Patrick's `surprised` also scales the eye x1.15: keep that as a custom key `eyePop` (sparse, eye verts only) |
| 22 | eyeWideRight | | | | B | |

Jaw and mouth:

| # | ARKit name | FACS | What moves | Build recipe | Drive | Patrick |
|---|---|---|---|---|---|---|
| 23 | jawForward | AU29 | Lower jaw forward | Bone: jaw translate Fwd 0.3M. Shape: none needed (the jaw verts follow the bone). | B | ok |
| 24 | jawLeft | AU30 | Jaw sideways | Bone: jaw yaw +6 deg or translate +X 0.35M. | B | ok |
| 25 | jawRight | AU30 | | mirror | B | ok |
| 26 | jawOpen | AU26/27 | Jaw rotates down | Bone: rotate about the jaw hinge about X; target interlip gap about 1.1M at weight 1 (Jeff about 20 deg, Patrick about 28 deg, section 2). Corrective key: corners and cheeks pinch in 0.08M (x), chin Fwd 0.05M, lower-lip corner Down 0.1M, to stop LBS collapse at the lip corners. | B+S (the corrective takes the same weight) | ok |
| 27 | mouthClose | AU8 "lips toward each other" | Lips seal while jaw is open | Compute as the inverse of the jaw bone at weight 1 for the lower-lip verts: `delta = R_jaw(-theta) (v-hinge) + hinge - v`, weighted by the jaw weight, and the upper lip Down 0.15M. Morph runs before skinning, so at jawOpen=1 the bone re-applies theta and the lips land back sealed. At jawOpen=0 this key distorts, so **drive it as jawOpen x k only** (section 3 rule). | S | Patrick: same, on `lipring` + `mouth` parts |
| 28 | mouthFunnel | AU22 | Lips flare into an "O" (open) | Radius r=1.6M about MOUTH_C: x scale 0.55 about the centre; upper lip Fwd 0.5M and Up 0.15M, lower lip Fwd 0.5M and Down 0.15M (rim rolls out, opening 1.4x taller); teeth Fwd 0.15M; cavity pocket narrows with the lips (Jeff already does this via fw groups). | S | `lipring` Fwd + scale; mouth blob x 0.6, z 2.8 (existing `round`) |
| 29 | mouthPucker | AU18 | Closed lips pushed out and compressed | Corners x scale 0.45, lips Fwd 0.7M, gap closed 20% (z scale 0.8 about the parting), skin radius r=2M Fwd 0.2M. Teeth x 0.5 (Jeff U). | S | blob x 0.5, Fwd |
| 30 | mouthLeft | | Both lips shift left | Mouth + skin r=1.8M: +X 0.5M x fall (right corner drags). | S | ok |
| 31 | mouthRight | | | mirror | S | ok |
| 32 | mouthSmileLeft | AU12 (+AU6 weakly) | Left corner up and back | Corner gaussian-ish `fall` r=1.0M: Up 0.7M, Out 0.35M, Back 0.15M; cheek skin r=1.8M at 30%; lip rim follows 60%. Include Up 0.12M cheek lift. | S | existing `smile`, split per side |
| 33 | mouthSmileRight | | | mirror | S | |
| 34 | mouthFrownLeft | AU15 | Corner down | Corner r=0.9M: Down 0.5M, In 0.1M; chin Up 0.1M | S | existing `frown` |
| 35 | mouthFrownRight | | | | S | |
| 36 | mouthDimpleLeft | AU14 | Corner pulls back into the cheek | Corner r=0.5M (tight): Back 0.25M, Out 0.15M, Up 0.05M; morph normals matter here | S | optional; low value on a starfish |
| 37 | mouthDimpleRight | | | | S | |
| 38 | mouthStretchLeft | AU20 | Corner stretches sideways/down | Corner r=1.0M: Out 0.45M, Down 0.1M, Back 0.1M; lips z scale 0.9 | S | existing `wide` (x1.3) |
| 39 | mouthStretchRight | | | | S | |
| 40 | mouthRollLower | AU28/32 (lower) | Lower lip rolls inward | Rotate the lower-lip rim about its bottom edge (about 100 deg): rim Back 0.45M, Up 0.20M; mid-lip Back 0.2M, Up 0.1M; bottom edge fixed; x taper `1-sm((x/M)^2)`. Lower teeth stay (they sit on the jaw). | S | optional: `lipring` Up/Back, drives the existing `fv` and Jeff's bite |
| 41 | mouthRollUpper | AU28 (upper) | Upper lip rolls inward | mirror in Z: rim Back 0.4M, Down 0.2M | S | optional |
| 42 | mouthShrugLower | AU17 | Lower lip out and up (chin raiser) | Lower lip + chin r=1.5M: Fwd 0.3M, Up 0.2M | S | ok |
| 43 | mouthShrugUpper | (disputed, weakest AU agreement in the clinical mapping) | Upper lip outward | Upper lip Fwd 0.25M, Up 0.1M | S | optional |
| 44 | mouthPressLeft | AU24 | Lower lip compresses upward on the left | Left half: lower lip Up 0.2M, upper lip Down 0.1M, vertical thickness x0.85, corner Out 0.1M, side ramp from midline | S | existing `closed` |
| 45 | mouthPressRight | | | | S | |
| 46 | mouthLowerDownLeft | AU16 | Lower lip drops, left half | Lower lip, x ramp from midline to corner, peak at 0.5M: Down 0.45M, Out 0.05M; r_z=1.2M | S | ok |
| 47 | mouthLowerDownRight | | | | S | |
| 48 | mouthUpperUpLeft | AU10 | Upper lip lifts, left half | Upper lip Up 0.4M; nasolabial skin Up 0.15M | S | ok |
| 49 | mouthUpperUpRight | | | | S | |
| 50 | noseSneerLeft | AU9 | Nostril wing raises | Ala + lateral bridge r=0.8M (about 0.3M of nose radius): Up 0.35N, Out 0.1N; adjacent upper lip Up 0.1M | S | **SKIP** (no nose) |
| 51 | noseSneerRight | | | | S | **SKIP** |
| 52 | tongueOut | AU19 | Tongue protrudes | Tongue chain: root translate Fwd about 1.0M, chain straightens, tip pitch down 10 deg. Optional shape on tongue verts only: flatten z x0.8, widen x x1.1 (this is what Patrick's `tongue_out` does: scale (1.1, 1.6, 3.4) and move (0.02,-0.03,-0.034)). | B + S | ok (Patrick uses it heavily: `tongue_out`, `derp`) |

Notes:
- FACS mapping is from FACS (Wikipedia list) plus the Quest Pro reduced-FACS column in the community conversion sheet and the 2026 Turrisi et al. expert mapping (single-AU: mouthClose, mouthPucker, mouthFunnel, jawLeft/Right/Forward, browInnerUp; jawOpen = AU26 or 27 by degree; blink = AU45 or 43 by duration; cheekPuff = AU33 or 34; mouthShrugUpper is the one shape without expert agreement). Treat the AU column as a labelling aid; ARKit itself is defined by Apple's one-line descriptions, not by AUs.
- Apple's own `eyeLookIn/OutLeft` wording is garbled (it says "rightward gaze" for LookInLeft). Meaning: In = toward the nose, Out = away.
- Patrick keeps ~44 of 52: drop 50, 51, and for the eye/lid group ship bones, not shapes (rows 11-22 are bone-driven).
- ARKit shapes are additive with no combination correctives (Blender Artists thread; MetaHuman-baked rigs add them). Expect a few overlaps (smile + stretch + funnel) to need a clamp in the driver (section 3.4).

### 1.2 Extras that are not ARKit (keep as custom keys on the relevant mesh)
`blush` (cheek discs, about 100 verts, sparse; or move it to a shader instance parameter and drop the key), `drool`, `stain` (separate mesh, as now), `eyePop` (Patrick), `teethDown` if Patrick's fv needs it. `peek` should become a **bone** `shades` (translate -Z 0.04, -Y 0.012, parented to head) instead of a shape.

---
## 2. Face bones

### 2.1 Recommended set (parent -> child)

```
head
  jaw              hinge at the TMJ, tail toward the chin; weights: lower lip, chin, under-jaw, lower teeth, tongue base
    tongue.0       root, at the back of the lower teeth, parented to jaw (follows the jaw)
      tongue.1
        tongue.2
          tongue.3 tip
  eye.L / eye.R    head at the eyeball centre, tail 1E forward; weights: eyeball + iris/pupil 100%
  lidU.L / lidU.R  head at the eye centre (rotates about X), tail along the lid; weights: upper lid + upper lashes
  lidL.L / lidL.R  optional; lower lid + lower lashes
  shades           (Jeff, replaces the `peek` shape)
```
Naming matches the repo (`shoulder.L`). All are `use_deform=True` so the exporter keeps them; Godot's humanoid BoneMap leaves them unmapped (fine). Parent to `head` (not neck) so they ride head animation.

Jaw hinge (cartoon): y = mouth plane + about 0.45 of head depth, z = mouth line + 0.15H; for Jeff about (0, 0.0, 1.76) with MOUTH_C (0,-0.12,1.715): chin arc radius about 0.156 m, so about 20 deg gives about 0.053 m of drop, about 1.1M. Patrick: about 28 deg (his mouth gape is taller). Skin weights: `w_jaw = sm((z_mouth + 0.35M - z) / (0.7M))` on the lower face, fade to 0 beyond the hinge in Y (ears), lip corners about 0.5, upper lip 0, throat blends to neck. Use <=4 influences (head, jaw, neck + 1).

### 2.2 What the bones do vs the shapes
| Channel | Bone | Shape | Reason |
|---|---|---|---|
| jawOpen | jaw rotX = 20 deg (Jeff) / 28 deg (Patrick) x w | corrective `jawOpen` (same weight): pinch corners, chin Fwd | rotation is an arc; Epic's Face AR sample says joint + corrective "never one without the other" |
| jawFwd/L/R | translate/yaw | none | rigid |
| mouthClose | none | shape, weight = jawOpen x k | cancels the bone; only valid together with it (Unity AR team found it the same way) |
| eyeLook* | eye bone: yaw/pitch +/-28 deg (up/down +/-22 deg as Patrick's LOOK) | none; lids follow via lid bones | spherical rotation, iris comes along |
| eyeBlink / wide | lidU rotation about eye centre | optional skin crease key | arc again |
| eyeSquint | lidL up | skin key | |
| tongue visemes (L/N, TH, "tongueOut") | chain | optional | pose, not geometry |
| everything on lips/cheeks/brows/nose | none | shape | non-rigid |

**Order of operations in glTF/Godot (and Blender): shape keys first, then skinning.** A shape delta on a jaw-weighted vertex is rotated by the jaw bone. So author every key in the rest pose (jaw closed), as above. This is also why `mouthClose` works as an inverse-jaw delta.

Lids: upper lid angle (runtime) = `-blink x 38 (human) or -88 (Patrick caps) + eye_pitch x 0.5 + wide x -8 deg`; lower lid = `squint x 6 deg + eye_pitch x 0.2`. Lashes are skinned 100% to the lid bone so they close with it; no lash shape is needed (section 5).

### 2.3 Keeping it working in glTF and Godot
- Export bones with `export_skins=True` (default), `export_influence_nb=4` (default). `export_def_bones` stays False (it is a Godot-docs gotcha with shape keys; with False all bones export, with True ensure Root/hat have deform). Face bones must not be keyed in actions (finding 2).
- In Godot, drive them from a `SkeletonModifier3D` child of the Skeleton3D, overriding `_process_modification_with_delta`. It runs after the AnimationPlayer's playback in the same frame, so the body animation cannot overwrite it. Do not apply `influence` yourself. Godot bone poses include the rest, so compose: `pose.rot = rest.rot * Quaternion(axis, angle)`.
- `Skeleton3D.get_bone_pose` returns what you set, not necessarily the final result; read the result in `modification_processed`.
- If you set many bone poses per frame, use `set_bone_pose_rotation` with precomputed quaternions; `set_bone_global_pose` triggers dirty-pose recomputation.

---
## 3. Viseme mapping, with no re-analysis of the lipsync JSON

### 3.1 Rules
- Convert at load: `MAP[source_shape] = {arkit_name: weight}`. Per frame: `out[k] += w_src * map`, then clamp 0..1. Sources of weight < 0.01 are skipped.
- `jawOpen` is accumulated like any key, then drives the bone angle (`jaw_deg = JAW_MAX x jawOpen`) and the corrective.
- **Cross-terms:** `mouthClose = clamp(jawOpen_total x 0.9) x max(MBP, closed)` so M/B/P seals the lips even while the jaw is partly open from coarticulation; `browInnerUp += 0.4 x min(brow_up_L, brow_up_R)`; `jawOpen = min(1, jawOpen)`.
- Left/right pairs are written once and expanded to L and R; `brow_up_L` maps only to `browOuterUpLeft`.
- Existing `boss.gd` maps Jeff `open` to `AI`; keep that alias before the MAP step.

### 3.2 Jeff (AI, E, O, U, MBP, FV, LN + face shapes). Values are weights per 1.0 of source.
| Jeff shape | ARKit weights | Bone / note |
|---|---|---|
| AI | jawOpen .55, mouthLowerDown L/R .20, mouthUpperUp L/R .10, mouthStretch L/R .10 | existing AI drops the lower lip 0.03 m, 0.6M; jaw 11 deg |
| E | jawOpen .15, mouthStretch L/R .55, mouthSmile L/R .25, mouthUpperUp L/R .10, mouthLowerDown L/R .10 | width x1.2 |
| O | jawOpen .30, mouthFunnel .80, mouthPucker .15 | |
| U | jawOpen .10, mouthPucker .85, mouthFunnel .35 | width x0.42 |
| MBP | mouthPress L/R .50, mouthRollLower .10, mouthRollUpper .10, mouthShrugUpper .10, (+ cross-term mouthClose) | lips together, teeth hidden |
| FV | jawOpen .12, mouthRollLower .55, mouthUpperUp L/R .45, mouthShrugLower .15 | lower lip tucked under the top teeth |
| LN | jawOpen .30, mouthLowerDown L/R .15 | tongue bones: tip curl up (tongue.3 -35 deg, tongue.2 -20 deg) at weight LN |
| smile | mouthSmile L/R 1.0, cheekSquint L/R .45, eyeSquint L/R .15, mouthDimple L/R .25 | |
| frown | mouthFrown L/R 1.0, mouthShrugLower .35, mouthPress L/R .15 | |
| brow_up_L / brow_up_R | browOuterUp Left / Right 1.0 | + cross-term for browInnerUp |
| brow_angry | browDown L/R 1.0, noseSneer L/R .30, eyeSquint L/R .35, mouthPress L/R .15 | |
| brow_sad | browInnerUp 1.0, browDown L/R .25, mouthFrown L/R .25 | |
| peek | bone `shades` pos -Z 0.04, -Y 0.012 (x weight), eyeWide L/R .25 | no shape |
| blink | eyeBlink L/R 1.0 (lid bones) | |
| bite | mouthRollLower .45, mouthPress L/R .30, mouthUpperUp L/R .35, jawOpen .05 | AU32 |
| blush | custom `blush` key (or shader) | |

### 3.3 Patrick (open, wide, round, closed, fv + face shapes)
| Patrick shape | ARKit weights | Note |
|---|---|---|
| open | jawOpen 1.0, mouthLowerDown L/R .30, mouthUpperUp L/R .15 | existing slit x3.6 tall + lipring -0.034 |
| wide | jawOpen .35, mouthStretch L/R .70, mouthSmile L/R .20 | x1.3 wide |
| round | jawOpen .60, mouthFunnel .85, mouthPucker .35 | x0.6 wide, x2.8 tall |
| closed | mouthPress L/R .60, mouthRollLower .05 (+ cross-term mouthClose) | slit z x0.35 |
| fv | jawOpen .10, mouthRollLower .50, mouthPress L/R .20, custom `teethDown` .5 | teeth move down 0.008 onto the lip |
| blink | eyeBlink L/R 1 | lid bones |
| look_left | eyeLookOutLeft 1, eyeLookInRight 1 | yaw +28 deg (toward +X, left), the existing LOOK matrix |
| look_right | eyeLookInLeft 1, eyeLookOutRight 1 | |
| look_up / look_down | eyeLookUp / Down L/R 1 | 22 deg |
| smile | mouthSmile L/R 1, cheekSquint L/R .40 | |
| frown | mouthFrown L/R 1 | |
| surprised | eyeWide L/R 1, browInnerUp .6, browOuterUp L/R .5, jawOpen .25, custom `eyePop` .5 | |
| tongue_out | tongueOut 1 | |
| derp | eyeLookIn L/R .9 (cross-eyed), eyeBlinkLeft .5 (left lid droop), tongueOut 1 | existing: pupils +/-30 deg, lid_L (0.5, 1.6) |

### 3.4 Oculus 15-viseme and Preston-Blair to ARKit (authored by me; Meta publishes no weight table, its Movement SDK has a built-in A2E ARKit helper. The Oculus Lipsync plugin is end-of-life.)
| Oculus viseme | Phonemes | ARKit weights | Bones |
|---|---|---|---|
| sil | rest | all 0 (smooth to neutral in 80 ms) | |
| PP | p b m | mouthPress L/R .60, mouthRollLower .15, mouthRollUpper .10, jawOpen 0 (+ mouthClose cross-term) | |
| FF | f v | mouthRollLower .50, mouthUpperUp L/R .40, jawOpen .10 | |
| TH | th | jawOpen .20, mouthLowerDown L/R .10, tongueOut .35 | tongue tip forward between teeth |
| DD | t d | jawOpen .25, mouthLowerDown L/R .10 | tongue tip up (alveolar) |
| kk | k g | jawOpen .25, mouthStretch L/R .10 | tongue back up |
| CH | ch j sh | mouthFunnel .55, mouthPucker .25, jawOpen .20 | |
| SS | s z | mouthStretch L/R .25, mouthSmile L/R .15, mouthUpperUp L/R .15, jawOpen .06 | |
| nn | n l | jawOpen .20, mouthLowerDown L/R .08 | tongue tip up |
| RR | r | mouthPucker .35, mouthFunnel .20, jawOpen .18 | |
| aa | father | jawOpen .80, mouthLowerDown L/R .25, mouthUpperUp L/R .10 | |
| E | bed | jawOpen .30, mouthStretch L/R .35, mouthSmile L/R .25 | |
| ih | tip | jawOpen .22, mouthStretch L/R .45, mouthSmile L/R .20 | |
| oh | toe | jawOpen .45, mouthFunnel .70, mouthPucker .20 | |
| ou | book | jawOpen .15, mouthPucker .80, mouthFunnel .35 | |

Preston-Blair (10 shapes: AI, E, O, U, FV, L, MBP, WQ, etc, rest) is what Jeff and Patrick already use: `AI`=aa, `E`=E/ih, `O`=oh, `U`/`WQ`=ou with a stronger pucker (mouthPucker 1.0, mouthFunnel .2), `FV`=FF, `L`=nn + tongue up, `MBP`=PP, `etc` (consonants k g s t d) = DD/kk blend (jawOpen .25), rest = sil. If you later add a speech-to-viseme front end, produce Oculus visemes and convert with the table above, then reuse the same driver.

---
## 4. Godot 4 runtime, glTF export, size, mobile cost

### 4.1 glTF export (Blender 5.2 argument names verified in `io_scene_gltf2/__init__.py`)
```python
bpy.ops.export_scene.gltf(filepath=..., export_format="GLB", use_selection=False,
    export_morph=True,                # "Shape Keys"
    export_morph_normal=True,         # keep ON for head/lips/lids (shading follows), see 4.3
    export_morph_tangent=False,       # no normal maps on the cartoon faces; also halves data
    export_morph_animation=False,     # weights come from GDScript; True would add morph tracks per action
    export_morph_reset_sk_data=False,
    export_try_sparse_sk=True,        # default True: sparse accessor if smaller
    export_try_omit_sparse_sk=False,  # keep all targets so counts match across primitives
    export_skins=True, export_influence_nb=4, export_def_bones=False,
    export_animation_mode="ACTIONS", export_apply=False)   # never apply modifiers with shape keys
```
- The exporter computes sparse as: non-zero = exact `np.any(array, axis=1)`, dtype of indices uint8/uint16/uint32 by the last index, and picks sparse when `indices + values + 170 + 64 > dense` is false. So sparse works only if untouched vertices are **exactly** zero: snap tiny deltas to 0 (1.1). Normal deltas near moved vertices are non-zero by nature.
- Morph target names go to `mesh.extras.targetNames`; Godot reads them (`morph_N` fallback). Names must match what `boss.gd` looks up: use the exact ARKit camelCase names.
- All primitives of one glTF mesh must have the same number of targets (spec); Blender object = glTF mesh, so objects that need different shape sets must be separate objects.
- The glTF spec says clients SHOULD support at least 8 morphed attributes; Godot places no limit (importer, `modules/gltf/gltf_document.cpp`, no cap).
- **Godot's importer expands everything to dense, absolute (NORMALIZED mode)** positions and normals per surface (delta + base) and it disables vertex compression on any mesh with targets (`mesh_prim.has("targets")`). So sparse shrinks the GLB, **not** runtime memory.

### 4.2 Driving 52 shapes + bones from GDScript (cheap)
```gdscript
class_name FaceDriver extends SkeletonModifier3D
const AK := ["browDownLeft", ...52 names in fixed order...]            # index = enum
var meshes: Array[MeshInstance3D]; var idx: Array[PackedInt32Array]    # per mesh: ARKit index -> blend shape index or -1
var cur := PackedFloat32Array(); var w := PackedFloat32Array()         # 52 each
var jaw := -1; var jaw_rest: Quaternion; var tongue: PackedInt32Array; var eye := [-1, -1]; var lidU := [-1, -1]
func bind(root: Node) -> void:                                          # once after instancing
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		if m.mesh == null or m.mesh.get_blend_shape_count() == 0: continue
		meshes.append(m); var a := PackedInt32Array(); a.resize(AK.size())
		for i in AK.size(): a[i] = m.find_blend_shape_by_name(AK[i])
		idx.append(a)
	cur.resize(AK.size()); w.resize(AK.size())
	var s := get_skeleton(); jaw = s.find_bone("jaw"); jaw_rest = s.get_bone_rest(jaw).basis.get_rotation_quaternion() # etc.
func set_weights(arkit: PackedFloat32Array) -> void: w = arkit      # called from _face_update after the MAP step
func _process_modification_with_delta(_d: float) -> void:
	var s := get_skeleton()
	s.set_bone_pose_rotation(jaw, jaw_rest * Quaternion(Vector3.RIGHT, deg_to_rad(JAW_MAX * w[JAW_OPEN])))
	# eyes: yaw = (out - in) * 28 deg, pitch = (down - up) * 22 deg; lids: see 2.2; tongue chain: see 3.2
	for i in AK.size():
		if absf(w[i] - cur[i]) < 0.004: continue                    # only touch changed channels
		cur[i] = w[i]
		for m in meshes.size():
			var k := idx[m][i]
			if k >= 0: meshes[m].set_blend_shape_value(k, w[i])
```
Notes: build `idx` once (no per-frame `get_blend_shape_name`, unlike the current inner loop that walks all shapes by name each frame). Skip invisible/off-screen bosses. Clamp tiny weights to 0 below 0.01 so a zero-weight shape costs nothing in the engine (both renderers skip near-zero weights: compat `is_zero_approx`, Forward/Mobile `abs(w) > 0.0001`). Meshes shared between two instances: blend weights are per MeshInstance3D, but upstream issue #63198 reports corruption when instances sharing one mesh resource differ; `duplicate()` the mesh per boss if you see it. Shadow refresh bug #91871 (blend shape changes did not dirty shadows) was fixed in 4.3.

The alternative, baking the 30 fps JSON into `Animation` blend-shape tracks, removes the per-frame script but you still need an AnimationPlayer in sync with audio; not worth it here (unverified path syntax).

### 4.3 Size and memory estimates
- glTF per vertex per shape: POSITION 12 B + NORMAL 12 B = 24 B dense (float32 VEC3). Sparse adds an index (1/2/4 B; 4 B above 65 535 verts) per **touched** vertex.
- **100k-vertex mesh, 52 morphs, dense:** 100 000 x 52 x 24 = **124.8 MB**. Sparse = about 145.6 MB x s (28 B per touched vertex), where s = average fraction touched: s=3% (eye/lip keys on a whole-body mesh) about 4.4 MB; s=10% about 14.6 MB; s=20% about 29 MB. Without morph normals: about 12 B + idx per touched vertex, roughly halved.
- **Runtime VRAM/RAM in Godot is dense regardless:** per vertex per shape about 16-20 B (12 B position + 4 B oct normal [+4 B tangent]; compat stores each shape in its own VBO, RD in one storage buffer). 100k x 52 x 16 B = about 83 MB; 237 shapes on a character was reported at 97 MB in the Godot forum thread. Hence keep morphs off the body.
- **Recommended budget for your bosses:** head skin mesh 8-10k verts (Godot may split at hard edges, budget x1.3), 52 shapes, s about 15%: about 2.2 MB in the GLB with normals (about 1.2 MB without), about 8 MB in memory; teeth/tongue/eyes/lashes/brows as separate small meshes carrying only the 8-15 keys that touch them (so a 600-vertex teeth mesh with 12 keys costs 0.1 MB); body mesh has **no** morph targets at all (today Patrick's 33k-vertex mesh carries 15 and Jeff's body carries 7, all dense in the engine).
- Current files for comparison: `jeff_boss.glb` 2.03 MB, `patrick.glb` 4.56 MB.

### 4.4 Mobile performance notes (from Godot master source)
- **Compatibility (GLES3):** `update_mesh_instances` runs one transform-feedback "point draw" pass over every vertex of every surface **per non-zero shape** (one base pass, N blend passes with ping-pong buffers, the last shape fused with skinning). Cost is (active shapes) x (vertices of all surfaces of that mesh instance), not total shapes. The pass runs only when the instance is dirty (weights or skeleton changed); a talking boss is dirty every frame. With a 10k-vertex head and about 8 active shapes that is about 80k vertex invocations per frame, modest. Normals are re-packed to 16-bit octahedral between passes and divided by the shape count each pass, so many simultaneous shapes lose normal precision; a user thread reports normal-map distortion with blend shapes on Compatibility only. Keep morph normals on but avoid normal maps on the faces.
- **Mobile / Forward+ (RD):** one compute pass per mesh with a loop over all shapes that skips `abs(w) < 0.0001`, reading a dense storage buffer. Memory is the same dense cost. An Arm blog notes the Vulkan Mobile renderer lagged the GL backend at some point (fixed bandwidth issue), so measure; your project ships `gl_compatibility` for mobile (project.godot), which is the path in the test above.
- Rules: shapes only on head meshes; threshold the driver (above); cap simultaneously active channels to about 12 (viseme and expression mixes rarely exceed 10); skip updates for off-screen or distant bosses; use the same blend-shape-less LOD for the duet when small on screen.
- Measure on a real phone: reuse `/tmp/claude-0/s/737407623511/scratchpad/bstest` (set `NS`, `SK`, `ONLY`) and the Monitors > Rendering time.

---
## 5. Meshes that must follow the face

| Part | How it follows | Details |
|---|---|---|
| Eyeball + iris/pupil | eye bone, 100% weight, no shapes | Patrick's `pupil_*` rotate about the eyeball centre today (LOOK matrices); same thing as a bone. Keep sphere centres exactly at the bone head. |
| Upper lid (Patrick `lid_*` caps) | lidU bone about the eye centre, X axis | Cap sits on top (LID_UP 0.86 r above centre, thickness 0.4 r): a blink needs about 88 deg; add 0.02E outward offset so it clears the ball; the existing scale-down blink is replaced. Jeff: replace the 8% vertical squash of `eye_*` with lids too. |
| Upper lashes | skinned 100% to lidU (so blinks, wide, look-down carry them) | No lash shapes needed. If you ever must ship morph-only: for each lash vertex copy the delta of the nearest lid-margin vertex (`mathutils.kdtree.KDTree`) for eyeBlink/eyeWide/eyeLook keys. Lower lashes: lidL bone. Jeff's lash move -0.006 in `blink` becomes irrelevant. |
| Brows | separate meshes carrying only the 5 brow keys (+ eyeSquint if they should lower) | Same key names as the head so one name->index loop drives all meshes (boss.gd already does). Piercings/studs weighted to head or follow nearest brow vertex. |
| Upper teeth | head bone, 100%; shape deltas only for funnel/pucker/stretch x-scales (Jeff already scales teeth 0.5-1.15 in O/U/E) and `mouthRollUpper`/`mouthUpperUp` | They must not move with the jaw. |
| Lower teeth | jaw bone 100%; deltas for the same x-scale keys | `JAW[...]` offsets in build_jeff.py (teeth_low, tongue, pocket floor) disappear: the bone does it. |
| Tongue | tongue.0-3 chain, root parented to jaw; keys only `tongueOut` flatten | Poses: rest; `LN`/nn: tip up (tongue.3 -35, tongue.2 -20); TH: root Fwd 0.35M; tongueOut: root Fwd 1.0M, tip down 10 deg; keep the cavity clear of the lips at full funnel. |
| Mouth cavity / pocket (Jeff) | head+jaw skin weights + the same `fw_mouth/fw_up/fw_jaw` falloffs in every lip key | Existing W271 rule: the pocket must narrow with the lips or its sides show past the corners in O/U; the new keys (funnel, pucker, stretch, roll, press) must all apply that rule. |
| Patrick's `mouth` blob + `lipring` | blob/ring parts carry the lip keys; skin near the mouth gets a r=1.3M falloff for jawOpen/funnel so the blob does not poke through | His slit mouth is an ellipsoid on the skin, so build lip keys as scales/translations of those parts (as `VISEMES` does now) plus a small skin follow. Lip ring rides `mouthLowerDown`, `jawOpen`. |
| Goatee (Jeff) | jaw weights + `mouthShrugLower` / `mouthPucker` deltas (`goatee` rows exist in `VISEMES`) | |
| Shades (Jeff) | `shades` bone; `peek` = translate | Not a face shape. |
| Cheek blush discs | `blush` key (grows from a point under the skin) or a shader parameter | |

---
## 6. Build order I would use
1. Retopologise the face areas of both heads and make them a separate object `*_head` (skin, plus separate lips/teeth/tongue/lash/brow objects). Remove body-wide targets.
2. Add FACE_BONES and weights (jaw, eyes, lids, tongue chain); exclude them from `key_action`/`BONES` keying loops.
3. Generate the 52 keys with the helper functions; mute the ones not shipped (Patrick 50, 51; bone-only eye keys).
4. Export with the settings in 4.1; check `targets` counts and sparse accessors with a short script (as above for the existing GLBs).
5. Godot: `FaceDriver` + `MAP` JSON (3.2/3.3), run the existing lipsync clips unchanged, compare against the current look.
6. Run the 52-shape test project on a target phone before shipping.

---
## URLs used
- Apple, ARFaceAnchor.BlendShapeLocation: https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation (fetched as .md variant: https://developer.apple.com/documentation/arkit/arfaceanchor/blendshapelocation.md)
- Epic, Face AR Sample (jaw joint + corrective, head rotation, eye look correctives, custom character tips): https://dev.epicgames.com/documentation/unreal-engine/face-ar-sample-in-unreal-engine
- Epic, recording face animation with Live Link Face: https://dev.epicgames.com/documentation/unreal-engine/recording-face-animation-on-ios-device-in-unreal-engine
- Epic forums, UE 5.6 Live Link MetaHuman and ARKit 52: https://forums.unrealengine.com/t/get-new-5-6-livelink-metahuman-video-audio-working-with-arkit-52-faceshapes/2534692
- Epic forums, jaw joints + blend shapes advice: https://forums.unrealengine.com/t/facial-animation-advice-joints-and-blend-shapes/125864
- Reallusion CC4 manual, ARKit profile (52 ARKit + 11 tongue shapes): https://manual.reallusion.com/Character-Creator-4/Content/ENU/4.0/08_Animation/Creating-Character-with-ARKit-Profile.htm
- Reallusion forum, eyeball motion is joint rotation, not in blend shapes: https://www.reallusion.com/FeedBackTracker/Issue/A-checkbox-at-export-for-ARKit-eye-Look-blendshapes
- Ready Player Me, ARKit morph targets (search result only; docs.readyplayer.me not reachable from this sandbox): https://docs.readyplayer.me/ready-player-me/api-reference/avatars/morph-targets/apple-arkit
- FACS Action Units list: https://en.wikipedia.org/wiki/Facial_Action_Coding_System
- Turrisi et al., ARKit/MediaPipe blendshapes to FACS AUs, clinical mapping (pre-proof PDF): https://iris.cnr.it/retrieve/b57d9fa2-3eb6-403b-8190-dbe4bbda0a16/Blendshape%20features%20meet%20action%20units%20pre-proof.pdf
- Community cross-reference sheet ARKit / FACS-reduced (Quest Pro) / SRanipal / Unified Expressions: https://docs.google.com/spreadsheets/d/118jo960co3Mgw8eREFVBsaJ7z0GtKNr52IB4Bz99VTA/edit
- Meta, FACS blendshape and viseme reference (XrFaceExpression2FB): https://developers.meta.com/horizon/documentation/native/android/move-ref-blendshapes/
- Meta, Oculus Lipsync viseme reference (15 visemes): https://developers.meta.com/horizon/documentation/unity/audio-ovrlipsync-viseme-reference/
- Meta, Movement SDK face tracking (A2E ARKit helper): https://developers.meta.com/horizon/documentation/unity/move-face-tracking/
- Blender Artists, ARKit 52 shape keys baked from MetaHuman DNA: https://blenderartists.org/t/a-fast-way-to-create-arkit-52-shapekeys-blendshapes/1600358
- Blender Artists, bones vs blendshapes for the face: https://blenderartists.org/t/facial-rigging-how-do-you-decide-what-goes-to-bones-vs-blendshapes/1645021
- ARKit blendshape helper (Blender add-on, pose-based generation): https://github.com/elijah-atkins/ARKitBlendshapeHelper
- Unity blog, ARKit Facial AR Remote (mouthClose as a corrective; page not retrievable, from search snippet): https://blog.unity.com/de/technology/facial-ar-remote-animating-with-ar
- Unity forum, Face Capture drives blendshapes only, jaw bone script: https://discussions.unity.com/t/face-capture-jaw-bone-movement/897802
- Preston Blair phoneme set (blog): https://impossiblekisses.blogspot.com/2007/10/lip-synching-for-animation.html
- Blender manual, Shape Keys panel (vertex group, range, mirror; page itself returned 403, from search listing): https://docs.blender.org/manual/en/5.0/animation/shape_keys/shape_keys_panel.html
- Blender glTF exporter source (local): /opt/blender-5.2.0-linux-x64/5.2/scripts/addons_core/io_scene_gltf2 (`__init__.py`, `blender/exp/accessors.py`, `blender/exp/primitive_extract.py`, `blender/com/data_path.py`); upstream: https://raw.githubusercontent.com/KhronosGroup/glTF-Blender-IO/main/addons/io_scene_gltf2/__init__.py
- glTF 2.0 specification, morph targets, sparse accessors, targetNames: https://raw.githubusercontent.com/KhronosGroup/glTF/main/specification/2.0/Specification.adoc
- Godot GLES3 mesh storage (blend shape passes): https://raw.githubusercontent.com/godotengine/godot/master/drivers/gles3/storage/mesh_storage.cpp
- Godot GLES3 skeleton shader (lowp blend_shape_count, normal packing): https://raw.githubusercontent.com/godotengine/godot/4.6/drivers/gles3/shaders/skeleton.glsl
- Godot RD mesh storage + skeleton compute shader: https://raw.githubusercontent.com/godotengine/godot/master/servers/rendering/renderer_rd/storage_rd/mesh_storage.cpp and https://raw.githubusercontent.com/godotengine/godot/master/servers/rendering/renderer_rd/shaders/skeleton.glsl
- Godot glTF importer (targets, NORMALIZED mode, targetNames): https://raw.githubusercontent.com/godotengine/godot/4.6/modules/gltf/gltf_document.cpp
- Godot docs, MeshInstance3D: https://docs.godotengine.org/en/stable/classes/class_meshinstance3d.html
- Godot docs, Skeleton3D: https://docs.godotengine.org/en/stable/classes/class_skeleton3d.html
- Godot docs, SkeletonModifier3D: https://docs.godotengine.org/en/stable/classes/class_skeletonmodifier3d.html
- Godot forum, extreme VRAM use for meshes with blend shapes (237 shapes, 97 MB): https://forum.godotengine.org/t/extreme-vram-use-for-meshes-with-blendshapes/128808
- Godot forum, blend shapes mess up normal maps (Compatibility only): https://forum.godotengine.org/t/blend-shapes-mess-up-normal-maps/96695
- Godot issue #91871, shadows not updating on blend shape change (fixed in 4.3): https://github.com/godotengine/godot/issues/91871
- Godot issue #63198, shared-mesh blend shape tracker: https://github.com/godotengine/godot/issues/63198
- Godot docs, 3D rendering limitations (Compatibility colour precision): https://docs.godotengine.org/en/stable/tutorials/3d/3d_rendering_limitations.html
- Arm, optimizing 3D scenes in Godot on Arm GPUs: https://developer.arm.com/community/arm-community-blogs/b/mobile-graphics-and-gaming-blog/posts/optimizing-3d-scenes-in-godot-on-arm-gpus-part-2
- Local empirical test (not a URL): /tmp/claude-0/s/737407623511/scratchpad/bstest
