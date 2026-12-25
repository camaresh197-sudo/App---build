# STATE: Jake platform fight (level a2_4b "JAKE'S SECOND HELPING")
- User, 2026-12-25, verbatim: "A smash bros like clone after Jake dies. He puts away his chili dogs, puts a visor on so he can use prendendo bitch 2 in front of his eyes and then he punches you while holding onto the pretendo bitch 2 controllers in his hands. Sometimes he shoots you with the guns. Joystick range smash attacks, jump, dodge button, power up button. Full animations for both Jake and the hero and full Xbox one controller and customizable control scheme"
- User, later: "Make it a new level after the chili dogs level. No music for now". So: own map node, sound effects only.
- No names, art or sound of any real game or console.

## Files (godot/hula)
- `scripts/fight/`: `level` (interface as jake_level, hits, bullets, KO, HUD, camera, endings), `body` (fighter states, 60 Hz), `moves_hero`/`moves_jake` (clips and hit data), `anim` (43-channel poses), `rig_hero`/`rig_jake`, `brain` (Jake), `pad` (bindings), `pad_ui` (CONTROLS screen), `touch_art`, `arena`, `fx`, `puke` (the hero's special), `cut` (intro, skippable), `qa` (tests).
- `art/fight/jake_fight_kit.glb` from `tools/jake_fight/build_kit.py`; `audio/fight/*.ogg` from `tools/jake_fight/build_sfx.py OUTDIR`.
- Wiring: `main.gd` (`controls`, `nd.has("fight")`, `--jakefight`), `map.gd`, `menu.gd` (CONTROLS in settings), `data_map.json`.

## Rules
- Controls (user, 2026-12-25): "Over a is a smash attack. Y and b are jump. X is a special attack. Also, running is a double tap and you walk without it". Read as: A attack, stick over + A = smash (holding A alone also winds one up). RT/LT dodge, RB/LB power.
- User, 2026-12-25: "B should changed to a parry. A parry can be used at any time and can animation cancel". B (key O, PARRY button on touch) cancels anything but death, respawn and the ledge: 12 frames that turn a hit or shot back and stagger Jake, 34 frames before the next after a miss. Y alone jumps. Saved pad schemes before `v` 3 are reset. Touch: drag off HIT = smash. Saved schemes from before (`v` < 2) are reset.
- "The heros special attack should be a puke": X stream (hold = longer, stick aims), side X glob, up X puke jet (his way back to the stage), down X puddle that Jake slips on. Jake's X: guns, flying fist, lariat, belly flop.
- User, 2026-12-25: "The straps should be around his wrists. He should be gripping the controllers in his hands. Not them floating" (rig_jake `_grip`, `_strap`) and "the screen eyes should look like poke balls. Full eye expressions. The system also looks like it's turned off from Jake's perspective" (15 faces in a 4x4 atlas from build_kit.py, mapped in level.gd; console screen and visor inside show the lit game, with a glow).
- After rebuilding the kit glb, delete the extracted `art/fight/jake_fight_kit_*.png` and `.godot/imported/jake_fight_kit*` and re-import, or the old pictures stay in use.
- User, 2026-12-25: "Jake should have the same amount of actions as the hero" / "Not the same moveset. Just the same amount" / "So they follow the same purpose". 20 each, paired by job: parry = his "rage quit" (slam, `L.blast`, out of anything, 420-frame wait), puddle = his dropped ball item (trap, `L.drop_item`), puke = guns, glob = flying fist, up = up. qa `play` counts them.
- User, 2026-12-25: "Walking shouldn't just be a slowed down running". Hero swaggers (thumbs in belt), Jake shuffles hunched over his controllers; hero top walk now about 3.4 m/s. Later: "Running is activated by double tapping the stick. Variable walking based on how much of the stick you hold": walk speed follows the stick from `WALK_AT` .08 (qa: 0.8, 1.8, 2.8, 3.4 m/s at 30, 55, 80, 100%); run only by double tap. The walk's playback divisor in body.gd (2.5 / 1.9) matches the stride.
- Knock-out lines (user, 2026-12-25: "a little bit further in each direction"): x +-18.5, top 17.5, bottom -11.5 (`BLAST` in level.gd; the camera limits in `_camera` go with it). Check with qa mode `edge`.
- 3 lives each; stars = lives left. Smash reach = how far the stick is pushed (touch: how far you drag off HIT); holding charges.
- Jake's level is `.30 + .16 * lives lost`, his damage x .86 (eased once to .20 and .78; the user, 2026-12-25: "I didn't find him too hard", so put back; then hero bots of .3 to .6 won 7 of 9) (+.10 powered up).

## Tests: `godot ... -- OUTDIR 0 fight MODE` (shotter.gd to qa.gd)
- `play` scripted pad/touch/rebinding checks (all pass), `sim N` computer against computer (env HLV = hero level, SEED), `ends` (env LOSE=1), `ui`, `cut "t1,t2"`, `set`, `clip FROM TO SEED STEP`, `perf`.
- 2026-12-25, with Jake eased: hero bots of .2 to .6 won 14 of 17, mostly on the last life; 82 to 232 s. `play` 56 checks pass. `spec` (env Q=puke|glob|rise|puddle) shows the specials. 182 draws, 299k triangles + 245k shadow, about 3 ms of script per tick in the cloud container. NOT measured on a phone; not tried with a real controller.
