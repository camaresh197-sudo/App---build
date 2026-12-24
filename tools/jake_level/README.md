# Jake Techno Rave Disco Jungle Kit (`godot/hula/art/jake_jungle_kit.glb`)

Reproducible Blender (`bpy 5.3`) + NumPy/Pillow generator for the high-definition sculpted 3D environment & obstacle kit used by `godot/hula/scripts/jake_level.gd`.

## Build

```bash
/home/antigravity/.venv_bpy313/bin/python tools/jake_level/build_jungle_kit.py
```

Outputs `godot/hula/art/jake_jungle_kit.glb` (~5.7 MB, 19 triangulated PBR meshes with Mikktspace tangents and packed albedo/normal/ORM/emission textures):

- **Jungle Foliage & Terrain:** `PalmTree` (ringed curved trunk, neon fiber vine, 12 arching pinnate fronds, coconuts), `TropicalBush` (arched veined monstera/fern leaves on mossy mound), `GlowMushroomA`/`B` (spotted bioluminescent caps with sculpted radial gills), `JungleGround` (undulating 1024px mossy humus + fallen leaves PBR), `BgTempleRidge` (distant misty Mayan pyramid + mountain silhouette).
- **Architecture & Club:** `MayanArch` (stepped beveled basalt columns/lintel with gold capitals, cyan glyph inlay, hanging vines), `DiscoBall` (32×20 mirror ball with 1024×512 tilted-facet normal map), `DiscoTileA`/`B` (beveled 3D obsidian club glass tiles with 512px LED circuit PBR), `TrackCurb`, `EqBar`.
- **Obstacles & FX:** `ObsLow` (carved jungle bass-drum log), `ObsHigh` (Mayan laser-vine slide gate), `ObsFull` (dual-woofer Mayan bass monolith speaker tower), `ObsBoost` (faceted golden crystal + twin gyro rings), `GutsSausage`/`GutsCoil`/`GutsChunk`/`GutsBun`.
