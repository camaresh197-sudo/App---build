# Cam (working name): man + cat fighter

One fighter, one rig (`DuoRig`, 129 bones), 101.6k triangles (man 70.6k, cat 31k). Saved build: `Cam.blend` (textures packed), opens in his A-pose (= the rest pose).
Clips: `idle walk run squat jump fall land hop meow talk` (`hop` = whole jump with its height; `meow`/`talk` = idle with her calling / him speaking).

- Faces: man has blinks, winks, brows, mouth shapes (`v_*`, `jawOpen`, `smile` ...) on Head, Skin, Teeth_lower, Lashes, Brows, EyeCorner, Eyes; cat has `jawOpen`, `blink_L`, `blink_R` on Cat_head, Cat_fur, Cat_whiskers, Cat_eyes. Gaze = bones `eye_l/r`, `cat_eye_l/r`.
- Every clip holds three slots: `DuoRig`, `man face`, `cat face`. `faces.play("idle")` (in `duo/faces.py`) sets all; `faces.play(None)` = A-pose.
- Not in the game yet. No attacks.
- Scripts are in `duo/`. The dense 930k build that the light one is made from is in git history: `git show 76c6a1ff:tools/fighters/Cam.blend > Cam_full.blend`.
  1. `blender -b Cam_full.blend --python lite_photo.py -- PHOTOS part parts` (pictures of her coat from all sides; about 10 minutes)
  2. `LITE_PHOTOS=PHOTOS blender -b Cam_full.blend --python lite.py -- OUT.blend` (slims, then `apose.py` and `faces.py`)
  Older: `geo.py`, `tex.py` (man), `pair.py` (join), `clips.py` (bake), `posture.py` (head back), `film.py` (preview). Building the dense one from scratch needs pictures that are not in the repo.
