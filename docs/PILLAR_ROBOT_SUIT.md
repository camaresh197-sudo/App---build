# STEEL SUIT — Hula Vaquero hero mech (Pillar)

The Pillar robot suit is now a **mech version of the game's hero, Hula Vaquero**: the 1980s super-robot keeps the hero's cream charro sombrero (red band + gold trim), black hair locks/sideburns, warm bronze face with big expressive eyes and a handlebar mustache, red charro jacket with gold vine embroidery and white shirt bib, brown leather belt/boots, white/gold necklace, green striped hula hoop and twin thrusters — in the same chunky toy proportions as before (big round cream fists, big round sombrero-concho shoulder discs, big black/leather boots).

* **Revision:** hero-mech re-skin/re-design. **Node names, hierarchy, pivots, rest transforms and facing are unchanged** from the previous delivered GLB.
* **Facing:** same exporter and authoring orientation as before — **nothing was flipped**. In raw GLB/Godot coordinates the front geometry (eyes, mustache, toes, sombrero front) is at **negative Z** (`visor` at `Z = -0.215`, sombrero front at `Z = -0.640`, toes at `Z = -0.4725`). If the level sees the previous GLB as facing the +Z camera at rotation 0 and rotates it `PI`, that still works identically, because this GLB has the same orientation as the previous one.
* **29 rigid mesh nodes + 1 empty root**, **13,996 triangles**, **12 materials**, no armature/skinning/UVs/textures/animations.

| | |
|---|---|
| Model | `godot/hula/art/robot_suit.glb` |
| Builder | `tools/pillar_suit/build_suit.py` |
| Verify | `tools/pillar_suit/verify_import.py` → `verify_report.json` |
| Stats | `tools/pillar_suit/build_stats.json` |
| Previews | `preview/pillar_suit/turnaround.png`, `parts.png`, `poses.png` |
| Preview tools | `tools/pillar_suit/render_previews.py`, `tools/pillar_suit/composite_previews.py` |

---

## 1. Coordinates, naming, facing, rest pose

* **Godot axes:** `+Y` up, raw front `-Z`, `+X` = the character's own **left**. `L` nodes are at **+X**; `R` nodes at **-X**. Root `Suit` is at `(0, 0, 0)` between the feet; lowest point `Y = 0`.
* **Facing note (read this):** raw GLB/Godot front is `-Z` (same as the previous build). Blender authoring front is `+Y`; Blender's default `+Y up` glTF export maps it to raw Godot `-Z`. The level code that rotates the suit `PI` to face the +Z camera remains valid. **No facing change was made.**
* **Rest transforms:** every node has identity rotation, unit scale and a pure local translation = `child_pivot − parent_pivot`. Mesh origin = joint pivot; meshes are stored in node-local space. Rest pose remains the A-pose (arms 20° out in the X–Y plane, legs straight, feet parallel pointing `-Z`).
* **Unchanged arm chain (L):** shoulder `(0.63, 1.80, 0)` → elbow `(0.7531, 1.4617, 0)` (0.36 m) → wrist `(0.8557, 1.1798, 0)` (0.30 m). R mirrored in X.
* **Unchanged leg chain (L):** hip `(0.28, 1.20, 0)` → knee `(0.28, 0.65, 0)` → ankle `(0.28, 0.20, 0)`; sole `Y = 0`. R mirrored.
* **Other fixed pivots:** pelvis `(0, 1.25, 0)`, torso `(0, 1.45, 0)`, chest_core `(0, 1.70, -0.33)`, beads `(0, 1.90, 0)`, backpack `(0, 1.83, 0.285)`, thrusters `(±0.30, 1.76, 0.555)`, neck `(0, 1.985, 0)`, head `(0, 2.065, 0)`, visor/eyes `(0, 2.295, -0.215)`, crest_V/sombrero `(0, 2.445, -0.155)`, ears `(±0.232, 2.295, 0.015)`, foot thrusters `(±0.28, 0.045, -0.08)`.

### Overall bounds (Godot, rest pose)

