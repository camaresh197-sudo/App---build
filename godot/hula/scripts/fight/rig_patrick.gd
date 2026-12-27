extends "res://scripts/fight/rig_glb.gd"
# Patrick on the GLB skeleton (patrick.glb): 1.84 m, mohawk and tail, belly that swells for his belly moves.

func _init() -> void:
	who = "patrick"; MODEL = "res://art/patrick.glb"; SCHEME = "pat"; MID = 0.92; K = 1.05; HAS_BELLY = true
	SWAY = ["mohawk_1", "mohawk_2", "mohawk_3", "tail_1", "tail_2", "tail_3", "pendant", "arm_tip.L", "arm_tip.R"]
