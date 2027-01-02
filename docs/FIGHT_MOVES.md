# Making or tuning one move (fight level)
User, 2026-12-25: "Keep Context Small: When making a specific move (like a forward tilt or up-special), only pass the
base State class and AttackData script to the AI—never the whole project."

Give the AI these two files and the one move's own pieces, nothing else:
- `godot/hula/scripts/fight/states/state.gd` (the base class)
- `godot/hula/scripts/fight/attack_data.gd` (the stats)
- the move's line in `moves_hero.gd` / `moves_jake.gd` (poses and frame events)
- its `attacks/<who>/<move>.tres` (or `<move>_1.tres`, `_2`...) and its animation in `frames_<who>.tres`

A move is:
1. **Stats** `attacks/<who>/<move>.tres`: damage, base knockback, growth, launch angle, radius, bone, id, effect. Edit in the Inspector.
2. **Timing** its entry in `moves_<who>.gd` (the one place for it):
   - the pose clip's last key = full clip length in frames (60/s)
   - `"end": N` = frame the move releases him, if not the clip's last key (optional)
   - `"hb": [[on, off], ...]` = one `[on, off)` hit window per hit, in the same order as `attacks/<who>/<move>*.tres`
   - `"len": N` = retime the whole move uniformly to N frames (pose keys, `end`, `hb`, sounds, trails, shots, movement events)
   Then run `python tools/quickrig/frames.py [who]` to rebuild `frames_<who>.tres` from every move's `hb`/`end`/clip
   (`--check` fails while any file is stale; new fighters in `roster.gd` are picked up automatically). Never hand-edit
   `frames_<who>.tres`: generated tracks are `Hitbox/HitN:disabled` (false while hit N is on) and `.:move_over` (true on
   the last frame), Continuous + Nearest, times frame/60.
3. **Look and feel** its entry in `moves_<who>.gd`: pose clip, sounds, trails, movement. No damage numbers, no hit frames.

`states/attack.gd` runs every move; `fighter.gd` picks which move a button gives. `roster.clips()` applies `"len"`
(through `anim.retime`) once per fighter, so runtime poses and `frames_*.tres` always agree.

The grab is not an attack move: its timing, hold length and throw paths are constants at the top of `states/grab.gd`, its
poses are `grabs()` in `moves_hero.gd` (both fighters), and only its damage and knockback are in `attacks/<who>/pummel.tres`
and `throw<f|b|u|d>.tres`.


## Adding a fighter (KEY = his short name)
Up to four players and the computer's fighters all come from `roster.gd`; nothing else in the fight knows anybody by name.
1. **Roster** one entry in `LIST`: name, scale, hurtbox size, grab distances, hand and body thicknesses, `coop` (may he play against Jake).
2. **Rig** `rig_KEY.gd`: `build(level)`, `apply(pose, dt, vel)`, `face`, `react`, `outfit(skin)` (his start state and colour), `dress(me, level, dt)`
   (props, face and effects of this frame), `meshes()`; fields `tilt`, `pts` (joint name -> world position: PE CH HD LH RH LF RF LK RK LE RE MO...), `grip`, `solid`;
   constants `MID` and `SHADOW` (the mesh names that throw a shadow in a crowd). Copy `rig_jake.gd` for a skinned glb.
3. **Moves** `moves_KEY.gd`: `STATS` (all the keys the others have) and `clips()`. The lobby and the endings use `idle`, `win`, `lose`, `taunt`; the shared
   grab clips come from `grabs()` in `moves_hero.gd`.
4. **Timing and stats** `frames_KEY.tres` and `attacks/KEY/*.tres`, as above.
5. **Colours** a line in `tools/jake_fight/dye.py`, then `DYED` in his rig: players 2-4 and the red team get dyed clothes.
6. **Portrait** `art/fight/portraits/KEY.png`: rendered from his lobby model by the qa mode `portraits` (`godot --path godot/hula -- <out> 0 fight portraits`, needs a display, not `--headless`), then `--import`; the lobby's select tile shows it, and `TILE_COL` in `lobby.gd` gives its tile colour.
Then run the qa modes `fit`, `hands`, `airhands`, `party`, and `brawl 1` with `HOW=1`.