| Axis | Min | Max | Size |
|---|---|---|---|
| X (width) | `-1.1972` | `+1.1972` | `2.3944 m` |
| Y (height) | `0.0000` | `+2.7410` | **2.741 m** (sombrero crown top) |
| Z (depth) | `-0.6400` (sombrero brim front) | `+0.8126` (thruster exits) | `1.4526 m` |

Height landmarks: sole `0.00`, ankle `0.20`, knee `0.65`, hip `1.20`, pelvis pivot `1.25`, waist/torso pivot `1.45`, chest core `1.70`, shoulders `1.80`, head pivot `2.065`, eyes `2.295`, sombrero brim `≈2.43–2.55`, sombrero crown top `2.741`. Sombrero diameter `1.40 m` (radius 0.70, depth-scaled 0.90).

---

## 2. Hierarchy (unchanged names and parents)

```
Suit  (empty root at origin between the feet)
└─ pelvis
   ├─ torso
   │  ├─ chest_core                 (gold charro brooch + amber glowing heart)
   │  ├─ beads                      (white + gold necklace, 24 beads)
   │  ├─ backpack                   (leather saddle-pack + rolled serape) → thruster_L, thruster_R
   │  ├─ neck → head                (black hair, bronze face, mustache, smile)
   │  │           ├─ visor          (TWO BIG EYES: cyan-white lenses, pupils, catchlights)
   │  │           ├─ crest_V        (THE SOMBRERO: brim + crown + red band + gold trim)
   │  │           ├─ ear_L, ear_R   (gold/steel/red concho ear discs)
   │  ├─ shoulder_L → upperarm_L → forearm_L → fist_L
   │  └─ shoulder_R → upperarm_R → forearm_R → fist_R
   ├─ thigh_L → shin_L → foot_L → thruster_foot_L
   └─ thigh_R → shin_R → foot_R → thruster_foot_R
```

`crest_V` keeps its name/pivot and is now the whole sombrero; `visor` keeps its name/pivot and is now the two expressive robot eyes. No `antenna` node (optional).

---

## 3. Node table (Godot rest coords, metres)

World/locals are unchanged from the previous delivered GLB. Local bounds are the axis-aligned size of each node's mesh in its own local space (includes trims such as sombrero brim, hoop, hair locks).

