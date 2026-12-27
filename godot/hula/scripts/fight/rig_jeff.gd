extends "res://scripts/fight/rig_glb.gd"
# Jeff on his boss skeleton (jeff_boss.glb): 2.17 m, hat, glasses, cape and plume; the stain and drool meshes stay hidden.

func _init() -> void:
	who = "jeff"; MODEL = "res://art/jeff_boss.glb"; SCHEME = "dot"; MID = 1.08; K = 1.15; HAS_BELLY = false
	SWAY = ["cape.0", "cape.1", "cape.2", "plume", "mullet.1", "mullet.2", "earring.L", "earring.R", "tongue.1", "tongue.2"]
	HIDE = ["Jeff_stain", "Jeff_drool"]
