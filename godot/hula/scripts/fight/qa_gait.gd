extends RefCounted
# OUT 0 fight gait [pics]: a tool-made fighter (WHO=autori) walks and runs beside the hero. Same stick, frame for frame: they must cover
# the same ground on the same clip frame, and hold every joint at the same angle. Pictures come in pairs, hero on the left.
const DT := 1.0 / 60.0
const Pad_ = preload("res://scripts/fight/pad.gd")
static func _bend(a: Vector3, b: Vector3, c: Vector3) -> float: return 180.0 - rad_to_deg((a - b).angle_to(c - b))
static func _pitch(a: Vector3, b: Vector3, B: Basis) -> float: var d: Vector3 = B.inverse() * (b - a); return rad_to_deg(atan2(d.z, -d.y))
static func _side(a: Vector3, b: Vector3, B: Basis) -> float: var d: Vector3 = (B.inverse() * (b - a)).normalized(); return rad_to_deg(asin(d.x))

static func angles(r) -> Dictionary:
	var o := {}; var B: Basis = r.global_basis.orthonormalized(); var hero: bool = r.get("h") != null
	for sd in ["l", "r"]:
		var P: Array[Vector3] = []
		if hero:
			for n in ["hip_", "knee_", "ankle_", "shoulder_", "elbow_", "hand_"]: P.append((r.h.j[n + ("r" if sd == "l" else "l")] as Node3D).global_position)
		else:
			for n in ["thigh_", "calf_", "foot_", "upperarm_", "lowerarm_", "hand_"]: P.append(((r.sk as Skeleton3D).global_transform * (r.sk as Skeleton3D).get_bone_global_pose(r._b(n + sd))).origin)
		o["thigh_" + sd] = _pitch(P[0], P[1], B); o["thigh out_" + sd] = _side(P[0], P[1], B); o["knee_" + sd] = _bend(P[0], P[1], P[2])
		o["upper arm_" + sd] = (B.inverse() * (P[4] - P[3])).normalized(); o["forearm_" + sd] = (B.inverse() * (P[5] - P[4])).normalized()
	return o

static func run(q, L, pics: bool) -> void:
	var who := OS.get_environment("WHO"); who = "autori" if who == "" else who
	L.cut.done_now(); q._au_seat(L, [{"who": "hero", "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}, {"who": who, "dev": 7, "team": 1, "seat": 1, "skin": 0}])
	var h = L.fighters[0]; var b = L.fighters[1]
	for k in ["walk", "run", "dash", "stride", "fric"]: q.ck("same " + k, h.ST[k] == b.ST[k], "%s %s" % [h.ST[k], b.ST[k]])
	var cam: Camera3D = null
	if pics: cam = Camera3D.new(); cam.fov = 26.0; L.arena.cam.get_parent().add_child(cam); L.vp.size = Vector2i(1280, 720); L.fx.visible = false
	for clip in ["walk", "run"]:
		var worst := {}; var total := 0.0; var cnt := 0; var shots := 0
		for w in [h, b]: w.play(clip, 1.0); w.st = "scene"; w.face = 1; w.bt = 99.0
		h.pos = Vector2(-1.1, 0); b.pos = Vector2(1.1, 0); b.depth = 0.0
		for i in 30: h.draw_pose(DT); b.draw_pose(DT)
		for i in 36:
			for w in [h, b]: w.cf = float(i) * w._cl().n / 36.0; w.bt = 99.0; w.draw_pose(DT)
			var x := angles(h.rig); var y := angles(b.rig)
			for k in x:
				var d: float = rad_to_deg((x[k] as Vector3).angle_to(y[k])) if x[k] is Vector3 else absf(x[k] - y[k])
				var kk: String = k.get_slice("_", 0); worst[kk] = maxf(worst.get(kk, 0.0), d); total += d; cnt += 1
			if cam and i % 2 == 0:
				for v in [["side", Vector3(0, 1.0, 5.6)], ["front", Vector3(4.2, 1.3, 4.0)], ["back", Vector3(-4.2, 1.3, 4.0)]]:
					if v[0] != "side" and i % 6 != 0: continue
					cam.look_at_from_position(v[1], Vector3(0, .95, 0), Vector3.UP); cam.current = true; L.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
					await q.m.get_tree().process_frame; await RenderingServer.frame_post_draw; L.vp.get_texture().get_image().save_jpg("%s/%s_%s_%02d.jpg" % [q.out, clip, v[0], shots], .93)
				shots += 1
		q.ck(clip + ": same pose", worst.values().max() < 12.0, "mean %.1f deg, worst %s" % [total / cnt, str(worst)])
	if cam: cam.queue_free(); L.arena.cam.current = true; L.fx.visible = true
	# played with the stick, the two of them on the same one
	for push in [0.5, 1.0]:
		for w in [h, b]: w.pos = Vector2(-6, 0); w.vel = Vector2.ZERO; w.push = Vector2.ZERO; w.plat = 0; w.ground = true; w.face = 1; w.lag = 0; w.rate = 1.0; w.act("idle"); w.cmd = h.Cmd.new()
		var off := 0.0; var step := 0.0; var seen := {}
		for i in 50:
			for w in [h, b]: w.cmd.stick = Vector2(push * minf(1.0, (i + 1) / (24.0 if push < 1.0 else 1.0)), 0); w.cmd.dash = 0 if push == 1.0 and i == 0 else w.cmd.dash; w.push = Vector2.ZERO; w.step()
			seen[h.st] = 1; off = maxf(off, absf(h.pos.x - b.pos.x)); step = maxf(step, absf(h.cf - b.cf) if h.clip == b.clip else 99.0)
		q.ck("stick %.1f: same ground, same step" % push, off < .02 and step < .02 and absf(h.pos.x + 6.0) > 1.0, "%s apart %.3f m, step %.3f, went %.1f m" % [seen.keys(), off, step, h.pos.x + 6.0])
