# STATE: Jake platform fight (level a2_4b "JAKE'S SECOND HELPING")
- User, 2026-12-25, verbatim: "A smash bros like clone after Jake dies. He puts away his chili dogs, puts a visor on so he can use prendendo bitch 2 in front of his eyes and then he punches you while holding onto the pretendo bitch 2 controllers in his hands. Sometimes he shoots you with the guns. Joystick range smash attacks, jump, dodge button, power up button. Full animations for both Jake and the hero and full Xbox one controller and customizable control scheme"
- User, later: "Make it a new level after the chili dogs level. No music for now". So: own map node, sound effects only.
- No names, art or sound of any real game or console.

## Files (godot/hula)
- `scripts/fight/`: `level` (interface as jake_level, hits, bullets, KO, HUD, camera, endings), `body` (fighter states, 60 Hz), `moves_hero`/`moves_jake` (clips and hit data), `anim` (43-channel poses), `rig_hero`/`rig_jake`, `brain` (Jake), `pad` (bindings), `pad_ui` (CONTROLS screen), `touch_art`, `arena`, `fx`, `cut` (intro, skippable), `qa` (tests).
- `art/fight/jake_fight_kit.glb` from `tools/jake_fight/build_kit.py`; `audio/fight/*.ogg` from `tools/jake_fight/build_sfx.py OUTDIR`.
- Wiring: `main.gd` (`controls`, `nd.has("fight")`, `--jakefight`), `map.gd`, `menu.gd` (CONTROLS in settings), `data_map.json`.

## Rules
- 3 lives each; stars = lives left. Smash reach = how far the stick is pushed (touch: how far you drag off SMASH); holding charges.
- Jake's level is `.30 + .16 * lives lost` (+.10 powered up).

## Tests: `godot ... -- OUTDIR 0 fight MODE` (shotter.gd to qa.gd)
- `play` scripted pad/touch/rebinding checks (all pass), `sim N` computer against computer (env HLV = hero level, SEED), `ends` (env LOSE=1), `ui`, `cut "t1,t2"`, `set`, `clip FROM TO SEED STEP`, `perf`.
- 2026-12-25: hero bot .15 won 1 of 3, .35 won 3 of 4, .6 won 3 of 4; 97 to 218 s. 182 draws, 299k triangles + 245k shadow, about 3 ms of script per tick in the cloud container. NOT measured on a phone; not tried with a real controller.
