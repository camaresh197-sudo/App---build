extends "res://scripts/fight/rig_glb.gd"
# AUTORI on a quick-rigged GLB (tools/quickrig/fight.py): 1.80 m, SCHEME dot.

func _init() -> void:
	who = "autori"; MODEL = "res://art/autori.glb"; SCHEME = "dot"; MID = 0.900; K = 1.029; HAS_BELLY = false
	SWAY = []
	HIDE = []
	CLEAR = true
	HYBRID = true

const DYED := {"photo_skin": ["photo_skin"], "photo_skin_001": ["photo_skin.001"]}
func outfit(skin: int = 0) -> void:
	preload("res://scripts/fight/roster.gd").dye("autori", skin, meshes(), DYED)
