# Body + face rig, 65-80 bones, for Jeff and Patrick (research, 2026-12-13)

Scope: Blender 5.2 headless builders (`tools/boss_jeff/build_jeff.py`, `tools/boss_starfish/build_patrick.py`), Python-keyed actions (`tools/boss_duet/build_duet.py`, `plant.py`), Godot 4.6 mobile. Verified facts are tagged [V] (read in code or run in Blender 5.2 here), [W] (web source, URL in list), [?] (not confirmed; test on device).

## 0. What the scripts do today (constraints that shape everything)

- Bones are one dict `BONES = {name: (head, tail, parent)}`; edit bones made with no roll; `use_connect=False` everywhere. Z up, front = -Y, `.L` = +X. [V]
- Jeff, 26 bones: `Root, hips, spine, chest, neck, head, hat, cape.0-2, shoulder.L/R, upperarm, forearm, hand, thigh, shin, foot, toe` (each x2). Z of joints: hips 0.93-1.06, spine 1.06-1.26, chest 1.26-1.50, neck 1.50-1.66, head 1.66-2.00. `shoulder.*` (0.05,0,1.47)->(0.27,0,1.5) already IS the clavicle. No new clavicle needed. [V]
- Patrick, 24 bones: same minus hat/cape, plus `tail`, `tail_tip` (the fifth starfish arm, curls out the back). All points go through `_map()` (zmap/armz/head_pt squash), so new Patrick bones must be written in the same pre-squash coordinates and passed through `_map`. HANDS/TOES come from per-side frames. [V]
- Poses are `turn(bone, world_axis, deg)` about WORLD axes from rest, converted to bone-local with `matrix_local^-1` ([V] build_jeff.py:1469, build_patrick.py:805). `make_action` keys EVERY bone in `BONES` at every key (rotation_quaternion) and Root location. So: any new bone is keyed at identity automatically, and old animations stay pixel-identical as long as new in-chain bones are identity.
- `build_duet.py` reads `[b.name for b in rig.data.bones]` (all bones keyed per frame), mirrors poses by `.L`/`.R` suffix, solves hands against posed mesh BVH (`solve_reach` touches only upperarm/forearm), and `plant.py` touches only Root/hips/thigh/shin/foot/toe. Nothing there enumerates bone counts. [V]
- Weights: per mesh PART, `part_bones(name)` gives a short candidate list, weights are inverse-distance^4 to the bone SEGMENT, normalized, cut at 2 %; torso is by height ramps (`torso_w`); cape by height; toe by smoothstep across the ball; then `match_arm_weights`, welded seam averaging, `match_leg_weights`, and `copy_skin_weights` (own nearest-point Data Transfer) for shells (crop top, shorts, belt). Face parts are tagged `tag_*`/`fw_*` groups (removed later) and drive viseme shape keys on separate meshes `Jeff_face`, stain. [V]
- Current glTF: 1 skin, 26 joints, 29 actions, each bone gets T, R and S channels (754 per channel type = 26 x 29). Animation payload 673 KB of Jeff's 2.0 MB glb; Patrick 477 KB of 4.6 MB (24 anims). Godot import has `animation/remove_immutable_tracks=true`. [V]
- Blender 5.2 glTF exporter defaults [V, queried]: `export_skins=True`, `export_influence_nb=4`, `export_all_influences=False`, `export_def_bones=False` (all bones go out), `export_leaf_bone=False`, `export_force_sampling=True`, `export_optimize_animation_size=True`, `export_animation_mode=ACTIONS`.

Design rules that follow:
1. Never reparent or reorient an existing bone in a way that changes its pivot. Subdivide a bone by giving the ORIGINAL NAME to the proximal half (same head, shorter tail) and a new name to the distal half, which takes over the original children. A key `R` on the proximal bone still rotates the same pivot and the same downstream mass, so poses match exactly while the new bone is identity.
2. Twist/jiggle/finger bones are LEAF children, never in the limb chain, so `solve_reach`, `plant.py`, `posed()` and the world-axis `turn()` see the same FK chain.
3. Edit bone roll 0 like today (bone local axes unchanged for old bones). For fingers set roll so local +X is the curl hinge (section 1.4).

## 1. Jeff, 78 bones (26 kept + 52 new)

Benchmarks that set the target [W]: Mixamo = 65 joints, of which ~13 are leaf "end" joints (HeadTop_End, finger tips, toe end) that carry no weights; Godot SkeletonProfileHumanoid = 56 (Root, Hips, Spine, Chest, UpperChest, Neck, Head, shoulders, arms, legs, Toes, Jaw, LeftEye/RightEye, 15 finger bones/hand, no toe segments, no twist); Unity Humanoid = 55 mapped (fingers, toes, jaw, eyes, UpperChest optional); UE5 Manny/Quinn add 2 twist bones per limb segment plus corrective roots (thigh_correctiveRoot etc.) driven in a post-process AnimBP/Control Rig, not in the FBX [W]; Reallusion G5/CC: 24 twist bones (2 each on upper arm, forearm, thigh, calf; 1 each elbow, knee, ribs, 2 neck) plus Breast, Ribs, Abdominal helpers [W]. Rigify "GameRig": deform-only single hierarchy, no bendy bones [W].

Recommendation: our 78 = Godot humanoid body+face (all 56 slots usable) + twists + jiggle + the existing hat/cape/tail extras. Every bone named so the humanoid BoneMap is 1:1 (section 4.3).

### 1.1 Trunk, neck, face

