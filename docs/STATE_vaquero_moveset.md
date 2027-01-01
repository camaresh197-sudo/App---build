# Vaquero: custom move list (user, 2027-01-01)
Plan: `docs/FIGHT_PLAN.md`. Frames are written (startup/faf). FAF = first actionable frame.

## The user's list, word for word
> Format = startup and faf. Example (5/25)
> Faf= First actionable frame
> Jab: kick kick butt slam
> Forward tilt hat remove and smack (5/26)
> Up tilt: two handed karate chop (6/33)
> Down tilt: yours is good
> Dash attack: face first spin dive (startup 13 frames, faf 43, active frames 12-14
> Forward smash: two handed clap
> Down smash: spinning dance
> Neutral air: agressive hip thrust
> Back air: inside foot (depends on direction) quick kick
> Up air: hat throw
> Down air: yours works
> Specials:same
> Throws: headbutt when holding, hard hump (forward), heavy spin (up, flips scale with damage), face slam twice (down)

Later: "Up smash should be one handed up punch"

## How it is read
| Move | Build | Frames |
|---|---|---|
| Jab | kick, kick, butt slam | first hit 3 (draft) |
| Forward tilt | Hat Swat | 5/26 |
| Up tilt | two-handed karate chop | 6/33 |
| Down tilt | Spur Hook: low ankle hook that pops them up (draft) | 6 |
| Dash attack | face-first spin dive | 13 (13-15), faf 43 |
| Forward smash | two-handed clap | draft 15 |
| Up smash | one-handed up punch | 12 |
| Down smash | spinning dance | draft 9 |
| Neutral air | hip check (a bump, not a pelvic thrust) | draft 5 |
| Forward air | not named: keeping draft Sombrero Slam unless told | draft 9 |
| Back air | quick kick with the inside foot | draft 7 |
| Up air | hat throw | draft 5 |
| Down air | Hat Dance heel stomps (draft) | draft 11 |
| Specials | unchanged (puke) | |
| Pummel, up throw, down throw | headbutt; heavy spin, flips scale with damage; face slammed twice | |
| Forward throw | a hip check that launches (the user agreed; the "hard hump" is not built) | |

## Build
- All batches pushed to godot 2027-01-01 (user: "Keep it, then push").
- Ground batch BUILT (2027-01-01), frames match the user's (`fight vaq`: 7/7 PASS; nonsmash 0 below tier; play 133 PASS).
- Dash attack hits on 13 (user, 2027-01-01: "Yes, make it 13, make it a hip check"): 13-15. Forward throw = hip check (throws batch).
- Up smash = one-handed up punch (user). Air BUILT: hip check (hit 5), sombrero slam (9), inside-foot back kick (7), hat throw (5), hat dance (11, three stomps + spike).
- Throws BUILT: headbutt, hip check (forward), two-turn heavy spin (up; flips 2, +1 per 20%), face slam twice (down, 2.5% + 2.5%, user: half each; growth raised to 115 so the launch is unchanged). BACK THROW = ole and boot (Wren's idea; user: "Keep it, then push"). Air grab throws are still the shared ones.
- Smashes BUILT: two-handed clap (hit 15), up punch (12), spinning dance (9).
1. Ground (jab, tilts, dash). 2. Smashes. 3. Air. 4. Throws.
Autori uses `moves_hero.clips(false)` and its own attacks/autori numbers: unchanged until its turn.
