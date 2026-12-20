# Pillar arena — sunset stadium set piece
> **Status (v57):** no longer used by the level — `_build_world()` now builds the Jeff & Patrick song hall stadium (`scripts/boss_hall.gd`, `pillar_mode`) instead of loading `art/pillar_arena.glb`. This GLB and its build tool stay in the repo as legacy reference only.


Replaces the flat dark disc + box stands of **The Pillar of Jeff** with a recognisable circular sunset
stadium. Self-contained, deterministic, palette-recoloured by the level.

| File | What |
|---|---|
| `tools/pillar_arena/build_arena.py` | Blender 5.3 headless generator → GLB + palette JSON (+ `build_stats.json`) |
| `tools/pillar_arena/render_previews.py` | Re-imports the GLB, applies the palette, renders 3 EEVEE previews (+ re-import check in stdout) |
| `tools/pillar_arena/verify_arena.py` | Standalone GLB/palette verifier (pure Python, no Blender/Godot) → `verify_report.json` |
| `godot/hula/art/pillar_arena.glb` | 35 mesh nodes, 35 materials, **56,696 triangles**, 3,184,248 bytes |
| `godot/hula/art/pillar_arena.json` | palette, `{"nodes": {"<mesh node>": {"color": "#rrggbb", "kind": "lit|neon|glow|sky"}}}` |
| `preview/pillar_arena/arena_high.png` | elevated 3/4 outside/above view: roof, floodlights, jumbotron, bowl |
| `preview/pillar_arena/arena_from_floor.png` | eye-level from the arena floor across the hazard pit ring to the far stands |
| `preview/pillar_arena/arena_from_stage.png` | wide top view from stage height: whole bowl, crowd, roof ring, mesas |

Regenerate from the repo root:

```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools\pillar_arena\build_arena.py
python tools/pillar_arena/verify_arena.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools\pillar_arena\render_previews.py
```

No `godot --import` was run by this work; no commit or push.

## Coordinates / integration

- Godot coordinates, metres, **+Y up**, origin = arena floor centre. Every mesh node is a direct root
  node with identity transform and baked geometry (vertices authored in Godot space, rotated +90° X
  for Blender, exported Y-up).
- The level can keep its own sky/sun, central pillar/stage/pit disc, seat pod, lights and fog. This
  asset owns everything from the painted floor outward.
- `pillar.gd::_load_arena()` finds every `MeshInstance3D`, matches its name (or parent name) against
  the palette via exact / longest-prefix match, and overrides its material. All GLB material slots are
  one-per-node, so per-node palette colours replace everything cleanly.
- Kinds: `lit` = ordinary surface; `neon` = hot emissive strip/trim; `glow` = promoted colour panel
  (ad boards, banners, hazard paint); `sky` = bright emissive (floodlight lamps, scoreboard panels).
  In `pillar.gd` as read at build time, `"lit"` → lit `StandardMaterial3D`, every other kind → unshaded
  (`sky`) material. Keep that mapping or make all kinds unshaded; both are tuned to read.

## Geometry summary

- **Centre clearance:** no vertex with radius `< 21 m` above `y = 0.3 m`; in fact the highest surface
  inside r < 21 m is `y = 0.079 m` (floor paint). All non-floor structure is at radius `>= 33.07 m`
  (ad boards; stand wall starts at 33.3 m). `verify_arena.py` and Blender re-import both report **0
  violations**.
- **Bounds:** X/Z `-150.0 … +150.0 m` (`plaza_ground`), Y `-0.18 … 37.822 m` (plaza underside to
  floodlight head tops).
- **Floor** (`floor_field` r 35.2, top y 0.03):
  - `floor_rings`: 3 concentric bands r 15.30–16.10, 23.60–24.50, 30.90–31.80 + 48 outer tick marks,
    top y 0.060.
  - `floor_emblem`: dark backing r 10.15–12.62 (top 0.055) + inner plinth ring r 9.40–10.15 framing
    the level's own pit disc (r 9), top y 0.079.
  - `pit_hazard`: 24 angled yellow hazard bars r 10.42–12.32 (top 0.077) + inner/outer rims r
    10.20–10.32 and 12.42–12.56 (top 0.079). Gaps between bars show the dark `floor_emblem` backing.
  - `floor_markings`: 8 compass rays r 13.1–29.7, 8 shorter rays r 13.1–22.6, 4 quadrant yard arcs at
    r 18.30–18.85, 4 gate-axis diamonds at r 27.2; top <= 0.066.
