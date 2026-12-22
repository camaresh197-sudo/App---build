# STEEL SUIT — Hula Vaquero hero mech (Pillar)

> **2026-12-22: new model.** The level loads `art/robot_suit.glb` (`tools/pillar_robots/robot_suit.py`, 196k tris, one material + an LED visor face;
> `RobotShell.dress_suit / suit_face`). Node names, parents and rest pose below still hold, so sections 1-3 are current; the looks, materials,
> pose cheat sheet and assembly order (4-7) describe the old GLB. Poses now come from `scripts/pillar_moves.gd` (hand and foot targets, IK).
> Robot Jeff: `art/robot_jeff.glb` (`tools/pillar_robots/robot_jeff.py`, 162k tris, 5 skinned groups on Jeff's own bones).

The Pillar robot suit is now a **mech version of the game's hero, Hula Vaquero**: the 1980s super-robot keeps the hero's cream charro sombrero (red band + gold trim), black hair locks/sideburns, warm bronze face with big expressive eyes and a handlebar mustache, red charro jacket with gold vine embroidery and white shirt bib, brown leather belt/boots, white/gold necklace and twin thrusters — in the same chunky toy proportions as before (big round cream fists, big round sombrero-concho shoulder discs, big black/leather boots). The green striped hula hoop was **removed per user** (no hoop geometry, brackets or pegs; belt, serape roll and waist trims stay intact).

* **Revision:** hero-mech re-skin/re-design. **Node names, hierarchy, pivots, rest transforms and facing are unchanged** from the previous delivered GLB.
* **Facing:** same exporter and authoring orientation as before — **nothing was flipped**. In raw GLB/Godot coordinates the front geometry (eyes, mustache, toes, sombrero front) is at **negative Z** (`visor` at `Z = -0.215`, sombrero front at `Z = -0.640`, toes at `Z = -0.485`). If the level sees the previous GLB as facing the +Z camera at rotation 0 and rotates it `PI`, that still works identically, because this GLB has the same orientation as the previous one.
* **29 rigid mesh nodes + 1 empty root**, **300,936 triangles**, **12 material defs** (10 used in the exported GLB; `Suit_HoopDark` / `Suit_HoopLight` stay defined in the builder but are unused since the hula hoop was removed), no armature/skinning/UVs/textures/animations.

**v2 detail pass (2026-12-18):** round primitives (cylinders, icospheres, lathes, tori, round lofts) now export
smooth (per-face `use_smooth` flags carried through `MB.smooth`); boxes/prisms stay faceted. Sombrero lathe 16→24 seg, fist
icosphere subdiv 3→4, hula hoop 32×6, necklace beads ico 1→2, mustache = two continuous tapered tube lofts per side (dark +
gold curled tip, via `add_tube`), Gold/Steel metallic 0.80/0.85 → 0.45/0.55. Rebuilt with Blender 5.3 headless (13,996 → 18,148 tris).

**v3 model-detail pass (2026-12-18):** upgraded the hero close-up parts while keeping all 29 mesh nodes/root, pivots, 12
materials, pure-translation transforms and facing. New helpers in `build_suit.py`: `add_rbox` / `add_rbox_between` (smooth
multi-segment rounded boxes / oriented capsules), `oval_ring_y` (elliptical loft rings), `catmull_open` + `add_curve_tube`
(smooth tapered spline tubes).
- **Fists (`fist_L/R`, 708 → 2,256 tris each)** — replaced the icosphere + 4 slabs with a chunky gauntlet fist: rounded palm /
  back-of-hand block, 4 curled fingers each made of 3 rounded segments (knuckle row + middle phalanx + curled-under fingertip)
  with 4 gold knuckle studs, a 2-segment wrapping thumb with thenar bulge, leather back-of-hand plate + gold diamond + 2 gold
  conchos, gold wrist cuff ring over the steel collar. Same wrist pivot; bounds within ±5 cm of the old fist volume (local
  size 0.535 × 0.528 × 0.541 m vs 0.570 × 0.527 × 0.510 m).
- **Face (`head`, 1,756 → 3,448 tris)** — faceplate is now a smooth 18-sided oval loft (was an octagon); smooth ellipsoid eye
  sockets following the face curvature; brows are thick rounded arched tubes; nose ico subdiv 3; curved smile arc (dark tube +
  cream teeth tube + tooth gap); gold cheek jaw-hinge conchos with steel pins.
- **Chest gold vines (`torso`, 1,216 → 3,304 tris)** — the 6-gon cylinder chains are now continuous smooth Catmull-Rom tubes:
  an S-curved main stem with middle bulge, four curling tendrils per side and three small gold leaf diamonds tucked in the
  curls, mirrored.
- **Polish:** sombrero red band now has 6 gold conchos with steel pins between the 3 front diamonds; belt buckle is a layered
  gold plate + silver plate + gold diamond + 2 steel side studs; serape roll has 16-seg body, 2 cream fold ridges and spiral
  roll ends (gold rim / dark recess / cream core / gold hub); thrusters have 16-seg pods, a flared gold nozzle ring, recessed
  dark ring + glow disc and 6 steel rivets on the gold band; shoulder discs are 16-seg with 8 gold conchos around the red face
  ring; boots got a gold toe guard strip and a gold vaquero spur (heel band, neck, star rowel with steel hub). Rebuilt with
  Blender 5.3 headless (18,148 → 26,252 tris, GLB 751,100 bytes).

**v4 300k-face pass (2026-12-18, updated after hoop removal):** rebuilt to **300,936 tris** (GLB 6,362,720 bytes, ≈ 6.1 MiB; build ≈ 9 s) with no node/pivot/
facing changes and overall bounds within 8 mm of v3 (`Z -0.640 → -0.648` from the outer brim studs). **Hula hoop removed per user**
(the `Suit_HoopDark`/`Suit_HoopLight` torus around the waist, 256×16 = 8,192 tris; no brackets/pegs existed; belt, serape roll,
hem piping/rope and pelvis trims untouched; the two hoop material defs stay in `MAT_DEFS`, so the GLB carries 10 used materials).
The freed ~8k tris were re-spent by raising `SEG_MULT_CYL 5 → 6` (cylinders ×6). Tessellation is
raised globally inside the primitive helpers (`SEG_MULT_CYL 6`, `SEG_MULT_LATHE 6`, `TORUS_MAJ_MULT 4` / `TORUS_MIN_MULT 2`,
`TUBE_SEG_MULT 3`, `CURVE_SAMPLE_MULT 3`, `ICO_EXTRA 1`, `RBOX_EXTRA 3`, `BOX_BEVEL_SEGS 2`, `RING_CORNER_SEG 6`); the block lofts
(`oct_ring_y` / `oct_ring_xy`) now use rounded corner arcs (same bounds as the octagon) and `raw=True` opts fine filigree tori out of
the multipliers. New helpers: `add_sweep` (parallel-transport 3D tube), `add_rope` (braided multi-strand rope torus), `add_helix`
(helical rope wrap), `add_stud` (domed rivet/concho), `curve_points`. Genuine detail added:
- **Sombrero (`crest_V`, 39,024 tris):** 3-strand braided gold rope on the rolled brim edge, 2-strand ropes on both hat-band edges
  and the inner brim line, gold zigzag ribbon embroidered around the red band, 12 gold conchos with steel pins round the band, 3
  front diamonds, 8 gold diamonds around the crown, 36 gold beads inside the brim + 24 on the outer rolled edge + 12 on the crown
  base, 3 cream weave ridge rings on the brim top and 3 on the crown, 144-seg lathe shell.
- **Face/head (`head`, 29,040):** 36-sided smooth oval faceplate, ico-4 eye sockets + ico-4 nose, bronze upper-eyelid arcs, 5-strand
  combed mustache grooves + 3-strand gold curled tip + gold ring at the moustache knot, 2 brow hair strands per side, row of 9
  individual robot teeth with tooth gap + smile-corner dimples, twin cheek conchos with gold beaded rings, 4 hair strand grooves on
  the side locks/fringe, 20 sculpted hair-meridian strands over the hair shell, 4 extra temple fringe locks.
- **Eyes (`visor`, 14,912):** ico-5 smooth lenses (5,120 tris each), ico-4 pupils, glowing iris ring torus round each pupil,
  3 catchlight glints per eye.
- **Jacket/chest (`torso`, 37,936 — torso local bbox shrinks to 0.856 × 0.592 × 0.631 with the hoop gone; `chest_core`, 4,048):** vines now use ×3 spline samples + ×3 ring sides, 3 extra fine tendrils
  and 2 extra leaf diamonds per side + gold sequin beads along the stem; bib has 13+11 lace beads along its bottom/top edges and
  5 gold studs per lapel; braided gold rope around the collar and jacket hem; the green striped hoop is removed; chest brooch gets 16
  bezel beads, an inner rim ring, steel stud pins and a domed amber heart + glow ring.
- **Necklace (`beads`, 12,480):** ico-3 beads + dark cord sweep through all 24 beads + 24 small gold spacer beads.
- **Backpack (`backpack`, 17,444):** 16-seg serape roll wrapped in a 3-strand twisted cream braid + 2 fold ridges + spiral ends
  (gold rim / dark recess / cream core / gold hub) with 12 gold rim beads per end, pocket flaps with gold clasp domes, steel screw
  studs on the grille bars, gold stitch studs round the rear panel, gold rings on the exhaust pipes.
- **Thrusters (`thruster_L/R`, 7,376 each):** 16 gold nozzle fins around the bell, 16 steel bolt domes on the gold nozzle ring,
  12 pod rivets, gold rope rings on the pod, higher-seg cylinders.
- **Shoulders (`shoulder_L/R`, 11,836 each):** braided gold rope on the red circlet band and around the hub, 32 rim beads + 8 rim
  rivets, 12 face beads, 8 steel pin studs on the face conchos.
- **Arms (`upperarm` 3,376, `forearm` 3,944 each):** gold braid dome studs + braided gold rope on the sleeve band and around the
  felt cuff, elbow-ring gold domes, bracer corner gold rivets.
- **Fists (`fist_L/R`, 19,044 each):** higher-seg fingers (bevel segs 6) with 2 curved glove ribbing arcs hugging each middle phalanx, curved nail-fold crease arcs on the curled tips
  and the distal thumb, engraved ring bases under the gold knuckle studs, leather plate with nested steel diamond
  inlay + 12 border stitch studs, braided gold rope over the wrist cuff + 2 steel collar rings + 8 collar studs.
- **Pelvis (`pelvis`, 11,108):** gold rope ring round the buckle diamond, buckle corner studs + steel diamond inlay, belt loops +
  side loops, belt-top gold rope, 6 belt conchos, hip-concho rope rings + 8 beads per hip concho, rear-plate studs.
- **Legs/boots (`thigh` 4,040, `shin` 3,164, `foot` 8,936, `thruster_foot` 2,260 each):** gold rope on thigh knee bands and boot
  cuffs, stripe/strap studs + diamond inlays; knee-concho rings + 8 bead ring + 6 shin-plate studs; boot toe concho with steel
  ring + gold dome, 7 toe-cap studs, 4 instep-strap studs, 12 cuff-rim beads, 8 sole side tread lugs (dark), spur rowel rope ring
  + 8 spur teeth + heel-band studs; foot-thruster bezel rings + 8 gold bezel bolts. Circular parts (shoulder discs, thruster
  nozzles, ears, neck, foot thrusters) are 6× segment counts.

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
| X (width) | `-1.1943` | `+1.1943` | `2.3886 m` (fist knuckles; was ±1.1972) |
| Y (height) | `0.0000` | `+2.7410` | **2.741 m** (sombrero crown top) |
| Z (depth) | `-0.6482` (sombrero brim outer studs; v3 was -0.6400) | `+0.8247` (thruster nozzle ring) | `1.4729 m` |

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

World/locals are unchanged from the previous delivered GLB. Local bounds are the axis-aligned size of each node's mesh in its own local space (includes trims such as sombrero brim, hair locks).

| Node | Parent | World rest (X, Y, Z) | Local offset (X, Y, Z) | Local bounds X × Y × Z | Tris |
|---|---|---|---|---:|---:|
| `pelvis` | `Suit` | 0, 1.25, 0 | 0, 1.25, 0 | 0.814 x 0.421 x 0.586 | 11,108 |
| `torso` | `pelvis` | 0, 1.45, 0 | 0, 0.2, 0 | 0.856 x 0.592 x 0.631 | 37,936 |
| `chest_core` | `torso` | 0, 1.7, -0.33 | 0, 0.25, -0.33 | 0.288 x 0.288 x 0.125 | 4,048 |
| `beads` | `torso` | 0, 1.9, 0 | 0, 0.45, 0 | 0.839 x 0.277 x 0.751 | 12,480 |
| `backpack` | `torso` | 0, 1.83, 0.285 | 0, 0.38, 0.285 | 0.690 x 0.543 x 0.336 | 17,444 |
| `thruster_L` | `backpack` | 0.3, 1.76, 0.555 | 0.3, -0.07, 0.27 | 0.318 x 0.410 x 0.349 | 7,376 |
| `thruster_R` | `backpack` | -0.3, 1.76, 0.555 | -0.3, -0.07, 0.27 | 0.318 x 0.410 x 0.349 | 7,376 |
| `neck` | `torso` | 0, 1.985, 0 | 0, 0.535, 0 | 0.268 x 0.130 x 0.268 | 2,200 |
| `head` | `neck` | 0, 2.065, 0 | 0, 0.08, 0 | 0.633 x 0.435 x 0.531 | 29,040 |
| `visor` | `head` | 0, 2.295, -0.215 | 0, 0.23, -0.215 | 0.322 x 0.124 x 0.075 | 14,912 |
| `crest_V` | `head` | 0, 2.445, -0.155 | 0, 0.38, -0.155 | 1.416 x 0.339 x 1.276 | 39,024 |
| `ear_L` | `head` | 0.232, 2.295, 0.015 | 0.232, 0.23, 0.015 | 0.136 x 0.197 x 0.197 | 2,396 |
| `ear_R` | `head` | -0.232, 2.295, 0.015 | -0.232, 0.23, 0.015 | 0.136 x 0.197 x 0.197 | 2,396 |
| `shoulder_L` | `torso` | 0.63, 1.8, 0 | 0.63, 0.35, 0 | 0.448 x 0.514 x 0.514 | 11,836 |
| `upperarm_L` | `shoulder_L` | 0.63, 1.8, 0 | 0, 0, 0 | 0.363 x 0.562 x 0.254 | 3,376 |
| `forearm_L` | `upperarm_L` | 0.7531, 1.4617, 0 | 0.1231, -0.3383, 0 | 0.422 x 0.497 x 0.391 | 3,944 |
| `fist_L` | `forearm_L` | 0.8557, 1.1798, 0 | 0.1026, -0.2819, 0 | 0.535 x 0.536 x 0.546 | 19,044 |
| `shoulder_R` | `torso` | -0.63, 1.8, 0 | -0.63, 0.35, 0 | 0.448 x 0.514 x 0.514 | 11,836 |
| `upperarm_R` | `shoulder_R` | -0.63, 1.8, 0 | 0, 0, 0 | 0.363 x 0.562 x 0.254 | 3,376 |
| `forearm_R` | `upperarm_R` | -0.7531, 1.4617, 0 | -0.1231, -0.3383, 0 | 0.422 x 0.497 x 0.391 | 3,944 |
| `fist_R` | `forearm_R` | -0.8557, 1.1798, 0 | -0.1026, -0.2819, 0 | 0.535 x 0.536 x 0.546 | 19,044 |
| `thigh_L` | `pelvis` | 0.28, 1.2, 0 | 0.28, -0.05, 0 | 0.350 x 0.755 x 0.341 | 4,040 |
| `shin_L` | `thigh_L` | 0.28, 0.65, 0 | 0, -0.55, 0 | 0.370 x 0.657 x 0.442 | 3,164 |
| `foot_L` | `shin_L` | 0.28, 0.2, 0 | 0, -0.45, 0 | 0.471 x 0.324 x 0.824 | 8,936 |
| `thruster_foot_L` | `foot_L` | 0.28, 0.045, -0.08 | 0, -0.155, -0.08 | 0.216 x 0.051 x 0.216 | 2,260 |
| `thigh_R` | `pelvis` | -0.28, 1.2, 0 | -0.28, -0.05, 0 | 0.350 x 0.755 x 0.341 | 4,040 |
| `shin_R` | `thigh_R` | -0.28, 0.65, 0 | 0, -0.55, 0 | 0.370 x 0.657 x 0.442 | 3,164 |
| `foot_R` | `shin_R` | -0.28, 0.2, 0 | 0, -0.45, 0 | 0.471 x 0.324 x 0.824 | 8,936 |
| `thruster_foot_R` | `foot_R` | -0.28, 0.045, -0.08 | 0, -0.155, -0.08 | 0.216 x 0.051 x 0.216 | 2,260 |

**Total: 30 objects (1 empty root + 29 meshes), 300,936 triangles** (v4 300k-face pass after hoop removal: v3 was 26,252, v2 18,148, v1 13,996; target 300,000 ± 1%).
`foot_L/R` local X/Z grew ~2.6/0.8 cm for the sole lugs and spur rowel; `crest_V` grew 1.6 cm in X / 1.6 cm in Z for the outer brim studs; other trims stay within a few mm. With the hula hoop removed, `torso` local bounds shrink from 1.052 x 0.592 x 1.017 to **0.856 x 0.592 x 0.631 m** (overall model bounds unchanged).

---

## 4. What the hero-mech parts look like

* **`crest_V` — giant charro sombrero:** 1.40 m wide cream felt brim with rolled-up rim and gold piping, tall rounded cream crown, bold red hat band with gold piping above/below, three gold diamond studs at the front and six gold conchos with steel pins around the band (v3). Sits over the head at world Y ≈ 2.43–2.74; pivot stays at the forehead `(0, 2.445, -0.155)` so the hat can tip/tilt for a "tip of the sombrero" beat.
* **`head` — the vaquero's face as a robot:** black hair shell/back-of-head, angular fringe under the brim, slim sideburns and long flat side locks hanging behind the ears; warm bronze faceplate (`Suit_Skin` = hero skin `#a9714b`) as a smooth 18-sided oval loft (v3), dark ellipsoid eye sockets hugging the face, thick black brows as rounded arched tubes, bronze nose bump, black handlebar **charro mustache** with upturned **gold curled tips** and a gold centre knot, and a friendly curved smile with cream robot teeth under the mustache. Gold jaw-hinge conchos with steel pins.
* **`visor` — expressive robot eyes:** two large cyan-white glowing faceted lenses (`Suit_Visor`, emission `#1FD6FF × 2.2`), each with a dark oval pupil, a big white catchlight and a small secondary glint. Pivot centre `(0, 2.295, -0.215)` at the eyes.
* **`ear_L/R` — concho ear discs:** gold drum with steel centre and red stud; radius 0.092 m, pivot unchanged.
* **`torso` — red charro jacket:** crimson jacket body (`Suit_Red #a3121c`) with a white shirt bib (tilted plate), gold lapel bars, three silver buttons, gold **vine/scroll embroidery** on both red chest panels (v3: continuous smooth spline tubes — S-curved main stem, four curling tendrils and leaf diamonds per side, mirrored), gold waist piping and gold collar. The green striped hula hoop was **removed per user** (no hoop geometry, brackets or pegs; belt, serape roll and waist/hem trims stay). Pivot and overall torso loft unchanged.
* **`chest_core` — gold charro brooch / glowing heart:** 14-sided gold concho bezel with eight gold studs, dark ring and domed amber emissive heart (`Suit_Core`, base `#ffb43a`, emission `#ff8a12 × 1.6`).
* **`beads` — white + gold necklace:** 24 smooth beads on the same draped shoulder/chest loop (front centre large cream bead, every third bead gold, others alternating cream sizes).
* **`backpack` — vaquero saddle-pack + serape roll:** brown leather housing (`Suit_Leather`), dark side pockets, rolled cream serape roll on top with red bands, gold piping, two cream fold ridges and spiral roll ends (gold rim / dark recess / cream core / gold hub), red rear panel with three gold grille bars, steel sockets and lower steel/dark exhaust pipes.
* **`thruster_L/R` — twin thrusters:** crimson pods with gold band and six steel rivets, flared 16-seg steel bells with a gold nozzle ring, dark inner ring and recessed orange emissive exhaust disc (`Suit_Thruster`, `#ff3600 × 1.6`); unchanged pivots/axes, exits facing down/back so glow reads from behind.
* **`shoulder_L/R` — sombrero-concho shoulder discs:** 16-seg cream felt drum with red circlet band and gold piping, felt outer lip, red face disc with eight gold conchos, gold hub, small amber jewel (`Suit_Core`), six gold rim rivets, dark mount. Pivot unchanged at `(±0.63, 1.80, 0)`; `upperarm` remains a child at the same pivot.
* **Arm chain:** red charro sleeves with gold braid plate and gold elbow band; red gauntlets with a gold elbow ring and a cream (shirt) cuff; brown leather bracer plate with a gold concho; **chunky cream gauntlet fists** (v3: rounded palm/back-of-hand block, four curled 3-segment fingers with knuckle row + gold knuckle studs, wrapping 2-segment thumb with thenar bulge, leather back-of-hand plate with gold diamond and two conchos, gold wrist cuff ring over the steel collar).
* **`pelvis`:** red trousers hip block, brown leather belt with gold piping and a layered charro buckle (gold outer plate, silver inner plate, gold diamond centre, two steel side studs), red shield/diamond codpiece with gold stud, red rear plate, gold/steel hip conchos.
* **Legs:** red trousers with brown leather thigh strap + steel buckle, gold outer trouser stripe and gold diamond stud, gold knee band; red greaves with a brown leather knee pad, gold concho and steel pin, plus a brown leather shin plate with gold bar and gold diamond. Joints/soles remain `Suit_Dark`.
* **`foot_L/R` — big vaquero boots:** black boot body, brown leather turned-up cuff with gold piping, brown leather toe cap with gold concho and a gold toe guard strip, brown leather instep strap, dark sole and gold midsole strip, and a gold vaquero spur at the heel (heel band, neck, star rowel with steel hub); X ×1.07, Z ×1.05 chunk-up kept. Toe reaches `Z = -0.485` (gold toe guard; leather cap at -0.467).
* **`thruster_foot_L/R`:** orange emissive glow discs recessed flush in the sole channel, now with a gold bezel ring; bottom at `Y = 0`.

---

## 5. Materials (12 defs, 10 used in the GLB)

Colours are sRGB hex equivalents (linear in GLB). No textures/UVs. `Suit_HoopDark` / `Suit_HoopLight` remain defined in `MAT_DEFS` but are unused since the hula hoop was removed (the exporter only writes the 10 materials that geometry references).

| Material | Base (sRGB) | Metallic / Roughness | Emission (sRGB × strength) | Hero / mech use |
|---|---|---|---|---|
| `Suit_Red` | `#A3121C` | 0.20 / 0.42 | — | Charro jacket, pelvis, trousers, sleeves, gauntlets, thruster pods, **sombrero band** (hero band `#b3121f` is represented by this red) |
| `Suit_Felt` | `#EFE3C3` | 0.02 / 0.76 | — | **Sombrero** brim + crown, shoulder discs, white shirt bib, cuffs, robot teeth, neck/thigh/sole accents, **big cream-white fists**, white beads |
| `Suit_Gold` | `#E7B84A` | 0.45 / 0.30 | — | Gold vine embroidery, lapels, sombrero piping + diamonds + band conchos, knuckle studs, cuff/waist/knee bands, buckles, hubs, rivets, ear drums, bracers, boot conchos, toe guards, spurs, nozzle rings |
| `Suit_Leather` | `#8A5A2B` | 0.10 / 0.55 | — | Brown leather belt, boot cuff/toe/strap, thigh straps, knee pads, shin plates, bracers, back-of-hand plates, backpack housing, dark side pockets |
| `Suit_Skin` | `#A9714B` | 0.06 / 0.52 | — | Warm bronze hero-skin faceplate and nose |
| `Suit_Dark` | `#120C09` | 0.25 / 0.46 | — | **Black hair** (cap, fringe, sideburns, long side locks), brows, handlebar mustache, pupils, eye sockets, mouth line, black boots, soles, joints, thruster inner rings |
| `Suit_Steel` | `#D8DDE6` | 0.55 / 0.32 | — | **Silver** shirt buttons, belt buckle plate, wrist collars, thruster bells/sockets/rivets, exhaust pipes, ear centres, cheek/hat concho pins, spur hubs, knee/shin pins, hip concho centres |
| `Suit_HoopDark` | `#1E8449` | 0.15 / 0.42 | — | *Unused* (dark green hula-hoop segments; hoop removed per user) |
| `Suit_HoopLight` | `#58D68D` | 0.15 / 0.42 | — | *Unused* (light green hula-hoop segments; hoop removed per user) |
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
| Knee bent 90° | `shin_L/R.x = -90` | Sitting recipe: `pelvis.position = (0, 0.70, 0)` (local Y −0.55 from rest 1.25), `thigh_L/R.x = +90`, `shin_L/R.x = -90`, `shoulder_L/R.x = +28`, `forearm_L/R.x = +55`. Boots flat at Z ≈ −0.55; sombrero clears the legs. Same SITTING recipe. |
| Legs out / foot | `thigh_L.z = +30`, `thigh_R.z = -30`; `foot.x = +15` toe up; `foot_L.y = -12`, `foot_R.y = +12` toes out | Same as before. |
| Torso / head | `torso.x = -15` forward lean, `+` back; `torso.z = +10` side-bend to own right; `torso.y = +15` twist to own right; `head.x = +15` up / `-15` down; `head.y = +25` right; `head.z = +10` tilt right | Same as before. |
| Sombrero tip | `crest_V.x = +10` tips the hat back, `-10` tips it forward; `crest_V.z = ±10` cocks it sideways | Pivots at the forehead; the whole hat moves with `head` as well. |
| Thruster flare/tuck | `thruster_L/R.x = -10` further back, `+10` forward; `thruster_L.z = +8`, `thruster_R.z = -8` splay out | Pivots unchanged. |
| Beads / eyes / brooch | parts of `torso` (`beads`), `head` (`visor`), `torso` (`chest_core`) — keep rotations 0 and animate `scale` for assembly pops | All fixed to their parent nodes (rotate/twist with torso/head, bend with lean). |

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
| 1. Jacket + heart | `torso`, then `chest_core` | `torso.scale 0.01 → 1.08 → 1`; the vines, bib and lapels arrive with the torso. Pop `chest_core` with a quick amber flash. |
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

Fresh re-import (`tools/pillar_suit/verify_import.py`): 30 objects (empty `Suit` + 29 meshes), mesh names equal node names, 29/29 parents match the tree, **300,936 tris**, bounds `(-1.1943, 0.0, -0.6482) … (1.1943, 2.7410, 0.8247)`, `visor` at `(0, 2.295, -0.215)` (front at raw `-Z`, unchanged), `fist_L.x = +0.8557 > 0`, `fist_R.x < 0`, lowest Y `0.0`, all rest rotations identity and unit scales, 10 materials in the GLB (12 defs in the builder), emissive strengths 2.2 / 1.6 / 1.6. GLB size 6,362,720 bytes (≈ 6.1 MiB). Deterministic build (no timestamps in the GLB). Raw report: `tools/pillar_suit/verify_report.json`; bounds/tris: `tools/pillar_suit/build_stats.json`.
`godot/hula/art/robot_suit.glb` was installed in place and `godot --headless --path godot/hula --import` (Godot 4.6.3) reimported it with exit code 0 and no errors (v4, no hoop). Nothing was committed or pushed.

```powershell
# from the repo root
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/build_suit.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/verify_import.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_suit/render_previews.py -- all
python tools\pillar_suit\composite_previews.py
```

`godot --import` (v3) ran clean; nothing was committed or pushed.

## 9. Previews

* `preview/pillar_suit/turnaround.png` — front, left side, 3/4 front, back (4 tiles) of the Hula Vaquero hero mech (v4 model, 300,936 tris, no hoop).
* `preview/pillar_suit/parts.png` — contact sheet of all 29 mesh nodes + root/material summary (12 swatches), tris from `build_stats.json`.
* `preview/pillar_suit/poses.png` — PUNCH (unchanged), VICTORY (wide V clear of the sombrero), SITTING (unchanged).
