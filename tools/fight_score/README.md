# Fighter score
How strong a fighter is on paper, from measured numbers. Fitted to Melee's 26 characters (our game uses Melee's knockback formula and a stage scaled from Battlefield), then applied to ours.

Weights (of 100): combo 19, quickness 16, ground speed 14, safety 12, quick kill 12, range 10, air speed 9, projectile 6, weight 2.
Score = 50 + 15 per standard deviation of Melee's cast; each factor is a z-score squashed with 2*tanh(z/2). Ours are centred on our own average.

- `OUTD=data godot --headless --path godot/hula --script tools/fight_score/export.gd` (OUTD absolute) writes our moves and stats
- `python3 final.py` scores ours and Melee's; `python3 fit.py` refits and tests the weights
- By hand in `ours.py`: REACH (measured once in the game, metres), PROJ (0-10, a judgement), CPU (win % of the tier run)
- Not covered: special moves beyond a projectile, recovery, hurtbox size, crouching and grabs. Melee tier order: rank correlation 0.75 (0.70 held out); Ultimate only about 0.2
- Data: SmashWiki, FightCore, ikneedata, ultimateframedata (Melee list of March 2021). `melee_judged.csv`, `experts.md`, `methods.md`: research notes with sources

## What makes each type of move good (`moves/`)
`data/move_weights.csv`: weight of speed (startup), recovery (end and landing lag), range, power (damage, KO percent), follow-up (frames ahead after a hit at 40%) and coverage (active frames, hitbox size) for 14 move types. `python3 moves/wt.py` refits it.
- Target: average of two rankings of each move among Melee's 26: how SmashWiki rates it (`move_ratings.csv`, 305 moves) and how often players use it (`usage.csv`, 4,434 tournament replays). The two agree at about 0.66.
- Start: expert weights (`qualities.csv`), pulled toward the data. Held-out rank correlation 0.49 on average; up air 0.14 and forward tilt 0.28 are weak.
- `moves/qualities.md`: purpose, examples and reasons per type, also specials (expert judgement only, not tested on data)
- `reach.csv` from libmelee's frame data. Long grabs are the slow tether ones, so the data do not confirm range for grabs
- `python3 moves/score_ours.py` scores our fighters' attacks as a percentile of the same move on Melee's 26. Inputs: `ours_moves.csv` (export.gd) and `ours_reach.txt` (`godot --headless --path godot/hula -- OUT 1 fight reach`, the REACH lines). Our KO power is lower than Melee's on purpose, and grabs are the same for everybody, so they are left out
