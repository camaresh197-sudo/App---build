extends SceneTree
# Frames builder: regenerates godot/hula/scripts/fight/frames_<who>.tres from the moves in moves_<who>.gd.
# Run: python tools/quickrig/frames.py [who ...] [--check]   (no names = every fighter in roster.gd, so new fighters work as soon as they are in LIST)
#
# The moves file is the one place for a move's timing:
#   clip's last key     the full pose clip length (frames, 60/s)
#   "end": N            when the move lets him go, if not the clip's last key (optional)
#   "hb": [[on, off]]   one [on, off) frame window per hit, in the same order as attacks/<who>/<move>*.tres
#                       (Hitbox/Hit0.. disabled false on frame `on`, true again on frame `off`)
#   "len": N            retime the whole move (pose, end, hb, sounds, trails, shots) to N frames (see anim.retime)
# The builder writes each move's Animation in frames_<who>.tres: HitN:disabled tracks, then .:move_over at "end" (or
# the clip's last key). Hitbox windows and move_over are frame-exact, padded two frames of animation length.
# It refuses to write (exit 1) when hb and the hit list disagree in count, a window is malformed, or a hit outlives the move.
const FPS := 60.0

func _init() -> void:
	var names: Array = []
	var check := false
	for a in OS.get_cmdline_user_args():
		if str(a) == "--check": check = true
		else: names.append(str(a))
	var Roster = load("res://scripts/fight/roster.gd")
	var known: Array = Roster.LIST.keys()
	if names.is_empty(): names = known.duplicate()
	var bad := 0
	for who in names:
		if not Roster.LIST.has(who):
			print("frames: ERROR unknown fighter '%s' (known: %s)" % [who, ", ".join(known)])
			bad += 1; continue
		var res: Dictionary = _build(Roster, who)
		if not (res.errors as Array).is_empty():
			for e in res.errors: print("frames: ERROR %s: %s" % [who, e])
			bad += 1; continue
		var path := "res://scripts/fight/frames_%s.tres" % who
		var old := ""
		if FileAccess.file_exists(path): old = FileAccess.get_file_as_string(path)
		if old == res.text:
			print("frames: %s up to date (%d moves)" % [who, (res.moves as Array).size()])
			continue
		if check:
			print("frames: %s OUT OF DATE (%d moves; run python3 tools/quickrig/frames.py %s)" % [who, (res.moves as Array).size(), who])
			bad += 1
		else:
			var f := FileAccess.open(path, FileAccess.WRITE)
			if f == null:
				print("frames: ERROR cannot write %s" % path); bad += 1; continue
			f.store_string(res.text); f.close()
			print("frames: wrote %s (%d moves)" % [path, (res.moves as Array).size()])
	if bad > 0: quit(1)
	else: quit(0)

func _build(Roster, who: String) -> Dictionary:
	var errors: Array = []
	var moves: Array = []
	var names: Array = []
	var clips: Dictionary = Roster.clips(who)
	for k in clips:
		var mv = clips[k]
		if mv is Dictionary and mv.has("clip"): names.append(str(k))
	names.sort()
	var blocks: Array = []
	var data_lines: Array = []
	for m in names:
		var mv: Dictionary = clips[m]
		var c = mv.clip
		if not (c is Dictionary) or not c.has("t") or not c.has("n"):
			errors.append("%s: clip has no keys / length" % m); continue
		var n := float(c.n)
		var mo := n
		if mv.has("end"): mo = float(mv.end)
		if n <= 0.0 or mo <= 0.0:
			errors.append("%s: length must be positive (clip last key %s, end %s)" % [m, str(n), str(mo)]); continue
		var hb = mv.get("hb", [])
		var hit = mv.get("hit", [])
		if not (hb is Array): errors.append("%s: hb must be [[on, off], ...]" % m); continue
		if not (hit is Array): hit = []
		if (hb as Array).size() != (hit as Array).size():
			errors.append("%s: %d hit(s) in attacks/%s/%s*.tres but hb has %d window(s)" % [m, (hit as Array).size(), who, m, (hb as Array).size()])
		var lines: Array = []
		var ti := 0
		for w in hb:
			if not (w is Array) or (w as Array).size() != 2:
				errors.append("%s: hit window %s is not [on, off]" % [m, str(w)]); continue
			var on := float(w[0]); var off := float(w[1])
			if on < 0.0 or off <= on:
				errors.append("%s: hit window [%s, %s] must have 0 <= on < off" % [m, str(on), str(off)]); continue
			if off > maxf(mo, n):
				errors.append("%s: hit window [%s, %s] outlives the move (ends at frame %s)" % [m, str(on), str(off), str(mo)]); continue
			lines.append(_track(ti, "Hitbox/Hit%d:disabled" % ti, [0.0, on, off], [true, false, true]))
			ti += 1
		lines.append(_track(ti, ".:move_over", [0.0, mo], [false, true]))
		var blk := '[sub_resource type="Animation" id="Animation_%s"]\nlength = %s\n' % [m, _f((maxf(n, mo) + 2.0) / FPS)]
		blk += "".join(lines) + "\n"
		blocks.append(blk)
		data_lines.append('&"%s": SubResource("Animation_%s")' % [m, m])
		moves.append(m)
	if not errors.is_empty(): return {"errors": errors, "moves": moves}
	var text := '[gd_resource type="AnimationLibrary" format=3]\n\n' + "".join(blocks) + "[resource]\n_data = {\n" + ",\n".join(data_lines) + "\n}\n"
	return {"errors": [], "moves": moves, "text": text}

func _track(i: int, path: String, times: Array, values: Array) -> String:
	var ts: Array = []
	for t in times: ts.append(_f(float(t) / FPS))
	var vs: Array = []
	for v in values: vs.append("true" if v else "false")
	var tr: Array = []
	for _k in times: tr.append("1")
	return ('tracks/%d/type = "value"\ntracks/%d/imported = false\ntracks/%d/enabled = true\ntracks/%d/path = NodePath("%s")\n'
		+ 'tracks/%d/interp = 0\ntracks/%d/loop_wrap = true\ntracks/%d/keys = {\n"times": PackedFloat32Array(%s),\n'
		+ '"transitions": PackedFloat32Array(%s),\n"update": 0,\n"values": [%s]\n}\n') % [i, i, i, i, path, i, i, i, ", ".join(ts), ", ".join(tr), ", ".join(vs)]

func _f(v: float) -> String:
	var s := "%.6f" % v
	while s.ends_with("0"): s = s.left(s.length() - 1)
	if s.ends_with("."): s = s.left(s.length() - 1)
	return s