| Node | Parent | World rest (X, Y, Z) | Local offset (X, Y, Z) | Local bounds X × Y × Z | Tris |
|---|---|---|---|---:|---:|
| `Suit` | — (empty root) | 0, 0, 0 | 0, 0, 0 | — | 0 |
| `pelvis` | `Suit` | 0, 1.25, 0 | 0, 1.25, 0 | 0.808 × 0.409 × 0.581 | 692 |
| `torso` | `pelvis` | 0, 1.45, 0 | 0, 0.2, 0 | 1.052 × 0.592 × 1.017 | 1072 |
| `chest_core` | `torso` | 0, 1.70, -0.33 | 0, 0.25, -0.33 | 0.281 × 0.288 × 0.112 | 308 |
| `beads` | `torso` | 0, 1.90, 0 | 0, 0.45, 0 | 0.829 × 0.262 × 0.751 | 480 |
| `backpack` | `torso` | 0, 1.83, 0.285 | 0, 0.38, 0.285 | 0.690 × 0.540 × 0.336 | 680 |
| `thruster_L` | `backpack` | 0.30, 1.76, 0.555 | 0.30, -0.07, 0.27 | 0.286 × 0.409 × 0.337 | 300 |
| `thruster_R` | `backpack` | -0.30, 1.76, 0.555 | -0.30, -0.07, 0.27 | 0.286 × 0.409 × 0.337 | 300 |
| `neck` | `torso` | 0, 1.985, 0 | 0, 0.535, 0 | 0.236 × 0.130 × 0.248 | 72 |
| `head` | `neck` | 0, 2.065, 0 | 0, 0.08, 0 | 0.633 × 0.435 × 0.519 | 1732 |
| `visor` | `head` | 0, 2.295, -0.215 | 0, 0.23, -0.215 | 0.316 × 0.124 × 0.075 | 400 |
| `crest_V` | `head` | 0, 2.445, -0.155 | 0, 0.38, -0.155 | 1.400 × 0.339 × 1.260 | 1376 |
| `ear_L` | `head` | +0.232, 2.295, 0.015 | +0.232, 0.23, 0.015 | 0.136 × 0.184 × 0.175 | 92 |
| `ear_R` | `head` | -0.232, 2.295, 0.015 | -0.232, 0.23, 0.015 | 0.136 × 0.184 × 0.175 | 92 |
| `shoulder_L` | `torso` | +0.63, 1.80, 0 | +0.63, 0.35, 0 | 0.448 × 0.491 × 0.491 | 468 |
| `upperarm_L` | `shoulder_L` | +0.63, 1.80, 0 | 0, 0, 0 | 0.363 × 0.558 × 0.254 | 280 |
| `forearm_L` | `upperarm_L` | +0.7531, 1.4617, 0 | +0.1231, -0.3383, 0 | 0.422 × 0.497 × 0.386 | 304 |
| `fist_L` | `forearm_L` | +0.8557, 1.1798, 0 | +0.1026, -0.2819, 0 | 0.570 × 0.527 × 0.510 | 708 |
| `shoulder_R` | `torso` | -0.63, 1.80, 0 | -0.63, 0.35, 0 | 0.448 × 0.491 × 0.491 | 468 |
| `upperarm_R` | `shoulder_R` | -0.63, 1.80, 0 | 0, 0, 0 | 0.363 × 0.558 × 0.254 | 280 |
| `forearm_R` | `upperarm_R` | -0.7531, 1.4617, 0 | -0.1231, -0.3383, 0 | 0.422 × 0.497 × 0.386 | 304 |
| `fist_R` | `forearm_R` | -0.8557, 1.1798, 0 | -0.1026, -0.2819, 0 | 0.570 × 0.527 × 0.510 | 708 |
| `thigh_L` | `pelvis` | +0.28, 1.20, 0 | +0.28, -0.05, 0 | 0.340 × 0.755 × 0.333 | 400 |
| `shin_L` | `thigh_L` | +0.28, 0.65, 0 | 0, -0.55, 0 | 0.370 × 0.651 × 0.442 | 380 |
| `foot_L` | `shin_L` | +0.28, 0.20, 0 | 0, -0.45, 0 | 0.445 × 0.324 × 0.690 | 544 |
| `thruster_foot_L` | `foot_L` | +0.28, 0.045, -0.08 | 0, -0.155, -0.08 | 0.216 × 0.051 × 0.216 | 116 |
| `thigh_R` | `pelvis` | -0.28, 1.20, 0 | -0.28, -0.05, 0 | 0.340 × 0.755 × 0.333 | 400 |
| `shin_R` | `thigh_R` | -0.28, 0.65, 0 | 0, -0.55, 0 | 0.370 × 0.651 × 0.442 | 380 |
| `foot_R` | `shin_R` | -0.28, 0.20, 0 | 0, -0.45, 0 | 0.445 × 0.324 × 0.690 | 544 |
| `thruster_foot_R` | `foot_R` | -0.28, 0.045, -0.08 | 0, -0.155, -0.08 | 0.216 × 0.051 × 0.216 | 116 |

**Total: 30 objects (1 empty root + 29 meshes), 13,996 triangles** (limit 15,000).

---

## 4. What the hero-mech parts look like

