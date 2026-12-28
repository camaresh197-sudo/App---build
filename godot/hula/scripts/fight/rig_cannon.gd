extends "res://scripts/fight/rig_mama.gd"
# Cannon Mama: Trashy Mama in an alternate violet / cyan palette (art/fight/palettes/make_cannon.py).
# Same model, skeleton, belly and sway as Trashy Mama; her baby is fired like a cannonball (baby.gd, moves_cannon.gd).

func _init() -> void:
	who = "cannon"; MODEL = "res://art/pillar_mama.glb"; SCHEME = "mama"; MID = 0.92; K = 1.05; HAS_BELLY = true
	SWAY = ["ponytail_1", "ponytail_2", "ponytail_3", "ponytail_4", "ponytail_5", "strand_l", "strand_r", "earring_l", "earring_r"]

func build(level = null) -> void:
	super.build(level)
	_paint()

func _paint() -> void:
	# the three recoloured albedo sheets (violet top, cyan skirt, indigo hair, amber eyes); everything else as Mama's
	var tex := {
		"mama_body": "res://art/fight/palettes/cannon_body_albedo.png",
		"mama_head": "res://art/fight/palettes/cannon_head_albedo.png",
		"mama_acc": "res://art/fight/palettes/cannon_acc_albedo.png",
	}
	var done := {}
	for mi in meshes():
		var m := mi as MeshInstance3D
		if m.mesh == null: continue
		for s in m.mesh.get_surface_count():
			var mt = m.get_surface_override_material(s) if m.get_surface_override_material(s) else m.mesh.surface_get_material(s)
			if not (mt is BaseMaterial3D): continue
			var key := String(mt.resource_name)
			var at = (mt as BaseMaterial3D).albedo_texture
			var path: String = at.resource_path if at != null else ""
			if path.contains("body_albedo"): key = "mama_body"
			elif path.contains("head_albedo"): key = "mama_head"
			elif path.contains("acc_albedo"): key = "mama_acc"
			if not tex.has(key): continue
			if not done.has(mt):
				var c: BaseMaterial3D = mt.duplicate()
				c.albedo_texture = load(tex[key])
				done[mt] = c
			m.set_surface_override_material(s, done[mt])
