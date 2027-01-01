# Fighter score
How strong a fighter is on paper, from measured numbers. Fitted to Melee's 26 characters (our game uses Melee's knockback formula and a stage scaled from Battlefield), then applied to ours.

Weights (of 100): combo 19, quickness 16, ground speed 14, safety 12, quick kill 12, range 10, air speed 9, projectile 6, weight 2.
Score = 50 + 15 per standard deviation of Melee's cast; each factor is a z-score squashed with 2*tanh(z/2). Ours are centred on our own average.

- `OUTD=data godot --headless --path godot/hula --script tools/fight_score/export.gd` (OUTD absolute) writes our moves and stats
- `python3 final.py` scores ours and Melee's; `python3 fit.py` refits and tests the weights
- By hand in `ours.py`: REACH (measured once in the game, metres), PROJ (0-10, a judgement), CPU (win % of the tier run)
- Not covered: special moves beyond a projectile, recovery, hurtbox size, crouching and grabs. Melee tier order: rank correlation 0.75 (0.70 held out); Ultimate only about 0.2
- Data: SmashWiki, FightCore, ikneedata, ultimateframedata (Melee list of March 2021). `melee_judged.csv`, `experts.md`, `methods.md`: research notes with sources
