# STATE jeff v3 (user 2026-12-22: "Make Jeff 100k tris and make his animations way smoother. Same treatment as Patrick")
Confirmed
- Why he looked stiff: hands jump ~2 m in 4-5 frames, then sit at 0.0 cm/frame for 4-10 frames; several clips teleport a hand 80-110 cm in ONE frame.
- `tools/boss_jeff/v2/fluid.py` (RIG = 070793ca glb -> /tmp/pw/jeff/rig2.glb) eases that and adds 29 bones (63 -> 92). Never name a bone `butt.L` on Jeff: boss.gd reads it for "spread".
- boss.gd springs hat + cape.0-2 itself; do not bake more swing there.
Next: geometry to ~100k (geo.py, build_parts.py), weights for the new bones, paint, export with rig2.glb, renders, push only on go-ahead (Patrick's 2 commits are waiting too).
- 2026-12-22 user: "Why did his glasses go back to hearts? It's supposed to be butt cheeks" -> fixed (build_parts butt2, tex lens). Godot keeps old extracted PNGs: run teximg.py GLB jeff_boss w before import.
- DONE 2026-12-22: 99,121 tris, 92 bones, butt shades back, thinner tattoo outline, clips eased, cubic interpolation at load; boss + pillar renders 0 script errors; 13.8 MB textures; software-renderer 43 ms/frame (60k version 22-29, original ~69). Not pushed.