* **`crest_V` — giant charro sombrero:** 1.40 m wide cream felt brim with rolled-up rim and gold piping, tall rounded cream crown, bold red hat band with gold piping above/below and three gold diamond studs at the front. Sits over the head at world Y ≈ 2.43–2.74; pivot stays at the forehead `(0, 2.445, -0.155)` so the hat can tip/tilt for a "tip of the sombrero" beat.
* **`head` — the vaquero's face as a robot:** black hair shell/back-of-head, angular fringe under the brim, slim sideburns and long flat side locks hanging behind the ears; warm bronze faceplate (`Suit_Skin` = hero skin `#a9714b`), dark eye sockets, bold black brows, bronze nose bump, black handlebar **charro mustache** with upturned **gold curled tips** and a gold centre knot, and a friendly smile with cream robot teeth under the mustache. Gold jaw-hinge rivets.
* **`visor` — expressive robot eyes:** two large cyan-white glowing faceted lenses (`Suit_Visor`, emission `#1FD6FF × 2.2`), each with a dark oval pupil, a big white catchlight and a small secondary glint. Pivot centre `(0, 2.295, -0.215)` at the eyes.
* **`ear_L/R` — concho ear discs:** gold drum with steel centre and red stud; radius 0.092 m, pivot unchanged.
* **`torso` — red charro jacket:** crimson jacket body (`Suit_Red #a3121c`) with a white shirt bib (tilted plate), gold lapel bars, three silver buttons, gold wavy **vine/scroll embroidery** on both red chest panels, gold waist piping, gold collar, and a **green striped hula hoop** (alternating `Suit_HoopDark #1e8449` / `Suit_HoopLight #58d68d`, radius 0.48 m, tube 0.046 m, dipped 5° at the front) circling the waist. Pivot and overall torso loft unchanged.
* **`chest_core` — gold charro brooch / glowing heart:** 14-sided gold concho bezel with eight gold studs, dark ring and domed amber emissive heart (`Suit_Core`, base `#ffb43a`, emission `#ff8a12 × 1.6`).
* **`beads` — white + gold necklace:** 24 faceted beads on the same draped shoulder/chest loop (front centre large cream bead, every third bead gold, others alternating cream sizes).
* **`backpack` — vaquero saddle-pack + serape roll:** brown leather housing (`Suit_Leather`), dark side pockets, rolled cream serape roll on top with red bands and gold piping, red rear panel with three gold grille bars, steel sockets and lower steel/dark exhaust pipes.
* **`thruster_L/R` — twin thrusters:** crimson pods with gold band, steel flared bells, dark inner ring and orange emissive exhaust disc (`Suit_Thruster`, `#ff3600 × 1.6`); unchanged pivots/axes, exits facing down/back so glow reads from behind.
* **`shoulder_L/R` — sombrero-concho shoulder discs:** cream felt drum with red circlet band and gold piping, felt outer lip, red face disc, gold hub, small amber jewel (`Suit_Core`), six gold rivets, dark mount. Pivot unchanged at `(±0.63, 1.80, 0)`; `upperarm` remains a child at the same pivot.
* **Arm chain:** red charro sleeves with gold braid plate and gold elbow band; red gauntlets with a gold elbow ring and a cream (shirt) cuff; brown leather bracer plate with a gold concho; **big round cream fists** (ball radius 0.265 m, four finger ridges, thumb bump, steel wrist collar, leather back-of-hand plate with gold diamond).
* **`pelvis`:** red trousers hip block, brown leather belt with gold piping and a large silver buckle with gold centre, red shield/diamond codpiece with gold stud, red rear plate, gold/steel hip conchos.
* **Legs:** red trousers with brown leather thigh strap + steel buckle, gold outer trouser stripe and gold diamond stud, gold knee band; red greaves with a brown leather knee pad, gold concho and steel pin, plus a brown leather shin plate with gold bar and gold diamond. Joints/soles remain `Suit_Dark`.
* **`foot_L/R` — big vaquero boots:** black boot body, brown leather turned-up cuff with gold piping, brown leather toe cap with gold concho, brown leather instep strap, dark sole and gold midsole strip; X ×1.07, Z ×1.05 chunk-up kept. Toe reaches `Z = -0.4725`.
* **`thruster_foot_L/R`:** orange emissive glow discs recessed flush in the sole channel, now with a gold bezel ring; bottom at `Y = 0`.

---

## 5. Materials (12)

Colours are sRGB hex equivalents (linear in GLB). No textures/UVs.

