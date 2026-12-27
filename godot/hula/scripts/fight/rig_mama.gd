extends "res://scripts/fight/rig_glb.gd"
# Trashy Mama on her pillar-dancer skeleton (pillar_mama.glb): 1.84 m, belly, ponytail and earrings.

func _init() -> void:
	who = "mama"; MODEL = "res://art/pillar_mama.glb"; SCHEME = "mama"; MID = 0.92; K = 1.05; HAS_BELLY = true
	SWAY = ["ponytail_1", "ponytail_2", "ponytail_3", "ponytail_4", "ponytail_5", "strand_l", "strand_r", "earring_l", "earring_r"]
