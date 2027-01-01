extends SceneTree
# who,move,first,last,end,iasa,land,dmg,bkb,kbg,angle,radius (frames at 60; damage includes the fighter's power)
func _init():
	var R = load("res://scripts/fight/roster.gd")
	var f := FileAccess.open(OS.get_environment("OUTD") + "/ours_moves.csv", FileAccess.WRITE)
	f.store_line("who,move,first,last,end,iasa,land,dmg,bkb,kbg,angle,radius,proj")
	var g := FileAccess.open(OS.get_environment("OUTD") + "/ours_stats.json", FileAccess.WRITE); var all := {}
	for w in R.names():
		var S: Dictionary = R.moves(w).STATS; all[w] = S; var C: Dictionary = R.clips(w); var F = R.frames(w)
		for m in C:
			var mv = C[m]
			if not (mv is Dictionary) or not mv.has("clip"): continue
			var a: Animation = F.get_animation(m) if F.has_animation(m) else null
			var first := 999.0; var last := -1.0; var over := -1.0
			if a:
				for i in a.get_track_count():
					var p := str(a.track_get_path(i))
					for k in a.track_get_key_count(i):
						var t: float = a.track_get_key_time(i, k) * 60.0; var v = a.track_get_key_value(i, k)
						if p.contains("Hitbox/Hit") and p.ends_with(":disabled"):
							if not v: first = minf(first, t)
							elif k > 0 and not bool(a.track_get_key_value(i, k - 1)): last = maxf(last, t)
						elif p.ends_with("move_over") and v: over = t if over < 0 else minf(over, t)
			var hits: Array = mv.get("hit", []); var ids := {}; var best = null
			for h in hits:
				ids[h.id] = maxf(ids.get(h.id, 0.0), h.damage)
				if best == null or h.base_knockback + h.knockback_growth > best.base_knockback + best.knockback_growth: best = h
			var dm := 0.0
			for k in ids: dm += ids[k]
			var q: float = S.get("quick", 0.0) if m in load("res://scripts/fight/fighter.gd").QUICKENED else 0.0
			var hs := 1.0      # "haste" plays a move that much faster (fighter.gd _hasted: not the jab or the neutral air)
			if S.has("haste") and not (m.begins_with("jab") or m == "nair"): hs = float(S.haste)
			f.store_line("%s,%s,%.1f,%.1f,%.1f,%s,%s,%.2f,%.1f,%.1f,%.0f,%.2f,%s" % [w, m, (first - q) / hs if first < 900 else -1.0, (last - q) / hs, (minf(over, float(mv.get("end", 999))) - q) / hs, ("%.1f" % (float(mv.iasa) / hs)) if mv.has("iasa") else "", ("%.1f" % (float(mv.land) / hs)) if mv.has("land") else "", (best.damage if best else 0.0) * float(S.power), best.base_knockback if best else 0.0, best.knockback_growth if best else 0.0, best.launch_angle if best else 0.0, best.radius if best else 0.0, 1 if mv.has("proj") or mv.has("shots") or mv.has("rainbow_beam") or mv.has("baby") else 0])
	g.store_string(JSON.stringify(all)); f.close(); g.close(); quit()
