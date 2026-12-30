# STATE autori smash (El Charro as a fight-level fighter)

## Confirmed
- El Charro model + rig done: `preview/el_charro_model/el_charro.glb` (18.8 MB rigged copy, 1.80 m, 56 joints, 134,583 tris, 2 materials `photo_skin` body + `photo_skin.001` head, 6 embedded textures).
- One-command build: `python tools\quickrig\make_fighter.py <model> <key> --game <hula> [--display NAME] [--landmarks F] [--fight-scale S] [--force]` runs Blender quickrig + install + Godot import + material probe + dye.py patch + 10 dyed skins + lobby portrait + final import. Rebuilt autori end-to-end in 170 s with face pass (`E:\autori_work\make_fighter_face.log`).
- El Charro invocation: `preview\el_charro_model\el_charro.glb autori --display "AUTORI SMASH" --fight-scale 1.8 --landmarks preview\el_charro_model\rig\el_charro_landmarks_src.json --game E:\wt_autori_push\godot\hula --out-dir E:\autori_work\build3 --force`.
- In worktree `E:\wt_autori_push` (branch `wt_autori_push`, from `origin/godot`): `tools/quickrig/face.py` (new) + `tools/quickrig/quickrig.py` wiring + regenerated `godot/hula/art/autori.glb` (27.2 MB, 5 surfaces: photo_skin, photo_skin.001, mouth_inner, mouth_tongue, mouth_teeth, 28 blend shapes), `art/fight/portraits/autori.png`, `scripts/fight/rig_glb.gd` idle blink in `dress()`. `rig_autori.gd`, `moves_autori.gd`, `frames_autori.tres`, `attacks/autori/*`, `roster.gd`, skins unchanged by rebuild.
- Face pass (`face.py`, invoked in `quickrig.py` after `weights.finalize_all` and before validation): bisects lip seam in head skin, adds 25x11 mouth cavity grid + upper teeth strip + tongue, Jaw bone weights (with lip-corner anchor so corners stay with cheek), 28 blendshapes filtered to the names `rig_glb.gd` FACES uses (blink_L/R, eyeSquint/Wide Left/Right, smile, grin, wide, pout, jawOpen, v_AA, v_OH, mouthSmile/Frown, brows, noseSneer, cheekSquint, angry, sass_brow). Eye patch sized to painted eyes (0.28/0.18 eye_x), eye z landmark updated to 0.856 in `preview/el_charro_model/rig/el_charro_landmarks_src.json` (backup in `%TEMP%\opencode\el_charro_landmarks_src_v1.json`).
- Verification: quickrig validation ok (0 unweighted/bad_sum, max 4 inf, 37 bones); fight glb ok; Godot probe on `res://art/autori.glb` via `rig_autori.gd`: 56 bones, jaw idx 9, eye.L/R 7/8, head mesh 28 shapes, face("yell") jaw 0.32 + jawOpen/v_AA applied; 10 in-engine face shots (`E:\autori_work\godot_faces\sheet_godot_faces.png`) + idle blink (`dress()` with clock 3.35 -> blink_L/R) + side jaw open verified; smoke test rc=0 no SCRIPT ERROR.
- Earlier full game install verified (lobby flow 7/7 PASS, 56 bones, 80 clips draw, 19 attack moves fire, skin override swap, party QA unchanged); this was on the pre-face GLB.

## Next
- Commit in `E:\wt_autori_push` (done/pending user go-ahead to push `wt_autori_push:godot`).
- Moveset is still Jeff's clone (no El Charro-specific moves authored); portrait uses default framing (`framing` map in qa.gd has no autori entry).

## Paths/numbers
- landmarks: `preview/el_charro_model/rig/el_charro_landmarks_src.json`; build out `E:\autori_work\build3`; face renders `E:\autori_work\godot_faces`; Godot binary `C:\Users\Camden\Documents\Default Project\sandbox\godot\Godot_v4.6.3-stable_win64_console.exe`; Blender `...\sandbox\blender\blender-5.2.4-windows-x64\blender.exe`.
