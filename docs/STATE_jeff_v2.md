# STATE jeff v2 (user 2026-12-21: "Completely rework Jeff's 3d model. Add lots of detail, but don't make it so he lags the game or anything")
DONE, pushed 2026-12-22 as 070793ca. Superseded by STATE_jeff_v3.md. Code and build steps: `tools/boss_jeff/v2/README.md`.
- 215,818 -> 60,078 tris; 38 -> 9 surfaces; GLB 22 -> 15.6 MB; textures 14 MB in VRAM; 57 clips, 63 joints and shape names unchanged.
- Software renderer, Jeff alone, uncompressed textures: 68.6 -> 25.8 ms/frame.
- Rendered with 0 SCRIPT ERROR: boss 8-150 s, pillar 24-62 s and 150-200 s. NOT checked: a real phone/GPU, pillar top duel, pillar 62-150 s.
- White beads on his lip in the boss level are boss.gd's `_lipdrop_build`, not a model fault.
