# Pillar sunburst — hero-shot set piece

Art-directed replacement for the cutscene's flat yellow disc + 16 orange boxes (`Sunburst` emblem
behind the Steel Suit in S3/S6/S7 of *The Pillar of Jeff*).

- GLB: `godot/hula/art/pillar_sunburst.glb` (13,402 tris, 19 mesh nodes + empty root)
- Palette: `godot/hula/art/pillar_sunburst.json` (one entry per mesh node)
- Builder: `tools/pillar_sunburst/build_sunburst.py` (deterministic, no RNG)
- Verifier: `tools/pillar_sunburst/verify_sunburst.py` → `tools/pillar_sunburst/verify_report.json`
- Preview renderer: `tools/pillar_sunburst/render_previews.py` (EEVEE, palette-driven emission + 2.7 m block robot-suit mannequin)
- Previews: `preview/pillar_sunburst/{poster_full,poster_hero,hero_mid,three_quarter}.png`
- Stats: `tools/pillar_sunburst/build_stats.json`

## Contract

- **Root**: empty `Sunburst` at world `(0, 1.45, 0)`; emblem plane is XY facing **+Z**; all mesh
  nodes are direct children with identity local transforms and are built in emblem-local coords
  (world = local + `(0, 1.45, 0)`). Rotate a ray node around its local Z to spin it in place.
- **World bounds**: x `-7.87..7.70`, y `-6.18..9.40`, z `-0.795..+0.098` (inside the requested
  `[-0.8, +0.1]` depth budget; `disc_glow_rim` peaks at radius 3.20, outer rays at 7.95).
- **Pedestal**: occupies world y `-0.25..0.0`, **top surface exactly y = 0.0** (suit feet stay at
  y = 0, origin `(0,0,0)`). It is an **oval** Art-Deco dais (x radius 1.98 / 1.70 / 1.42, z depth
  0.68 / 0.54 / 0.47, centre z `-0.29 / -0.215 / -0.14`) so the whole asset fits the z `[-0.8, +0.1]`
  budget; a 1.98 m-radius circular cylinder would reach z = +2.0. Top tier spans z `-0.35..+0.09`
  so the suit at z = 0 stands on it near the front edge.
- Materials in the GLB: one per node (same name, base + emission from the palette, `doubleSided`),
  so the GLB is usable stand-alone; the level is expected to override colours from the JSON.
- Build: `& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tools/pillar_sunburst/build_sunburst.py`
  then `-P tools/pillar_sunburst/verify_sunburst.py` and `-P tools/pillar_sunburst/render_previews.py -- all`.

## Nodes & palette

