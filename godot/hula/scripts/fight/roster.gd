extends RefCounted
# Everyone who can fight. A new fighter is one entry here plus four things named after his key:
#   rig_KEY.gd (build(level), outfit, dress, apply, face, react; pts, tilt, grip, solid, MID, SHADOW), moves_KEY.gd (STATS, clips()), frames_KEY.tres, attacks/KEY/
# docs/FIGHT_MOVES.md > "Adding a fighter" is the checklist.
#   name   on the panels and in the lobby             scale  of his rig             body  size of his hurtboxes
#   gap    how far in front the one he holds stands: as long as his arms are
#   out    how far his throws take them out first: room to swing, and for a hat       head  the same for the down throw, from his middle to their head
#   size   half widths for hands laid on him: waist, chest, thigh, knee               tube  how thick he is for the other one's arms: hips, chest, head
#   coop   can be one of the players against Jake
const LIST := {
	"hero": {"name": "VAQUERO", "scale": 1.10, "body": 1.0, "gap": .45, "out": .97, "head": .88, "size": {"w": .225, "ch": .19, "th": .135, "kn": .08}, "tube": [.235, .20, .16], "coop": true},
	"jake": {"name": "JAKE", "scale": 1.12, "body": 1.12, "gap": .40, "out": .78, "head": .94, "size": {"w": .230, "ch": .19, "th": .115, "kn": .115}, "tube": [.252, .21, .21], "coop": true},
	"patrick": {"name": "PATRICK", "scale": 1.05, "body": 1.06, "gap": .42, "out": .84, "head": .93, "size": {"w": .245, "ch": .21, "th": .12, "kn": .09}, "tube": [.25, .23, .22], "coop": true},
	"jeff": {"name": "JEFF", "scale": 0.95, "body": 1.10, "gap": .43, "out": .82, "head": .95, "size": {"w": .235, "ch": .21, "th": .11, "kn": .09}, "tube": [.24, .22, .20], "coop": true},
	"mama": {"name": "MAMA", "scale": 1.04, "body": 1.06, "gap": .41, "out": .82, "head": .93, "size": {"w": .235, "ch": .215, "th": .115, "kn": .085}, "tube": [.24, .225, .215], "coop": true},
	"cannon": {"name": "CANNON", "scale": 1.04, "body": 1.06, "gap": .41, "out": .82, "head": .93, "size": {"w": .235, "ch": .215, "th": .115, "kn": .085}, "tube": [.24, .225, .215], "coop": true},
	"autori": {"name": "AUTORI SMASH", "col": "2fd6c3", "scale": 1.072, "body": 1.0, "gap": .43, "out": .82, "head": .95, "size": {"w": .235, "ch": .21, "th": .11, "kn": .09}, "tube": [.24, .22, .20], "coop": true},
	"freshtoast2": {"name": "FRESHTOAST2", "scale": 1.25, "body": 0.96, "gap": .44, "out": .78, "head": .86, "size": {"w": .26, "ch": .26, "th": .16, "kn": .12}, "tube": [.26, .26, .24], "coop": true},
	"cam": {"name": "CAM", "col": "39d0ff", "scale": 0.924, "body": 0.94, "gap": .42, "out": .82, "head": .92, "size": {"w": .225, "ch": .19, "th": .11, "kn": .085}, "tube": [.23, .205, .185], "coop": true},
}
const MAX_PLAYERS := 4
# players 1 to 4, then the one they all fight together. A player's outfit is dyed to match (skin 0 = as he is); in teams it is the team's colour
const TEAM_SKIN := [4, 1]
const BOSS := "jake"            # who they all fight together...
const TWIN_SKIN := 5            # ...and what a player 1 wears who chose the same one
const COL := [Color("ffcf3a"), Color("4aa8ff"), Color("5fe06a"), Color("c78bff"), Color("ff4a5e")]
const TEAM := [Color("ff5a4a"), Color("4aa8ff")]
const TEAM_NAME := ["RED TEAM", "BLUE TEAM"]
static func of(who: String) -> Dictionary: return LIST[who]
static func names(coop := false) -> Array: return LIST.keys().filter(func(k): return LIST[k].coop or not coop)
static func next(who: String, d: int, coop := false) -> String:
	var n := names(coop); return n[posmod(maxi(n.find(who), 0) + d, n.size())]
static var _clip_cache := {}
static func moves(who: String): return load("res://scripts/fight/moves_%s.gd" % who)
static func clips(who: String) -> Dictionary:
	if not _clip_cache.has(who):
		var c: Dictionary = moves(who).clips()
		var A = preload("res://scripts/fight/anim.gd")
		for m in c:
			var mv = c[m]
			if mv is Dictionary and mv.has("clip") and mv.has("len"): A.retime(mv, float(mv["len"]))
		load("res://scripts/fight/moves_shared.gd").add(who, c)
		_clip_cache[who] = c
	return (_clip_cache[who] as Dictionary).duplicate()
static func frames(who: String): return load("res://scripts/fight/frames_%s.tres" % who)
static func rig(who: String): return load("res://scripts/fight/rig_%s.gd" % who).new()

# the outfit in another colour: every material named in textures[KEY] wears the dyed copy art/fight/skins/WHO_KEY_SKIN.webp (tools/jake_fight/dye.py),
# and whatever is named in `tint` (white things) simply takes the player's colour
static func dye(who: String, skin: int, meshes: Array, textures: Dictionary, tint: Array = []) -> void:
	var TV = preload("res://scripts/fight/toon.gd")
	var by := {}
	for key in textures:
		var p := "res://art/fight/skins/%s_%s_%d.webp" % [who, key, skin]
		if ResourceLoader.exists(p): for n in textures[key]: by[n] = load(p)
	var done := {}
	for mi in meshes:
		if mi.mesh == null: continue
		for s in mi.mesh.get_surface_count():
			var ov = mi.get_surface_override_material(s)
			var toon := false; var kind := "default"
			if ov is ShaderMaterial and ov.has_meta("toon") and ov.has_meta("was"):
				toon = true; kind = String(ov.get_meta("ramp_kind", "default")); ov = ov.get_meta("was")
			if ov and ov.has_meta("was"): ov = ov.get_meta("was")      # out of the last colour first
			var mt = ov if ov else mi.mesh.surface_get_material(s)
			if not (mt is BaseMaterial3D):
				if ov != null and not toon: mi.set_surface_override_material(s, mt)
				continue
			if skin <= 0 or not (by.has(mt.resource_name) or mt.resource_name in tint):
				if toon: mi.set_surface_override_material(s, TV.wrap_mat(mt, kind))      # keep the toon look on the original colour
				elif ov != null: mi.set_surface_override_material(s, mt)
				continue
			if not done.has(mt):
				var c: BaseMaterial3D = mt.duplicate(); c.set_meta("was", mt); done[mt] = c
				if by.has(mt.resource_name): c.albedo_texture = by[mt.resource_name]
				else: c.albedo_color = COL[mini(skin, COL.size() - 1)].lerp(Color.WHITE, .25)
			var out: Material = done[mt]
			if toon: out = TV.wrap_mat(done[mt], kind)
			mi.set_surface_override_material(s, out)