- **Lower stands** (`stands_lower`, 32 sectors, sector centres `(i+0.5)*11.25°`, solid 9.25°, 2.0°
  aisle gaps centred at `k*11.25°`): front wall r 33.3, four tiers at y **1.4 / 2.9 / 4.4 / 5.9**,
  back parapet y **8.0** at r 43.15–44.6, outer retaining wall r 44.6. `stands_aisles` = 32 stepped
  stair blocks (2.0° wide, 0.04 m below the tiers). `stand_neon` = magenta ribbons on the front wall
  top and inner parapet; `stand_neon_b` = cyan ribbons on the three upper risers.
- **Crowd:** 856 stylised low-poly spectators — **640 on the lower tiers** (32 sectors × 4 tiers ×
  rows of 2+3, staggered) and **216 on the upper deck** (8 sectors × 3 tiers × rows of 4+5). Torso
  block 12 tris + 6-sided bead head 12 tris; ~8% lower / 5% upper have raised cheering arms. Bodies
  cycle through `crowd_a` / `crowd_b` / `crowd_c`; all heads are `crowd_heads` so faces read as warm
  beads. Scale 0.92–1.12, seated rows start 0.58 m / 0.60 m behind each tier front.
- **Upper deck** (`stands_upper`, 8 sectors centred at `22.5° + 45°k`, solid 28°, leaving **17° gaps
  centred on the four cardinal axes** so the gate arches are visible from the field): r 45.3–57.6,
  y **8 → 18**, three tiers at y 10.2 / 13.0 / 15.8. `upper_rail`: top + mid rails and 72 posts on
  the parapet (top rail y 18.94–19.08), plus lighter inner fascia and outer cornice bands.
- **Banners** (`banners` magenta / `banners_b` cyan, alternating): 24 tapered vertical pennants at
  r 50.25, every 15° starting at 7.5°, top embedded in the roof underside at y ~22.2, bottom at
  y ~18.85 (3.35 m long, 1.16 m wide at top).
- **Roof** (`roof_ring`): r 50.0–66.0, y 21.95–25.0, 64 angular segments, 2.2–2.8 m thick profile with
  an inner drop lip at r 50. `roof_neon`: magenta inner-lip band (r 49.88–50.02, y 22.72–23.10) and
  outer-rim band (r 65.96–66.10, y 23.78–24.14). `roof_ribs`: 32 under-soffit truss beams + 32 raised
  top-surface ribs at `5.625° + 11.25°k` so the roof is not a flat plate from above.
- **Floodlights:** 8 masts at `11.25° + 45°k` (aligned with lower-stand aisle gaps), r = 59.0.
  `tower_steel`: 7-segment square lattice mast (4 legs, ring beams, X braces on every face, y 0.35–33.8),
  plinth, roof collar at y 23.4–24.9, tilted head housing/visor/bottom lip. `light_lamps`: 8 × 24
  emissive rectangular panels (6 cols × 4 rows) on heads tilted 24° inward/down. `tower_neon`: cyan
  bars on the head. Head centre y 35.35, overall top **y 37.822**.
- **Gates** (`gate_arches` + `gate_neon`): 4 arches on the axes (+Z, +X, −Z, −X) at centre r 60.6,
  radial 59.0–62.2, width 14.0 (plinths 14.6), keystone top **16.0 m**. Each has two 1.8 m piers, 12
  voussoirs around inner r 5.2 / outer r 7.0 springing at y 8.9, keystone, plinths, capitals, front
  step; `gate_neon` adds cyan arcs on both faces, vertical strips on the opening edges and a top bar.
  The +Z gate sits behind the usual camera, as expected.
- **Jumbotrons** at +X and −X: centre r 59.0, y 30.8; `jumbotron` housing 15.2 wide × 8.8 tall × 2.0
  deep (tangent × up × radial) with roof pylons and cross-braces; `jumbo_screen` 13.4 × 6.8 panels on
  both faces; `jumbo_screen_b` pink header/footer/side bars + diamond emblem; `jumbo_screen_c` five
  gold ticker blocks. Clears the nearest mast heads.
- **Mesas:** `mesas_far` 7 dark-purple buttes (heights 20.5–32 m) at r 121–130; `mesas_near` 6
  teal-green ones (heights 12–17 m) at r 107–113. Low-poly 8/9-sided flat-topped forms, 3 rings,
  irregular radial profile. Measured radial span of all mesa vertices: **97.05–142.63 m** (inside
  90–150 m).
