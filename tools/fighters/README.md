# Cam (working name): man + cat fighter

One fighter, one rig (`DuoRig`, 129 bones), 101.6k triangles (man 70.6k, cat 31k). Saved build: `Cam.blend` (textures packed), opens in his A-pose (= the rest pose).
Clips: `idle walk run squat jump fall land hop meow talk` (`hop` = whole jump with its height; `meow`/`talk` = idle with her calling / him speaking).

- Faces: man has blinks, winks, brows, mouth shapes (`v_*`, `jawOpen`, `smile` ...) on Head, Skin, Teeth_lower, Lashes, Brows, EyeCorner, Eyes; cat has `jawOpen`, `blink_L`, `blink_R` on Cat_head, Cat_fur, Cat_whiskers, Cat_eyes. Gaze = bones `eye_l/r`, `cat_eye_l/r`.
- Every clip holds three slots: `DuoRig`, `man face`, `cat face`. `faces.play("idle")` (in `duo/faces.py`) sets all; `faces.play(None)` = A-pose.
- Walk (from the referee clip) 0.70 s at 2.14 m/s, run (from the skipping-kid clip) 0.80 s at 3.33 m/s; the poses are in `duo/man_gait.py`, hers in `duo/cat_gait.py` (she trots beside the walk).
- Not in the game yet. No attacks.
- Scripts are in `duo/`. The dense 930k build that the light one is made from is in git history: `git show 76c6a1ff:tools/fighters/Cam.blend > Cam_full.blend`.
  1. `blender -b Cam_full.blend --python lite_photo.py -- PHOTOS part parts` (pictures of her coat from all sides; about 10 minutes)
  2. `LITE_PHOTOS=PHOTOS blender -b Cam_full.blend --python lite.py -- OUT.blend` (slims, then `apose.py` and `faces.py`)
  3. `blender -b OUT.blend -P clips.py -- OUT2.blend walk run` (the dense build still has his older walk and run)
  4. `blender -b OUT2.blend -P clip_check.py -- --fix=OUT3.blend walk run idle squat jump land fall hop` (hands out of his legs; without `--fix` it only reports)
  Older: `geo.py`, `tex.py` (man), `pair.py` (join), `clips.py` (bake), `posture.py` (head back), `film.py` (preview). Building the dense one from scratch needs pictures that are not in the repo.
