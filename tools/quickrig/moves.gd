extends RefCounted
# __NAME__'s moveset, made by tools/quickrig: the vaquero's, move for move (user, 2026-12-31: "Autori smash should match the vanquero
# moveset"): his clips, frame data, hits and speeds (so his walk and run too; see gait.gd), plus the tool's duck and crouch jab.
# Only the body's own measurements in STATS belong to this fighter.
const Hero = preload("res://scripts/fight/moves_hero.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")

static var STATS: Dictionary = Hero.STATS.merged({"voice": 1.02, "h": 2.15, "w": 0.46}, true)

static func clips() -> Dictionary:
	var o: Dictionary = Hero.clips()
	var S := Hero.stance()
	o.crouch = preload("res://scripts/fight/duck.gd").crouch(S)
	o.cjab = preload("res://scripts/fight/duck.gd").jab(S)
	o.cjab["hit"] = AttackData.of("__KEY__", "cjab")
	return o
