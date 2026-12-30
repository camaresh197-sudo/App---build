extends RefCounted
# The walk and run of fighters made by tools/quickrig (user, 2026-12-30: "exactly like the vaquero"): the hero's own clips,
# at his speeds, so the two keep step side by side. The tool copies this file into scripts/fight/ and points the new
# fighter's moves at it; the source is tools/quickrig/gait.gd. rig_glb.gd (gait) copies the stride joint for joint.
const Hero = preload("res://scripts/fight/moves_hero.gd")
const CLIPS := ["walk", "dash", "run", "skid", "turn"]
const PACE := ["walk", "run", "dash", "stride", "fric"]

static func clips(o: Dictionary) -> void:
	var h: Dictionary = Hero.clips()
	for k in CLIPS: o[k] = h[k]

static func pace(st: Dictionary) -> Dictionary:
	var o := st.duplicate(); o.erase("run_at")      # the template (Jeff) steps slower than the hero
	for k in PACE: o[k] = Hero.STATS[k]
	return o
