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
2. **Timing** the animation `<move>` in `frames_<who>.tres`: `Hitbox/HitN:disabled` false while hit N is on, `.:move_over`
   true on the last frame. Times are frame/60. Keep the tracks Continuous + Nearest (Discrete is wrong when seeking back).
3. **Look and feel** its entry in `moves_<who>.gd`: pose clip, sounds, trails, movement. No damage numbers, no hit frames.

`states/attack.gd` runs every move; `fighter.gd` picks which move a button gives.

The grab is not an attack move: its timing, hold length and throw paths are constants at the top of `states/grab.gd`, its
poses are `grabs()` in `moves_hero.gd` (both fighters), and only its damage and knockback are in `attacks/<who>/pummel.tres`
and `throw<f|b|u|d>.tres`.