| Material | Base (sRGB) | Metallic / Roughness | Emission (sRGB × strength) | Hero / mech use |
|---|---|---|---|---|
| `Suit_Red` | `#A3121C` | 0.20 / 0.42 | — | Charro jacket, pelvis, trousers, sleeves, gauntlets, thruster pods, **sombrero band** (hero band `#b3121f` is represented by this red) |
| `Suit_Felt` | `#EFE3C3` | 0.02 / 0.76 | — | **Sombrero** brim + crown, shoulder discs, white shirt bib, cuffs, robot teeth, neck/thigh/sole accents, **big cream-white fists**, white beads |
| `Suit_Gold` | `#E7B84A` | 0.80 / 0.28 | — | Gold vine embroidery, lapels, sombrero piping + diamonds, cuff/waist/knee bands, buckles, hubs, rivets, ear drums, bracers, boot conchos |
| `Suit_Leather` | `#8A5A2B` | 0.10 / 0.55 | — | Brown leather belt, boot cuff/toe/strap, thigh straps, knee pads, shin plates, bracers, back-of-hand plates, backpack housing, dark side pockets |
| `Suit_Skin` | `#A9714B` | 0.06 / 0.52 | — | Warm bronze hero-skin faceplate and nose |
| `Suit_Dark` | `#120C09` | 0.25 / 0.46 | — | **Black hair** (cap, fringe, sideburns, long side locks), brows, handlebar mustache, pupils, eye sockets, mouth line, black boots, soles, joints, thruster inner rings |
| `Suit_Steel` | `#D8DDE6` | 0.85 / 0.30 | — | **Silver** shirt buttons, belt buckle plate, wrist collars, thruster bells/sockets, exhaust pipes, ear centres, knee/shin pins, hip concho centres |
| `Suit_HoopDark` | `#1E8449` | 0.15 / 0.42 | — | Dark green hula-hoop segments (hero hoop `#1e8449`) |
| `Suit_HoopLight` | `#58D68D` | 0.15 / 0.42 | — | Light green hula-hoop segments (hero hoop `#58d68d`) |
| `Suit_Visor` | `#58DDF4` | 0.00 / 0.12 | **`#1FD6FF` × 2.2** | Big expressive eye lenses |
| `Suit_Core` | `#FFB43A` | 0.00 / 0.20 | **`#FF8A12` × 1.6** | Amber chest-brooch heart + tiny shoulder-disc jewels |
| `Suit_Thruster` | `#FF5A0C` | 0.00 / 0.25 | **`#FF3600` × 1.6** | Backpack thruster exhaust discs + under-foot glow discs |

Felt plays the role of both the hero's `#efe3c3` sombrero felt and the `#f4efe6` shirt/fist whites (kept as one material to hold the palette at 12). The three emissive materials export as glTF `emissiveFactor` + `KHR_materials_emissive_strength` (2.2, 1.6, 1.6). Final glow look in Godot depends on WorldEnvironment glow/tonemap. Preview images use Blender EEVEE with Standard view transform.

---

## 6. Pose conventions and cheat sheet

Unchanged: local axes equal Godot world axes at rest (`+X` own left, `+Y` up, `+Z` back); rotations are node-local degrees from A-pose rest; right-hand rule. **`+X` swings a hanging limb forward (`-Z`); elbow `+X` bends forward/up; knee `-X` bends the shin backward; `Z` raises L arm outward with `+`, R arm with `-`; torso/head `Y +` turns toward own right (`-X`); torso `X -` leans forward; head `X +` looks up.**

