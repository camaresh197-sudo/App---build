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
	if OS.has_environment("NOHAT"): h.rig.h.j.hat.visible = false      # his arms go round the brim; without it they take the pose as written
	var cam: Camera3D = null
	if pics: cam = Camera3D.new(); cam.fov = 26.0; L.arena.cam.get_parent().add_child(cam); L.vp.size = Vector2i(1280, 720); L.fx.visible = false
	for clip in (Array(OS.get_environment("CLIPS").split(",")) if OS.has_environment("CLIPS") else ["walk", "run"]):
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

# OUT 0 fight strut [pics]: one fighter's own walk (WHO=jeff, CLIP=walk or run): how far a planted foot slides at STATS.stride, and pictures from three sides
static func solo(q, L, pics: bool) -> void:
	var who := OS.get_environment("WHO"); who = "jeff" if who == "" else who
	var clip := OS.get_environment("CLIP"); clip = "walk" if clip == "" else clip
	L.cut.done_now(); q._au_seat(L, [{"who": who, "dev": Pad_.ANY, "team": 0, "seat": 0, "skin": 0}, {"who": "hero", "dev": 7, "team": 1, "seat": 1, "skin": 0}])
	var h = L.fighters[0]; L.fighters[1].rig.visible = false; L.fighters[1].pos.x = 40.0; h.play(clip, 1.0); var n: float = h._cl().n; h.st = "scene"; h.face = 1; h.pos = Vector2.ZERO
	if clip == "walk_born": h.rig.belly_flat = 1.0
	for i in 40: h.bt = 99.0; h.draw_pose(DT)
	var sk: Skeleton3D = h.rig.get("sk"); var feet := []; var low := 9.0; var high := -9.0; var line := []
	var fz: Vector3 = h.rig.global_basis.orthonormalized() * Vector3(0, 0, 1); var fx: Vector3 = h.rig.global_basis.orthonormalized() * Vector3(1, 0, 0)
	for i in 36:
		h.cf = i; h.bt = 99.0; h.draw_pose(DT); var p: Vector3 = ((sk.global_transform * sk.get_bone_global_pose(h.rig._b("foot_l"))).origin if h.rig.has_method("_b") else h.rig.pts["LF"] as Vector3) - h.global_position; feet.append(p)
		if i <= 18: low = minf(low, p.y); high = maxf(high, p.y); line.append(snappedf(p.dot(fx), .001))
	var per: float = (feet[2].dot(fz) - feet[16].dot(fz)) / 14.0 * 60.0
	if clip.begins_with("walk"): print("planted foot goes back %.2f m/s at rate 1 (stride %.2f); height %.3f..%.3f; off his middle line %s..%s" % [per, h.ST.stride, low, high, line.min(), line.max()])
	if not pics: return
	var cam := Camera3D.new(); cam.fov = 26.0; L.arena.cam.get_parent().add_child(cam); L.vp.size = Vector2i(720, 900); L.fx.visible = false; L.vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var c := Vector3(0, 1.15, 0); var N := int(maxf(18.0, n / 2.0 if clip.begins_with("walk") else 18.0))
	if OS.get_environment("EVERY") != "": N = int(n)      # EVERY=1: a picture of every single frame
	for i in N:
		h.cf = i * n / N; h.bt = 99.0; if h.rig.has_method("dress"): h.rig.dress(h, L, DT); h.laced = 1.0 if OS.get_environment("BOW") != "" else 0.0
		h.draw_pose(DT); h.position.x = 0.0
		for v in [["game", Vector3(0, .6, 6.3)], ["front", fz * 6.3], ["side", fx * -6.3 if fx.z < 0 else fx * 6.3], ["back", fz * -5.0 + fx * (3.8 if fx.z > 0 else -3.8)]]:
			if v[0] == "back" and i % 3 != 0: continue
			if OS.get_environment("VIEW") != "" and v[0] != OS.get_environment("VIEW"): continue
			cam.look_at_from_position(c + v[1] + Vector3(0, .15, 0), c, Vector3.UP); cam.current = true
			await q.m.get_tree().process_frame; await RenderingServer.frame_post_draw; L.vp.get_texture().get_image().save_jpg("%s/%s_%s_%02d.jpg" % [q.out, clip, v[0], i], .93)

# OUT 0 fight strutbake: writes art/jeff_strut.res, the same walk as an animation for the shows (boss.gd puts it in place of his "walk").
# The body comes from the fight; cape, hair, face and the rest keep the tracks of the walk he had
static func bake(L) -> void:
	L.cut.done_now(); var r = load("res://scripts/fight/rig_jeff.gd").new(); L.arena.cam.get_parent().add_child(r); r.build()
	var A := preload("res://scripts/fight/anim.gd"); var c: Dictionary = preload("res://scripts/fight/moves_jeff.gd").strut(preload("res://scripts/fight/moves_jake.gd").stance())
	var a: Animation = (r.ap as AnimationPlayer).get_animation("walk").duplicate(true); var sk: Skeleton3D = r.sk; var root := ""; var used := {}
	for t in a.get_track_count():
		if a.track_get_type(t) == Animation.TYPE_ROTATION_3D: root = String(a.track_get_path(t).get_concatenated_names()); break
	for b in r.NM.values():
		if b != "" and sk.find_bone(b) >= 0 and not (b in ["jaw", "belly"]) and not b.begins_with("eye"): used[b] = sk.find_bone(b)
	for t in range(a.get_track_count() - 1, -1, -1):
		if a.track_get_type(t) != Animation.TYPE_BLEND_SHAPE and used.has(String(a.track_get_path(t).get_concatenated_subnames())): a.remove_track(t)
	var rot := {}; var hips: String = r.NM.pelvis; var pt := a.add_track(Animation.TYPE_POSITION_3D); a.track_set_path(pt, NodePath(root + ":" + hips))
	for b in used: rot[b] = a.add_track(Animation.TYPE_ROTATION_3D); a.track_set_path(rot[b], NodePath(root + ":" + b))
	for i in 33:
		r.apply(A.sample(c, fmod(i * 36.0 / 32.0, 36.0)), DT); var t: float = a.length * i / 32.0
		a.position_track_insert_key(pt, t, sk.get_bone_pose_position(used[hips]))
		for b in used: a.rotation_track_insert_key(rot[b], t, sk.get_bone_pose_rotation(used[b]))
	a.loop_mode = Animation.LOOP_LINEAR; print("strutbake ", a.length, " s, ", used.size(), " bones of ", root, " save ", ResourceSaver.save(a, "res://art/jeff_strut.res", ResourceSaver.FLAG_COMPRESS))
