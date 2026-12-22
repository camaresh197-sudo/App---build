# STATE patrick v2 (user 2026-12-22: "Rebuild patricks 3d model to add a of detail without adding performance slowdowns")
Old: 148,406 tris, 20 surfaces, one 460 KB texture, 90 joints, 39 clips, 47 face shapes + teethDown, tongueOut. No clothes textures, no neck.
Code: `tools/boss_starfish/v2/` (geo -> paint -> export -> `boss_jeff/v2/splice.py`). Star head, shapes, lids, teeth come from the old GLB; body is MakeHuman CC0.
User 2026-12-22, second round: no pride flags on him; go to 100k tris with more detail; "make his bone rig more fluid with the dance moves he currently has".
Done, committed, waiting for push go-ahead: 99,744 tris, 3 surfaces, 100 joints, 12 MB compressed textures. Alone on the software renderer 56.2 (original) -> 41.5 ms/frame; the 51k version was about half the original.
Checked: boss 8-145 s, 0 SCRIPT ERROR; feet and TOUCH wrists within 10 mm of the old clips. Not checked: real phone.
`patrick_patrick_shirt_paper.png` (old model's texture) is probably unused now; left in place.
`patrick_undead.glb` (pillar dancer) is a separate decimated copy of the OLD model; not touched.