| name | parent | head -> tail (Jeff rest, metres) | deform | notes |
|---|---|---|---|---|
| spine | hips | UNCHANGED (0,0,1.06)->(0,0,1.26) | yes | maps to Godot Spine. Not split (see 1.5) |
| chest | spine | (0,0,1.26)->(0,0,1.38) (tail shortened from 1.5) | yes | keeps name/pivot; Godot Chest |
| chest_up | chest | (0,0,1.38)->(0,0,1.50) | yes | NEW; Godot UpperChest. shoulder.L/R, neck, cape.0 reparent here (identity, pose-exact) |
| neck | chest_up | (0,0,1.50)->(0,0,1.58) | yes | same head, tail shortened |
| neck_2 | neck | (0,0,1.58)->(0,0,1.66) | yes | NEW; head reparents to it. Optional (-1) |
| head | neck_2 | UNCHANGED (0,0,1.66)->(0,0,2.00) | yes | |
| jaw | head | head `hs((0,-0.01,1.745))` hinge just below/in front of the ear, tail `hs((0,-0.115,1.66))` (chin; goatee at z1.668) | yes | lower teeth (`teeth_low`), lower lip, goatee, chin skin via `fw_jaw` group. Visemes stay shape keys (lipsync.py); jaw bone only for big opens (sing, gasp, groin_hit) |
| tongue_1 | jaw | `MOUTH_C + (0,0.060,-0.012)` -> `(0,0.040,-0.012)` | yes | tongue mesh at (0,FACE_Y0+0.021,1.7045), 3.8 cm long in Y |
| tongue_2 | tongue_1 | ... -> `MOUTH_C + (0,0.020,-0.012)` | yes | |
| tongue_3 | tongue_2 | ... -> `MOUTH_C + (0,-0.002,-0.012)` | yes | `LN` viseme lifts the tip; keep the shape key too, or replace it with tongue_3 +X rotation |
| eye.L / eye.R | head | `hs((±0.052,-0.105,1.832))` (pupil_ at (±0.052,-0.125,1.832)) -> tail 1.5 cm toward -Y | yes | carries `eye_*`, `pupil_*` parts; heart shades are separate (head). Blink stays shape key |
| eyelid.up.L/R, eyelid.lo.L/R | head | optional, +4 | - | skip for Jeff (shades hide them; blink is a squash shape key). Patrick uses upper lids (below) |

`hs()` is the head scale about HEAD_PIV (0,0,1.655), HEAD_K=1.0 today; always pass face landmarks through it.

### 1.2 Arms, legs, twists (all leaf children of the limb bone)

Twist stations are placed at fractions t of the parent segment, measured from the proximal joint. Heads sit on the segment axis (`lerp(head, tail, t)`), tail = head + 1/3 of the segment length along the same axis, roll 0.

| name (x .L/.R) | parent | t | deform |
|---|---|---|---|
| upperarm_twist | upperarm | 0.5 (0.27,0,1.5)->(0.47,0,1.22): head (0.37,0,1.36) | yes |
| forearm_twist | forearm | 0.33 | yes |
| forearm_twist2 | forearm | 0.66 | yes |
| thigh_twist | thigh | 0.5: (0.12,0,0.725) | yes |
| shin_twist | shin | 0.5: (0.12,0,0.33) | yes |
| pec | chest | surface point of the crop-top front at (±0.085, y, 1.38) | yes | jiggle helper; head 1.5 cm inside the skin, tail 2 cm outside (raycast `-Y` onto the torso BVH to find y) |
| butt | hips | (±0.07, 0.03, 0.985) -> (±0.07, 0.10, 0.96), pointing back | yes | spank target; glutes + shorts seat. Weight by ellipsoid falloff (1.4) |

Existing joint-ball meshes (elbow_, wristball_, knee_) stay on forearm/hand/shin as today.

### 1.3 Fingers (30)

