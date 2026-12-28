extends RefCounted
# Cannon Mama: the same moves, stats and clips as Trashy Mama (moves_mama.gd), with one difference:
# her neutral X fires the baby out like a cannonball instead of leaving it sitting on the cord (baby.gd stage 9).
# The baby flies until it hits a solid platform, the stage or a fighter, then explodes (attacks/cannon/baby_blast.tres).
const M = preload("res://scripts/fight/moves_mama.gd")
const STATS = M.STATS
const STATS_BORN = M.STATS_BORN
const ALT_BORN = M.ALT_BORN

static func clips() -> Dictionary: return M.clips()