## Advanced techniques (constants at the top of `fighter.gd`; tests: qa mode `tech`)
| Technique | Input | What it does |
|---|---|---|
| Short hop, fast fall | tap jump; down in the air | low jump; faster fall |
| Wavedash | jump, then dodge aimed down-diagonal | slides 2 m, any ground action out of it |
| Wavedash to ledge | the same backwards off the roof | grabs the ledge |
| L-cancel | dodge or grab up to 7 frames before an aerial lands | half landing lag |
| Dash dance, fox trot | tap the stick back and forth / let go and tap again | |
| Dash cancel | down during a dash or run | crouch |
| Pivot | reverse in the dash, then any action | done from a stand |
| Jump-cancel grab | jump, grab before leaving the floor | standing grab; a dash grab recovers 14 frames slower |
| Wall jump | by the stage wall, flick away from it | 3 per airtime, each weaker |
| Tech, wall/ceiling tech | dodge just before hitting | no bounce; the stick rolls him 1.5 to 3.4 m (how far it is pushed + the speed he came down with), held = out of it running, through the other one; off a wall he goes where it points, up = jump |
| Meteor cancel | jump or up special within 16 frames of a meteor | recovers. Jake's down air is a meteor, the hero's a spike |
| Powershield | shield within 6 frames of the hit | no damage or push; shots go back |
| Parry dash | powershield, then the stick towards them within 16 frames | dashes through them, safe, any move out of it already facing them |
| Hitstop nudge | flick the stick in the freeze of a multi-hit move (up special, jab 1-2) | slips .9 m out of the string; the attacker stays on him by holding the same way |
| Heavy juggle | (6th hit in a row and on) | falls faster with every hit, up to 2.6 times |
| Feint | jump in the first 7 frames of a smash or heavy special | out of it, tap = hop; sound and flash play all the same, the special is not used up; in the air it costs the double jump |
| Masked air dodge | (always) | a round flash; the line he takes shows only after 8 frames, to Jake's brain too |
| Air grab | grab in the air, then a direction at once | only takes someone in the air, beats air dodges; the caught one breaks it with grab within 8 frames |
| Air throws | direction in an air grab | the pair rolls as one body: forward, up and back he is kicked off with both feet, down he is ridden on to his back; poses `air*` in `grabs()`, path `AIR` in `states/grab.gd` |
| Speed transfer | hit while running or fast-falling | the speed goes into the launch |
| Items | A by the ball picks it up (grab in the air), A throws; press A/grab as it arrives to catch | |
| Jump-cancel throw, glide toss | throw in the jump squat or as a roll starts | keeps the speed |
| Smash DI | tap the stick during the hit freeze | shifts him, up to 4 taps; the held stick once more |
| Mashing | any inputs while held or dizzy | out sooner |
| Crouch cancel | crouching when hit | two thirds the knockback and freeze |
| V-cancel | dodge within 3 frames before a mid-air hit | 5% less knockback |
| Lock | a hit of 7% or less on a downed fighter | forced up with no safety |
| Auto-cancel | land in the last 8 frames of an aerial | 4 frames of lag |
| Angled tilt / smash | diagonal with a forward attack | aimed up (+5%) or down (-5%) |
| Jab cancel | shield, crouch or turn during jab 1-2 | |
| Ledge attack | attack (or smash) while hanging | climbs and sweeps with a kick (8%) |
| Ledge roll | shield while hanging | climbs and rolls on into the stage, safe |
| Get-up attack | attack (or smash) while down | a kick to each side on the way up (6%) |
| Boost grab | grab in the first frames of a dash attack | the grab slides further |
| Moonwalk | in a dash, ease the stick back, then push it | slides backwards facing forward |
| Turn, PC walk | flick back and let go | turns; keeps a walk's speed |
| Teeter, ledge cancel | let go at the edge in a dash / slide off while landing | stops on it / no landing lag |
| Shield grab, shield drop | A in the shield / ease the stick down on a platform | |
| Shield drop lag | letting go of the shield | 15 frames, a jump gets out; a powershield skips it |
| Shield poke, shield break | hit outside a worn shield / shield runs out | goes in / thrown upward, dizzy |
