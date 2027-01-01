extends RefCounted
# AUTORI's moveset, made by tools/quickrig: the vaquero's, move for move (user, 2026-12-31: "Autori smash should match the vanquero
# moveset"): his clips, frame data, hits and speeds (so his walk and run too; see gait.gd), plus the tool's duck and crouch jab.
# Only the body's own measurements in STATS belong to this fighter.
const Hero = preload("res://scripts/fight/moves_hero.gd")
const AttackData = preload("res://scripts/fight/attack_data.gd")

static var STATS: Dictionary = Hero.STATS.merged({"voice": 1.02, "h": 2.15, "w": 0.46,
		"vox_taunt": "autori_v_taunt", "vox_hurt": "autori_v_ay", "vox_ko": "autori_v_ko", "vox_power": "autori_v_aguas"}, true)

static func clips() -> Dictionary:
	var o: Dictionary = Hero.clips(false)      # the moves from before the vaquero got his own (2027-01-01); Autori's own come when it is their turn
	var S := Hero.stance()
	for m in ["jab1", "jab2", "jab3", "ftilt", "utilt", "dtilt", "dashatk", "fsmash", "usmash", "dsmash", "nair", "bair", "uair", "dair"]: o[m]["hit"] = AttackData.of("autori", m)      # their own numbers, which are the old ones
	o.fair["hit"] = AttackData.of("autori", "fair").slice(0, 2)      # (the third file in that folder was never used)
	o.crouch = preload("res://scripts/fight/duck.gd").crouch(S)
	o.cjab = preload("res://scripts/fight/duck.gd").jab(S)
	o.cjab["hit"] = AttackData.of("autori", "cjab")
	for v in [["fsmash", 12, "autori_v_ole"], ["usmash", 10, "autori_v_upa"], ["rise", 7, "autori_v_arriba"], ["puddle", 3, "autori_v_ijole"]]:      # his own voice on the big ones
		o[v[0]] = o[v[0]].duplicate(); o[v[0]].sfx = o[v[0]].sfx + [[v[1], v[2]]]
	return o