Per hand: `thumb_1/2/3`, `index_1/2/3`, `middle_*`, `ring_*`, `pinky_*` + `.L/.R`; parent chain `hand` -> `X_1` -> `X_2` -> `X_3` (thumb_1 is the metacarpal in the palm, like Godot's thumb). Godot/Unity want 3 joints per finger (VRChat note: 3 mapped finger bones per hand for full-body IK [W]).

Source points: the finger loop in build_jeff.py (~line 478) already has `b0, b1, b2` per finger (`pc = (0.68sx,-0.035,0.91) + d*0.03`, lengths 0.032/0.038/0.036/0.029, `d` = hand direction). Capture them in a dict while building the meshes:
`FJ[(s,i)] = [b0, b0.lerp(b1,0.6), b1.lerp(b2,0.4)..., b2]` so the 3 bones are: MCP->PIP (mesh `hand_f{i}_a`), PIP->mid of mesh b, mid of b->tip (b2). Thumb: `t0, t1, t2` give thumb_2 and thumb_3; thumb_1 = from `hand.head + 0.4*(t0-hand.head)` to `t0`.
Naming order: finger rank counted from the thumb side (index_ = nearest the thumb). On the R hand the code's `w` is not mirrored, so loop index i runs in the opposite direction vs the L hand; map i->name per side (index first). Note for the user: right-hand finger lengths come out reversed relative to the thumb (0.029 next to thumb) because `w` is not mirrored. That is a tiny mesh asymmetry, safe to fix when splitting meshes.
Hinge: `eb.align_roll(palm_normal)` (aligns bone +Z to the palm normal, so local +X is perpendicular to the finger and the palm normal = the curl hinge). A curl is then just `rotation_quaternion = Quaternion((1,0,0), +angle)` for all three joints (Z-up hanging hand: this equals the "X+ swings tip backward" convention in the file). Add a small gesture library (`relax` 10/18/12 deg, `fist` 85/95/70, `point` index straight rest fingers 80, `flat` 0, `open` -10) applied by a post pass, never per hand-authored key.

### 1.4 Secondary (non-skeleton) Jeff bones already there

hat (keep), cape.0-2 (keep). Optional over budget: `cape.L.1/.2`, `cape.R.1/.2` (+4), `hair_front.1/.2` (+2); to stay <= 80 drop `neck_2`, `forearm_twist2.*` (-3) and the optional lids.

Count: 26 + chest_up, neck_2 (2) + jaw, tongue x3, eye x2 (6) + twists 5x2 (10) + fingers 30 + pec x2 + butt x2 (4) = **78**.

### 1.5 Why not split `spine`
Godot's humanoid has Spine/Chest/UpperChest only; a 4th trunk bone would be unmapped and break the BoneMap parent chain. The torso is still smooth because `torso_w` becomes a partition-of-unity over hips/spine/chest/chest_up/neck with wide ramps (section 3.1). If you do want a split anyway: name the lower half `spine` (1.06-1.16), new `spine_2` (1.16-1.26) with `chest` reparented (identity => pose exact), then map Spine=spine, Chest=spine_2? NO: keep Chest=chest and skip mapping spine_2 (Godot warns, import still works).

### 1.6 Animation channels to redistribute
Nothing is mandatory. Existing keys stay on the original names; new bones key at identity (= current output). Subdivided bones: `chest` key `R` already rotates the whole upper body about z=1.26; `chest_up` identity => identical pose. Optional spread for NEW actions only:
```python
def spread(q, fracs):                    # q: quaternion key of bone B; fracs sum to 1, e.g. (0.5, 0.5)
    ang, ax = q.to_axis_angle()[1], q.to_axis_angle()[0]
    return [Quaternion(ax, ang*f) for f in fracs]
# chest key -> chest 0.5, chest_up 0.5. Same axis so the end orientation is identical;
# positions along the chest differ by <= (1-cos(a/2))*0.12 m, small. build_duet's overlap check + plant.py rerun covers it.
```
Compare before/after with build_duet's existing mesh-overlap log; keep identity for paired moves that were tuned (spanks), spread only for new solo dances.
Twist/finger/jiggle channels are DERIVED, never hand-keyed: see 3.4.

## 2. Patrick, 79 bones (24 kept + 55 new)

Facts [V]: starfish head (5 points, bone `head` 1.62->2.10 post `head_pt`), humanoid body under it squashed (`zmap`: legs x0.889, torso x0.64, `armz` arm x0.72), arms with human chunky hands (4 fingers + thumb, 2 segments per finger, hand scaled 1.3x about the wrist AFTER the frames are built: transform finger points with `HS`), tail = fifth arm (3 points `TAIL`, `tail_0/1` tapered tubes + `tailjoint` ball), mohawk = 4 cones up the top point (`mohawk_0..3` at z 1.9,1.94,1.98,2.02, tilted -0.35 rad), eyes with separate `eyeball_/pupil_/lid_` meshes (L r=0.058 at (0.064,1.845), R r=0.05 at (-0.062,1.848)), mouth slit + 2 buck teeth + `tongue` + `lipring` + `brow_stud_*`; belly mesh hangs under the tee; no hat, no cape, no breast. Pigeon-toed feet along `TOES[s][2]`.

| name | parent | head -> tail (pre-squash coords, then `_map`/`head_pt`) | deform |
|---|---|---|---|
| chest, chest_up | as Jeff | chest 1.26->1.37, chest_up 1.37->1.48 (the body is 1.05-1.48 pre-map) | yes |
| neck (kept) | chest_up | 1.48->1.62, no neck_2 (neck is only ~10 cm after the squash) | yes |
| jaw | head | hinge `head_pt((0,0.0,1.745))`, tail at chin `head_pt((0.015,MY-0.01,1.69))` | yes: `mouth`, `tooth_*` lower? (buck teeth are UPPER: leave on head), `tongue`, `lipring` follow jaw |
| tongue_1..3 | jaw / chain | along TONGUE_C=(0.02,MY+0.012,1.728), 3 cm, 3 x 1 cm along -Y | yes |
| eye.L/R | head | EYES[s][0] (centre) -> +0.9 r toward -Y | yes: eyeball_, pupil_ (+ gaze) |
| eyelid.L/R | head | head at eye centre + (0,0,0.0) tail at `c + (0,0,r*LID_UP)`, hinge about X | yes: `lid_L/R` (upper lids). Blink shape key can stay; the bone is cheaper to animate and lets lids droop |
| upperarm_twist, forearm_twist (single) | upperarm / forearm | t=0.5 | yes (arms are short; 1 twist each) |
| thigh_twist, shin_twist | thigh / shin | t=0.5 | yes (pigeon-toed thigh runs (0.1,0,0.9)->(0.11,-0.02,0.5)) |
| fingers x30 | hand | from the finger loop: `p0, p1, p1+d2*ln*0.45` per finger (`hand_f{k}a/b`), all transformed by `HS`; thumb `tb, tb+t1*0.03, ...` with thumb_1 as palm metacarpal. ranks: k=0 index (+0.027 along `a`), 1 middle, 2 ring, 3 pinky (verified: thumb at +0.027 along `a`, so already thumb-relative on both sides) | yes |
| belly | hips | belly mesh centre, pointing forward/down (jiggle) | yes |
| butt.L/R | hips | (±0.06,0.05,0.9)->(±0.06,0.12,0.88) pre-map | yes |
| mohawk_1..3 | head (mohawk_1), chain | up the top point: z 1.9->1.94->1.98->2.02(+0.05) tilt (0,-0.35,1.0) | yes: cones `mohawk_0..3` weighted by height along the chain; tape `head_tape_mohawk` follows |
| tail (kept) | hips | P0 -> midpoint M01 (shortened) | yes |
| tail_2 | tail | M01 -> P1 | yes (takes `tailjoint` partially) |
| tail_tip (kept) | tail_2 | P1 -> M12 (shortened) | yes |
| tail_end | tail_tip | M12 -> P2 | yes |

Pivots of `tail`, `tail_tip` unchanged (rule 1). Starfish arm should curl: spread 4 bones with the existing `tail` key distributed (0.25 each) for NEW actions; old stay.
Patrick's star head arms: the head star points are mesh only (spots on points); if you want them to wobble add `head_pt_L1, head_pt_R1, head_pt_L2, head_pt_R2` 1-bone each (+4, 83 total; trade against `mohawk_3`, `belly`, `tail_end`).
Count: 24 + chest_up 1 + jaw, tongue x3, eye x2, eyelid x2 (8) + twists 4x2 (8) + fingers 30 + belly 1 + butt 2 + mohawk 3 + tail_2, tail_end 2 = **79**.
Humanoid slots filled: Root..Head, shoulders(`shoulder.*`), arms, legs, toes, jaw, eyes, fingers. Extras (tail, mohawk, belly, butt, eyelid, twists) are unmapped, fine for Godot (section 4.3).

## 3. Procedural skin weighting (Blender 5.x, headless)

### 3.1 Method comparison
| method | works headless in 5.2 | verdict for this project |
|---|---|---|
| `bpy.ops.object.parent_set(type='ARMATURE_AUTO')` (bone heat) | [V] ran: groups created, ARMATURE modifier added; needs `context.temp_override(selected_editable_objects=[mesh, rig], selected_objects=[...], active_object=rig, object=rig)` | good for ONE welded, manifold, non-self-intersecting skin mesh (torso+arms+legs union you already build). FAILS ("failed to find solution", islands not visible to bones) on separate overlapping tube parts, open cylinders, shells. [W] Use on a proxy, then transfer. Fingers (1 cm tubes) usually fail: weight them procedurally |
| `ARMATURE_ENVELOPE` | works | too soft; only for rough props (hat, cape ring) |
| your current inverse-distance^4 to bone SEGMENT | in script | keep, but it makes hard seams exactly where two limb bones' distance ties (knee, elbow, hip). Upgrade it as 3.2 |
| geodesic / voxel heat diffusion (third-party "Voxel Heat Diffuse Skinning", WeightMend) [W] | add-ons, not stock | skip: stock `ARMATURE_AUTO` on a proxy + the three fixes below gives similar quality without dependencies |
| Data Transfer (modifier or `bpy.ops.object.data_transfer`) | [V] DATA_TRANSFER modifier, `VGROUP_WEIGHTS`, `vert_mapping='POLYINTERP_NEAREST'`, `layers_vgroup_select_src='ALL'`, `layers_vgroup_select_dst='NAME'`, then `modifier_apply` | use for ALL shells: clothes, hat, hair cards, belt, boots (replaces your hand-written `copy_skin_weights`; destination groups must exist first) |

### 3.2 Partition-of-unity along a chain (replaces torso_w and the distance^4 on limb tubes)
```python
def smooth(t): t = max(0.0, min(1.0, t)); return t*t*(3-2*t)

def chain_weights(s, joints, half):
    """s: coordinate along the chain (z for the spine, t along a limb). joints: sorted joint positions
    [j0(top of bone0 start) ... jn]; bone i spans joints[i]..joints[i+1]. half: blend half-width (list or float).
    Returns n weights summing to 1 with smooth ramps centred ON each interior joint."""
    n = len(joints) - 1
    def step(i):                      # 0 below joint i, 1 above
        h = half[i] if isinstance(half, (list, tuple)) else half
        return smooth((s - (joints[i] - h)) / (2*h))
    up = [1.0] + [step(i) for i in range(1, n)] + [0.0]
    return [up[i] - up[i+1] for i in range(n)]
# Jeff trunk: joints [0.93, 1.06, 1.26, 1.38, 1.50]..., halves 0.05/0.06/0.05/0.04 -> hips, spine, chest, chest_up
# then neck: keep your radial mask (only the neck tube, not the traps): w_neck = nk*(1-...) shares chest_up|neck by nk, then neck|neck_2 by chain_weights.
```
Limb tubes (arm_, leg_, upperarm_, forearm_, boots): compute `t` = projection of the vertex onto the segment axis (0 proximal joint, 1 distal), then weights over STATIONS instead of by distance:
- forearm tube: stations (t, bone) = `(0.0 forearm)`, `(0.33 forearm_twist)`, `(0.66 forearm_twist2)`, `(1.0 hand)`; linear interpolation between neighbouring stations, smoothstep'd. Same for upperarm: `(0 shoulder|chest_up blend near the deltoid)`, `(0.5 upperarm_twist)`, `(1.0 forearm)`; thigh `(0 hips)`, `(0.5 thigh_twist)`, `(1 shin)`; shin `(0 thigh/shin)`, `(0.5 shin_twist)`, `(1 foot)`.
- Every joint transition needs >= 6-8 cm of ramp on BOTH sides (the 4 cm toe smoothstep is fine for a toe but too tight for knees/elbows; the elbow/knee ball meshes hide the rest).
- Keep your existing `match_arm_weights` / seam welding / `match_leg_weights` order AFTER this step (they read groups by name, so new groups just need to exist).

### 3.3 Specific problem areas
- Knee: the knee bends up to ~100-130 deg in the dances. Weight the bend as a ramp across `thigh_twist` -> shin over +-9 cm; add a knee ball `knee_` weighted 50/50 thigh/shin (you have it). If the front of the knee collapses, add a corrective `knee_corr.L/R` (non-deform helper is NOT needed: a deform leaf on shin, driven by shin bend, translating forward 1-2 cm; UE does this with correctives [W]). Optional (+2).
- Hip/crotch/butt (spanks hit it): three groups share the seat: hips, thigh, `butt`. Use an ellipsoid falloff around the butt bone (radius 0.09 x 0.07 x 0.10): `wb = 0.7*smooth(1 - d/R)`; subtract `wb` from hips/thigh proportionally. Gives a slap response when `butt` is driven by a damped spring (3.5) while both thighs stay planted. Also fade the thigh weight over the first 6 cm below the crotch ring instead of stopping at the belt line; `match_leg_weights` already copies tube weights to the torso bottom: apply it to the RAW chain_weights output first.
- Shoulder: `shoulder.*` (clavicle) gets the trapezius/collarbone ridge (z 1.517-1.535), `upperarm` the deltoid + upper arm, `chest_up` the pec/lat zone; the existing deltoid studs/crop top copy the skin. Arms rise 90-150 deg in dances: keep a 10 cm blend from `chest_up` to `upperarm` across the armpit and let `pec`/`shoulder` take 30 % of the pec area. Dual quaternion skinning does not exist in Godot [?], so candy-wrapper must be fixed with twist weights.
- Wrist: forearm_twist2 -> hand over 6 cm; thumb root (`thumb_1`) gets palm weights falling off over 3 cm.
- Fingers: weight by projection along the polyline of each finger (partition of unity of 3 bones, 1 cm ramps), palm = hand; never ARMATURE_AUTO.
- Face: jaw weights from your `fw_jaw` group (already the follow-jaw amount per vertex): `W_jaw = fw_jaw`, `W_head = 1 - fw_jaw`, tongue chain by position along Y. Keep viseme shape keys as the primary lip animation (lipsync.py); jaw bone adds only gross open.

### 3.4 Post-passes (order matters)
```python
import bmesh
def clean(ob, max_inf=4):
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.object.vertex_group_limit_total(group_select_mode='BONE_DEFORM', limit=max_inf)   # ignores tag_/fw_/seam_soft groups
        bpy.ops.object.vertex_group_clean(group_select_mode='BONE_DEFORM', limit=0.02, keep_single=True)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode='BONE_DEFORM', lock_active=False)
```
[V] `vertex_group_limit_total`, `_normalize_all`, `_clean`, `data_transfer` all exist and ran in 5.2 background mode. `bpy.ops.object.vertex_group_smooth` FAILED headless ("poll() failed, context is incorrect": needs weight-paint/edit mode selection), so smooth with bmesh yourself:
```python
def smooth_weights(ob, iters=3, factor=0.5):             # [V] ran in 5.2; ~1k verts instantly; for 14k verts use sparse dicts as here
    me = ob.data; names = {g.index: g.name for g in ob.vertex_groups}
    bm = bmesh.new(); bm.from_mesh(me)
    W = [{names[g.group]: g.weight for g in v.groups} for v in me.vertices]
    for _ in range(iters):
        N = []
        for v in bm.verts:
            nb = [e.other_vert(v).index for e in v.link_edges]; w = W[v.index]; new = {}
            for k in set(w) | {k for i in nb for k in W[i]}:
                new[k] = (1-factor)*w.get(k, 0.0) + factor*sum(W[i].get(k, 0.0) for i in nb)/max(1, len(nb))
            t = sum(new.values()) or 1.0
            N.append({k: x/t for k, x in new.items() if x/t > 1e-4})
        W = N
    for g in ob.vertex_groups: g.remove(range(len(me.vertices)))
    for i, w in enumerate(W):
        for k, x in w.items(): ob.vertex_groups[k].add([i], x, 'REPLACE')
    bm.free()
```
Smooth only deform groups (skip `tag_*`, `fw_*`, `seam_soft`), keep a mask so hard-edged things (belt, boot tops) are not smoothed; run order: stations -> match_arm/leg -> smooth (2-3 iters, 0.4) -> limit 4 -> clean -> normalize -> copy to shells (Data Transfer) -> limit/normalize shells again. Assert after: no unweighted verts (already printed), every vertex has 1-4 groups summing to 1, every deform bone has >= 1 vertex (jaw/eyelid/pec/butt/tongue may be near empty if landmarks are off: print the count per bone).
Separate meshes: Data Transfer from the skin proxy to each shell (clothes: nearest face interpolated; hat/hair: copy from `head` bone = rigid, no transfer); hair cards/fringe with chains: weight by distance along the chain.

### 3.5 Driven bones (derived, no hand keys): swing/twist pass
Do this as a post-pass over every action (in build_jeff make_action end, and in build_duet after the planting step), writing `rotation_quaternion` keys for twist/finger/jiggle bones; export then bakes them.
```python
def swing_twist(q, axis=Vector((0,1,0))):          # bone-local rest frame: bone points along +Y
    v = Vector((q.x, q.y, q.z)); p = axis * v.dot(axis)
    t = Quaternion((q.w, p.x, p.y, p.z)); t.normalize() if t.magnitude > 1e-9 else t.identity()
    return q @ t.inverted(), t                      # (swing, twist)

def twist_angle(q): return 2*math.atan2(q.y, q.w)   # angle about local Y (valid, wrapped to (-pi, pi])

# per frame, for segment B with child C (forearm: B=forearm, C=hand; upperarm: B=upperarm, C=None; thigh: B=thigh; shin: B=shin):
phi = twist_angle(B.rotation_quaternion)                         # B's own roll relative to its parent
psi = twist_angle(C.rotation_quaternion) if C else 0.0           # child's roll about B's axis (wrist pronation)
for tw, t in stations:                                           # t = 0.33/0.66 for forearm, 0.5 for the rest
    roll = t*(phi + psi) - phi                                   # local roll of the leaf twist bone (child of B)
    tw.rotation_quaternion = Quaternion((0,1,0), roll)
```
Meaning: the net roll of the skin at fraction t along B (relative to B's parent) is `t*(phi+psi)`: 0 at the proximal joint (matches the parent) and the full roll at the distal joint (matches the child). This is the same rule in UE twist bones, Reallusion twists and Rigify limbs (rotation fraction copied along the segment) [W]. Keep `phi` small on base bones where you can: if animators roll the forearm Z by >20 deg, move that roll into `psi` (rotate the hand) rather than the forearm. Cascadeur documents twist strength as the shared fraction (0.5 at the midpoint) and an "untwist" for upper arm/thigh [W]. Swing/twist is singular near 180 deg swing (not reached by these moves). Alternatives: (a) Blender Copy Rotation constraints (Y only, Local, mix Add, influence t) on twist bones, which the exporter bakes when force-sampling is on (default True) [V: option present; baking of constraints not tested here, test once]; (b) runtime in Godot 4.6: `BoneTwistDisperser3D` (added 4.6) spreads a chain end bone's twist across parent bones EVEN/WEIGHTED/CUSTOM, no animation size, but costs CPU on 2 characters [W]. Recommended: (explicit baked python pass), because plant/duet solves run in Blender and mesh overlap checks see the twisted result.
Jiggle (pec, butt, belly, mohawk, tail_*, cape): either bake a damped spring in Python (critically underdamped 2nd-order follower of the parent bone's world acceleration, 25 lines, deterministic, loops cleanly) or at runtime `SpringBoneSimulator3D` (Godot 4.5+, per-joint stiffness/drag/gravity, radius, collisions via child SpringBoneCollision3D; chain must be linear, unscaled skeleton; call `reset()` after hard animation jumps) [W]. For the boss duet where the spank must be seen at an exact frame, bake; for idle sway, runtime springs are fine. If animations include the baked jiggle, remove those bones from any SpringBoneSimulator3D chain.

## 4. Runtime / export notes

### 4.1 Export (Blender 5.2 glTF)
- One armature, N meshes (Jeff body, Jeff_face, stain) parented with Armature modifiers all to the same rig; the exporter writes ONE skin with all joints and each mesh node references it [V: current Jeff glb has 1 skin, 3 meshes]. Joint count is unlimited by spec; the practical limit is the engine/GPU palette [?]. Limit per-vertex influences to 4 (`export_influence_nb=4`, `export_all_influences=False` is the default) [V]; JOINTS_1/WEIGHTS_1 sets would be needed for more and many importers truncate (UE Interchange keeps only the first four) [W].
- Keep `export_def_bones=False` (hat/cape/tail all deform; `Root` is a non-weighted parent). If you add helper non-deform bones, either set `export_def_bones=True` (non-deform parents of deform bones are kept) or keep them out of the rig. `export_leaf_bone=False` (default) means no `_end` leaf bones, unlike Mixamo's 13 leaf joints.
- Animation size: today every bone gets T+R+S channels in every action (754 channels per path = 26 x 29). At 78 bones x 29 actions = ~2,260 channels per path; payload scales ~3x: Jeff glb +~1.3 MB (2.0 -> ~3.4 MB), Patrick +~1.0 MB (24 actions). The imported `.scn` is smaller: `animation/remove_immutable_tracks=true` already drops constant tracks, so the new identity bones cost nothing at runtime. To keep the repo small: skip scale channels (all 1.0) and translation for bones other than Root/hips by post-processing the glb JSON, or key new bones only where non-identity (leaks are handled by `export_reset_pose_bones=True` default [V]). Baked twist/finger/jiggle tracks stay as rotation only.
- Godot import: set `Skeleton3D` bone names unchanged; the file already relies on names like `thigh.L` in tracks. Avoid `:` and `/` in bone names [W]; parent index < child index is required (build order in the BONES dict follows parents-first; insert chest_up/neck_2 BEFORE their children in dict order or sort by depth before creating edit bones, since the exporter orders joints by hierarchy walk but your dict order drives the edit bone creation only).
- Godot humanoid retarget needs T-pose reference; Jeff/Patrick are A-pose, so Rest Fixer `Fix Silhouette` is needed for humanoid profile retargeting, `Overwrite Axis` rewrites rests [W].

### 4.2 Perf on mobile
- Godot does not document a hard bone limit [?]; skinning is GPU vertex-shader work scaling with vertices x 4 influences, and the per-skeleton bone palette upload (78 x 12 floats = 3.7 KB per frame per character) is negligible. Older/low-end GLES uniform-array limits (the 75-bone figure for Unreal mobile, ~128-256 vertex uniforms on old three.js targets) do not apply to Godot's buffer/texture-based skeleton data, but there is no source here that confirms Godot's Compatibility renderer limit: test on the lowest Adreno/Mali target [W,?].
- Cost drivers that DO change: AnimationPlayer evaluates every track of the active animation: 78 bones x 3 tracks = 234/char/frame; immutable-track removal prunes identity ones. Mesh vertex count (14k tri budget) and the 4-influence cap dominate. Two characters + SpringBoneSimulator3D chains: a handful of joints, trivial. BoneTwistDisperser3D/IK/LookAt modifiers run every physics/process frame; baked twist avoids them.
- Do not enable more than 4 weights; Godot supports 8 per vertex via `ARRAY_FLAG_USE_8_BONE_WEIGHTS` [W] but it doubles skin attribute size and is slower on mobile.

### 4.3 BoneMap (humanoid) for both rigs
`Root->Root, hips->Hips, spine->Spine, chest->Chest, chest_up->UpperChest, neck->Neck, head->Head, jaw->Jaw, eye.L->LeftEye, shoulder.L->LeftShoulder, upperarm.L->LeftUpperArm, forearm.L->LeftLowerArm, hand.L->LeftHand, thigh.L->LeftUpperLeg, shin.L->LeftLowerLeg, foot.L->LeftFoot, toe.L->LeftToes, thumb_1/2/3->LeftThumbMetacarpal/Proximal/Distal, index_1/2/3->LeftIndexProximal/Intermediate/Distal (middle, ring, pinky same)`. Everything else is unmapped and untouched (`Remove Tracks > Unmapped Bones` OFF here, since baked twist/jiggle tracks must stay). Godot's own profile shows 56 slots [W].

## 5. Free mocap and retargeting (optional)

| source | licence (as reported; verify the exact download) | fit |
|---|---|---|
| CMU Graphics Lab Mocap DB (2,605 trials; dance category) | original site: free for all uses incl. commercial; cgspeed.com BVH release: "free for use in research and commercial projects" [W]. A 2024 FBX conversion on 4TU is CC BY-NC 4.0 (avoid) | best free option; 120 fps, 31 markers-derived skeleton, noisy feet; BVH from cgspeed |
| Mixamo (Adobe) | royalty-free personal/commercial/non-profit use; no redistribution of raw files as the product; no use for training ML; no credit required; terms at time of use apply [W] | easiest: 65-joint skeleton already named; export FBX/BVH "without skin", 30 fps; baked into the game only |
| Bandai Namco motion dataset | CC BY-NC-ND (research/personal) [W] | NOT usable commercially |
| AMASS (incl. CMU in SMPL) | non-commercial only [W] | NOT usable |
| UCY DanceDB | conflicting pages (non-commercial vs. may include in commercial products, not resell) [W] | ask before use |
Hand-authored remains primary for paired moves (spanks, hip bumps need `solve_reach` contact); mocap only drives solo dance/idle/sing loops, then `plant.py` + the 3.4 pass run on top.

Retarget recipe (no add-on, deterministic, runs in the same Blender script):
1. `bpy.ops.import_anim.bvh(filepath=..., axis_forward='-Y', axis_up='Z', rotate_mode='QUATERNION', global_scale=0.01, use_fps_scale=True)` creates a source armature.
2. Name map `SRC2DST` (e.g. Mixamo `mixamorig:Spine->spine`, `Spine1->chest`, `Spine2->chest_up`, `LeftArm->upperarm.L`, `LeftForeArm->forearm.L`, `LeftUpLeg->thigh.L`, `LeftLeg->shin.L`, `LeftToeBase->toe.L`; CMU: `lowerback->spine`, `upperback->chest`, `thorax->chest_up`, `lhumerus->upperarm.L`, `lradius->forearm.L`, `lfemur->thigh.L`, `ltibia->shin.L`).
3. Per frame, parents first, with rest delta (the source and target rests differ, A vs T pose): `D = src_pose_world_rot @ src_rest_world_rot.inverted()` then `dst_pose_world_rot = D @ dst_rest_world_rot`, `local = dst_parent_pose_world_rot.inverted() @ dst_pose_world_rot`, then convert to your quaternion channel (pose-bone local space). Hips translation: `(src_hips_pos - src_hips_rest) * (dst_hip_height / src_hip_height)` for Root/hips location (Jeff 0.93 m hips). Different heights: Patrick 1.65 m vs Jeff 1.98 m.
4. Skip `spine_2`/fingers/twist/jiggle (derive them), set `Root`/feet to planted by `plant.py`, then the swing-twist pass, then clip loop-seam blend.
5. Quick tools if you prefer an add-on: "Humanoid Remap Studio" (Blender Extensions, lists 5.2.0 compatible), "Retarget" extension (Blender 5.0+), Diffeomorphic BVH Retargeter, ReNim [W]. In Godot instead: import the mocap glb with `SkeletonProfileHumanoid` BoneMap + `Rest Fixer` and play it through `RetargetModifier3D` (4.4) on each boss; `Normalize Position Tracks` handles the 1.98 vs 1.65 m height [W]. Do not use it for paired spanks.

## 6. Order of work (suggested)
1. Add the BONES additions + `chain_weights` torso; run, confirm identical renders of existing actions (identity = pixel-identical).
2. Fingers + hand weights, twist stations + the derived pass; check a forearm 90 deg roll and a raised arm.
3. Butt/pec/belly weights + jiggle bake; verify spank frames.
4. Face bones (jaw/tongue/eye/lids).
5. Export, import to Godot, BoneMap, size check, on-device test.

## 7. URLs
- Godot SkeletonProfileHumanoid: https://docs.godotengine.org/en/stable/classes/class_skeletonprofilehumanoid.html
- Godot retargeting 3D skeletons: https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/retargeting_3d_skeletons.html
- Godot SpringBoneSimulator3D: https://docs.godotengine.org/en/stable/classes/class_springbonesimulator3d.html
- Godot BoneTwistDisperser3D: https://docs.godotengine.org/en/stable/classes/class_bonetwistdisperser3d.html
- Godot Skeleton3D: https://docs.godotengine.org/en/stable/classes/class_skeleton3d.html
- Godot 4.6 modifiers article: https://godotengine.org/article/inverse-kinematics-returns-to-godot-4-6/
- Godot SkeletonModifier3D design: https://godotengine.org/article/design-of-the-skeleton-modifier-3d/
- Godot 4.4 release: https://godotengine.org/releases/4.4
- Godot 4.4 jiggle physics note: https://gamefromscratch.com/godot-4-4-gets-jiggle-physics/
- Mesh array 8-bone flag search hit: https://forum.godotengine.org/t/godots-skinning-algorithm/72317
- UE twist/corrective discussion: https://forums.unrealengine.com/t/manny-twist-bones-how/1906562/3
- UE Manny skeleton thread: https://forums.unrealengine.com/t/manny-skeleton/2692109
- UE anim blueprint twist corrective: https://dev.epicgames.com/documentation/unreal-engine/animation-blueprint-twist-corrective-in-unreal-engine
- UE skeletal mesh rendering paths: https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-rendering-paths-in-unreal-engine
- UE mobile 75-bone forum quote: https://forums.unrealengine.com/t/characters-skeletal-mesh-disappears-under-mobile-html-5-preview-rendering-level/31746
- UE Interchange glTF 4-influence truncation: https://forums.unrealengine.com/t/interchange-gltf-importer-truncates-skeletal-mesh-bone-influences-to-4-per-vertex/2745391
- Reallusion twist bone naming: https://www.reallusion.com/FeedBackTracker/Issue/Inconsistent-twist-bone-hierarchy-in-Unreal-Engine-skeletons
- Reallusion G5 skinning whitepaper (24 twist bones): https://developer.reallusion.com/whitepaper/g5_character/Skinning.html
- Cascadeur twists and untwists: https://cascadeur.com/help/rig/advanced_rigging/advanced_rigging_techniques/twist_bones
- Ready Player Me template (Mixamo leaf joints): https://docs.readyplayer.me/asset-creation-guide/asset-creation/templates
- Mixamo bone rename script: https://gist.github.com/kerbeh/c6af2cfcd7d79cd8f43574b983548904
- Mixamo skeleton guide (65-bone claim): https://mocaponline.com/blogs/mocap-news/skeleton-hierarchy-animation-guide
- Unity HumanBodyBones: https://docs.unity3d.com/ScriptReference/HumanBodyBones.html
- Unity Avatar mapping (required/optional): https://docs.unity3d.com/2017.4/Documentation/Manual/ConfiguringtheAvatar.html
- VRChat rig requirements (3 finger joints, toes optional): https://creators.vrchat.com/avatars/rig-requirements
- GameRig (Rigify game rig): https://github.com/Arminando/GameRig
- Rigify game export problems: https://developer.blender.org/T57536
- Blender FBX Only Deform Bones issue: https://developer.blender.org/T44825
- Blender bone heat failures: https://projects.blender.org/blender/blender/issues/51250
- Blender bone heat island failure: https://projects.blender.org/blender/blender/issues/45493
- Blender bone glow proposal: https://projects.blender.org/blender/blender/issues/93341
- Voxel Heat Diffuse Skinning add-on: https://superhivemarket.com/products/voxel-heat-diffuse-skinning
- Blender glTF2 manual (older versions load; current page 403 here): https://docs.blender.org/manual/en/3.5/addons/import_export/scene_gltf2.html
- Blender 5.0 export operators API: https://docs.blender.org/api/5.0/bpy.ops.export_scene.html
- glTF skins tutorial: https://github.khronos.org/glTF-Tutorials/gltfTutorial/gltfTutorial_020_Skins.html
- three.js 4-weight discussion: https://discourse.threejs.org/t/is-the-limit-of-4-skinning-weights-per-vertex-a-hard-limit-of-webgl/801
- Babylon Maya glTF 128 bone issue: https://forum.babylonjs.com/t/maya-gltf-exporter-mesh-breaks-when-bone-count-exceeds-128-is-this-a-known-issue/10297
- Armory Adreno uniform limit: https://github.com/armory3d/armory/issues/2020
- three.js CPU skinning fallback (uniform limits): https://discourse.threejs.org/t/cpu-skinning-fallback/10435
- Unity GPU skinning on Android: https://issuetracker.unity3d.com/issues/android-gpu-skinning-drops-performance-severely-when-using-skinned-meshes-on-some-devices
- CMU mocap site: https://mocap.cs.cmu.edu/resources.php
- cgspeed BVH announcement: https://groups.google.com/g/bvhacker/c/r906SGjjcTA
- CMU FBX conversion (CC BY-NC): https://data.4tu.nl/datasets/0448aab2-3332-449f-a8e2-d208cb58c7df
- AMASS licence: https://amass.is.tue.mpg.de/license.html
- Bandai Namco dataset coverage: https://www.cgchannel.com/?p=136588
- UCY DanceDB licence pages: https://dancemuseum.cs.ucy.ac.cy/license.html and https://dancedb.cs.ucy.ac.cy/main/faq
- Mixamo FAQ: https://helpx.adobe.com/gr_en/creative-cloud/faq/mixamo-faq.html
- Mixamo licensing thread: https://community.adobe.com/t5/mixamo-discussions/mixamo-faq-licensing-royalties-ownership-eula-and-tos/td-p/13234775
- Humanoid Remap Studio: https://extensions.blender.org/add-ons/humanoid-remap-studio/
- Retarget extension: https://extensions.blender.org/add-ons/retarget/
- Diffeomorphic BVH retargeter: https://bitbucket.org/Diffeomorphic/retarget_bvh.git/wiki
- ReNim: https://github.com/anasrar/ReNim
- Rigify to Unity humanoid: https://github.com/vignedev/Rigify-To-Unity
