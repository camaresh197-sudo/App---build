# Cam (working name): man + cat fighter

One fighter, one rig (`DuoRig`, 129 bones). Saved build: `Cam.blend` (textures packed), with the clips
`idle walk run squat jump fall land hop` (`hop` = whole jump with its height).

- Not in the game yet: about 930k triangles, needs slimming first; eye iris material still needs a glTF-friendly form.
- No attacks, no openable cat mouth, no moving cat lids.
- Scripts are in `duo/`: `geo.py`, `tex.py` (man), `pair.py` (join), `clips.py` (bake), `film.py` (preview), `posture.py` (head back; already applied to `Cam.blend`).
  Rebuilding from scratch also needs the reference pictures and intermediate data, which are not in the repo;
  work from `Cam.blend`.
