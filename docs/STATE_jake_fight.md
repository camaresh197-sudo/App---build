# STATE: Jake platform fight (level a2_4b "JAKE'S SECOND HELPING")
- User, 2026-12-25, verbatim: "A smash bros like clone after Jake dies. He puts away his chili dogs, puts a visor on so he can use prendendo bitch 2 in front of his eyes and then he punches you while holding onto the pretendo bitch 2 controllers in his hands. Sometimes he shoots you with the guns. Joystick range smash attacks, jump, dodge button, power up button. Full animations for both Jake and the hero and full Xbox one controller and customizable control scheme"
- User, later: "Make it a new level after the chili dogs level. No music for now". So: own map node, sound effects only.
- No names, art or sound of any real game or console.

## Files (godot/hula)
- `scripts/fight/`: `level` (interface as jake_level, hits, bullets, KO, HUD, camera, endings), `body` (fighter states, 60 Hz), `moves_hero`/`moves_jake` (clips and hit data), `anim` (43-channel poses), `rig_hero`/`rig_jake`, `brain` (Jake), `pad` (bindings), `pad_ui` (CONTROLS screen), `touch_art`, `arena`, `fx`, `puke` (the hero's special), `cut` (intro, skippable), `lobby` (who plays), `roster` (every fighter), `qa` (tests).
- `art/fight/jake_fight_kit.glb` from `tools/jake_fight/build_kit.py`; `audio/fight/*.ogg` from `tools/jake_fight/build_sfx.py OUTDIR`.
- Wiring: `main.gd` (`controls`, `nd.has("fight")`, `--jakefight`), `map.gd`, `menu.gd` (CONTROLS in settings), `data_map.json`.

## Rules
- Controls (user, 2026-12-25): "Over a is a smash attack. Y and b are jump. X is a special attack. Also, running is a double tap and you walk without it". Read as: A attack, stick over + A = smash (holding A alone also winds one up). RT/LT dodge, RB/LB power.
- User, 2026-12-25: "B should changed to a parry. A parry can be used at any time and can animation cancel". B (key O, PARRY button on touch) cancels anything but death, respawn and the ledge: 12 frames that turn a hit or shot back and stagger Jake, 34 frames before the next after a miss. Y alone jumps. Saved pad schemes before `v` 3 are reset. Touch: drag off HIT = smash. Saved schemes from before (`v` < 2) are reset.
- "The heros special attack should be a puke": X stream (hold = longer, stick aims), side X glob, up X puke jet (his way back to the stage), down X puddle that Jake slips on. Jake's X: guns, flying fist, lariat, belly flop.
- User, 2026-12-25: "The straps should be around his wrists. He should be gripping the controllers in his hands. Not them floating" (rig_jake `_grip`, `_strap`) and "the screen eyes should look like poke balls. Full eye expressions. The system also looks like it's turned off from Jake's perspective" (15 faces in a 4x4 atlas from build_kit.py, mapped in level.gd; console screen and visor inside show the lit game, with a glow).
- After rebuilding the kit glb, delete the extracted `art/fight/jake_fight_kit_*.png` and `.godot/imported/jake_fight_kit*` and re-import, or the old pictures stay in use.
- User, 2026-12-25: "Jake should have the same amount of actions as the hero" / "Not the same moveset. Just the same amount" / "So they follow the same purpose". 20 each, paired by job: parry = his "rage quit" (slam, `L.blast`, out of anything, 420-frame wait), puddle = his dropped ball item (trap, `L.drop_item`), puke = guns, glob = flying fist, up = up. qa `play` counts them.
- User, 2026-12-25: "Walking shouldn't just be a slowed down running". Hero swaggers (thumbs in belt), Jake shuffles hunched over his controllers; hero top walk now about 3.4 m/s. Later: "Running is activated by double tapping the stick. Variable walking based on how much of the stick you hold": walk speed follows the stick from `WALK_AT` .08 (qa: 0.8, 1.8, 2.8, 3.4 m/s at 30, 55, 80, 100%); run only by double tap. The walk's playback divisor in fighter.gd (2.5 / 1.9) matches the stride.
## User requests of 2026-12-25 (after build 51858265139), verbatim
1. "Hitting the stick fast should make you run. Dodge only makes you invincible for 6 frames. Add half a second cooldown on dodge. You can't animation cancel a dodge. Shield should come out faster. You get killed while still on the screen. You should be about eight character lengths past the screen before it kills you in each direction. Hitboxes are kind of messed up. Sometimes attacks would go through the Jake. Add in tilt attacks. Getting hit while in the air resets the up special."
2. "Hitstun & DI (Directional Influence): Lock the player out of actions during hitstun based on knockback strength, and allow slight angle adjustments based on stick input at the moment of impact."
3. "Merge all the assets into these 1. Core Architecture & File Structure: fighter.tscn / fighter.gd (CharacterBody2D or 3D on a 2.5D plane, movement variables, damage percentage, stock count); state_machine.gd (FSM: Idle, Run, Jump, Fall, Attack, Hitstun, LedgeGrab; individual state scripts with a clear base class); hitbox.gd & hurtbox.gd (separate Area2D/Area3D; hitboxes hold damage, base knockback, knockback growth, launch angle; hurtboxes detect and pass to the fighter's damage calculator); camera_rig.gd (tracks the bounding box of all active fighters, zooms smoothly by distance)."
4. "Hitboxes & Frame Data: Use Godot's AnimationPlayer to keyframe when Hitbox collision shapes turn on and off, and to trigger state transitions (e.g., returning to Idle when an attack ends)."
5. "Define Signal Contracts First: ... establish global or parent signals (e.g., signal hit_landed(attacker, defender, attack_data) and signal fighter_ko(player_index)). Use Resource Files (.tres) for Moves: ... create a custom AttackData resource script. You can then easily tweak knockback, damage, and angles in the Inspector without touching code."
- AnimationPlayer (tested): key `disabled` with UPDATE_CONTINUOUS + INTERPOLATION_NEAREST and seek to (frame+.5)/60; UPDATE_DISCRETE is wrong when seeking backwards. Gameplay commit 5d33ab6f is the "before" for the restructure.
- DONE, restructure: `fighter.tscn` + `fighter.gd` (was fighter.gd), `state_machine.gd` + `states/*.gd`, `hitbox.gd`, `hurtbox.gd`, `camera_rig.gd`, `attack_data.gd` + `attacks/<who>/*.tres`, `frames_hero/jake.tres` (AnimationPlayer), signals `hit_landed` / `fighter_ko` on level.gd, guide docs/FIGHT_MOVES.md. Checked: qa `play` 87/0; seeded sims (`SEED`, `HLV`, mode `sim`) match the pre-restructure ones; third fight of a process can still wobble run to run (rig head motion on the wall clock).
- Plan: finish 1-2 and commit; then 3-4 as a pure restructure, checked by identical seeded sims and qa `play`.
- Parry no longer works in hitstun (request 2 overrides the earlier "at any time" there); tell the user.

- User, 2026-12-26, verbatim: "When Jake takes the last bite before he puts on his headset he bites his hand rather than the chili dog. Also, the pretendo bitch 2 and accessories are in that pouch. Not from thin air. Have him open the pouch, put on the head attachment, insert the console, then pull off the controllers". DONE in `cut.gd` / `rig_jake.gd` (`bag`, `carry`, `wear`, `ins`, `flap`); intro is 1.35 s longer (W393).

- User, 2026-12-26, on that: "He puts on the game system twice. The head straps are not the samec". Read as: the head straps are not the game system. The kit's `Visor` is now only straps and an empty bracket; `Console` carries the one screen (LED eyes outside, game inside) and stays visible on his head, with the pads on its sides.

- Knock-out lines: Melee Battlefield blast lines (side 155.6, top 200, bottom 108.8 units) scaled to our 17.2 m stage width (136.8 units): x +-19.56, top 25.15, bottom -13.68 (`BLAST` in level.gd; camera limits LO/HI +-11 / -3.5..9 in camera_rig.gd). Check with qa mode `edge`.
- 3 lives each; stars = lives left. Smash reach = how far the stick is pushed (touch: how far you drag off HIT); holding charges.
- Jake's level is `.30 + .16 * lives lost`, his damage x .86 (eased once to .20 and .78; the user, 2026-12-25: "I didn't find him too hard", so put back; then hero bots of .3 to .6 won 7 of 9) (+.10 powered up).

## Tests: `godot ... -- OUTDIR 0 fight MODE` (shotter.gd to qa.gd)
- `play` scripted pad/touch/rebinding checks (all pass), `sim N` computer against computer (env HLV = hero level, SEED), `ends` (env LOSE=1), `ui`, `cut "t1,t2"`, `set`, `clip FROM TO SEED STEP`, `perf`.
- 2026-12-25, with Jake eased: hero bots of .2 to .6 won 14 of 17, mostly on the last life; 82 to 232 s. `play` 56 checks pass. `spec` (env Q=puke|glob|rise|puddle) shows the specials. 182 draws, 299k triangles + 245k shadow, about 3 ms of script per tick in the cloud container. NOT measured on a phone; not tried with a real controller.

- User, 2026-12-27: "Right before the fight starts, Jake should do a quick neck crack. He puts one hand on the top of his head, the other on his chin. A quick motion and a popping sound". DONE in `cut.gd` (frames 858-902, replaced the old head tilts; own close camera; pads hang from the straps meanwhile; sfx `neck`).

## User request of 2026-12-26 (after the intro fixes), verbatim
"He shouldnt be able to shield through a jab. Remove parry. Holding shield and pressing a direction spot dodges in the direction you press. Rb should be a new grab button. You hold the character and throw them in the direction you press. You can do light punches instead of throwing, but they can break out of grabs if you hold them too long. How long that period is depends on how much damage they have. With more damage being harder to break out, but never anything very extreme. If you get knocked down, you can press a direction to do a short roll left or right, depending on what direction you press this roll can't roll you off edges. Make stage edges rounded so you can up special from the corner bottom to a ledge grab"

DONE 2026-12-26 (all of it):
- Jabs: `min_stun = 16` on jab1/jab2 .tres, so a landed string cannot be shielded out of (read as that; tell the user).
- Parry and Jake's counterpart "rage quit" removed (supersedes the parry lines above). B jumps; RB grabs; LB alone powers up. Saved pad bindings reset (`v` 5).
- Shield + a newly pressed direction: left/right side step (~1.2 m), down spot dodge, up a small air dodge. Stick + shield together still rolls.
- Grab (`states/grab.gd`, `attacks/<who>/pummel|throw*.tres`): goes through shields; A light punch; direction throws; breaks out after `clamp(60 + pct*.6, 60, 150)` frames, set at the catch. Jake's controllers hang by the straps while he holds.
- Knocked down + left/right: 1.5 m roll, stops at edges.
- Stage lower corners rounded (`ROUND` 1.5, `arena.gd` edge_x / curved); the up special catches the ledge on the way up.
- Checked: qa `play` 106/0, `edge` 4/0, `sim 3` uses grab/pummel/throw, stills with qa mode `grabs`. Not tried on a phone or controller.

User, 2026-12-26: "They are throwing each other through their heads", then "Clipping issues" (screenshots: the hero's arms through his sombrero on the up and back throws). DONE: nothing goes overhead any more; the back throw swings the held one round behind (`spin`/`depth`), up and down push from in front, the thrown one holds a set pose (`flung*`) instead of spinning. qa `fit` measures body-in-body and arms-in-hat on every throw (all clear); User then: "Fix the small grazes". DONE: rig_hero `_arm` steers his arms round the drawn hat every frame (3 cm gap), head grazes fixed key by key; `fit` lists nothing for either fighter.


User, 2026-12-26: "https://en.wikibooks.org/wiki/Super_Smash_Bros._Melee/Techniques/Advanced Implement all non character specific tech listed here in the game"
- Already there: short hop, SHFFL parts, DI, dash dance, fast fall, edge hogging (one per ledge), ground tech + roll, roll (stick + RT), air dodge/triangle jump, arms outside the hurtbox (disjoint).
- DONE (qa `tech` 19/19, `play` 106/106; docs/FIGHT_MOVES.md): wavedash slide (+ backwards onto the ledge), L-cancel, wall jump, wall/ceiling tech, dash cancel, fox trot, pivot ("DA dash"), jump-cancel grab vs slower dash grab, meteor cancel (Jake dair meteor, hero dair spike), phantom hit, powershield + reflect, item pick up/throw/catch (the trap ball). 
- Neoseeker and reddit links could not be fetched; user asked to paste the text.
- DONE (qa `tech` 40/40, `play` 106/106, 3 sim fights): user, "https://www.ssbwiki.com/Category:Techniques_(SSBM) Use all linked tech on this page" then "Ignore character specific ones". Table in FIGHT_MOVES.md; strategy/jargon entries need no code. Not phone tested. Not pushed.
- Left out as character-specific or not game tech: bftb, chain throws, DJC, Fox team, kidnapping, missile cancel, projectile sliding, sex kick, SH laser, SmashFest, life stealing (teams).

## Audit 2026-12-27 (user: "Do a full audit of the new action fighting gameplay"), nothing changed
- qa: tech, edge, fit, ends clean; play 102 pass / 4 FAIL, all from 83e001ce's intended-looking changes (A held no longer smashes; shield spot-dodge 3 safe frames; shield+left/right is a 3.2 m roll). Tests not updated.
- 9 bot fights: hero 8-1 (lv .3 2/3, .55 3/3, .85 3/3), Jake dealt less damage in every one; 118-207 s; every move of both got used.
- No jab/shield-cancel loop. 190 draws, 300k + 245k shadow tris. Kills from centre start at 40-80 % (smashes, no DI).
- DONE (user: "Make Jake harder and put the spot-dodge back at 6 frames"): Jake's level .65 + .15 per life lost (max 1.0), damage x 1.08 (was .30 + .16, x .86); SPOT_INV 6. 12 bot fights: hero 5, Jake 7. play 103 pass, 3 FAIL (the A-hold and shield-roll expectations). Next: push on the user's word.

## Second audit 2026-12-27 (user doubted "no errors"); all six FIXED the same day (below)
- Random-input fights (42, ~290k steps) on top of the scripted tests: no crash, nobody stuck, no soft lock.
- level.gd _hits: hero is tested first and take_hit ends Jake's move, so when both land on the same frame only the hero's counts.
- level.gd _step/_ko: after GAME! the winner's controls are dead; off stage he can fall out: life lost after the win (proved: 1 -> 0 lives, hp 0, still "win", 1 star).
- level.gd _dress: dead_t -= ceil(dt*60): respawn 1.15 s at a steady 60 Hz, 0.58 s when a frame is slightly longer or at 120 Hz.
- level.gd _bullets: `break` when a shot meets inv > 0 skips the rest of the list: later shots hang in the air meanwhile.
- fighter.gd _try_ledge: catches up to ~1.9 m away and puts him on the edge in one step: a visible jump.
- Bodies overlap: only pushed apart gently, on the same floor. Inside each other 2-5 s of every 120 s, never over 0.4 s, mostly attacks and tumbles.
- FIXED: _hits collects both sides (fighter.weigh) and deals after; no KO once phase is "end"; dead_t counts real time; bullets `continue`; ledge pull over 6 frames (ledge_grab REACH_T); bodies kept apart on floor and in the air (level BODY_W/BODY_H/THROUGH, _nudge): inside each other 0.1-0.5 s of 120 s.
- Tests: `fight glitch` (one check per fault, 11 pass), play 106 / tech 40 / fit 8 / edge 4 pass, stale A-hold and roll checks brought up to date. 12 bot fights: hero 7, Jake 5. 18 random-input fights clean. Next: push on the user's word.
- DONE (user: "Shield plus direction should do the directions dodge. You don't have to wait for the shield to come up"): stick already held left/right/up/down when the shield is pressed (also from a crouch) dodges on that frame. Next: push on the user's word.

## Grabs and smash charge, 2026-12-27
User: "Hands should be around the other characters waist when they have them grabbed, not floating. Grab up: the hero has one hand on their crotch and the other on their leg and flips them. should do one flip at 0% damage. More flips scaling up with damage. Forward throw: one hand hits their knee and the other pushes them away. Down throw: he slams their head into the ground. Also, on down smashes and up smashes, you see the character phasing in and out of the final animation. It should be a charge without going back and forth of you decide to charge"
- DONE, both fighters: `grips.gd` lays the hands on named places of the held body (waist, seat, leg, knee, chest, head, nape); the rigs' `grip` pulls the arm there; the held one is posed first (`_held_first`). Up throw: scoop, then 1 + pct/30 backflips (max 8) over the hitstun (`flips`, clip `flipped`). Forward: knee at frame 8, push at 16 (`shoved`). Down: head to the floor at 16 (`slammed`; launch angle 78 -> 66 so he bounces clear).
- Smash charge: the held frame wobbled +-.02 into the next key; it is one still pose now.
- Checked: `glitch` 21, `play` 115, `tech` 40, `fit` 8, pictures of every throw. Not on a phone. Next: push on the user's word (also holds "stick plus shield dodges at once").
- User: "Grabbing should bring the other character close to your body. Full extended arms don't make sense". DONE: the catch drags them in over 7 frames to .45 / .40 m (`GAP`, `_in`), the held one arches back (keeps the sombrero clear), elbows bent (107 / 116 deg); throws start from there and take them out to `OUT` first. `glitch` checks distance and elbows (23), `fit` 8.

## Air grabs, 2026-12-27
User: "Add in air grabs. With air grabs, you must immediately throw them in a direction or they will break out. You can't hold them in air grabs. If you air grab someone, it resets their up special. They must also also be in the air or you can't engage the grab"
- DONE: grab button in the air (`airgrab`); only takes someone off the ground (tumbling counts). Both hang 24 frames (`AIR_HOLD`): a new stick push throws at once, a stick already held from frame 7, else he breaks out. No punches. The CAUGHT one gets his up special back. Down throw sends him straight down (-78). A miss costs 30 frames, or 12 of landing. Jake does it too (brain `_air_hit`). `tech` 58.
- DONE (user: "Finish the hand clipping, then push"): hands out of the body. `grips.gd` body tubes + `push`, wrists that bend, fighters square to each other. Down throw rebuilt: he is turned about his head, which stays between the hands (Jake holds the near edge of the sombrero brim) down to the floor. `hands` 12/12 (nothing deeper than 2 cm, on the meshes), `fit` 8/8 (also: hands within .18 m of the head all through the slam).

## Air grab rules and speed transfer, 2026-12-27 (user's design list)
- Air grabs: go through air dodges (not respawn/other safe frames); the caught one's grab button within 8 frames of the catch breaks it (`AIR_BREAK`), no damage; both on one frame clank, apart, one air dodge back each; a miss = 30 frames, then 24 more without the double jump, 18 of landing lag; one air grab per airtime for the victim (`used.caught`, also after the bounce) so no loops.
- Air throws have their own data (`airthrowf/b/u/d.tres`): low base, high growth. Attacker free 13 frames after. Up gives him his double jump back; half his entry speed stays with him, .4 goes to the thrown one.
- Down throw within 2.6 m of a floor or platform = slam: bounces 1.6 m with 34 frames of stun, techable. Otherwise a meteor.
- Speed transfer (`momentum()`): sideways over 6 m/s passes .35, a fast fall .75 downward, rising over 12 m/s .2. Speed the move sets itself does not count, except the dash attack.
- `tech` 88. Jake breaks some grabs and slams or launches (brain.gd).

## Defence and mind games, 2026-12-27 (user's design notes, all in one evening)
- User: "Directional Hitstop Nudging (Reactive DI)", "Combo-Decay Gravity Scaling", "Tech-Roll Momentum Carry", "Universal Parry-Dash", "Startup Feint-Cancels", "Air-Dodge Vector Masking". DONE, table in FIGHT_MOVES.md, constants at the top of `fighter.gd` (NUDGE, JUGGLE*, TECH_KEEP*, PDASH*, FEINT, MASK).
- No parry button came back (user had it removed): the parry dash hangs on the powershield.
- Multi-hit = the move still has a higher hit id to come, or jab1/jab2; everything else keeps smash DI.
- Jake uses them (brain.gd). With them he had slipped to 8 wins of 27 against the .55 hero bot: he feinted too much. Now he feints smashes mostly at a raised shield, and grabs a shielding hero (.2 + .6 lv): 10 of 20.
- Checked: `tech` 126, `play` 115, `glitch` 23, `fit` 8, `hands` 12, `edge` 4 (edge and ends need xvfb: they take pictures). Not on a phone. Next: the user tries it on the phone.

## Dodge delay, edges, air grab poses, sounds, 2026-12-27
User: "Too much of a delay between when you can use the next shield dodge. Also, the edge of some attacks don't cause knockback for some reason. Air grabs should be a different animation similar to how a real air grab would be... The sound effects also are not to my liking. For example, it should sound like the hero is throwing up. Half the delay between control again after third normal attack jab too"; "Get rid of the arrows that point when you charge attack"
- `DODGE_CD` 30 -> 12 frames (user: "Make it ready again after 0.2"; replaces the half second above); a tap during those 12 still dodges as soon as they are over.
- Phantom hits removed (level.gd): any touch is a full hit.
- Third jab: free 11 frames after the hit ends (hero, was 22), 13 (Jake, was 25).
- The arrow of a held smash is gone.
- Air grab: own clips `airgrab/airhold/airheld/airthrow*/airflung*/airslam`; grips "collar"; `roll` turns a fighter about his middle. qa mode `airhands`.
- Sounds: mostly CC0 recordings now (`tools/jake_fight/cut_rec.py` -> `rec/` -> `build_sfx.py`, CREDITS.md). `name_2`, `name_3` = other takes, never the same twice running (`level.gd sfx`).

## Up to four players, 2026-12-27
User: "This will be up to four players. Allow multiple controller support". Asked who fights whom: "Both, chosen before the fight" (free-for-all or
together against Jake); which fighters: "More characters are being made right now"; push the dodge/grab/sound update first: "Wait" (all goes out together).
- User, 2026-12-27: "Yes, test level only, then push": the lobby and four players are on 2-1 `a2_0` JAKE'S SECOND HELPING (TEST) only (`level.test`), and every
  fight there ends back in the lobby. The real level `a2_4b` is one player against Jake. PRACTICE (first choice) is the old test stage.
- `lobby.gd`: the test level opens on it. Each controller that presses A takes the next of four places; keyboard and touch are one player
  between them. PRACTICE / ALL VS JAKE / FREE-FOR-ALL / TEAMS (LB RB), fighter (left right), team (up down), Y computer, X its fighter, B back. Everybody ready = go.
- `level.gd`: `fighters`, `pads`, `brains` instead of hero/jake; `foes(b)` is who he can hit (no friendly fire); `b.foe` is whoever is nearest, or the
  other one in a grab. `hero`/`jake` are the first and last fighter, for the story's intro and ending. One player against Jake is unchanged
  (same seeds give the same fights).
- Against Jake he gets one more life, 10% more weight and a sharper computer for each extra player. Nothing on the test level counts for the map.
- A pulled controller pauses the game; the next unused one to press a button takes the place over. All controllers share one button layout.
- `roster.gd` holds what used to be `who == "hero"` numbers. Colours: `tools/jake_fight/dye.py` -> `art/fight/skins/`.
- A crowd (3 or more): lighter meshes, fewer shadows, one pose per step, 1.35 instead of 1.65 picture scale on phones. NOT measured on a phone, no real controllers tried.
- Tests: qa `party` (add `pics` for pictures), `HOW=0|1|2 brawl N` (four computers in that mode), `cost`, `crowd`.

## Files (godot/hula)
- `scripts/fight/`: `level` (interface as jake_level, hits, bullets, KO, HUD, camera, endings), `body` (fighter states, 60 Hz), `moves_hero`/`moves_jake` (clips and hit data), `anim` (43-channel poses), `rig_hero`/`rig_jake`, `brain` (Jake), `pad` (bindings), `pad_ui` (CONTROLS screen), `touch_art`, `arena`, `fx`, `puke` (the hero's special), `cut` (intro, skippable), `lobby` (who plays), `roster` (every fighter), `qa` (tests).
- `art/fight/jake_fight_kit.glb` from `tools/jake_fight/build_kit.py`; `audio/fight/*.ogg` from `tools/jake_fight/build_sfx.py OUTDIR`.
- Wiring: `main.gd` (`controls`, `nd.has("fight")`, `--jakefight`), `map.gd`, `menu.gd` (CONTROLS in settings), `data_map.json`.

## Rules
- Controls (user, 2026-12-25): "Over a is a smash attack. Y and b are jump. X is a special attack. Also, running is a double tap and you walk without it". Read as: A attack, stick over + A = smash (holding A alone also winds one up). RT/LT dodge, RB/LB power.
- User, 2026-12-25: "B should changed to a parry. A parry can be used at any time and can animation cancel". B (key O, PARRY button on touch) cancels anything but death, respawn and the ledge: 12 frames that turn a hit or shot back and stagger Jake, 34 frames before the next after a miss. Y alone jumps. Saved pad schemes before `v` 3 are reset. Touch: drag off HIT = smash. Saved schemes from before (`v` < 2) are reset.
- "The heros special attack should be a puke": X stream (hold = longer, stick aims), side X glob, up X puke jet (his way back to the stage), down X puddle that Jake slips on. Jake's X: guns, flying fist, lariat, belly flop.
- User, 2026-12-25: "The straps should be around his wrists. He should be gripping the controllers in his hands. Not them floating" (rig_jake `_grip`, `_strap`) and "the screen eyes should look like poke balls. Full eye expressions. The system also looks like it's turned off from Jake's perspective" (15 faces in a 4x4 atlas from build_kit.py, mapped in level.gd; console screen and visor inside show the lit game, with a glow).
- After rebuilding the kit glb, delete the extracted `art/fight/jake_fight_kit_*.png` and `.godot/imported/jake_fight_kit*` and re-import, or the old pictures stay in use.
- User, 2026-12-25: "Jake should have the same amount of actions as the hero" / "Not the same moveset. Just the same amount" / "So they follow the same purpose". 20 each, paired by job: parry = his "rage quit" (slam, `L.blast`, out of anything, 420-frame wait), puddle = his dropped ball item (trap, `L.drop_item`), puke = guns, glob = flying fist, up = up. qa `play` counts them.
- User, 2026-12-25: "Walking shouldn't just be a slowed down running". Hero swaggers (thumbs in belt), Jake shuffles hunched over his controllers; hero top walk now about 3.4 m/s. Later: "Running is activated by double tapping the stick. Variable walking based on how much of the stick you hold": walk speed follows the stick from `WALK_AT` .08 (qa: 0.8, 1.8, 2.8, 3.4 m/s at 30, 55, 80, 100%); run only by double tap. The walk's playback divisor in fighter.gd (2.5 / 1.9) matches the stride.
## User requests of 2026-12-25 (after build 51858265139), verbatim
1. "Hitting the stick fast should make you run. Dodge only makes you invincible for 6 frames. Add half a second cooldown on dodge. You can't animation cancel a dodge. Shield should come out faster. You get killed while still on the screen. You should be about eight character lengths past the screen before it kills you in each direction. Hitboxes are kind of messed up. Sometimes attacks would go through the Jake. Add in tilt attacks. Getting hit while in the air resets the up special."
2. "Hitstun & DI (Directional Influence): Lock the player out of actions during hitstun based on knockback strength, and allow slight angle adjustments based on stick input at the moment of impact."
3. "Merge all the assets into these 1. Core Architecture & File Structure: fighter.tscn / fighter.gd (CharacterBody2D or 3D on a 2.5D plane, movement variables, damage percentage, stock count); state_machine.gd (FSM: Idle, Run, Jump, Fall, Attack, Hitstun, LedgeGrab; individual state scripts with a clear base class); hitbox.gd & hurtbox.gd (separate Area2D/Area3D; hitboxes hold damage, base knockback, knockback growth, launch angle; hurtboxes detect and pass to the fighter's damage calculator); camera_rig.gd (tracks the bounding box of all active fighters, zooms smoothly by distance)."
4. "Hitboxes & Frame Data: Use Godot's AnimationPlayer to keyframe when Hitbox collision shapes turn on and off, and to trigger state transitions (e.g., returning to Idle when an attack ends)."
5. "Define Signal Contracts First: ... establish global or parent signals (e.g., signal hit_landed(attacker, defender, attack_data) and signal fighter_ko(player_index)). Use Resource Files (.tres) for Moves: ... create a custom AttackData resource script. You can then easily tweak knockback, damage, and angles in the Inspector without touching code."
- AnimationPlayer (tested): key `disabled` with UPDATE_CONTINUOUS + INTERPOLATION_NEAREST and seek to (frame+.5)/60; UPDATE_DISCRETE is wrong when seeking backwards. Gameplay commit 5d33ab6f is the "before" for the restructure.
- DONE, restructure: `fighter.tscn` + `fighter.gd` (was fighter.gd), `state_machine.gd` + `states/*.gd`, `hitbox.gd`, `hurtbox.gd`, `camera_rig.gd`, `attack_data.gd` + `attacks/<who>/*.tres`, `frames_hero/jake.tres` (AnimationPlayer), signals `hit_landed` / `fighter_ko` on level.gd, guide docs/FIGHT_MOVES.md. Checked: qa `play` 87/0; seeded sims (`SEED`, `HLV`, mode `sim`) match the pre-restructure ones; third fight of a process can still wobble run to run (rig head motion on the wall clock).
- Plan: finish 1-2 and commit; then 3-4 as a pure restructure, checked by identical seeded sims and qa `play`.
- Parry no longer works in hitstun (request 2 overrides the earlier "at any time" there); tell the user.

- User, 2026-12-26, verbatim: "When Jake takes the last bite before he puts on his headset he bites his hand rather than the chili dog. Also, the pretendo bitch 2 and accessories are in that pouch. Not from thin air. Have him open the pouch, put on the head attachment, insert the console, then pull off the controllers". DONE in `cut.gd` / `rig_jake.gd` (`bag`, `carry`, `wear`, `ins`, `flap`); intro is 1.35 s longer (W393).

- User, 2026-12-26, on that: "He puts on the game system twice. The head straps are not the samec". Read as: the head straps are not the game system. The kit's `Visor` is now only straps and an empty bracket; `Console` carries the one screen (LED eyes outside, game inside) and stays visible on his head, with the pads on its sides.

- Knock-out lines: Melee Battlefield blast lines (side 155.6, top 200, bottom 108.8 units) scaled to our 17.2 m stage width (136.8 units): x +-19.56, top 25.15, bottom -13.68 (`BLAST` in level.gd; camera limits LO/HI +-11 / -3.5..9 in camera_rig.gd). Check with qa mode `edge`.
- 3 lives each; stars = lives left. Smash reach = how far the stick is pushed (touch: how far you drag off HIT); holding charges.
- Jake's level is `.30 + .16 * lives lost`, his damage x .86 (eased once to .20 and .78; the user, 2026-12-25: "I didn't find him too hard", so put back; then hero bots of .3 to .6 won 7 of 9) (+.10 powered up).

## Tests: `godot ... -- OUTDIR 0 fight MODE` (shotter.gd to qa.gd)
- `play` scripted pad/touch/rebinding checks (all pass), `sim N` computer against computer (env HLV = hero level, SEED), `ends` (env LOSE=1), `ui`, `cut "t1,t2"`, `set`, `clip FROM TO SEED STEP`, `perf`.
- 2026-12-25, with Jake eased: hero bots of .2 to .6 won 14 of 17, mostly on the last life; 82 to 232 s. `play` 56 checks pass. `spec` (env Q=puke|glob|rise|puddle) shows the specials. 182 draws, 299k triangles + 245k shadow, about 3 ms of script per tick in the cloud container. NOT measured on a phone; not tried with a real controller.

- User, 2026-12-27: "Right before the fight starts, Jake should do a quick neck crack. He puts one hand on the top of his head, the other on his chin. A quick motion and a popping sound". DONE in `cut.gd` (frames 858-902, replaced the old head tilts; own close camera; pads hang from the straps meanwhile; sfx `neck`).

## User request of 2026-12-26 (after the intro fixes), verbatim
"He shouldnt be able to shield through a jab. Remove parry. Holding shield and pressing a direction spot dodges in the direction you press. Rb should be a new grab button. You hold the character and throw them in the direction you press. You can do light punches instead of throwing, but they can break out of grabs if you hold them too long. How long that period is depends on how much damage they have. With more damage being harder to break out, but never anything very extreme. If you get knocked down, you can press a direction to do a short roll left or right, depending on what direction you press this roll can't roll you off edges. Make stage edges rounded so you can up special from the corner bottom to a ledge grab"

DONE 2026-12-26 (all of it):
- Jabs: `min_stun = 16` on jab1/jab2 .tres, so a landed string cannot be shielded out of (read as that; tell the user).
- Parry and Jake's counterpart "rage quit" removed (supersedes the parry lines above). B jumps; RB grabs; LB alone powers up. Saved pad bindings reset (`v` 5).
- Shield + a newly pressed direction: left/right side step (~1.2 m), down spot dodge, up a small air dodge. Stick + shield together still rolls.
- Grab (`states/grab.gd`, `attacks/<who>/pummel|throw*.tres`): goes through shields; A light punch; direction throws; breaks out after `clamp(60 + pct*.6, 60, 150)` frames, set at the catch. Jake's controllers hang by the straps while he holds.
- Knocked down + left/right: 1.5 m roll, stops at edges.
- Stage lower corners rounded (`ROUND` 1.5, `arena.gd` edge_x / curved); the up special catches the ledge on the way up.
- Checked: qa `play` 106/0, `edge` 4/0, `sim 3` uses grab/pummel/throw, stills with qa mode `grabs`. Not tried on a phone or controller.

User, 2026-12-26: "They are throwing each other through their heads", then "Clipping issues" (screenshots: the hero's arms through his sombrero on the up and back throws). DONE: nothing goes overhead any more; the back throw swings the held one round behind (`spin`/`depth`), up and down push from in front, the thrown one holds a set pose (`flung*`) instead of spinning. qa `fit` measures body-in-body and arms-in-hat on every throw (all clear); User then: "Fix the small grazes". DONE: rig_hero `_arm` steers his arms round the drawn hat every frame (3 cm gap), head grazes fixed key by key; `fit` lists nothing for either fighter.


User, 2026-12-26: "https://en.wikibooks.org/wiki/Super_Smash_Bros._Melee/Techniques/Advanced Implement all non character specific tech listed here in the game"
- Already there: short hop, SHFFL parts, DI, dash dance, fast fall, edge hogging (one per ledge), ground tech + roll, roll (stick + RT), air dodge/triangle jump, arms outside the hurtbox (disjoint).
- DONE (qa `tech` 19/19, `play` 106/106; docs/FIGHT_MOVES.md): wavedash slide (+ backwards onto the ledge), L-cancel, wall jump, wall/ceiling tech, dash cancel, fox trot, pivot ("DA dash"), jump-cancel grab vs slower dash grab, meteor cancel (Jake dair meteor, hero dair spike), phantom hit, powershield + reflect, item pick up/throw/catch (the trap ball). 
- Neoseeker and reddit links could not be fetched; user asked to paste the text.
- DONE (qa `tech` 40/40, `play` 106/106, 3 sim fights): user, "https://www.ssbwiki.com/Category:Techniques_(SSBM) Use all linked tech on this page" then "Ignore character specific ones". Table in FIGHT_MOVES.md; strategy/jargon entries need no code. Not phone tested. Not pushed.
- Left out as character-specific or not game tech: bftb, chain throws, DJC, Fox team, kidnapping, missile cancel, projectile sliding, sex kick, SH laser, SmashFest, life stealing (teams).

## Audit 2026-12-27 (user: "Do a full audit of the new action fighting gameplay"), nothing changed
- qa: tech, edge, fit, ends clean; play 102 pass / 4 FAIL, all from 83e001ce's intended-looking changes (A held no longer smashes; shield spot-dodge 3 safe frames; shield+left/right is a 3.2 m roll). Tests not updated.
- 9 bot fights: hero 8-1 (lv .3 2/3, .55 3/3, .85 3/3), Jake dealt less damage in every one; 118-207 s; every move of both got used.
- No jab/shield-cancel loop. 190 draws, 300k + 245k shadow tris. Kills from centre start at 40-80 % (smashes, no DI).
- DONE (user: "Make Jake harder and put the spot-dodge back at 6 frames"): Jake's level .65 + .15 per life lost (max 1.0), damage x 1.08 (was .30 + .16, x .86); SPOT_INV 6. 12 bot fights: hero 5, Jake 7. play 103 pass, 3 FAIL (the A-hold and shield-roll expectations). Next: push on the user's word.

## Second audit 2026-12-27 (user doubted "no errors"); all six FIXED the same day (below)
- Random-input fights (42, ~290k steps) on top of the scripted tests: no crash, nobody stuck, no soft lock.
- level.gd _hits: hero is tested first and take_hit ends Jake's move, so when both land on the same frame only the hero's counts.
- level.gd _step/_ko: after GAME! the winner's controls are dead; off stage he can fall out: life lost after the win (proved: 1 -> 0 lives, hp 0, still "win", 1 star).
- level.gd _dress: dead_t -= ceil(dt*60): respawn 1.15 s at a steady 60 Hz, 0.58 s when a frame is slightly longer or at 120 Hz.
- level.gd _bullets: `break` when a shot meets inv > 0 skips the rest of the list: later shots hang in the air meanwhile.
- fighter.gd _try_ledge: catches up to ~1.9 m away and puts him on the edge in one step: a visible jump.
- Bodies overlap: only pushed apart gently, on the same floor. Inside each other 2-5 s of every 120 s, never over 0.4 s, mostly attacks and tumbles.
- FIXED: _hits collects both sides (fighter.weigh) and deals after; no KO once phase is "end"; dead_t counts real time; bullets `continue`; ledge pull over 6 frames (ledge_grab REACH_T); bodies kept apart on floor and in the air (level BODY_W/BODY_H/THROUGH, _nudge): inside each other 0.1-0.5 s of 120 s.
- Tests: `fight glitch` (one check per fault, 11 pass), play 106 / tech 40 / fit 8 / edge 4 pass, stale A-hold and roll checks brought up to date. 12 bot fights: hero 7, Jake 5. 18 random-input fights clean. Next: push on the user's word.
- DONE (user: "Shield plus direction should do the directions dodge. You don't have to wait for the shield to come up"): stick already held left/right/up/down when the shield is pressed (also from a crouch) dodges on that frame. Next: push on the user's word.

## Grabs and smash charge, 2026-12-27
User: "Hands should be around the other characters waist when they have them grabbed, not floating. Grab up: the hero has one hand on their crotch and the other on their leg and flips them. should do one flip at 0% damage. More flips scaling up with damage. Forward throw: one hand hits their knee and the other pushes them away. Down throw: he slams their head into the ground. Also, on down smashes and up smashes, you see the character phasing in and out of the final animation. It should be a charge without going back and forth of you decide to charge"
- DONE, both fighters: `grips.gd` lays the hands on named places of the held body (waist, seat, leg, knee, chest, head, nape); the rigs' `grip` pulls the arm there; the held one is posed first (`_held_first`). Up throw: scoop, then 1 + pct/30 backflips (max 8) over the hitstun (`flips`, clip `flipped`). Forward: knee at frame 8, push at 16 (`shoved`). Down: head to the floor at 16 (`slammed`; launch angle 78 -> 66 so he bounces clear).
- Smash charge: the held frame wobbled +-.02 into the next key; it is one still pose now.
- Checked: `glitch` 21, `play` 115, `tech` 40, `fit` 8, pictures of every throw. Not on a phone. Next: push on the user's word (also holds "stick plus shield dodges at once").
- User: "Grabbing should bring the other character close to your body. Full extended arms don't make sense". DONE: the catch drags them in over 7 frames to .45 / .40 m (`GAP`, `_in`), the held one arches back (keeps the sombrero clear), elbows bent (107 / 116 deg); throws start from there and take them out to `OUT` first. `glitch` checks distance and elbows (23), `fit` 8.

## Air grabs, 2026-12-27
User: "Add in air grabs. With air grabs, you must immediately throw them in a direction or they will break out. You can't hold them in air grabs. If you air grab someone, it resets their up special. They must also also be in the air or you can't engage the grab"
- DONE: grab button in the air (`airgrab`); only takes someone off the ground (tumbling counts). Both hang 24 frames (`AIR_HOLD`): a new stick push throws at once, a stick already held from frame 7, else he breaks out. No punches. The CAUGHT one gets his up special back. Down throw sends him straight down (-78). A miss costs 30 frames, or 12 of landing. Jake does it too (brain `_air_hit`). `tech` 58.
- DONE (user: "Finish the hand clipping, then push"): hands out of the body. `grips.gd` body tubes + `push`, wrists that bend, fighters square to each other. Down throw rebuilt: he is turned about his head, which stays between the hands (Jake holds the near edge of the sombrero brim) down to the floor. `hands` 12/12 (nothing deeper than 2 cm, on the meshes), `fit` 8/8 (also: hands within .18 m of the head all through the slam).

## Air grab rules and speed transfer, 2026-12-27 (user's design list)
- Air grabs: go through air dodges (not respawn/other safe frames); the caught one's grab button within 8 frames of the catch breaks it (`AIR_BREAK`), no damage; both on one frame clank, apart, one air dodge back each; a miss = 30 frames, then 24 more without the double jump, 18 of landing lag; one air grab per airtime for the victim (`used.caught`, also after the bounce) so no loops.
- Air throws have their own data (`airthrowf/b/u/d.tres`): low base, high growth. Attacker free 13 frames after. Up gives him his double jump back; half his entry speed stays with him, .4 goes to the thrown one.
- Down throw within 2.6 m of a floor or platform = slam: bounces 1.6 m with 34 frames of stun, techable. Otherwise a meteor.
- Speed transfer (`momentum()`): sideways over 6 m/s passes .35, a fast fall .75 downward, rising over 12 m/s .2. Speed the move sets itself does not count, except the dash attack.
- `tech` 88. Jake breaks some grabs and slams or launches (brain.gd).

## Defence and mind games, 2026-12-27 (user's design notes, all in one evening)
- User: "Directional Hitstop Nudging (Reactive DI)", "Combo-Decay Gravity Scaling", "Tech-Roll Momentum Carry", "Universal Parry-Dash", "Startup Feint-Cancels", "Air-Dodge Vector Masking". DONE, table in FIGHT_MOVES.md, constants at the top of `fighter.gd` (NUDGE, JUGGLE*, TECH_KEEP*, PDASH*, FEINT, MASK).
- No parry button came back (user had it removed): the parry dash hangs on the powershield.
- Multi-hit = the move still has a higher hit id to come, or jab1/jab2; everything else keeps smash DI.
- Jake uses them (brain.gd). With them he had slipped to 8 wins of 27 against the .55 hero bot: he feinted too much. Now he feints smashes mostly at a raised shield, and grabs a shielding hero (.2 + .6 lv): 10 of 20.
- Checked: `tech` 126, `play` 115, `glitch` 23, `fit` 8, `hands` 12, `edge` 4 (edge and ends need xvfb: they take pictures). Not on a phone. Next: the user tries it on the phone.

## Dodge delay, edges, air grab poses, sounds, 2026-12-27
User: "Too much of a delay between when you can use the next shield dodge. Also, the edge of some attacks don't cause knockback for some reason. Air grabs should be a different animation similar to how a real air grab would be... The sound effects also are not to my liking. For example, it should sound like the hero is throwing up. Half the delay between control again after third normal attack jab too"; "Get rid of the arrows that point when you charge attack"
- `DODGE_CD` 30 -> 12 frames (user: "Make it ready again after 0.2"; replaces the half second above); a tap during those 12 still dodges as soon as they are over.
- Phantom hits removed (level.gd): any touch is a full hit.
- Third jab: free 11 frames after the hit ends (hero, was 22), 13 (Jake, was 25).
- The arrow of a held smash is gone.
- Air grab: own clips `airgrab/airhold/airheld/airthrow*/airflung*/airslam`; grips "collar"; `roll` turns a fighter about his middle. qa mode `airhands`.
- Sounds: mostly CC0 recordings now (`tools/jake_fight/cut_rec.py` -> `rec/` -> `build_sfx.py`, CREDITS.md). `name_2`, `name_3` = other takes, never the same twice running (`level.gd sfx`).

## Up to four players, 2026-12-27
User: "This will be up to four players. Allow multiple controller support". Asked who fights whom: "Both, chosen before the fight" (free-for-all or
together against Jake); which fighters: "More characters are being made right now"; push the dodge/grab/sound update first: "Wait" (all goes out together).
- User, 2026-12-27: "Yes, test level only, then push": the lobby and four players are on 2-1 `a2_0` JAKE'S SECOND HELPING (TEST) only (`level.test`), and every
  fight there ends back in the lobby. The real level `a2_4b` is one player against Jake. PRACTICE (first choice) is the old test stage.
- User, 2026-12-27: "It only let's me pick the hero": Jake can be chosen in every mode now; a player 1 Jake wears gold against Jake (`TWIN_SKIN`), and the intro is skipped.
- User, same evening: "Open up all the characters in all the modes" / "There should be five". Only hero and jake exist in `roster.gd`; the other three were on no branch, release or issue on 2026-12-28. Every fighter gets `coop` true.
- `lobby.gd`: the test level opens on it. Each controller that presses A takes the next of four places; keyboard and touch are one player
  between them. PRACTICE / ALL VS JAKE / FREE-FOR-ALL / TEAMS (LB RB), fighter (left right), team (up down), Y computer, X its fighter, B back. Everybody ready = go.
- `level.gd`: `fighters`, `pads`, `brains` instead of hero/jake; `foes(b)` is who he can hit (no friendly fire); `b.foe` is whoever is nearest, or the
  other one in a grab. `hero`/`jake` are the first and last fighter, for the story's intro and ending. One player against Jake is unchanged
  (same seeds give the same fights).
- Against Jake he gets one more life, 10% more weight and a sharper computer for each extra player. Nothing on the test level counts for the map.
- A pulled controller pauses the game; the next unused one to press a button takes the place over. All controllers share one button layout.
- `roster.gd` holds what used to be `who == "hero"` numbers. Colours: `tools/jake_fight/dye.py` -> `art/fight/skins/`.
- A crowd (3 or more): lighter meshes, fewer shadows, one pose per step, 1.35 instead of 1.65 picture scale on phones. NOT measured on a phone, no real controllers tried.
- Tests: qa `party` (add `pics` for pictures), `HOW=0|1|2 brawl N` (four computers in that mode), `cost`, `crowd`.

## Roster: Patrick and Jeff on the shared GLB rig (2026-12-27, merged onto the four-player lobby)
- Patrick and Jeff are Roster.LIST entries (rig/moves loaded by key, scale/body/gap/out/head/size/tube) with 
ig_patrick.gd / 
ig_jeff.gd on 
ig_glb.gd (build(level), outfit, dress, meshes, SHADOW) and moves_patrick.gd / moves_jeff.gd, rames_*.tres, ttacks/*/.
- Chosen through the test level's lobby (left/right cycles Roster.names; coop true so they can play against Jake); no separate select screen. Intro cut only for hero vs Jake.
- Checked: import and smoke on the merged tree; QA pending at this entry.

## 2026-12-30: new (img2model) Jake in the cutscene
- rig_jake.gd now loads art/jake_i2m_apose.glb; old rest (jake.glb) still drives the clip maths (H/RB/G), new skeleton is solved as D_old * align[n] on its own rest offsets; align only for clavicle/upperarm/lowerarm/forearm_twist/hand/fingers (rest direction new -> old), Root unaligned.
- Faces: new FACES on the new blend shapes; chew blend shape pulses (3.3 Hz) and blink has a faster rate so 5-frame blinks read.
- cut.gd: bite dip + snappier raise, chew/savour bobs, visor-raise head dip, peeks left/right while the visor loads, blink windows.
- qa.gd: \cutvid [LEN]\ renders the whole intro to f00000.jpg... at 30 fps for ffmpeg.
- Output: E:/autori_work/jake_second_helping_new.mp4 and jake_second_helping_old_vs_new.mp4 (old cut_vid_old left, new right).
- Dog prop fix (S225): rig_jake.gd align["prop_chili_dog"] = 1.42 * R (new rest world -> old rest world, PCA axes of rest-world dog verts) + dog_off; the old jake.glb dog is 1.42x the 2-5 dog. E:/autori_work/dog_fix.py recomputes both from the two GLBs (glTF rest world == Godot get_bone_global_rest, verified).
- cut.gd 143 key: rh=V(-.26,.25,.38) er=-.70 tr=-1.05 -> dog tip at the mouth, dog horizontal, fist below-left (was brow/wrist). Rest mouth point (0,1.50,0.11); camera right (0.905,0,0.416).
- QA: cutvid render E:/autori_work/cut_vid_new3 (960x540, 556 frames); old reference cut_vid_old.

## 2026-12-30 later: bite arm + mouth + neck crack
- User complaints fixed: arm bending/snap at the bite, mouth not opening ("trash"), hand looked like it grabbed the dog instead of wrapping the bun, neck crack needed one palm on head + one palm on jaw.
- Mouth: FACES "yell" = {"yell":0.9, "angry":0.45, "jawOpen":0.55} (Jake_Mouth cavity opens; the head 'yell' shape alone does not part the lips). Jaw bone drop stays 0: 0.30 rad + jawOpen .85 dropped the chin away from the lips/teeth (gaping maw). Chew = {"chew":0.42, "happy":0.85, "smug":0.2}, chew pulse 2.4 Hz, min 0.30.
- Bite arm (cut.gd lines 31-34): er stays tucked (0.2-0.3), never flared/up. The old keys swung er .35 -> 1.24 -> 1.0 (elbow flipped over his head = the snap; er=-.7 swung the hinge the other way). f143 rh=V(-.155,.26,.31) er=.08 tr=.32: elbow down by his ribs, palm up under the bun, dog tip at the open mouth (probe: E:/autori_work/probe_bite.py). f132 transitional rh=V(-.17,-.02,.52) er=.2 tr=.28; chew bobs 162-189 around the same pose; f200 lower to chest rh=V(-.15,.01,.5) er=.2 tr=.2; f214 er .3.
- Hand on the bun: the dog sits across the palm along the knuckle line (palm side +z, dog centre 6-8cm above the wrist with palm up); the old tr=-.75 made the palm face down so the fist sat on top of the bun.
- Neck crack: f864 key lh=V(-.174,.154,.13) el=.3 tl=.22 gl=.15 (near hand: palm cupping the right jaw/chin rest (-.058,1.432,.078)); rh=V(-.375,.67,.158) er=1.5 tr=.93 gr=.08 (palm flat on the crown rest (-.015,1.748,.03), normal down). f873 wind-up hd=V(2,5,-5), f878 hold, f881 snap hd=V(6,-46,30) "x" with hands released (lh V(-.45,.10,.28), rh V(-.18,.52,.24)); pads "" while 856<f<899 (hang/behind dangled in front of the jaw).
- QA: E:/autori_work/cut_vid_new4 (960x540, 556 frames, 30 fps); E:/autori_work/jake_second_helping_new4.mp4; E:/autori_work/jake_second_helping_old_vs_new4.mp4 (cut_vid_old left, new4 right, same timestamps).

## 2026-12-30: 2-5 Jake (jake_i2m_apose.glb) smash-ready pass
- Moveset: unchanged (moves_jake.gd / frames_jake.tres untouched); the same clips drive the new skeleton (old rest math -> rest-aligned new rig). Verified in play: qa `play` all pass; `sim 3` 3 clean bot fights (run/jump/attacks/gun/guns2/grabs/throws/KO all used, no script errors); `grabs` pictures render every Jake grab/throw; bot `clip` 5-20 s renders a full fight with the new model (E:/autori_work/newjake_clip, newjake_grabs, newjake_set).
- Skins: DYED in rig_jake.gd was still the old model's material names (chili_coat/chili_fur) -> `outfit(skin)` did nothing on the new atlas. Now DYED = {"coat": ["jake_apose_mat"]} and tools/jake_fight/dye.py dyes the khaki jacket in art/jake_i2m_apose_albedo.png (hue 30-58, sat>.15, value .25-.78 so skin/hair/jeans stay); jake_coat_1..5.webp regenerated + imported. Checked skin 1 (blue) on the 3D lobby model: jacket blue, face/hair intact.
- Crowd shadows: SHADOW was ["Body","Coat","Head"] (old mesh names); new nodes are Jake_APose / Jake_Hands / Jake_Props -> SHADOW updated (otherwise 3+ players dropped most of his shadow).
- Lobby portrait art/fight/portraits/jake.png re-rendered from the new model (`qa portraits jake`); old portrait was the old Jake (backup E:/autori_work/jake_portrait_old.png).
- Known small leftovers (same as before the model swap, not fixed): qa `hands` 4 checks over the .025 m limit (hero b/u/d 0.03-0.07 m, jake hold/pummel/u 0.025-0.056 m arm/hand graze on held body); qa `fit` 1 fail hero throws u (hero's own hat), jake throws f/b/u/d pass; qa `tech` 1 fail ("a throw of the stick in the freeze slips him out", hero/string mechanic). Old skin files jake_fur_*.webp are now unused (new atlas has no separate fur material).

## 2026-12-30: rebuilt Jake (jake_model.glb), first Jake's motion again (Wren 40)
- `rig_jake.gd` drives the clips on the model's own skeleton again (no rest table, no re-aligning: `jake_rest_old.gd` removed); chew pulse, fast blink and the FACES of the cutscene pass are kept. `cut.gd` staging unchanged.
- He is wider than the first Jake (jacket): `size`/`tube` in roster.gd measured new, else three grab hands sank 28-35 mm into his thigh. `tube` side is .252: at .238 two throws sat on the 25 mm limit.
- Skins: only the jacket is dyed; `keep/jake_coat.png` (written by the build) masks shirt and jeans.
- Sounds: `OWN` in level.gd swaps a fighter's step and hard landing for his own; belly moves slosh and slap (`jk_belly`), taunt and win burp, the intro chews, gulps and burps.
- Checks: `play` 130, `tech` 140, `glitch` 23, `fit` 8, `hands` 12, no fail.
