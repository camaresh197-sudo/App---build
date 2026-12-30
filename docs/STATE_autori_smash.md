# STATE autori smash (El Charro as a fight-level fighter)

## Confirmed
- El Charro model + rig done: `preview/el_charro_model/el_charro.glb` (18.8 MB rigged copy in `preview/autori_smash/rig/autori_rigged.glb`, 1.80 m, 56 joints, 134,583 tris, 2 materials `photo_skin` body + `photo_skin.001` head, 6 embedded textures).
- One-command build (new, 2026-12-30): `python tools\quickrig\make_fighter.py <model> <key> --game <hula> [--display NAME] [--landmarks F] [--fight-scale S] [--force]` runs Blender quickrig + install + Godot import + material probe + dye.py patch + 10 dyed skins + lobby portrait + final import. Rebuilt autori end-to-end in 134 s (`make_autori3.log`).
- El Charro invocation: `preview\el_charro_model\el_charro.glb autori --display "AUTORI SMASH" --fight-scale 1.8 --landmarks preview\el_charro_model\rig\el_charro_landmarks_src.json --game %TEMP%\opencode\fight_wt\godot\hula --out-dir preview\autori_smash\rig --force`.
- In fight_wt/godot/hula (uncommitted): art/autori.glb (+ Godot-extracted pngs), art/fight/portraits/autori.png (320px, lobby tile shows it), art/fight/skins/autori_photo_skin{,_001}_1..5.webp (dye hue 350..14, sat .5; skin 1 blue, 2 green, 3 purple, 4 red, 5 gold), rig_autori.gd (DYED + outfit() -> Roster.dye), moves_autori.gd (Jeff clone), frames_autori.tres, attacks/autori/* (34 tres), roster.gd entry name "AUTORI SMASH", tools/jake_fight/dye.py 2 autori jobs.
- Verified in game: lobby flow test (pick via lobby -> practice vs Jake) 7/7 PASS: 56 bones, 80 clips draw, 19 attack moves fire, 30 s bot fight states idle/dash/run/walk/attack/grab. Skin override check: outfit(1..5) swaps both surfaces to the dyed webps. Party QA unchanged from baseline (63 PASS / 1 pre-existing FAIL, also fails without autori). qa.gd test edits reverted; fight_wt changes uncommitted.

## Next
- Commit/push when the user gives the go-ahead (fight_wt is detached at origin/godot e301d028).
- Moveset is Jeff's clone (El Charro-specific moves were never authored); portrait uses default framing.

## Paths/numbers
- landmarks: `preview/el_charro_model/rig/el_charro_landmarks_src.json`; fight output `preview/autori_smash/rig`; Godot binary `sandbox/godot/Godot_v4.6.3-stable_win64_console.exe`.