- **Plaza / ad boards:** `plaza_ground` is a flat r 150 disc at y −0.18…−0.07 so the level is
  self-contained if the old ground discs are removed. `ad_boards` / `ad_boards_b` / `ad_boards_c`:
  60 LED ribbon blocks r 33.07–33.26, y 0.28–1.12, 20 of each colour alternating pink/cyan/gold along
  the lower stand front wall.

## Mesh nodes and palette (all 35)

Every GLB mesh node has exactly one palette entry; `pillar_arena.json` lists all 35, and
`verify_arena.py` checks both directions.

| Node | Tris | Colour | Kind | Notes |
|---|---:|---|---|---|
| `plaza_ground` | 384 | `#0f1826` | lit | dark outer ground disc, r 150 |
| `floor_field` | 384 | `#1b3440` | lit | dark teal arena floor, r 35.2 |
| `floor_rings` | 2,304 | `#2f5f70` | lit | 3 ring bands + 48 ticks |
| `floor_emblem` | 1,024 | `#14182e` | lit | dark hazard backing + pit plinth ring |
| `pit_hazard` | 1,696 | `#ffd23a` | glow | 24 angled hazard bars + 2 rims |
| `floor_markings` | 448 | `#3f7d8f` | lit | compass rays, yard arcs, gate diamonds |
| `stands_lower` | 2,368 | `#2a2150` | lit | 32 sectors × 4 tiers, front + parapet walls |
| `stands_aisles` | 1,408 | `#3a3a70` | lit | 32 stepped stair aisles |
| `stand_neon` | 768 | `#ff5fae` | neon | magenta front-top + parapet ribbons |
| `stand_neon_b` | 1,152 | `#3bd6ff` | neon | cyan tier-riser ribbons |
| `ad_boards` | 240 | `#ff5fae` | glow | LED ribbon blocks A (pink) |
| `ad_boards_b` | 240 | `#3bd6ff` | glow | LED ribbon blocks B (cyan) |
| `ad_boards_c` | 240 | `#ffd23a` | glow | LED ribbon blocks C (gold) |
| `crowd_a` | 4,056 | `#7e5bb0` | lit | violet fan torsos (+ cheer arms) |
| `crowd_b` | 3,780 | `#4a7fc4` | lit | blue fan torsos |
| `crowd_c` | 3,900 | `#c26a7a` | lit | rose/copper fan torsos |
| `crowd_heads` | 10,272 | `#f0c3a2` | lit | 856 warm bead heads |
| `stands_upper` | 928 | `#232752` | lit | 8 upper sectors × 3 tiers, y 8–18 |
| `upper_rail` | 2,272 | `#4a4b86` | lit | parapet rails, 72 posts, fascia/cornice bands |
| `banners` | 144 | `#ff6aa8` | glow | 12 magenta pennants under roof lip |
| `banners_b` | 144 | `#3bd6ff` | glow | 12 cyan pennants |
| `roof_ring` | 1,024 | `#1e2444` | lit | cantilevered roof ring r 50–66, y 22–25 |
| `roof_ribs` | 768 | `#343a66` | lit | 32 soffit beams + 32 raised top ribs |
| `roof_neon` | 1,024 | `#ff4fa8` | neon | inner-lip + outer-rim magenta bands |
| `tower_steel` | 9,408 | `#272d58` | lit | 8 lattice masts, collars, head housings |
| `light_lamps` | 2,304 | `#fff4c8` | sky | 192 warm-white lamp panels |
| `tower_neon` | 384 | `#3bd6ff` | neon | 32 cyan head bars |
| `gate_arches` | 960 | `#2f2860` | lit | 4 arches: piers, plinths, arch rings, keystones, steps |
| `gate_neon` | 1,088 | `#3bd6ff` | neon | arch arcs, jamb strips, keystone bars |
| `jumbotron` | 168 | `#121830` | lit | 2 housings + roof pylons/cross-braces |
| `jumbo_screen` | 48 | `#3bd6ff` | sky | 4 cyan scoreboard faces (both sides × ±X) |
| `jumbo_screen_b` | 240 | `#ff5fae` | sky | pink header/footer/side bars + diamond emblems |
| `jumbo_screen_c` | 240 | `#ffd23a` | sky | gold ticker blocks |
| `mesas_far` | 504 | `#3f316b` | lit | 7 far purple mesas, 20.5–32 m tall |
| `mesas_near` | 384 | `#235254` | lit | 6 nearer teal mesas, 12–17 m tall |

Extra nodes beyond the minimum named set exist because the level replaces materials **per node** and
one palette colour per node cannot alternate: `ad_boards_b/c`, `banners_b`, `jumbo_screen_b/c`,
`crowd_heads`, `stand_neon_b`, `mesas_far/near`, plus optional detail nodes `plaza_ground`,
`stands_aisles`, `upper_rail`, `roof_ribs`, `tower_neon` and `floor_emblem` / `pit_hazard` (the named
pit-ring geometry). All are listed in the palette; none are required to be handled specially.

