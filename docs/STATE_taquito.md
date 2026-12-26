# STATE El-Taquito Hombre (user 2026-12-26: "Make a 3d model similar in rig to Jeff"; then "Not with Jeff's moves. Just rigged and modeled in a similar fashion")
No earlier model of him exists on any GitHub branch or in the Brin repo (searched taquito/toquito/hombre). Built new from the user's drawing: `tools/taquito/` (README there), model `tools/taquito/taquito.glb`.
Confirmed: imports in Godot 4.6; poses (arms up/down, squat, bend, fist, point) and face shapes looked at in renders; weights sum to 1, no shape turns a face over.
Not done: not in the game, no animations, not run on a phone; 134k triangles against Jeff's 99k.
Open for the user: what he is in the game (enemy/boss/friend); belt item is a closed pouch that also reads as a holster.

## Backup dancer in the Jeff pillar song (user, 2026-12-26: "Make him a backup dancer in the Jeff pillar song. Reduce him to 30k triangles")
- DONE: `lod.py` simplifies the full model part by part (29,812 tris, 1024 px, 4.5 MB, about 1 mm off) -> `godot/hula/art/pillar_taquito.glb`. Slot 1: next to Jeff, a step behind, opposite the goofy one; he took a generic camp dancer's place.
- `pillar_taquito.gd`: crew moves (pillar_moves.gd) solved for his proportions; hands kept off body, face and brim; springs on vest, tail, moustache, hat, bow, pouch; blinks, eyes, GO GO GO mouth. Own-colour glow .34 because the violet light eats yellow.
- Checked: 12 moves (planted feet slide < 1 mm per frame, hands no faster than the move), cutscene 24-148 s, outro, fight bot wins, no script errors. Not run on a phone.
- Next: push on the user's go-ahead.