| Goal | Node(s) and setting | Notes |
|---|---|---|
| Straight punch forward | `shoulder_R.x = +90` (or `L`), `shoulder_L.x = +42`, `forearm_L.x = +100`, `torso.y = +14`, `head.y = -14` | Same PUNCH recipe as before (`poses.png`). Exact parallel-to-`-Z` punch optional: `shoulder_L.rotation_degrees = (90, 0, -20)`, `shoulder_R = (90, 0, 20)`. |
| **Victory V (updated for the sombrero)** | `shoulder_L.rotation_degrees = (150, 0, +25)`; `shoulder_R = (150, 0, -25)`; `forearm_L/R.x = +12`; `head.x = +8`; `torso.x = -5` | With Godot's default YXZ Euler order this is `Rx(150) · Rz(±25)`: the Z part spreads the arm to 45°, X lifts it up/forward. The previous pure `x = +163°` now drives the forearms/fists through the 1.4 m sombrero brim; the extra outward Z clears it (see VICTORY in `poses.png`). |
| Arms straight up beside the hat | `shoulder_L.z = +155`, `shoulder_R.z = -155` | Frontal-plane raise; fists remain just outside the brim (brim radius 0.70, shoulder 0.63 + arm offset). |
| T-pose / arms at sides | `shoulder_L.z = +70` / `-20`; `shoulder_R.z = -70` / `+20` | Same as before. |
| Elbow bent 90° | `forearm_L/R.x = +90` | +100…+120 tight guard; never negative. |
| Forearm sideways / fist flex / twist | `forearm_L.z = ±45`; `fist.x = +25`; `shoulder`/`forearm.y = ±45` | Same as before. |
| Hip flex forward 90° | `thigh_L/R.x = +90` | Knee moves to `y = 0.65, z = -0.55` (hips at rest). |
| Knee bent 90° | `shin_L/R.x = -90` | Sitting recipe: `pelvis.position = (0, 0.70, 0)` (local Y −0.55 from rest 1.25), `thigh_L/R.x = +90`, `shin_L/R.x = -90`, `shoulder_L/R.x = +28`, `forearm_L/R.x = +55`. Boots flat at Z ≈ −0.55; hula hoop and sombrero clear the legs. Same SITTING recipe. |
| Legs out / foot | `thigh_L.z = +30`, `thigh_R.z = -30`; `foot.x = +15` toe up; `foot_L.y = -12`, `foot_R.y = +12` toes out | Same as before. |
| Torso / head | `torso.x = -15` forward lean, `+` back; `torso.z = +10` side-bend to own right; `torso.y = +15` twist to own right; `head.x = +15` up / `-15` down; `head.y = +25` right; `head.z = +10` tilt right | Same as before. |
| Sombrero tip | `crest_V.x = +10` tips the hat back, `-10` tips it forward; `crest_V.z = ±10` cocks it sideways | Pivots at the forehead; the whole hat moves with `head` as well. |
| Thruster flare/tuck | `thruster_L/R.x = -10` further back, `+10` forward; `thruster_L.z = +8`, `thruster_R.z = -8` splay out | Pivots unchanged. |
| Hoop / beads / eyes / brooch | part of `torso` (hoop), `beads`, `visor`, `chest_core` — keep rotations 0 and animate `scale` for assembly pops | Hoop is fixed to `torso` (rotates/twists with the torso, bends with lean). |

**Exact pose recipes used in `preview/pillar_suit/poses.png`** (node-local Euler degrees `(X, Y, Z)` from A-pose rest; unlisted = 0):

| Pose | Settings |
|---|---|
| **PUNCH** | `torso = (0, +14, 0)`; `head = (0, -14, 0)`; `shoulder_R = (+90, 0, 0)`; `shoulder_L = (+42, 0, 0)`; `forearm_L = (+100, 0, 0)` |
| **VICTORY** | `shoulder_L = (150, 0, +25)`; `shoulder_R = (150, 0, -25)`; `forearm_L/R = (+12, 0, 0)`; `head = (+8, 0, 0)`; `torso = (-5, 0, 0)` |
| **SITTING** | `pelvis.position.y = 1.25 − 0.55 = 0.70`; `thigh_L/R = (+90, 0, 0)`; `shin_L/R = (-90, 0, 0)`; `shoulder_L/R = (+28, 0, 0)`; `forearm_L/R = (+55, 0, 0)` |

For multi-axis shoulder rotations use quaternions or the YXZ Euler `(x, 0, z)` order above; PUNCH and SITTING remain single-axis and unchanged.