| node | tris | role | colour | kind | spin | pulse |
|---|---:|---|---|---:|---:|---:|
| `disc_glow_rim` | 120 | 12-point crown lip, 24-gon shallow dish (r 2.97/3.20, z -0.70..-0.455) | `#8f1e3c` | glow | 0 | 0 |
| `disc_glow` | 640 | coral halo plate + raised dais + 32 engraved ticks (r 2.90, z -0.46/-0.385) | `#c8324a` | glow | 0 | 0 |
| `disc_core` | 736 | stepped golden sun medal (r 2.10→1.02, z -0.47..-0.118): flange, two bevel steps, hammered coin facets, 24 bezel studs | `#ffb52e` | glow | 0 | 1 |
| `disc_core_crest` | 264 | cream 12-point inner sun (r 1.40/1.14) + raised boss (z up to +0.06) | `#ffe27a` | glow | 0 | 1 |
| `rays_outer_a` | 132 | 22 long slim bevelled blades, ridge peak, tips 7.30–7.95 | `#ff7a2f` | neon | +1 | 0 |
| `rays_outer_b` | 132 | 22 shorter slim blades interleaved, tips 5.86–6.38 | `#ffcf4a` | neon | +1 | 0 |
| `rays_mid_a` | 78 | 13 fatter blades, half-step offset, tips 5.28–5.98 | `#ff9f2f` | neon | -1 | 0 |
| `rays_mid_b` | 78 | 13 fatter shorter blades, tips 4.66–5.16 | `#ffc53d` | neon | -1 | 0 |
| `rays_inner` | 108 | 18 chunky short bright blades, r 1.96→3.08–3.62, z -0.16..+0.03 | `#ffe27a` | neon | +1 | 1 |
| `ring_pulse` | 1024 | 64×8 faceted torus, R 2.30, tube 0.062, z -0.16 | `#fff6c8` | neon | 0 | 1 |
| `ring_dots` | 224 | 28 halftone diamond beads at r 2.72 (alternating big/small), z -0.115 | `#ffd75e` | glow | 0 | 1 |
| `stars` | 312 | 13 four-point sparkles (pinched waist + raised centre gem), sizes 0.14–0.44, radii 3.12–6.70 | `#fff3c4` | neon | 0 | 1 |
| `cloud_L` | 1680 | left Art-Deco cloud bank: 10 flattened lobes + stepped tails (world x ≈ -2.2..-5.7, y ≈ -1.68..-0.77) | `#cf4f68` | glow | 0 | 0 |
| `cloud_L_hi` | 1068 | left cloud top lights: 4 upper lobes + spiral scroll curl + streaming tail | `#ffa27e` | glow | 0 | 0 |
| `cloud_R` | 1680 | right plum cloud bank: 10 lobes + stepped tails | `#9c4274` | glow | 0 | 0 |
| `cloud_R_hi` | 1068 | right cloud top lights: 4 lobes + scroll curl | `#ee818c` | glow | 0 | 0 |
| `pedestal` | 840 | navy 3-tier oval beveled dais (top y = 0.0, world y -0.25..0) | `#232a54` | lit | 0 | 0 |
| `pedestal_trim` | 1746 | gold: 2 pinstripe rings, 15 ledge studs, 9-blade shell fan crest on the front rim | `#f6b51e` | lit | 0 | 0 |
| `pedestal_rim` | 1472 | cyan neon top-edge ellipse torus (R 1.425/0.216, tube 0.031) + inner floor ring | `#3bd6ff` | neon | 0 | 1 |

Ray counts: outer 44, mid 26, inner 18. Splitting the ray families into `_a` / `_b` nodes lets the
level colour the alternating starburst without per-part materials (outer = long orange points +
shorter gold points; mid = orange-amber + gold-amber). Clouds are also split into body + highlight
sets. `pillar_sunburst.json` lists all 19 mesh nodes plus `origin`.

## Animation hints (suggested use of palette fields)

- `spin`: rotate the node around emblem-local Z. Outer ±1, mid ∓1, inner ±1 (alternating layers);
  e.g. 8–14°/s outer, 14–22°/s inner, reversed for mid. Clouds (`spin 0`) can billow/sway ±0.08 m.
- `pulse`: 0/1 — pulse emission/brightness or tiny uniform scale on the disc core/crest, ring_pulse,
  ring_dots, stars, rays_inner and the cyan pedestal rim (e.g. 1 + 0.15·sin(t·6..8)).
- `kind`: `neon` = bright unshaded accent, `glow` = soft emissive, `lit` = physical surface
  (pedestal navy/gold take scene lights; keep a little self-emission so they never go black).
- `stars` can twinkle individually by alternating node scale or splitting the mesh if desired.

## Preview notes

Renders read the palette JSON and use Principled base + emission (lit parts also pick up key/fill/rim
area lights), a dark indigo gradient world, and a Blender 5.3 compositor Fog-Glow/Bloom pass, with a
2.7 m blocky robot-suit mannequin standing at the origin:

- `poster_full.png` — straight-on 1400², no mannequin (emblem alone)
- `poster_hero.png` — straight-on 1400² with mannequin at origin
- `hero_mid.png` — closer 1200² hero framing (suit + disc + inner/mid rays)
- `three_quarter.png` — 3/4 view 1200² showing ray thickness, cloud depth and the oval dais

## Verification

`verify_sunburst.py` parses the GLB chunks directly and re-imports into Blender:
13,402 tris, 19 mesh nodes all parented to `Sunburst` (origin `[0, 1.45, 0]`), per-node tri counts
match on re-import, z `[-0.795, +0.098]`, pedestal top world y = 0.000, palette covers every mesh
node with valid colour/kind/spin/pulse, no orphan entries → `ok: true`, 0 errors.