## Preview method

`render_previews.py` imports the exported GLB fresh (so it doubles as a re-import check), reads
`pillar_arena.json`, and gives every mesh a palette-driven EEVEE preview material: `lit` keeps its
palette base colour plus a 0.34-strength self-lit floor so the flat colour still reads on the dusk
side; `glow` = emission 1.65, `neon` = 3.2, `sky` = 4.2. A procedural sunset gradient world, low sun
disc, large preview-only ground plane, warm sun key, cool/warm/top area fills and four warm pools
approximate the level's sunset + unshaded palette look. Preview-only objects are named `PV_*` and are
not part of the GLB.

- `arena_high`: camera Godot `(104, 52, 26)` → target `(0, 14, -2)`, 20 mm. Shows roof ring + ribs,
  +X jumbotron screen, near gate arch, lattice masts, bowl, crowd, hazard ring, mesas and sunset band.
- `arena_from_floor`: camera `(-8, 1.7, 23.5)` → target `(0, 9.2, -26)`, 21 mm. Eye-level from the
  floor: hazard ring + compass marks, LED boards, 4 tiers of crowd, neon ribbons, far gate arch,
  banners, roof lip, two floodlight heads and sunset behind the upper deck.
- `arena_from_stage`: camera `(0, 90, 48)` → target `(0, 2, -4)`, 15 mm. Wide top view from above
  stage height: whole bowl, packed lower tiers, upper deck, roof ring with top ribs, jumbotrons, gates,
  mesas.

## Verification (`verify_arena.py`, raw GLB parse)

- `ok: true`; 35 mesh nodes, 35 palette keys; `missing_in_palette: []`, `missing_in_glb: []`,
  `bad_palette_entries: []`.
- Triangles **56,696** (<= 60,000), glTF accessor vertex entries 117,504 (flat-shaded faces split).
- Bounds min `[-150.0, -0.18, -150.0]`, max `[150.0, 37.822, 150.0]`.
- Centre clearance: **0** vertices with r < 21 m and y > 0.3 m; max y inside r < 21 m = **0.0790 m**;
  floor pieces > 0.08 m inside r < 21 m = 0.
- All non-floor vertices above y 0.3 m start at radius **33.07 m** (0 violations under 32 m).
- Mesas radial span **97.05–142.63 m**; crowd instances **640 lower + 216 upper = 856**.
- Blender 5.3 re-import in `render_previews.py`: 35 mesh nodes, 56,696 tris, same bounds, 0 centre
  clearance violations, palette covers every mesh, no unused palette keys.

## Findings to bank (scope note)

This subagent was scoped to `tools/pillar_arena/`, `preview/pillar_arena/`, `docs/PILLAR_ARENA.md`
and the two `godot/hula/art/pillar_arena.*` outputs, so the repo findings bank was not edited. For the
parent to bank:

- **Flat per-node palette needs separate nodes for alternating colours.** One GLB material slot per
  mesh node is replaced by one palette colour, so hazard stripes, tri-colour ad boards, alternating
  banners, scoreboard accents and crowd colour groups each need their own mesh node/key; pattern
  inside a node is lost. Gaps (not second-colour geometry) create the dark half of the hazard ring.
- **Godot/Blender Y-up round-trip:** authoring vertices as Godot `(x, y_up, z)` and rotating the mesh
  data +90° X in Blender makes glTF export come back as exact Godot `(x, y, z)` with identity node
  transforms — verified by raw GLB accessor bounds and Blender re-import.
- **Blender glTF float32 can nudge 0.08 to 0.0800008 m:** keep floor-paint tops <= 0.079 m when the
  clearance limit is 0.08 m and a verifier checks raw float values.
- **Notch the upper deck on the cardinal axes (17° gaps) so 16 m gate arches at r 60.6 are actually
  visible from the field**; otherwise the 18 m upper facade hides gates whose height is below it.
- **Jumbotron screens at ±X are edge-on from a +Z camera.** They read from a +X-biased 3/4 high view;
  if the level wants them visible from the +Z floor/stage shots, cant the housings toward +Z by
  20–30° (currently exact ±X, per spec).
- **A centre-aligned floodlight mast at azimuth 56.25° back-blocks a 3/4 camera at the same azimuth.**
  The preview high camera at azimuth ~76° flanks the masts and still shows the +X jumbotron.
