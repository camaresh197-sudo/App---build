# STATE: Wacky Chili Dog Guy, v4 rebuild to the user's sheet (user, 2026-12-23: "Improve on the chili 3d blender. This is what he should look like")
- DONE: everything rebuilt except the rig, the face shapes and the animation maths. README in `tools/pillar_dancers/chili_dog_guy/` describes it.
- The sheet's labels: thin fur coat, even smaller pistol in chest pocket (coloured like a chili dog), 3x chest phone pouches, Pretendo Bitch 2 fanny pack, hole in left shoe with toes poking out, small pistol in front pocket, endless chili dogs; back view: sling pouch, elbow patches.
- Another agent on the same account made v1-v3 and committed the v3 GLB (3d800f34) to `godot/hula/art/`; fetch before pushing. No level uses him yet.
- Facts: W379 in docs/findings/WREN.md.
- Face pass 2 (user, 2026-12-23, "Do another pass of his face", from a reference photo they sent; the photo is not in the repo): narrower jaw, straight low brows, calmer eyes, slighter smile, finer hair, soft stubble. All in `shape.py`, `head.py`, `tex.py head()`.
- The game has v4 with the FIRST face (4d6c55ae); the new face goes in on the user's go-ahead.
- Next: user feedback; then use him in a level.
