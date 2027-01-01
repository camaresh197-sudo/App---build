# Vaquero: custom move list (DRAFT, waiting for the user's yes or changes)
User, 2027-01-01: "Yes, start with Vaquero and draft his move list". Plan: `docs/FIGHT_PLAN.md`.
Idea: he fights with what he wears. **Boots** are quick, the **sombrero** reaches, the **hula hoop** is for smashes. The puke specials stay.
Numbers are frames / m / percentile against Melee's same move (`score_ours.py` method, estimated from these draft numbers, not measured): average 29 -> 53.

| Move | Draft | Job | First hit | Reach | Score |
|---|---|---|---|---|---|
| Jab | two quick slaps, then a spur kick | get people off him | 3 (was 4) | 1.50 | 19 -> 46 |
| Forward tilt | Hat Swat: takes the sombrero off and swats with the brim | poke | 6 (8) | 2.05 (1.31) | 0 -> 31 |
| Up tilt | Brim Scoop: sweeps the hat up over his head | starts juggles | 4 | 2.9 up | 50 -> 62 |
| Down tilt | Spur Hook: low sweep that hooks the ankle and pops them up | starts combos | 6 | 1.95 (1.21) | 19 -> 42 |
| Dash attack | Mariachi Knee Slide, arms wide, goes under high attacks | get in | 7 | 1.5 + slide | 11 -> 44 |
| Forward smash | Hoop Lash: whips the hoop out like a lasso | longest hit, KO | 15 (17) | 2.45 (2.02) | 4 -> 27 |
| Up smash | Hoop Halo: spins the hoop overhead | catches people above | 12 (13) | 3.3 up | 35 -> 62 |
| Down smash | Ankle Hoop: hoop whirls round his boots, both sides | stops rolls | 9 (12) | 1.8 (1.39) | 35 -> 54 |
| Neutral air | Hula Spin: hoop round his waist, hits all round | safe landing | 5 (6) | 1.45 | 46 -> 73 |
| Forward air | Sombrero Slam: two hands, over the top, knocks down | chase off stage | 9 (11) | 2.1 (1.75) | 12 -> 58 |
| Back air | Mule Kick: both boots straight back | air KO | 7 (8) | 1.75 (1.15) | 8 -> 54 |
| Up air | Spur Flip: backflip kick (close to what he has) | juggles | 5 | 2.45 up | 65 |
| Down air | Hat Dance: rapid heel stomps, the last one spikes | drop on people | 11 (12) | 0.7 | 72 -> 76 |
| Neutral B / side B / up B / down B | keep: puke stream, glob, puke rocket, puddle | | | | |
| Grab | keep (same timing for everybody) | | | | |
| Pummel | headbutt with the brim | | | | |
| Forward throw | Lasso Sling: swings them round on the hoop and lets go | | | | |
| Back throw | Ole: steps aside like a bullfighter, boot to the backside | | | | |
| Up throw | Hat Spin: twirls them on top of the sombrero, pops them up | | | | |
| Down throw | Calf Rope: hoop over them, slams them down, arms up like a rodeo finish | | | | |

Notes for the build
- Non-smash KO floors (`fight nonsmash`) stay as they are.
- The hoop already shows round him while he is powered up (`rig_hero.gd` hoop): hide that one while an attack holds it.
- Sombrero off the head: show the hair, put the hat back before the move ends. Hat node `h.j.hat`; arms already avoid it.
- Autori copies `moves_hero.clips()`: freeze today's clips for him first, so he stays as he is until his turn.