---

## 7. Assembly-order suggestion (hierarchy-safe, updated for the hero parts)

Godot hides children when a parent is hidden, so reveal parents before children. All tweens end at rest transforms (`rotation 0`, `scale 1`, local offsets in §3).

| Beat | Show | Motion idea |
|---|---|---|
| 1. Jacket + heart | `torso`, then `chest_core` | `torso.scale 0.01 → 1.08 → 1`; the hula hoop, vines, bib and lapels arrive with the torso. Pop `chest_core` with a quick amber flash. |
| 2. Arms | `shoulder_L/R`, `upperarm_L/R`, `forearm_L/R`, `fist_L/R` | Sombrero-concho discs fly in from outside (`shoulder_L.position.x +1.15 → 0.63`, R mirrored) while spinning about X; pop upper arms; slide forearms up; dock the big cream fists with stretch-scale `0.25 → 1.12 → 1`. |
| 3. Saddle-pack + thrusters | `backpack`, `thruster_L`, `thruster_R` | Pack flies in from behind (`backpack.position.z 0.735 → 0.285`); thrusters pop/flare with an orange flash; serape roll and red grille come with the pack. |
| 4. Necklace | `beads` | Drop from above (`beads.position.y 0.72 → 0.45`) and bounce onto the white bib/red shoulders. |
| 5. Head, face, then eyes | `neck`, `head`, then `visor` | Head (black hair, bronze face, mustache, brows, smile, ears) drops in from `head.position.y 0.30 → 0.08`; then `visor` slides in (`visor.position.z -0.38 → -0.215`) and the big cyan eyes flash on. |
| 6. **The sombrero** | `crest_V` | Hat drops onto the head from above (`crest_V.position.y` local 0.38 + 0.35 → 0.38) or swings in with `crest_V.rotation.x -70° → 0°`, landing with a slight tilt and settle — the signature "Hula Vaquero" reveal beat. |
| 7. Legs + boots | `thigh_L/R`, `shin_L/R`, `foot_L/R`, `thruster_foot_L/R` | Thighs scale in, shins slide up (`local y -0.75 → -0.55`), boots stomp (`foot local y -0.68 → -0.45`), under-foot glow discs ignite. |
| 8. Final | everything | Pulse chest heart + eyes + thrusters, settle into a hero pose (PUNCH or the updated wide VICTORY from §6). |

The literal "fists → forearms → shoulders → torso" staging still works via temporary staging nodes/reparenting as before, but `torso` must be visible before its child chains can appear.

---

## 8. Verification and rebuild

Fresh re-import (`tools/pillar_suit/verify_import.py`): 30 objects (empty `Suit` + 29 meshes), mesh names equal node names, 29/29 parents match the tree, **13,996 tris**, bounds `(-1.1972, 0.0, -0.6400) … (1.1972, 2.7410, 0.8126)`, `visor` at `(0, 2.295, -0.215)` (front at raw `-Z`, unchanged), `fist_L.x = +0.8557 > 0`, `fist_R.x < 0`, lowest Y `0.0`, all rest rotations identity and unit scales, 12 materials, emissive strengths 2.2 / 1.6 / 1.6. GLB size ≈ 846 KB. Two consecutive builds produce identical SHA-256. Raw report: `tools/pillar_suit/verify_report.json`; bounds/tris: `tools/pillar_suit/build_stats.json`.

```powershell
# from the repo root
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/build_suit.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/verify_import.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/render_previews.py -- all
python tools\pillar_suit\composite_previews.py
```

`godot --import` was not run; nothing was committed or pushed.

## 9. Previews

* `preview/pillar_suit/turnaround.png` — front, left side, 3/4 front, back (4 tiles) of the Hula Vaquero hero mech.
* `preview/pillar_suit/parts.png` — contact sheet of all 29 mesh nodes + root/material summary (12 swatches).
* `preview/pillar_suit/poses.png` — PUNCH (unchanged), VICTORY (wide V clear of the sombrero), SITTING (unchanged).
