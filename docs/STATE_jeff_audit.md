# STATE jeff model audit (user 2026-12-25: "Do a full audit of Jeff's 3d model")
Audit, then user: "Do 1-8" -> all eight fixed (polish.py + pillar.gd), checked in viewer renders; boss and pillar levels load with 0 errors. Not watched in a played level or on the phone. Numbers: `python3 tools/boss_jeff/v2/audit.py godot/hula/art/jeff_boss.glb OUTDIR`.
Model: 99,112 tris, 92 joints, 9 surfaces, 57 clips, 23.5 MB, 12 textures. No unweighted verts, weights sum to 1, UVs in 0-1, looping clips close.
Found (seen in a model viewer in Godot, not in a level run):
1. pillar.gd never hides Jeff_stain/Jeff_drool at shape 0 -> dark spike between his legs in pillar dances (boss.gd hides them). One-line fix.
2. Corset through the back of the cape: duo_punch, groin_hit, knockout; thin slivers at idle. boss.gd springs the cape, so check in the level.
3. Open mouth (jaw 13 deg): teeth read as fangs.
4. Skin through the top of the neckerchief.  5. Corset top edge jagged at the armpit with an arm up.
6. Neck ledge and hat brim through glasses in hit clips.  7. Tone seams on hands/arms.  8. Drool is a white rod, blush two flat ovals.
Smaller: pinecone goatee, slab-like front hair, cape through floor (spin 47 cm, defeat 20), toes dip up to 10 cm (disco).
Not done: phone speed test; the explicit two-person moves not looked at by eye.
## Fix results (2026-12-25)
Confirmed: 1 pillar probe shows stain/drool visible=false. 2-8 before/after renders. Face shapes look unchanged.
Causes worth knowing: the neckerchief's front columns had been built inside the neck (raycast fell through a body/head gap);
the throat's back wall uses lip/skin texels; morph targets are SPARSE accessors (copying a face vertex means growing them too).
Left: small crease in the deepest armpit fold; "smaller" items above not requested.
Ruled out: cape torso-follow limited by per-vertex distance (edge flap in duo_makeout) or by row distance (shelf in hit poses).
Next: push to godot only with the user's go-ahead.
