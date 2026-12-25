extends Node
# test helper: args after "--": out.png frames [play]
# Every harness run starts from the same RNG state, so clip/hat logs and face renders are reproducible.
# Pass seed=<n> anywhere in the args to use a different one; normal launches are untouched.
const SEED := 20261118
func _ready() -> void:
	await get_tree().process_frame
	var a := OS.get_cmdline_user_args()
	if a.size() < 2:
		queue_free()   # normal launch (no "-- out.png frames ..." args): this is only a test helper
		return
	var sd := SEED
	for arg in a:
		if arg.begins_with("seed="): sd = int(arg.substr(5))
	seed(sd)   # shotter is a child, so this runs before main/_ready builds the hero: even its first randf is repeatable
	print("shotter: rng seed %d" % sd)
	var m = get_parent()
	if a.size() > 2 and a[2] == "play": m.start_run()
	if a.size() > 2 and a[2] == "secret":
		m.state = m.S.SECRET
		if a.size() > 3:
			m.menu.song_test = a[3]; m.snd.vox_only = a.size() > 4 and a[4] == "voxonly"; m.snd.start_music(a[3])
	if a.size() > 2 and a[2] == "timing":
		# TIMING tab: a[3]=line id, a[4]=word index (optional, opens the IPA/length editor)
		m.state = m.S.SECRET
		m.menu.song_test_tab = 3
		if a.size() > 3: m.menu.timing_sel = a[3]
		if a.size() > 4: m.menu.timing_word = int(a[4])
		if a.size() > 5 and a[5] == "play":
			# force the sketch path (one phone length edit), then start PLAY
			m.menu._timing_load()
			m.menu.timing_word = maxi(0, m.menu.timing_word)
			m.menu._timing_phone_dur(0.02)
			m.menu._timing_play(m.menu.timing_sel)
		if a.size() > 5 and a[5] == "pick":
			m.menu._timing_load()
			m.menu.timing_menu_open = true
		if a.size() > 5 and a[5] == "ipa":
			m.menu._timing_load()
			m.menu.timing_word = 0
			m.menu.timing_phone = 0
			m.menu._timing_phone_set("a")
		if a.size() > 5 and a[5] == "before":
			m.menu._timing_load()
			m.menu._timing_play_before(m.menu.timing_sel)
	if a.size() > 3 and a[2] == "hub": m.menu.open_hub(int(a[3]))
	if a.size() > 3 and a[2] == "title":      # the title card at given song times: DIR 0 title "0.5,9,40" (seconds into the loop, needs --fixed-fps)
		for i in 3: await get_tree().process_frame
		for ts in a[3].split(","):
			var tt := float(ts); m.snd.beat_t = m.snd.now - maxf(0.0, tt - 1.2); m.card.open_t = maxf(0.0, tt - 1.2)
			for i in 200:
				await get_tree().process_frame
				if m.snd.title_time() >= tt or m.snd.now - m.snd.beat_t >= tt: break
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/t%06.2f.png" % [a[0], tt])
		if a.size() > 4 and a[4] == "leave":      # out to the wardrobe and the map and back: everything the card changed must be put back
			var o := [m.hero3d.vp.size, m.hero3d.cam.fov, m.hero3d.yaw]
			for st in ["hub", "back", "map", "play"]:
				if st == "hub": m.menu.open_hub(1)
				elif st == "back": m.menu.close_hub()
				elif st == "map":      # by the hub's own RIDE button: it must land on the map, there is no endless run
					m.menu.open_hub(0)
					for i in 3: await get_tree().process_frame
					for b in m.buttons.duplicate():
						if (b[0] as Rect2).size == Vector2(82, 36): (b[1] as Callable).call()
				else: m.start_run("a1_1", 150)
				for i in 40: await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/%s.png" % [a[0], st])
				print("title leave ", st, " hub ", m.menu.in_hub, " map ", m.map.in_map, " state ", m.state, " card ", m.card.on, " hero ", m.hero3d.vp.size, " fov ", m.hero3d.cam.fov, " yaw ", m.hero3d.yaw, " song ", m.snd.cur, " ", m.snd.title_p.playing, " kids ", m.hero3d.vp.get_child_count(), " was ", o)
		if a.size() > 6 and a[4] == "clip":       # DIR 0 title "0" clip FROM TO [FPS]: every frame as a jpg (FPS 24 unless given; run with the same --fixed-fps)
			var from := float(a[5]); var fps := float(a[7]) if a.size() > 7 else 24.0; var pre := minf(from, 1.5); m.snd.beat_t = m.snd.now - from + pre; m.card.open_t = from - pre; var n := 0      # a run-up, so his pose has settled
			while n < int((float(a[6]) - from) * fps):
				await RenderingServer.frame_post_draw
				if m.snd.now - m.snd.beat_t >= from - 0.001: get_viewport().get_texture().get_image().save_jpg("%s/f%05d.jpg" % [a[0], int(round(from * fps)) + n], 0.93); n += 1
				await get_tree().process_frame
		get_tree().quit(); return
	if a.size() > 2 and a[2] == "map":
		m.open_map()   # a[3]=act, a[4]=node (both optional) so a locked node can be reviewed too
		if a.size() > 3: m.map.act = int(a[3])
		if a.size() > 4: m.map.sel = int(a[4])
	if a.size() > 2 and a[2] == "boss":
		await _boss_run(a, m)
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "anthem":
		await _anthem_run(a, m)
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "pillar":
		await _pillar_run(a, m)
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "jake":
		await _jake_run(a, m)
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "hand":
		await _hand_run(a, m)
		get_tree().quit()
		return
	var n := int(a[1])
	if a.size() > 2 and a[2] == "anim":
		# record the face: a[0]=out dir, a[3]=fps. Timeline of expressions below; one png per frame.
		var h3 = m.hero3d
		m.set_process(false)
		var fps := int(a[3])
		h3.fixed_dt = 1.0 / fps
		h3.pvp.size = Vector2i(360, 360)
		h3.portrait_on = true
		var tl := [[0.0, "grin"], [1.2, "laugh"], [2.6, "worried"], [3.8, "sob"], [5.6, "rage"], [7.0, "smug"], [8.2, "surprise"], [9.2, "grin"]]
		var total := 10.4
		var idx := 0
		for f in int(total * fps):
			var tt: float = float(f) / fps
			while idx < tl.size() and tl[idx][0] <= tt:
				h3.set_expr(tl[idx][1]); idx += 1
			h3.gaze = Vector2(sin(tt * 0.9) * 0.7, sin(tt * 0.6) * 0.3)
			h3.talk = 1.0 if tt > 9.3 else 0.0
			h3.pose(tt * 3.2)
			await get_tree().process_frame
			await get_tree().process_frame
			h3.ptex().get_image().save_png("%s/f%04d.png" % [a[0], f])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "legs":
		var hl = m.hero3d
		m.set_process(false)
		hl.fixed_dt = 1.0 / 30.0
		var lg := FileAccess.open("/tmp/legs.log", FileAccess.WRITE)
		for mode in ["hula", "dance"]:
			hl.gesture(mode); hl.gest_cur = mode; hl.gk = 1.0 if mode != "hula" else 0.0
			var mn := Vector3(9, 9, 9); var mx := Vector3(-9, -9, -9)
			for f in 90:
				hl._clock = f / 30.0
				hl.pose(f / 30.0 * 3.2)
				var p1: Vector3 = (hl.j["ankle_l"] as Node3D).global_position
				mn = mn.min(p1); mx = mx.max(p1)
			lg.store_line("%s left ankle range: x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f" % [mode, mn.x, mx.x, mn.y, mx.y, mn.z, mx.z])
		lg.close()
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "face":
		# a[0]=out dir, a[3]=comma list of expressions: each is held 1 s (24 fps, springs and couplings running), portrait saved at the end
		var hf = m.hero3d
		m.set_process(false)
		hf.fixed_dt = 1.0 / 24.0
		hf.portrait_on = true
		hf.pvp.size = Vector2i(640, 640)
		hf.auto_blink = false
		hf.gesture("hula")
		var fyaws: PackedStringArray = (a[4] if a.size() > 4 else "0").split(",")   # a[4] optional: yaw list (front 0, three-quarter 0.6, side 1.57)
		for nm in a[3].split(","):
			hf.set_expr(nm, false)
			for k in fyaws.size():
				hf.yaw = float(fyaws[k])
				for f in 24:
					hf.pose(f / 24.0)
					await get_tree().process_frame
				hf.ptex().get_image().save_png("%s/%s%s.png" % [a[0], nm, "" if fyaws.size() == 1 else "_y%d" % k])
		get_tree().quit()
		return
	if a.size() > 4 and a[2] == "seq":
		# continuous clip with the springs running: a[3]=gesture, a[4]=seconds; one png per frame at 24 fps
		var hs = m.hero3d
		m.set_process(false)
		hs.fixed_dt = 1.0 / 24.0
		hs.vp.size = Vector2i(420, 570)
		hs.gesture(a[3])
		var nf := int(float(a[4]) * 24.0)
		for f in nf:
			hs.pose(f / 24.0 * 3.2)
			await get_tree().process_frame
			hs.tex().get_image().save_png("%s/f%04d.png" % [a[0], f])
		get_tree().quit()
		return
	if a.size() > 6 and a[2] == "beats":
		# exact poses of a gesture on the beat grid: a[3]=gesture, a[4]=first beat, a[5]=last beat, a[6]=step,
		# a[7]=yaws (comma list, default "0"). Muscle lag off (snap), hat clearance on. One png per (yaw, beat): y<k>_<i>.png
		var hb2 = m.hero3d
		m.set_process(false)
		hb2.fixed_dt = 1.0 / 30.0
		hb2.vp.size = Vector2i(420, 570)
		hb2.gesture(a[3]); hb2.gest_cur = a[3]; hb2.gk = 1.0
		hb2.beat_on = true
		var yws: PackedStringArray = (a[7] if a.size() > 7 else "0").split(",")
		for k in yws.size():
			hb2.yaw = float(yws[k])
			var bb := float(a[4]); var i := 0
			while bb <= float(a[5]) + 0.0001:
				hb2._phrase0 = 0.0; hb2.beat = bb; hb2._clock = 2.0
				hb2.snap = true; hb2.pose(0.0)
				await get_tree().process_frame
				await get_tree().process_frame
				hb2.tex().get_image().save_png("%s/y%d_%03d.png" % [a[0], k, i])
				bb += float(a[6]); i += 1
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "views":
		# a[3] = gesture; renders front / side / back / three-quarter at time a[4]
		var hv = m.hero3d
		m.set_process(false)
		hv.fixed_dt = 1.0 / 30.0
		hv.vp.size = Vector2i(600, 800)
		hv.gesture(a[3]); hv.gest_cur = a[3]; hv.gk = 1.0 if a[3] != "hula" else 0.0
		var k := 0
		for yw in [0.0, 1.57, 3.14, -0.8]:
			hv.yaw = yw
			hv._clock = float(a[4]) if a.size() > 4 else 2.4
			hv.beat_on = false; hv.gest_t = (float(a[4]) if a.size() > 4 else 0.0) / hv.BPS      # a gesture runs on gest_t: a[4] is its beat (it was ignored before)
			hv.snap = true; hv.pose(float(a[4]) * 3.2 if a.size() > 4 else 1.0)
			await get_tree().process_frame
			await get_tree().process_frame
			hv.tex().get_image().save_png("%s/v%d.png" % [a[0], k]); k += 1
		get_tree().quit()
		return
	if a.size() > 4 and a[2] == "clapsim":
		# a[3] gesture, a[4] beats: run the game's frames (60 fps, muscle lag on) and print the palm-to-palm gap per frame,
		# the gap being the distance between the two palm centres minus the two palms' thickness (3.4 cm): <= 0 is a touch
		var cs2 = m.hero3d
		m.set_process(false)
		cs2.fixed_dt = 1.0 / 60.0
		cs2.gesture(a[3]); cs2.gest_cur = a[3]; cs2.gk = 1.0
		cs2.yaw = 0.0; cs2.beat_on = false; cs2.snap = false; cs2.gest_t = 0.0
		var nf := int(float(a[4]) * 60.0 / cs2.BPS)
		var lh2 := cs2.j.hand_l as Node3D; var rh2 := cs2.j.hand_r as Node3D
		for f in nf + 120:
			cs2.pose(0.0)
			if f >= 120:
				var g := (lh2.to_global(Vector3(0, -0.045, 0)) - rh2.to_global(Vector3(0, -0.045, 0))).length() - 0.034
				print("clapsim b=%.3f gap_cm %.1f" % [cs2.gest_t * cs2.BPS, g * 100.0])
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "clapfit":
		# a[3] gesture, a[4] beat, a[5] side, a[6] start (12 values, right-arm convention, as GRIP_*): fit the arm so the palm
		# faces the midline, its centre 1.7 cm off it (two palms touch), at the start's height and depth, fingers up and forward
		var cf = m.hero3d
		m.set_process(false)
		cf.fixed_dt = 1.0 / 30.0
		cf.gesture(a[3]); cf.gest_cur = a[3]; cf.gk = 1.0
		cf.yaw = 0.0; cf.beat_on = false; cf.gest_t = float(a[4]) / cf.BPS; cf.snap = true; cf.pose(0.0)
		await get_tree().process_frame
		var cs: String = a[5]; var cd := -1.0 if cs == "l" else 1.0
		var rinv := (cf.root as Node3D).global_transform.affine_inverse()
		var mid: float = (rinv * (cf.j.chest as Node3D).global_position).x
		if a[6] == "live":      # measure the game's own pose: each palm centre's distance from the midline, and its normal
			cf.gest_t = float(a[4]) / cf.BPS - cf.fixed_dt; cf.pose(0.0)      # pose() steps the clock one frame before posing: land on the beat itself
			mid = (rinv * (cf.j.chest as Node3D).global_position).x
			for ls in ["l", "r"]:
				var lh := cf.j["hand_" + ls] as Node3D
				print("clapfit live %s t=%s %s palm_cm %s (mid %.1f) N %s" % [a[3], a[4], ls, (rinv * lh.to_global(Vector3(0, -0.045, 0))) * 100.0, mid * 100.0, (rinv.basis * (lh.global_basis * Vector3(0, 0, 1))).normalized()])
			if a.size() > 7:      # debug: the game's joint angles, then the fit's (_hg_set with the given values) on side a[5]
				for jn in ["clav_", "shoulder_", "elbow_", "fore_", "hand_"]: print("dbg game ", jn, (cf.j[jn + cs] as Node3D).rotation)
				var pd: Array = Array(a[7].split(",")).map(func(x): return float(x))
				_hg_set(cf, cs, cd, pd, pd[11])
				for jn in ["clav_", "shoulder_", "elbow_", "fore_", "hand_"]: print("dbg fit  ", jn, (cf.j[jn + cs] as Node3D).rotation)
			get_tree().quit()
			return
		var p0: Array = Array(a[6].split(",")).map(func(x): return float(x))
		# a[7] (optional) finger elevation in degrees: the hands cross at contact (one hand's fingers forward, the other's up)
		var el := deg_to_rad(float(a[7]) if a.size() > 7 else 53.0)
		var FT := Vector3(0, sin(el), cos(el))
		var os := "r" if cs == "l" else "l"
		_hg_set(cf, os, -cd, p0, p0[11]); _hg_set(cf, cs, cd, p0, p0[11])
		var hn := cf.j["hand_" + cs] as Node3D
		var T0 := (rinv * hn.to_global(Vector3(0, -0.045, 0)) + rinv * (cf.j["hand_" + os] as Node3D).to_global(Vector3(0, -0.045, 0))) * 0.5      # both palms meet at one point
		var T := Vector3(mid + cd * (float(a[8]) if a.size() > 8 else 0.017), T0.y, T0.z)      # a[8]: palm centre's distance off the midline (m)
		var cost := func(p: Array) -> float:
			_hg_set(cf, cs, cd, p, p[11])
			var pc := rinv * hn.to_global(Vector3(0, -0.045, 0))
			var N := (rinv.basis * (hn.global_basis * Vector3(0, 0, 1))).normalized(); var F := (rinv.basis * (hn.global_basis * Vector3(0, -1, 0))).normalized()
			return (pc - T).length_squared() / 0.0001 + 60.0 * (1.0 - N.dot(Vector3(-cd, 0, 0))) + 20.0 * (1.0 - F.dot(FT)) + 30.0 * (pow(maxf(0.0, absf(p[5]) - 0.8), 2.0) + pow(maxf(0.0, absf(p[6]) - 0.5), 2.0))
		var p := p0.duplicate(); var best: float = cost.call(p); var st := 0.2
		while st > 0.002:
			var moved := false
			for i in [0, 1, 2, 3, 4, 5, 6, 7]:
				for sg in [1.0, -1.0]:
					var q := p.duplicate(); q[i] = q[i] + sg * st
					var cq: float = cost.call(q)
					if cq < best: best = cq; p = q; moved = true
			if not moved: st *= 0.5
		cost.call(p)
		var pc2 := rinv * hn.to_global(Vector3(0, -0.045, 0))
		var N2 := (rinv.basis * (hn.global_basis * Vector3(0, 0, 1))).normalized(); var F2 := (rinv.basis * (hn.global_basis * Vector3(0, -1, 0))).normalized()
		print("clapfit %s t=%s %s cost %.2f palm_off_mid_cm %.1f N %s F %s p %s" % [a[3], a[4], cs, best, (pc2.x - mid) * 100.0 * cd, N2, F2, p.map(func(x): return snappedf(x, 0.001))])
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "palmface":
		# a[3] gesture, a[4] beat, a[5] side: sweep the forearm twist (right-arm convention, as GRIP_* index 7) on top of the
		# posed arm and print the palm normal and finger direction in the body frame, and the twist that turns the palm to the midline
		var pf = m.hero3d
		m.set_process(false)
		pf.fixed_dt = 1.0 / 30.0
		pf.gesture(a[3]); pf.gest_cur = a[3]; pf.gk = 1.0
		pf.yaw = 0.0; pf.beat_on = false; pf.gest_t = float(a[4]) / pf.BPS; pf.snap = true; pf.pose(0.0)
		await get_tree().process_frame
		var ps: String = a[5]; var pd := -1.0 if ps == "l" else 1.0
		var fo := pf.j["fore_" + ps] as Node3D; var hn := pf.j["hand_" + ps] as Node3D
		var ry0: float = fo.rotation.y
		var rb := (pf.root as Node3D).global_basis.inverse()
		var best := -2.0; var bt := 0.0
		for k in 125:
			var tw := -3.1 + k * 0.05
			fo.rotation.y = ry0 + pd * tw
			var N := (rb * (hn.global_basis * Vector3(0, 0, 1))).normalized(); var F := (rb * (hn.global_basis * Vector3(0, -1, 0))).normalized()
			var sc := N.dot(Vector3(-pd, 0, 0))
			if sc > best: best = sc; bt = tw
		fo.rotation.y = ry0
		var N0 := (rb * (hn.global_basis * Vector3(0, 0, 1))).normalized()
		fo.rotation.y = ry0 + pd * bt
		var N1 := (rb * (hn.global_basis * Vector3(0, 0, 1))).normalized(); var F1 := (rb * (hn.global_basis * Vector3(0, -1, 0))).normalized()
		print("palmface %s t=%s %s  now N=%s  best twist %.2f -> N=%s F=%s dot %.3f" % [a[3], a[4], ps, N0, bt, N1, F1, best])
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "hipgrip":
		# hand-on-hip solver. a[3] gesture, a[4] beat of the move, a[5] side (l|r), a[6] optional "eval" + a[7] comma list of the 11 grip values
		# (right-arm convention: sx,sy,sz,ex,ez,hx,hz,twist,thumb x,y,z,curl) to measure instead of solve.
		# Torso = the skinned suit in the posed frame (CPU skinning), as radius per (height, angle) round the pelvis axis.
		var hg = m.hero3d
		m.set_process(false)
		hg.fixed_dt = 1.0 / 30.0
		hg.gesture(a[3]); hg.gest_cur = a[3]; hg.gk = 1.0
		hg.yaw = 0.0; hg.beat_on = false; hg.gest_t = float(a[4]) / hg.BPS; hg.snap = true; hg.pose(0.0)      # a[4] = the move's beat
		await get_tree().process_frame
		var gs: String = a[5]
		var gd: float = -1.0 if gs == "l" else 1.0
		var res := _hg_solve(hg, gs, gd, a[6] == "eval" if a.size() > 6 else false, a[7] if a.size() > 7 else "")
		print("hipgrip ", a[3], " t=", a[4], " side=", gs, " ", res)
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "hands":
		# hand close-ups: a[3] gesture at beat a[4] of the move (views ignores time; this does not). Each hand from front, its own
		# outer side, back and three-quarter front, 0.45 m from the wrist, hat hidden -> <side><k>.png (l0..l3, r0..r3)
		var hh = m.hero3d
		m.set_process(false)
		hh.fixed_dt = 1.0 / 30.0
		hh.vp.size = Vector2i(500, 500)
		hh.j.hat.visible = false
		hh.gesture(a[3]); hh.gest_cur = a[3]; hh.gk = 1.0 if a[3] != "hula" else 0.0
		hh.yaw = 0.0; hh.beat_on = false; hh.gest_t = (float(a[4]) if a.size() > 4 else 0.0) / hh.BPS
		hh.snap = true; hh.pose(0.0)
		await get_tree().process_frame
		for hs in ["l", "r"]:
			var dd := -1.0 if hs == "l" else 1.0
			var kh := 0
			for yw in [0.0, dd * 1.57, 3.14, dd * 0.7]:
				var pc: Vector3 = (hh.j["hand_" + hs] as Node3D).global_position
				var dh: float = float(yw) + hh.root.rotation.y
				hh.cam.look_at_from_position(pc + Vector3(sin(dh), 0.12, cos(dh)) * 0.45, pc)
				await get_tree().process_frame
				await get_tree().process_frame
				hh.tex().get_image().save_png("%s/%s%d.png" % [a[0], hs, kh]); kh += 1
		var wc: Vector3 = ((hh.j["hand_l"] as Node3D).global_position + (hh.j["hand_r"] as Node3D).global_position) * 0.5
		var kw := 0
		for yw in [0.0, 1.57, 3.14, -0.8]:       # waist shots: both hands and both hips -> w0..w3.png
			var dw: float = float(yw) + hh.root.rotation.y
			hh.cam.look_at_from_position(wc + Vector3(sin(dw), 0.15, cos(dw)) * 1.0, wc)
			await get_tree().process_frame
			await get_tree().process_frame
			hh.tex().get_image().save_png("%s/w%d.png" % [a[0], kw]); kw += 1
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "neckpose":
		# deterministic neck close-ups (posed like "views", framed like "dancecam", hat hidden), for before/after checks:
		# a[0]=out dir, a[3]=comma-separated gestures, a[4]=comma-separated times, a[5]=comma-separated yaws (default 0,1.57,3.14)
		var hn = m.hero3d
		m.set_process(false)
		hn.fixed_dt = 1.0 / 30.0
		# a[6]=image px (default 300), a[7]=comma-separated node names to hide (e.g. neck_code_skinned), for finding which mesh shows
		var npx := int(a[6]) if a.size() > 6 and a[6] != "" else 300
		hn.vp.size = Vector2i(npx, npx)
		hn.j.hat.visible = false
		var yaws: Array = ["0", "1.57", "3.14"]
		if a.size() > 5 and a[5] != "": yaws = Array(a[5].split(","))
		var hide_names: Array = []
		if a.size() > 7: hide_names = Array(a[7].split(","))
		for g in a[3].split(","):
			hn.gesture(g); hn.gest_cur = g; hn.gk = 1.0 if g != "hula" else 0.0
			for tt in a[4].split(","):
				for yw in yaws:
					hn.yaw = 0.0
					hn._clock = float(tt)
					hn.snap = true; hn.pose(float(tt) * 3.2)
					for hname in hide_names:
						var found: Array = hn.find_children(String(hname), "Node3D", true, false)
						for hnode in found: (hnode as Node3D).visible = false
						if found.is_empty(): print("neckpose: no node ", hname)
					await get_tree().process_frame
					var nc: Vector3 = (hn.j.chest as Node3D).to_global(Vector3(0.0, 0.22, 0.0))
					var dy: float = float(yw) + hn.root.rotation.y
					hn.cam.look_at_from_position(nc + Vector3(sin(dy), 0.05, cos(dy)) * 0.6, nc)
					await get_tree().process_frame
					await get_tree().process_frame
					hn.tex().get_image().save_png("%s/%s_%s_%s.png" % [a[0], g, tt, yw])
					# head-space heights on the throat front (z 0.03) and the chin (z 0.07), as image rows: to read off the collar
					var hxf: Transform3D = (hn.fr.head as Node3D).global_transform
					var rows_s := ""
					for hy in [-0.10, -0.118, -0.13, -0.14, -0.15, -0.16, -0.17, -0.18, -0.20]:
						var pz := 0.07 if hy > -0.125 else 0.031
						rows_s += " %.3f:%d" % [hy, int(hn.cam.unproject_position(hxf * Vector3(0.0, hy, pz)).y)]
					print("neckrows %s_%s_%s%s" % [g, tt, yw, rows_s])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "auto":
		# menu auto-dance test: simulate the title screen for 12 s, log gesture state
		var ha = m.hero3d
		m.set_process(false)
		ha.fixed_dt = 1.0 / 30.0; ha.auto_dance = true
		var lg := FileAccess.open("/tmp/auto.log", FileAccess.WRITE)
		for f in 360:
			ha.pose(f / 30.0 * 3.2)
			if f % 15 == 0: lg.store_line("t=%.1f clock=%.2f want=%s cur=%s gk=%.2f" % [f / 30.0, ha._clock, ha.gest, ha.gest_cur, ha.gk])
		lg.close()
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "gest":
		# gesture test: a[0]=out dir, a[3]=gesture names; 6 frames across 1.3 s each, one png per frame
		var hg = m.hero3d
		m.set_process(false)
		hg.fixed_dt = 1.0 / 30.0
		for nm in String(a[3]).split(","):
			hg.gesture(nm); hg.gest_cur = nm; hg.gk = 1.0
			for fi in 6:
				hg._clock = 2.0 + fi * 0.25
				hg.snap = true; hg.pose(0.0)
				await get_tree().process_frame
				await get_tree().process_frame
				hg.tex().get_image().save_png("%s/%s_%d.png" % [a[0], nm, fi])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "arms":
		# arm test: a[0]=out dir. Four phases of the hula sweep, then each reaction held, one png (whole body) per pose.
		var h4 = m.hero3d
		m.set_process(false)
		h4.fixed_dt = 1.0 / 30.0
		h4.vp.size = Vector2i(420, 570)
		var poses := [["w0", "", 0.0], ["w1", "", 1.57], ["w2", "", 3.14], ["w3", "", 4.71], ["flinch", "flinch", 0.0], ["cheer", "cheer", 0.0], ["limp", "limp", 0.0]]
		for ps in poses:
			h4.arm_kick(ps[1], 999.0 if ps[1] != "" else 0.0)
			for i in 40:
				h4.pose(ps[2])
			await get_tree().process_frame
			await get_tree().process_frame
			h4.tex().get_image().save_png("%s/%s.png" % [a[0], ps[0]])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "portrait":
		var h2 = m.hero3d
		m.start_run()
		if a.size() > 3: h2.set_expr(a[3], true)
		for i in n:
			await get_tree().process_frame
		h2.ptex().get_image().save_png(a[0])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "headdims":
		# head and neck vertices in head space, for proportion checks against anthropometric data (tools/neck_dims.py):
		# a[0]=out file; one line per vertex "part x y z". Waits for the code head and neck to be built.
		var hh = m.hero3d
		for i in 30:
			await get_tree().process_frame
		var f := FileAccess.open(a[0], FileAccess.WRITE)
		for part in [["head", hh.fr.head], ["neck", hh._neck]]:
			var mi := part[1] as MeshInstance3D
			if mi == null or mi.mesh == null: continue
			for s in mi.mesh.get_surface_count():
				var sa: Array = mi.mesh.surface_get_arrays(s)
				var vv: PackedVector3Array = sa[Mesh.ARRAY_VERTEX]
				var nn: PackedVector3Array = sa[Mesh.ARRAY_NORMAL] if sa[Mesh.ARRAY_NORMAL] != null else PackedVector3Array()
				var cc: PackedColorArray = sa[Mesh.ARRAY_COLOR] if sa[Mesh.ARRAY_COLOR] != null else PackedColorArray()
				for k in vv.size():
					var v: Vector3 = vv[k]
					var nv: Vector3 = nn[k] if k < nn.size() else Vector3.ZERO
					var cv: Color = cc[k] if k < cc.size() else Color.WHITE
					# columns 5-10 (normal, colour) are ignored by tools/neck_dims.py
					f.store_line("%s %.5f %.5f %.5f %.3f %.3f %.3f %.3f %.3f %.3f" % [part[0], v.x, v.y, v.z, nv.x, nv.y, nv.z, cv.r, cv.g, cv.b])
		# a[3]="suit": also the suit jacket's bind-pose vertices in head space, posed at rest (no dance), for collar height checks
		if a.size() > 3 and a[3] == "suit":
			m.set_process(false); hh.snap = true; hh.pose(0.0)
			await get_tree().process_frame
			var hinv: Transform3D = (hh.fr.head as Node3D).global_transform.affine_inverse()
			for jm in hh.find_children("suit_jacket", "MeshInstance3D", true, false):
				var jmi := jm as MeshInstance3D
				if not jmi.is_visible_in_tree(): continue
				var xf: Transform3D = hinv * jmi.global_transform
				for s2 in jmi.mesh.get_surface_count():
					for v2 in (jmi.mesh.surface_get_arrays(s2)[Mesh.ARRAY_VERTEX] as PackedVector3Array):
						var q2: Vector3 = xf * v2
						f.store_line("suit %.5f %.5f %.5f" % [q2.x, q2.y, q2.z])
		f.close()
		for mn in hh.find_children("*", "MeshInstance3D", true, false):
			if (mn as MeshInstance3D).is_visible_in_tree(): print("mesh ", mn.name)
		print("headdims written")
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "dancecam":
		# title-screen dance, neck close-up: a[0]=out dir, a[3]=yaw, a[4]=frames, a[5]=save every n frames, a[6]=distance (0.6)
		# The menu keeps running (auto-dance cycles the moves as on the phone); the hat is hidden so the collar shows.
		var hd = m.hero3d
		hd.fixed_dt = 1.0 / 30.0
		hd.vp.size = Vector2i(400, 400)
		hd.j.hat.visible = false
		var dyaw := float(a[3]); var nfr := int(a[4]); var every := int(a[5])
		var ddist := float(a[6]) if a.size() > 6 else 0.6
		for f in nfr:
			await get_tree().process_frame
			var nc: Vector3 = (hd.j.chest as Node3D).to_global(Vector3(0.0, 0.22, 0.0))   # just above the collar
			hd.cam.look_at_from_position(nc + Vector3(sin(dyaw + hd.root.rotation.y), 0.05, cos(dyaw + hd.root.rotation.y)) * ddist, nc)
			if f % every == 0:
				await get_tree().process_frame
				hd.tex().get_image().save_png("%s/d%04d.png" % [a[0], f])
			if hd._neck != null:
				# neck base (bottom ring centre, head space y -0.235) in chest space: how far it leaves its rest spot
				var nb: Vector3 = (hd.j.chest as Node3D).to_local(hd._neck.to_global(Vector3(0.0, -0.235, -0.022)))
				var hp: Vector3 = (hd.j.chest as Node3D).to_local((hd.fr.head as Node3D).global_position)
				print("dancecam %d %s base %.3f %.3f %.3f head %.3f %.3f %.3f" % [f, hd.gest_cur, nb.x, nb.y, nb.z, hp.x, hp.y, hp.z])
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "sheet":
		# face sheet: a[0]=out dir, a[3]=comma-separated expression names; one png per expression (hat hidden, face close-up)
		var h = m.hero3d
		m.set_process(false)   # the game loop would keep setting the menu mood
		h.auto_blink = false
		h.fixed_dt = 1.0 / 24.0   # no wall-clock dt: the face's breathing/twitch channels must be repeatable too
		# v18 zoom: a[6] = camera distance in m (default 0.82), a[7] = viewport px (default 400), a[8] = "ear" aims at the right ear
		var dist := float(a[6]) if a.size() > 6 and a[6] != "" else 0.82
		var px := int(a[7]) if a.size() > 7 and a[7] != "" else 400
		h.vp.size = Vector2i(px, px)
		var fyaw := float(a[4]) if a.size() > 4 else 0.0     # orbit the face camera so the profile can be checked too
		var fc: Vector3 = (h.fr["head"] as Node3D).global_position   # orbit around the head itself (it sits ~10 cm right of the body axis)
		if a.size() > 8 and a[8] == "ear":
			fc = (h.fr["head"] as Node3D).to_global(Vector3(0.0, 0.002, -0.004))   # the ear's centre in head space (see _ear)
		elif a.size() > 8 and a[8].begins_with("aim:"):
			var av := a[8].substr(4).split(",")   # aim at a head-space point, e.g. aim:0,-0.06,0.08 for the mouth
			fc = (h.fr["head"] as Node3D).to_global(Vector3(float(av[0]), float(av[1]), float(av[2])))
		h.cam.look_at_from_position(fc + Vector3(sin(fyaw), 0.0, cos(fyaw)) * dist, fc)
		if a.size() > 5 and a[5] == "nohead": h.fr["head"].visible = false
		h.j.hat.visible = false
		for nm in a[3].split(","):
			h.set_expr(nm, true)
			h.pose(0.0)
			h.set_expr(nm, true)
			h.pose(0.0)
			await get_tree().process_frame
			await get_tree().process_frame
			h.tex().get_image().save_png(a[0] + "/" + nm + ".png")
		if a.size() > 9 and a[9] != "":
			# a[9] = comma-separated head-space x planes to project: prints "proj y z px py" so marks on a render map back to head space
			var hn := h.fr["head"] as Node3D
			for xs in a[9].split(","):
				for iy in 41:
					for iz in 53:
						var hp := Vector3(float(xs), -0.16 + 0.005 * iy, -0.14 + 0.005 * iz)
						var sp: Vector2 = h.cam.unproject_position(hn.to_global(hp))
						print("proj %.3f %.3f %.3f %.1f %.1f" % [hp.x, hp.y, hp.z, sp.x, sp.y])
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "beat":
		# coordinator harness: drive the dance from a synthetic musical beat and log the motion, so beat-lock can be measured.
		# args: a[0]=out dir, a[3]=gesture, a[4]=beats to run, a[5]=steps per beat,
		#       a[6]=beat at which the gesture is triggered (default 0), a[7]=="fallback" to use the internal clock instead
		var hb = m.hero3d
		m.set_process(false)
		var spb := int(a[5])
		var start_beat := float(a[6]) if a.size() > 6 else 0.0
		hb.fixed_dt = 1.0 / (float(spb) * 2.0)   # one commanded beat == 1/BPS seconds of internal clock
		hb.set("beat_bpm", 120.0)
		hb.set("beat_on", not (a.size() > 7 and a[7] == "fallback"))
		var lg := FileAccess.open("%s/beat_%s_%.2f.csv" % [a[0], a[3], start_beat], FileAccess.WRITE)
		lg.store_line("beat,yaw,handdist,hand_l_y,hand_r_y,ankle_l_y,ankle_r_y,gest_cur,gk")
		var trigger := true
		for s in int(float(a[4]) * spb):
			var bt := start_beat + float(s) / float(spb)
			if trigger:
				# trigger the gesture at start_beat, exactly like the game does (blend out of hula first)
				hb.gesture(a[3]); hb.gest_cur = "hula"; hb.gk = 0.0; trigger = false
			hb.set("beat", bt)
			if a.size() > 9 and a[9] == "barfeed": hb.set("beat_bar", fmod(bt, 4.0))   # mimic the producer: beats into the 4/4 bar
			hb._clock = bt * 0.5
			hb.snap = not (a.size() > 8 and a[8] == "nosnap")
			hb.pose(0.0)
			var hl: Vector3 = (hb.j["hand_l"] as Node3D).global_position
			var hr: Vector3 = (hb.j["hand_r"] as Node3D).global_position
			var al: Vector3 = (hb.j["ankle_l"] as Node3D).global_position
			var ar: Vector3 = (hb.j["ankle_r"] as Node3D).global_position
			lg.store_line("%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%s,%.3f" % [bt, (hb.root as Node3D).rotation.y, hl.distance_to(hr), hl.y, hr.y, al.y, ar.y, hb.gest_cur, hb.gk])
		lg.close()
		get_tree().quit()
		return
	if a.size() > 5 and a[2] == "clip":
		# coordinator: log the arm joints and the hat in world space, so sombrero clipping can be measured numerically
		# args: a[0]=out dir, a[3]=gesture, a[4]=beats, a[5]=steps/beat, a[6]=optional arm_kick to hold ("cheer"/"flinch"/"limp")
		var hc = m.hero3d
		m.set_process(false)
		var cspb := int(a[5])
		hc.fixed_dt = 1.0 / (float(cspb) * 2.0)
		hc.set("beat_on", true)
		hc.gesture(a[3]); hc.gest_cur = a[3]; hc.gk = 1.0 if a[3] != "hula" else 0.0
		if a.size() > 6 and a[6] != "": hc.arm_kick(a[6], 999.0)
		var cg := FileAccess.open("%s/clip_%s.csv" % [a[0], a[3]], FileAccess.WRITE)
		cg.store_line("beat,hatx,haty,hatz,shlx,shly,shlz,ellx,elly,ellz,halx,haly,halz,shrx,shry,shrz,elrx,elry,elrz,harx,hary,harz")
		for s in int(float(a[4]) * cspb):
			var bt2 := float(s) / float(cspb)
			hc.set("beat", bt2)
			hc._clock = bt2 * 0.5
			hc.snap = true
			hc.pose(0.0)
			var hp: Vector3 = (hc.j.hat as Node3D).global_position
			var shl: Vector3 = (hc.j.shoulder_l as Node3D).global_position
			var ell: Vector3 = (hc.j.elbow_l as Node3D).global_position
			var hal: Vector3 = (hc.j.hand_l as Node3D).global_position
			var shr: Vector3 = (hc.j.shoulder_r as Node3D).global_position
			var elr: Vector3 = (hc.j.elbow_r as Node3D).global_position
			var har: Vector3 = (hc.j.hand_r as Node3D).global_position
			var line := "%.4f" % bt2
			for v in [hp, shl, ell, hal, shr, elr, har]:
				line += ",%.4f,%.4f,%.4f" % [v.x, v.y, v.z]
			cg.store_line(line)
		cg.close()
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "live":
		# end-to-end: main._process is NOT disabled, so the real music feeds hero3d.beat; log the hero's clock and body every frame
		var hl = m.hero3d
		var lg := FileAccess.open("%s/live.csv" % a[0], FileAccess.WRITE)
		lg.store_line("t,beat,beat_on,phrase0,gest,gk,talk,handdist,yaw")
		for f in n:
			await get_tree().process_frame
			var hd2: Vector3 = (hl.j["hand_l"] as Node3D).global_position
			var hr2: Vector3 = (hl.j["hand_r"] as Node3D).global_position
			lg.store_line("%.4f,%.4f,%s,%.4f,%s,%.3f,%.3f,%.4f,%.4f" % [m.t, hl.beat, str(hl.beat_on), hl._phrase0, hl.gest_cur, hl.gk, hl.talk, hd2.distance_to(hr2), (hl.root as Node3D).rotation.y])
		lg.close()
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "rigref":
		# regenerate data/character_rig.json from the CURRENT code (no glb export, no .blend touched): settle the
		# control rig at an expression, no glb overlay (rig_skel=null) so the pose is pure procedural code, and dump
		# the control joints' world transforms - this is the baseline _load_rig()'s rig_c math maps onto the file's
		# bones, so it must be regenerated whenever a bone's own control formula (e.g. mouth_cav's scale) changes
		var hr = m.hero3d
		m.set_process(false)
		hr.rig_skel = null
		hr.fixed_dt = 1.0 / 24.0
		hr.set_expr(a[3] if a.size() > 3 else "neutral", true)
		for i in 4:
			hr.pose(0.0)
			await get_tree().process_frame
		var refr := {}
		for name in hr.j:
			var nd: Node3D = hr.j[name]
			if not is_instance_valid(nd): continue
			var gt: Transform3D = nd.global_transform
			refr[name] = [gt.basis.x.x, gt.basis.x.y, gt.basis.x.z, gt.basis.y.x, gt.basis.y.y, gt.basis.y.z, gt.basis.z.x, gt.basis.z.y, gt.basis.z.z, gt.origin.x, gt.origin.y, gt.origin.z]
		var jfr := FileAccess.open("res://data/character_rig.json", FileAccess.WRITE)
		jfr.store_string(JSON.stringify(refr)); jfr.close()
		print("rigref: wrote reference rig (%d joints) to res://data/character_rig.json" % refr.size())
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "glb":
		# authoring export: build the hero, settle it into one expression, then write the whole rig out as glTF
		# (.glb) so it can be opened and edited in Blender. args: a[0]=res:// path, a[3]=expression (default neutral)
		# The mesh is now authored in Blender (blender/character_rigged.blend is the master), so this generator is
		# frozen: it will not overwrite an existing export unless you pass "force" (it would clobber the sculpt).
		var hx = m.hero3d
		if FileAccess.file_exists(a[0]) and not a.has("force"):
			print("glb: %s exists - the .blend is the master now; pass 'force' to regenerate from code" % a[0])
			get_tree().quit()
			return
		m.set_process(false)
		hx.rig_skel = null       # export the control rig itself, so the procedural parts (the mouth tubes) get built
		hx.fixed_dt = 1.0 / 24.0
		hx.set_expr(a[3] if a.size() > 3 else "neutral", true)
		for i in 4:
			hx.pose(0.0)
			await get_tree().process_frame
		# Write the reference rig: the control joints' world transforms at the exported pose. The game needs these to
		# map its joint transforms onto the file's bones (Blender's bone rests are not the empty transforms), and this
		# way it reads them from the file instead of trying to reproduce the export pose. Done before the prune, which
		# frees hidden joints that are still listed in the rig.
		var ref := {}
		for name in hx.j:
			var nd: Node3D = hx.j[name]
			if not is_instance_valid(nd): continue
			var gt: Transform3D = nd.global_transform
			ref[name] = [gt.basis.x.x, gt.basis.x.y, gt.basis.x.z, gt.basis.y.x, gt.basis.y.y, gt.basis.y.z, gt.basis.z.x, gt.basis.z.y, gt.basis.z.z, gt.origin.x, gt.origin.y, gt.origin.z]
		var jf := FileAccess.open("res://data/character_rig.json", FileAccess.WRITE)
		jf.store_string(JSON.stringify(ref)); jf.close()
		print("glb: wrote reference rig (%d joints)" % ref.size())
		# Drop the hidden parts before exporting. A hidden node is a part's on/off switch, so prune its whole subtree.
		# They carry no visible geometry, but a hidden node makes Godot write KHR_node_visibility into
		# extensionsRequired, and Blender does not implement that extension, so it refuses the file.
		var doomed: Array = []
		var stack: Array = [hx.root]
		while not stack.is_empty():
			var nd: Node = stack.pop_back()
			if nd is Node3D and not (nd as Node3D).visible:
				doomed.append(nd)
				continue                     # its children are hidden with it
			for c in nd.get_children(): stack.append(c)
		for nd in doomed:
			nd.get_parent().remove_child(nd)
			nd.free()
		print("glb: pruned %d hidden parts" % doomed.size())
		var doc := GLTFDocument.new()
		var st := GLTFState.new()
		var ae := doc.append_from_scene(hx.root, st)
		var we := doc.write_to_filesystem(st, a[0])
		print("glb: append=%d write=%d nodes=%d -> %s" % [ae, we, st.get_nodes().size(), a[0]])
		get_tree().quit()
		return
	if a.size() > 3 and a[2] == "mix":
		# audio QA: play one track in real time and capture the Master bus in front of and behind the limiter.
		# args: a[0]=out .wav ("-" to skip), a[3]=track, a[4]=seconds (default 12). Levels are printed as one line each.
		var track: String = a[3]
		var secs: float = float(a[4]) if a.size() > 4 else 12.0
		var pre_cap := AudioEffectCapture.new(); pre_cap.buffer_length = 4.0
		var post_cap := AudioEffectCapture.new(); post_cap.buffer_length = 4.0
		AudioServer.add_bus_effect(0, pre_cap, 0)   # before the limiter: the raw sum the limiter has to tame
		AudioServer.add_bus_effect(0, post_cap)     # after it: what actually reaches the speakers
		var mb := AudioServer.get_bus_index("Music")
		var mpre_cap := AudioEffectCapture.new(); mpre_cap.buffer_length = 4.0
		var mpost_cap := AudioEffectCapture.new(); mpost_cap.buffer_length = 4.0
		AudioServer.add_bus_effect(mb, mpre_cap, 0)   # the Music bus in front of its reverb
		AudioServer.add_bus_effect(mb, mpost_cap)     # and behind it, to see how much the reverb adds
		var vbx := AudioServer.get_bus_index("Vox")
		var vpre_cap := AudioEffectCapture.new(); vpre_cap.buffer_length = 4.0
		var vpost_cap := AudioEffectCapture.new(); vpost_cap.buffer_length = 4.0
		AudioServer.add_bus_effect(vbx, vpre_cap, 0)  # Vox bus input, in front of the compressor
		AudioServer.add_bus_effect(vbx, vpost_cap, 2) # after the compressor, in front of the reverb
		m.set_process(false)
		m.snd.set_volumes(8, 8)                     # pin the mix buses so runs stay comparable
		m.snd.start_music(track)
		if (a.size() > 5 and a[5] == "vocals") or (a.size() > 6 and a[6] == "vocals"):   # isolate the sung line + ad-libs (mute the band and SFX)
			AudioServer.set_bus_mute(mb, true)
			AudioServer.set_bus_mute(AudioServer.get_bus_index("SFX"), true)
		if (a.size() > 5 and a[5] == "gruntonly") or (a.size() > 6 and a[6] == "gruntonly"):  # QA: only the grunt ad-libs
			AudioServer.set_bus_mute(mb, true)
			AudioServer.set_bus_mute(AudioServer.get_bus_index("SFX"), true)
			m.snd.solo_grunt = true
		if (a.size() > 5 and a[5] == "voxnogrunt") or (a.size() > 6 and a[6] == "voxnogrunt"):  # QA: sung line with the grunts muted
			AudioServer.set_bus_mute(mb, true)
			AudioServer.set_bus_mute(AudioServer.get_bus_index("SFX"), true)
			m.snd.mute_grunt = true
		if a.size() > 5 and a[5] == "play":         # end-to-end: let the real game run so music and SFX overlap
			m.set_process(true)
			m.start_run()
		Engine.max_fps = 60                         # steady dt keeps the sequencer timing repeatable
		var pre := PackedVector2Array(); var post := PackedVector2Array()
		var mpre := PackedVector2Array(); var mpost := PackedVector2Array()
		var vpre := PackedVector2Array(); var vpost := PackedVector2Array()
		var t0 := Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < int(secs * 1000.0):
			await get_tree().process_frame
			var n1 := pre_cap.get_frames_available()
			if n1 > 0: pre.append_array(pre_cap.get_buffer(n1))
			var n2 := post_cap.get_frames_available()
			if n2 > 0: post.append_array(post_cap.get_buffer(n2))
			var n3 := mpre_cap.get_frames_available()
			if n3 > 0: mpre.append_array(mpre_cap.get_buffer(n3))
			var n4 := mpost_cap.get_frames_available()
			if n4 > 0: mpost.append_array(mpost_cap.get_buffer(n4))
			var n5 := vpre_cap.get_frames_available()
			if n5 > 0: vpre.append_array(vpre_cap.get_buffer(n5))
			var n6 := vpost_cap.get_frames_available()
			if n6 > 0: vpost.append_array(vpost_cap.get_buffer(n6))
		var sr := AudioServer.get_mix_rate()
		_audio_report("PRE ", pre, sr)
		_audio_report("POST", post, sr)
		_audio_report("Mpre", mpre, sr)
		_audio_report("Mpst", mpost, sr)
		_audio_report("Vpre", vpre, sr)
		_audio_report("Vpst", vpost, sr)
		if a[0] != "-":
			_audio_wav(a[0], post, sr)
			_audio_wav(a[0].get_basename() + "_voxpre.wav", vpre, sr)
			_audio_wav(a[0].get_basename() + "_voxpost.wav", vpost, sr)
			_audio_wav(a[0].get_basename() + "_masterpre.wav", pre, sr)   # before the master limiter: lets tools/snip_from_stem.py rebuild the instrument stem
		print("mix: track=%s secs=%.1f sr=%d frames=%d" % [track, secs, sr, post.size()])
		get_tree().quit()
		return
	if a.size() > 2 and a[2] == "sfx":
		# audio QA: fire each one-shot once with the music muted and report its level, so SFX loudness can be
		# compared against the music bed. args: a[0]=out .wav ("-" to skip), a[3]=comma list (default: all)
		var cap := AudioEffectCapture.new(); cap.buffer_length = 4.0
		AudioServer.add_bus_effect(0, cap, 0)
		m.set_process(false)
		m.snd.set_volumes(8, 8)
		Engine.max_fps = 60
		AudioServer.set_bus_mute(AudioServer.get_bus_index("Music"), true)
		AudioServer.set_bus_mute(AudioServer.get_bus_index("Vox"), true)
		var sr := AudioServer.get_mix_rate()
		var all := ["shoot", "hit", "pop", "coin", "click", "hurt", "beat", "buy", "power", "level", "trophy", "trumpet", "shield", "boss"]
		var names: Array = String(a[3]).split(",") if a.size() > 3 else all
		var mix := PackedVector2Array()
		for nm in names:
			cap.clear_buffer()
			m.snd.sfx(nm)
			var acc := PackedVector2Array()
			var t0 := Time.get_ticks_msec()
			while Time.get_ticks_msec() - t0 < 700:
				await get_tree().process_frame
				var nf := cap.get_frames_available()
				if nf > 0: acc.append_array(cap.get_buffer(nf))
			_audio_report("sfx %-8s" % nm, acc, sr)
			mix.append_array(acc)
		if a[0] != "-": _audio_wav(a[0], mix, sr)
		get_tree().quit()
		return
	for i in n: await get_tree().process_frame
	if a.size() > 2 and a[2] == "face":
		var h = m.hero3d
		h.fixed_dt = 1.0 / 24.0
		h.vp.size = Vector2i(600, 600)
		h.cam.look_at_from_position(Vector3(0.0, 1.56, 1.25), Vector3(0, 1.5, 0))
		h.j.hat.visible = false if a.size() > 4 else true
		h.pose(float(a[3]))
		await get_tree().process_frame
		await get_tree().process_frame
		h.tex().get_image().save_png(a[0])
	elif a.size() > 2 and a[2] == "herotex":
		m.hero3d.pose(float(a[3]))
		await get_tree().process_frame
		await get_tree().process_frame
		m.hero3d.tex().get_image().save_png(a[0])
	else:
		get_viewport().get_texture().get_image().save_png(a[0])
	get_tree().quit()

# ---------- boss fight QA: args out_dir 0 boss <times|-> [god] [bot]
# times: comma-separated song times (s) to save frames at (needs a display: xvfb-run ... --rendering-driver opengl3; headless
# never draws, so pass "-" there); god keeps the hero alive; bot steers the hero with a dodger, human is a slower one;
# full keeps running to the song's end after the last frame. Prints each model's missing lip shapes and the hit log.
func _boss_run(a: Array, m) -> void:
	var times: Array = []
	if a.size() > 3 and a[3] != "-":
		for s in String(a[3]).split(","): times.append(float(s))
	var god := "god" in a
	var bot := "bot" in a or "human" in a or "slow" in a
	var human := "human" in a or "slow" in a   # a slower bot: re-plans every 0.15 s and cannot see a bullet in its first 0.2 s
	var slow := "slow" in a     # slower still: every 0.25 s, blind for 0.35 s
	var plan_cd := 0.0
	m.start_run("a3_4", 0)
	await get_tree().process_frame
	var b = m.boss
	if OS.get_environment("BOSS_AUDIO_ONLY") == "1":   # audio-only pass (tools/render_boss.py): nothing needs drawing
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
		get_viewport().disable_3d = true
		if m is CanvasItem: (m as CanvasItem).visible = false
		for n in get_tree().root.find_children("*", "SubViewport", true, false):
			(n as SubViewport).render_target_update_mode = SubViewport.UPDATE_DISABLED
		b.set_meta("god", true)
	for x in a:   # v49 QA: skip=S starts the fight S s in (the timeline's past events fire at once; the music is off)
		if String(x).begins_with("skip="): m.snd.beat_t -= float(String(x).substr(5))
	for c in [b.J, b.P]:
		var mi: MeshInstance3D = c.mesh
		var miss: Array = []
		for k in b.lips:
			if not is_same(b.lips[k].c, c): continue
			for sh in b.lips[k].shapes:
				var found := false
				for mm in c.meshes: if (mm as MeshInstance3D).find_blend_shape_by_name(sh) >= 0: found = true
				if not found and not sh in miss: miss.append(sh)
		var anims: Array = c.ap.get_animation_list() if c.ap else []
		print("boss: %s shapes=%d missing=%s anims=%s" % [c.who, mi.mesh.get_blend_shape_count(), miss, anims])
	var ti := 0
	var min_hp := 1e9
	var died_t := -1.0
	if god: b.set_meta("god", true)
	b.set_meta("noclock", true)      # these runs are faster than real time: the outro must not follow the audio clock
	while m.boss and m.state == m.S.PLAY:
		await get_tree().process_frame
		if "look" in a:   # v50: the look is its own drag; the hero overdrag no longer moves the camera
			b.look = b.LOOK_MAX
		if "save" in a:   # v49 QA: tap every other t-shirt halfway through its flight (main.gd's path: boss.tap)
			for o in b.props:
				if o.k == "shirt" and not o.get("done", false) and b.t - float(o.t0) > b.SHIRT_T * 0.5 and int(o.fan) % 2 == 0:
					var q: Vector3 = b._pj(o.w)
					print("boss: tap shirt at t=%.2f -> %s" % [b.t, str(b.tap(Vector2(q.x, q.y)))])
					break
		if bot:
			plan_cd -= 1.0 / 60.0
			if plan_cd <= 0.0 or not human:
				plan_cd = 0.25 if slow else 0.15; _boss_bot(m, b, (0.35 if slow else 0.2) if human else 0.0)
		min_hp = minf(min_hp, m.hp)
		if m.hp <= 0.0 and died_t < 0.0: died_t = b.t
		while ti < times.size() and b.t >= float(times[ti]):
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/t%06.2f.png" % [a[0], float(times[ti])])
			print("boss: shot %.2f cam %s fwd %s fov %.1f near %.3f" % [float(times[ti]), str(b.cam.global_position), str(-b.cam.global_basis.z), b.cam.fov, b.cam.near])
			var oi := 0
			for x in a:   # v49 QA: over=x,y,z also saves the hall from there, looking at the stage's centre
				if not String(x).begins_with("over="): continue
				oi += 1
				var oc := Camera3D.new(); oc.fov = 60.0; oc.cull_mask = b.cam.cull_mask; b.vp.add_child(oc)
				if String(x) == "over=hero":   # the hero's own eye, wider
					oc.fov = 90.0; oc.global_transform = b.cam.global_transform
				else:
					var pv := String(x).substr(5).split_floats(",")
					oc.look_at_from_position(Vector3(pv[0], pv[1], pv[2]), Vector3(pv[3], pv[4], pv[5]) if pv.size() >= 6 else Vector3(0, 8, 8), Vector3.UP)   # over=x,y,z[,tx,ty,tz]
				oc.current = true
				await RenderingServer.frame_post_draw; await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/over%d_%06.2f.png" % [a[0], oi, float(times[ti])])
				print("boss: over %d from %s; hero camera at %s" % [oi, x, str(b.cam.global_position)])
				oc.current = false; b.cam.current = true; oc.queue_free()
			ti += 1
			if "pause" in a and ti == 1:   # QA of the pause menu: pause after the first shot for 1 s, check the song clock froze
				var t0: float = b.t
				m.set_paused(true)
				for k in 60: await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("%s/paused.png" % a[0])
				print("boss: pause t %.3f -> %.3f (froze %s)" % [t0, b.t, str(absf(b.t - t0) < 0.02)])
				m.set_paused(false)
		if b.t > 95.0 or (times.size() > 0 and ti >= times.size() and not "full" in a): break
	print("boss: hits ", b.hit_log)
	print("boss: shirts saved=%d fans lost=%d" % [b.shirts_saved, b.fans_lost])
	print("boss: end t=%.2f state=%s hits=%d dmg=%.0f min_hp=%.0f max_hp=%.0f died_t=%.2f dmg_j=%.0f dmg_p=%.0f" % [b.t, m.state, b.hits_taken, b.dmg_taken, min_hp, float(m.deck.st.max_hp), died_t, b.dmg_j, b.dmg_p])

# ---------- The Pillar of Jeff QA: args out_dir 0 pillar <times|-> [bot] [god] [climb[=h]] [fight[=hp]] [cage] [finish] [skip=S] [full]
# times: level times (b.t, s) to save frames at (comma separated; "-" = none, for headless bot runs).
# bot plays the level (climb + fire + duet + guard + dash); god keeps the suit armor alive. climb/fight/cage/finish jump straight in.
func _pillar_run(a: Array, m) -> void:
	var times: Array = []
	if a.size() > 3 and a[3] != "-":
		for s in String(a[3]).split(","): times.append(float(s))
	var bot := "bot" in a
	var god := "god" in a
	var out := String(a[0])
	DirAccess.make_dir_recursive_absolute(out)
	m.start_run("a3_4b", 0)
	await get_tree().process_frame
	var b = m.boss
	if b == null:
		print("pillar: NO BOSS NODE"); return
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if OS.get_environment("PILLAR_AUDIO_ONLY") == "1":
		get_viewport().disable_3d = true
		if m is CanvasItem: (m as CanvasItem).visible = false
		for n in get_tree().root.find_children("*", "SubViewport", true, false):
			(n as SubViewport).render_target_update_mode = SubViewport.UPDATE_DISABLED
	if god: b.set_meta("god", true)
	b.set_meta("noclock", true)      # these runs are faster than real time: the outro must not follow the audio clock
	if "nointroskip" in a: b.qa_bot_skip = false
	for x in a:
		var sx := String(x)
		if sx == "climb": b.qa_jump("climb", 0.0)
		elif sx.begins_with("climb="): b.qa_jump("climb", float(sx.substr(6)))
		elif sx == "fight": b.qa_jump("fight", 3000.0)
		elif sx.begins_with("trans="): b.qa_jump("trans", float(sx.substr(6)))
		elif sx == "grab": b.qa_jump("grab", 0.0)
		elif sx.begins_with("finish="): b.set_meta("noclock", true); b.qa_jump("finish", float(sx.substr(7)))
		elif sx.begins_with("fight="): b.qa_jump("fight", float(sx.substr(6)))
		elif sx == "cage": b.qa_jump("fight", 1950.0)
		elif sx == "finish": b.qa_jump("finish", 0.0)
		elif sx.begins_with("skip="): b.qa_skip(float(sx.substr(5)))
	if b.has_method("qa_info"): print("pillar: info ", b.qa_info())
	if "touch" in a:
		# v51 QA: exercise the on-screen hold zones (handle_touch), tap-to-fire and drag-look paths headlessly
		if b.state == "intro": b.qa_jump("climb", 0)
		await get_tree().process_frame
		var e1 := InputEventScreenTouch.new(); e1.index = 7; e1.pressed = true
		var e2 := InputEventScreenTouch.new(); e2.index = 8; e2.pressed = true
		var e3 := InputEventScreenTouch.new(); e3.index = 7; e3.pressed = false
		var e4 := InputEventScreenTouch.new(); e4.index = 8; e4.pressed = false
		var r1: bool = b.handle_touch(e1, Vector2(660, 310))     # CLIMB hold
		var r2: bool = b.handle_touch(e2, Vector2(40, 320))      # circle-left hold
		print("pillar: touchtest press climb=%s left=%s -> hold_climb=%s hold_left=%s hold_other=%s" % [str(r1), str(r2), str(b.hold_climb), str(b.hold_left), str(b.hold_other)])
		b.handle_touch(e3, Vector2(660, 310)); b.handle_touch(e4, Vector2(40, 320))
		print("pillar: touchtest release -> hold_climb=%s hold_left=%s" % [str(b.hold_climb), str(b.hold_left)])
		var y0: float = b.aim_yaw
		b.look_by(Vector2(60, -20))
		print("pillar: touchtest look_by -> aim_yaw %.3f -> %.3f pitch %.3f" % [y0, b.aim_yaw, b.aim_pitch])
		var fired: bool = b.tap(Vector2(386, 180))
		print("pillar: touchtest tap -> fired=%s fire_cd=%.2f score=%d" % [str(fired), b.fire_cd, b.score])
	if "ocut" in a:      # stills of the outro at song times
		b.set_meta("noclock", true); b.qa_jump("finish", 0.0)
		for tq in times:
			if float(tq) - 0.35 > float(b.outro.t): b.outro.t = float(tq) - 0.35
			while not b.finished and b.outro.t < float(tq): await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/t%06.2f.png" % [out, float(tq)])
		print("pillar: ocut done"); return
	if "cut" in a:
		# stills of the cutscene by SONG time: no audio clock, jump close to each time, run a few frames, shoot
		b.qa_bot_skip = false
		if b.intro_p: b.intro_p.stop()
		if "perf" in a:                       # CPU cost of the staging per song second (works headless), worst 10 first
			b.set_process(false)
			var rows: Array = []
			for sec in range(22, 150):
				b.intro_t = float(sec); var t0 := Time.get_ticks_usec(); var worst := 0
				for k in 30:
					var tk := Time.get_ticks_usec(); var tm: float = float(sec) + float(k) / 30.0
					b.show.crew((tm - b.mk_drop) / b.BEAT2, tm); b.show.scene(tm)
					worst = maxi(worst, Time.get_ticks_usec() - tk)
				rows.append([float(Time.get_ticks_usec() - t0) / 30000.0, sec, float(worst) / 1000.0])
			rows.sort_custom(func(x, y): return x[0] > y[0])
			var tot := 0.0
			for r in rows: tot += r[0]
			print("pillar: perf mean %.2f ms/frame; worst [ms, second, max]: %s" % [tot / rows.size(), str(rows.slice(0, 10))]); return
		for tq in times:
			if float(tq) - float(b.intro_t) > 0.7: b.qa_skip(float(tq) - 0.5)
			while b.state == "intro" and b.intro_t < float(tq): await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/t%06.2f.png" % [out, float(tq)])
			print("pillar: cut %.2f draws=%d tris=%dk" % [float(tq), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1000])
		print("pillar: cut done"); return
	var ti := 0
	var plan_cd := 0.0
	while m.boss and m.state == m.S.PLAY and not b.finished:
		await get_tree().process_frame
		if bot:
			plan_cd -= 1.0 / 60.0
			if plan_cd <= 0.0:
				plan_cd = 0.08
				b.bot_step(0.08)
		while ti < times.size() and b.t >= float(times[ti]):
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/t%06.2f.png" % [out, float(times[ti])])
			print("pillar: shot %.2f state=%s phase=%s t=%.2f armor=%.1f jeff=%.0f h=%.1f" % [float(times[ti]), str(b.state), str(b.phase), b.t, m.hp, b.jeff_hp, b.climb_h])
			ti += 1
		if b.t > 320.0 or (times.size() > 0 and ti >= times.size() and not "full" in a and (not bot or "stop" in a)): break
	print("pillar: end state=%s won=%s t=%.2f armor=%.1f jeff_hp=%.0f hits=%d score=%d duets=%d" % [str(m.state), str(m.won), b.t, m.hp, b.jeff_hp, b.hits_taken, b.score, b.duets_hit])
	if b.has_method("qa_info"): print("pillar: info ", b.qa_info())

# ---------- Jake Techno Rave Disco Jungle Runner QA:
# args: out_dir 0 jake <stills|bot|fail>
func _jake_run(a: Array, m) -> void:
	var mode := String(a[3]) if a.size() > 3 else "stills"
	var out := String(a[0])
	DirAccess.make_dir_recursive_absolute(out)
	m.start_run("a2_4", 0)
	await get_tree().process_frame
	var b = m.boss
	if b == null:
		print("jake: NO BOSS NODE"); return
	if a.size() > 4:      # rebuild the course from a chosen seed
		b.course_seed = int(a[4])
		b.course = b.build_course(b.course_seed)
		b.qa_jump(0.0)
	b.set_meta("noclock", true)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	print("jake: init ", b.qa_info())

	if mode == "replay":
		m.set_process(false)
		for _k in 8: b.tick(1.0 / 60.0)
		m._finish(true)
		await get_tree().process_frame
		m.open_map()
		await get_tree().process_frame
		m.start_run("a2_4", 0)
		await get_tree().process_frame
		var b2 = m.boss
		if b2 == null:
			print("jake: replay NO BOSS NODE"); return
		b2.set_meta("noclock", true)
		b2.set_meta("god", true)
		for _k in 16: b2.tick(1.0 / 60.0)
		m.queue_redraw()
		await get_tree().process_frame
		m.queue_redraw()
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		img.save_png("%s/replay_run2.png" % out)
		print("jake: replay ok size=%s -> %s" % [str(img.get_size()), b2.qa_info()])
		return

	if mode == "stills":
		# Capture 9 key visual moments across the entire 119.25s song!
		b.set_meta("god", true)
		m.set_process(false)
		var shots_plan := [
			{"name": "01_intro_run", "t": 4.2, "step": 0, "act": "run", "frames": 18},
			{"name": "02_chorus_jump", "t": 18.0, "step": 0, "act": "jump", "frames": 19},
			{"name": "03_pokemon_slide", "t": 44.0, "step": 0, "act": "slide", "frames": 18},
			{"name": "04_drop1_shoot", "t": 58.0, "step": 1, "act": "shoot", "frames": 14},
			{"name": "05_ballad_fat", "t": 76.0, "step": 1, "act": "run", "frames": 18},
			{"name": "06_blackout", "t": 85.4, "step": 1, "act": "run", "frames": 12},
			{"name": "07_final_danger", "t": 103.0, "step": 2, "act": "run", "frames": 18},
			{"name": "08_swell_peak", "t": 116.1, "step": 0, "act": "run", "frames": 18},
			{"name": "09_explosion_guts", "t": 116.70, "step": 0, "act": "explode", "frames": 34},
		]
		for row in b.course:      # first jump-then-slide gate: mid-air, flat, going through
			if row["kind"] == "window":
				shots_plan.insert(0, {"name": "10_gate_dive", "t": (float(row["x"]) - 5.0) / 15.6, "step": 0, "act": "gate", "frames": 17})
				shots_plan.insert(0, {"name": "11_gate_ahead", "t": (float(row["x"]) - 11.0) / 15.6, "step": 0, "act": "run", "frames": 8})
				break
		for kind in ["stump", "full"]:
			for row in b.course:
				if float(row["x"]) > 200.0 and row["cells"].values().has(kind):
					shots_plan.insert(0, {"name": "12_" + kind, "t": (float(row["x"]) - 9.0) / 15.6, "step": 0, "act": "run", "frames": 8})
					break
		for sp in shots_plan:
			var nm: String = String(sp["name"])
			var ts: float = float(sp["t"])
			var stp: int = int(sp["step"])
			var act: String = String(sp["act"])
			var nf: int = int(sp["frames"])
			b.qa_jump(ts, stp)
			if act == "jump": b._try_jump()
			elif act == "gate":
				b._try_jump()
				b._try_slide()
			elif act == "slide": b._try_slide()
			elif act == "shoot": b.qa_force_shoot()
			for _k in nf:
				b.tick(1.0 / 60.0)
			m.queue_redraw()
			await get_tree().process_frame
			m.queue_redraw()
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
			var d_calls := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
			var d_tris := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME) / 1000
			print("jake: shot %s draws=%d tris=%dk -> %s" % [nm, d_calls, d_tris, b.qa_info()])
		print("jake: stills done"); return

	if mode == "fail":
		# Verify touch swipes (left, right, release-flick, diagonal lane, chained 2-lane drag, up=jump, down=slide)
		var t_dn := InputEventScreenTouch.new(); t_dn.index = 3; t_dn.pressed = true; t_dn.position = Vector2(300, 180)
		var t_up := InputEventScreenTouch.new(); t_up.index = 3; t_up.pressed = false; t_up.position = Vector2(240, 180)
		var d_l := InputEventScreenDrag.new(); d_l.index = 3; d_l.position = Vector2(240, 180)
		var r_p: bool = b.handle_touch(t_dn, Vector2(300, 180))
		b.handle_touch(d_l, Vector2(240, 180)); b.handle_touch(t_up, Vector2(240, 180))
		var lane_after_l: int = b.lane
		# Release-only quick flick right (0 -> 1) with no drag event
		b.handle_touch(t_dn, Vector2(300, 180))
		b.handle_touch(t_up, Vector2(314, 180))
		var lane_after_flick: int = b.lane
		# Slightly diagonal swipe right (0/1 -> +1) must change lane, not jump
		b.handle_touch(t_dn, Vector2(300, 180))
		var d_diag := InputEventScreenDrag.new(); d_diag.index = 3; d_diag.position = Vector2(320, 166)
		b.handle_touch(d_diag, Vector2(320, 166)); b.handle_touch(t_up, Vector2(320, 166))
		var lane_after_diag: int = b.lane
		var jumped_diag: bool = b.jump_t > 0.0
		# Up = jump, Down = slide
		b.handle_touch(t_dn, Vector2(300, 180))
		var d_u := InputEventScreenDrag.new(); d_u.index = 3; d_u.position = Vector2(300, 110)
		b.handle_touch(d_u, Vector2(300, 110)); b.handle_touch(t_up, Vector2(300, 110))
		var jumped: bool = b.jump_t > 0.0
		b.handle_touch(t_dn, Vector2(300, 180))
		var d_d := InputEventScreenDrag.new(); d_d.index = 3; d_d.position = Vector2(300, 250)
		b.handle_touch(d_d, Vector2(300, 250)); b.handle_touch(t_up, Vector2(300, 250))
		var slid: bool = b.slide_t > 0.0
		print("jake: touchtest press=%s lane_l=%d flick=%d diag=%d diag_jump=%s jumped=%s slid=%s" % [str(r_p), lane_after_l, lane_after_flick, lane_after_diag, str(jumped_diag), str(jumped), str(slid)])

		# one finger, never lifted: up then down = jump, then slide while still airborne
		b.hero_y = 0.0; b.vel_y = 0.0; b.jump_t = 0.0; b.slide_t = 0.0; b._jump_buf = 0.0
		b.handle_touch(t_dn, Vector2(300, 180))
		var du := InputEventScreenDrag.new(); du.index = 3; b.handle_touch(du, Vector2(300, 130))
		for _k in 6: b.tick(1.0 / 60.0)
		b.handle_touch(du, Vector2(300, 180)); b.handle_touch(t_up, Vector2(300, 180))
		print("jake: updowntest airborne=%s sliding=%s y=%.2f" % [str(b.jump_t > 0.0), str(b.slide_t > 0.0), b.hero_y])

		# jump -> swipe down in the air -> flat through the gate band; standing or ground-sliding is hit
		var rep: Array = []
		for how in ["stand", "slide", "jump", "jump_slide"]:
			b.hero_y = 0.0; b.vel_y = 0.0; b.jump_t = 0.0; b.slide_t = 0.0; b._jump_buf = 0.0
			if how.begins_with("jump"): b._try_jump()
			if how == "jump_slide" or how == "slide": b._try_slide()
			b.vel_y = b.vel_y; b.set_meta("god", true)
			for _k in 18: b.tick(1.0 / 60.0)
			rep.append("%s:y=%.2f hit=%s" % [how, b.hero_y, str(b._touches("window"))])
		b.set_meta("god", false)
		print("jake: gatetest ", rep)
		# controller: A jumps, B slides, stick changes lane
		b.hero_y = 0.0; b.vel_y = 0.0; b.jump_t = 0.0; b.slide_t = 0.0; b.lane = 1; b.invuln_t = 0.0
		var pa := InputEventJoypadButton.new(); pa.button_index = JOY_BUTTON_A; pa.pressed = true; b._input(pa)
		var pj: bool = b.jump_t > 0.0
		var pb := InputEventJoypadButton.new(); pb.button_index = JOY_BUTTON_B; pb.pressed = true; b._input(pb)
		var st := InputEventJoypadMotion.new(); st.axis = JOY_AXIS_LEFT_X; st.axis_value = -0.9; b._input(st); b._input(st)
		print("jake: padtest jump=%s slide=%s lane=%d" % [str(pj), str(b.slide_t > 0.0), b.lane])
		var sig := {}
		for sd in [1, 2, 3, 1]:
			var c: Array = b.build_course(sd)
			var count := {}
			var order := ""
			for row in c:
				count[row["kind"]] = int(count.get(row["kind"], 0)) + 1
				order += String(row["kind"]).left(2)
			print("jake: course seed=%d rows=%d boosts=%d %s order_hash=%d" % [sd, c.size(), c.filter(func(r): return r.has("boost")).size(), str(count), order.hash()])

		b._take_fail("obstacle"); b.invuln_t = 0.0
		var g1: int = b.gap_step
		b._take_booster()
		var g_boost: int = b.gap_step
		b._take_fail("obstacle"); b.invuln_t = 0.0
		b._take_fail("shot"); b.invuln_t = 0.0
		b._take_fail("obstacle")
		await get_tree().process_frame
		print("jake: failtest g1=%d after_boost=%d final_gap=%d state=%s won=%s" % [g1, g_boost, b.gap_step, str(m.state), str(m.won)])
		return

	# Full bot playthrough test (headless, accelerated): survive full 119.25s song + verify explosion + win!
	b.set_meta("trace", true)
	var steps := 0
	while m.boss and m.state == m.S.PLAY and not b.finished and steps < 9000:
		b.bot_step()
		b.tick(1.0 / 60.0)
		steps += 1
		if steps % 1800 == 0:
			print("jake: bot progress ", b.qa_info())
	print("jake: bot end state=%s won=%s stars=%d %s" % [str(m.state), str(m.won), m.run_stars, b.qa_info()])

# ---------- anthem pre-boss level QA: args out_dir 0 anthem <kill|fail> [speed] [kill_delay]
# Saves frames at each stage of the level and exercises the shooter tap (kill) or the face-shot timeout (fail).
func _anthem_run(a: Array, m) -> void:
	var branch := String(a[3]) if a.size() > 3 else "kill"
	var spd := float(a[4]) if a.size() > 4 else 3.0
	var kill_delay := float(a[5]) if a.size() > 5 else 1.6
	var out := String(a[0])
	print("anthem: args ", a, " branch=", branch, " spd=", spd)
	DirAccess.make_dir_recursive_absolute(out)
	m.start_run("a3_3b", 0)
	await get_tree().process_frame
	var b = m.boss
	if b == null:
		print("anthem: NO BOSS NODE")
		return
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if OS.get_environment("ANTHEM_AUDIO_ONLY") == "1":   # audio-only MovieMaker pass: nothing needs drawing
		get_viewport().disable_3d = true
		if m is CanvasItem: (m as CanvasItem).visible = false
		for n in get_tree().root.find_children("*", "SubViewport", true, false):
			(n as SubViewport).render_target_update_mode = SubViewport.UPDATE_DISABLED
	b.qa_speed = spd
	if "animtest" in a: b.qa_anim = 1
	if "noface" in a: b.qa_noface = true
	if "hide" in a: b.trump.visible = false
	if "hidehead" in a:
		for n in b.trump.find_children("head_*", "MeshInstance3D", true, false): (n as Node3D).visible = false
	if "hidehair" in a:
		for n in b.trump.find_children("TrumpHair_*", "MeshInstance3D", true, false): (n as Node3D).visible = false
	if "noap" in a: b.qa_freeze = true
	print("anthem: clips ", b._clip_len, " trump ", b.trump != null, " ap ", b.ap != null, " qa_anim ", b.qa_anim)
	b.set_meta("god", true)
	var taken := {}
	var last_mode := ""
	var wall0 := Time.get_ticks_msec()
	var want_stills := OS.get_environment("ANTHEM_QA_STILLS") != "0"   # 0: raw-pipe render skips ~40 PNG writes
	var tapped := false
	var aim_on := false
	var aim_t := 0.0
	var t_prev := 0.0
	var fr_n := 0; var fr_t := Time.get_ticks_msec()
	while m.boss and m.state == m.S.PLAY and not b.finished:
		await get_tree().process_frame
		fr_n += 1
		if Time.get_ticks_msec() - fr_t >= 1500:
			print("anthem: fps %.1f mode %s song_t %.2f wall %.1f" % [fr_n * 1000.0 / maxf(1.0, Time.get_ticks_msec() - fr_t), b.mode, b.song_t, (Time.get_ticks_msec() - wall0) / 1000.0])
			fr_n = 0; fr_t = Time.get_ticks_msec()
		if b.mode != last_mode:
			last_mode = b.mode
			print("anthem: mode -> %s  (song_t %.2f find_t %.2f wall %.1f fps %.1f)" % [last_mode, b.song_t, b.find_t, (Time.get_ticks_msec() - wall0) / 1000.0, Engine.get_frames_per_second()])
		if b.ear_done and not bool(b.get_meta("printed_ear", false)):
			b.set_meta("printed_ear", true)
			print("anthem: EAR event song_t %.2f" % b.song_t)
		if branch == "kill" and b.mode == "sing" and b.ear_done and not b.shooter_dead and not tapped and b.find_t >= 1.75:
			# turn the camera onto the shooter (the player looking around), then tap him
			_aim_at(b, b.shooter_pos + Vector3(0, 1.25, 0))
			aim_on = true; aim_t += get_process_delta_time()
			if aim_t > 0.55 and not taken.has("06_shooter"):
				await RenderingServer.frame_post_draw
				if want_stills: get_viewport().get_texture().get_image().save_png("%s/06_shooter.png" % out)
				taken["06_shooter"] = true
				print("anthem: shooter screen ", b._shooter_screen(), " yaw %.1f look %.1f" % [b.look_yaw, b.look])
			if b.find_t >= kill_delay and aim_t > 0.7 and not tapped:
				var q: Vector3 = b._shooter_screen()
				var ok: bool = b.tap(Vector2(q.x, q.y))
				print("anthem: TAP shooter at %s -> %s (find_t %.2f song_t %.2f)" % [str(Vector2(q.x, q.y)), str(ok), b.find_t, b.song_t])
				if ok:
					tapped = true
					for k in 10: await get_tree().process_frame
					await RenderingServer.frame_post_draw
					if want_stills: get_viewport().get_texture().get_image().save_png("%s/08_killed.png" % out)
					taken["08_killed"] = true
					print("anthem: shooter dead; song_t %.2f" % b.song_t)
					b.look_yaw = 0.0; b.look = 0.0     # the QA player turns back to the stage
		if b.mode == "announce" and b.tl >= 1.25 and not taken.has("lookup"):
			b.look = 17.0; taken["lookup"] = true   # look up at the centre of the big screen for 02b
		if b.mode == "dead" and b.tl < t_prev: pass
		t_prev = b.tl
		# screenshots at named moments
		var shots := {
			"01_intro": b.mode == "intro" and b.tl >= 1.3,
			"02_announce": b.mode == "announce" and b.tl >= 1.0,
			"02b_announce_up": b.mode == "announce" and b.tl >= 1.45,
			"03_sing": b.mode == "sing" and b.song_t >= 1.5,
			"03a_sing_heart": b.mode == "sing" and b.song_t >= 2.2,
			"03b_sing_open": b.mode == "sing" and b.song_t >= 6.8,
			"03c_sing_heart2": b.mode == "sing" and b.song_t >= 11.0,
			"03d_sing_salute": b.mode == "sing" and b.song_t >= 15.5,
			"03e_sing_salute2": b.mode == "sing" and b.song_t >= 23.8,
			"03f_sing_fist": b.mode == "sing" and b.song_t >= 28.5,
			"03g_sing_heart3": b.mode == "sing" and b.song_t >= 33.0,
			"03h_sing_bothopen": b.mode == "sing" and b.song_t >= 37.0,
			"03i_sing_fist2": b.mode == "sing" and b.song_t >= 41.5,
			"03j_sing_openhip": b.mode == "sing" and b.song_t >= 46.0,
			"03k_sing_heart4": b.mode == "sing" and b.song_t >= 50.5,
			"03l_sing_high": b.mode == "sing" and b.song_t >= 54.5,
			"03m_sing_heart5": b.mode == "sing" and b.song_t >= 59.0,
			"03n_sing_wave": b.mode == "sing" and b.song_t >= 64.0,
			"03o_sing_open2": b.mode == "sing" and b.song_t >= 68.3,
			"03p_sing_high2": b.mode == "sing" and b.song_t >= 72.0,
			"03q_sing_high3": b.mode == "sing" and b.song_t >= 75.5,
			"04_ear": b.mode == "sing" and b.ear_done and b.find_t >= 0.06,
			"04b_ear_settle": b.mode == "sing" and b.ear_done and b.find_t >= 0.24,
			"04c_look_flip": b.mode == "sing" and b.ear_done and b.find_t >= 0.72,
			"05_msg": b.mode == "sing" and b.ear_done and b.find_t >= 1.05,
			"07_blink2": b.mode == "sing" and b.ear_done and b.msg_on and b.find_t >= 0.96,
			"09_resume": b.mode == "sing" and b.shooter_dead and b.song_t >= 24.0,
			"09c_song_late": b.mode == "sing" and b.shooter_dead and b.song_t >= 58.0,
			"09d_song_end": b.mode == "sing" and b.shooter_dead and b.song_t >= 74.0,
			"09e_knee_dip": b.mode == "sing" and b.shooter_dead and b.knee_a >= 0.44,
			"10_thanks": b.mode == "thanks" and b.tl >= 1.1,
			"10b_thanks_late": b.mode == "thanks" and b.tl >= 3.7,
			"11_wave": b.mode == "wave" and b.tl >= 1.5,
			"11b_wave": b.mode == "wave" and b.tl >= 3.2,
			"11c_wave": b.mode == "wave" and b.tl >= 4.9,
			"12_stumble": b.mode == "stumble" and b.tl >= 1.1,
			"12b_stumble": b.mode == "stumble" and b.tl >= 2.0,
			"12c_step1": b.mode == "stumble" and b.tl >= 0.30,
			"12d_step2": b.mode == "stumble" and b.tl >= 0.72,
			"12e_step3": b.mode == "stumble" and b.tl >= 1.18,
			"12f_trip": b.mode == "stumble" and b.tl >= 1.58,
			"12g_fall": b.mode == "stumble" and b.tl >= 1.88,
			"12h_fall2": b.mode == "stumble" and b.tl >= 2.16,
			"12i_hit": b.mode == "stumble" and b.tl >= 2.46,
			"12j_settle": b.mode == "stumble" and b.tl >= 3.05,
			"12k_end": b.mode == "stumble" and b.tl >= 3.70,
			"13_landed": b.mode == "lift" and b.tl >= 0.25,
			"14_lift": b.mode == "lift" and b.tl >= 1.3,
			"14b_lift": b.mode == "lift" and b.tl >= 2.2,
			"15_dead": b.mode == "dead" and b.tl >= 0.10,
			"16_fell": b.mode == "dead" and b.tl >= 1.4,
		}
		for nm in shots:
			if bool(shots[nm]) and not taken.has(nm):
				taken[nm] = true
				await RenderingServer.frame_post_draw
				if want_stills: get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, nm])
				if nm == "02b_announce_up": b.look = 0.0
				print("anthem: shot %s  mode=%s tl=%.2f song_t=%.2f fps %d wall %.1f" % [nm, b.mode, b.tl, b.song_t, Engine.get_frames_per_second(), (Time.get_ticks_msec() - wall0) / 1000.0])
		if "short" in a and (Time.get_ticks_msec() - wall0) > 9000:
			print("anthem: SHORT break")
			break
		if (Time.get_ticks_msec() - wall0) > 170000:
			print("anthem: TIMEOUT wall")
			break
	print("anthem: end state=%s mode=%s finished=%s ear=%s dead_shooter=%s dead=%s song_t=%.2f wall=%.1fs" % [str(m.state), b.mode, str(b.finished), str(b.ear_done), str(b.shooter_dead), str(b.dead), b.song_t, (Time.get_ticks_msec() - wall0) / 1000.0])

func _aim_at(b, target: Vector3) -> void:
	var f: Vector3 = -b.cam.global_transform.basis.z
	var cur_yaw := atan2(f.x, -f.z)
	var cur_pitch := asin(clampf(f.y, -1.0, 1.0))
	var d: Vector3 = target - b.cam.global_position
	var want_yaw := atan2(d.x, -d.z)
	var want_pitch := asin(clampf(d.normalized().y, -1.0, 1.0))
	b.look_yaw = clampf(b.look_yaw + rad_to_deg(cur_yaw - want_yaw) * 0.5, -b.YAW_MAX, b.YAW_MAX)
	b.look = clampf(b.look + rad_to_deg(want_pitch - cur_pitch) * 0.5, -b.LOOK_DOWN, b.LOOK_MAX)

# a dodger with full knowledge: picks the nearby spot that stays clearest of the bullets over the next 0.4 s
func _boss_bot(m, b, blind := 0.0) -> void:
	var R: float = m._right()
	var best: Vector2 = m.player
	var best_cost := 1e18
	for gx in range(-7, 8):
		for gy in range(-5, 6):
			var p: Vector2 = m.player + Vector2(gx * 15.0, gy * 13.0)
			p = p.clamp(Vector2(24, b.HERO_TOP), Vector2(R - 24, m.FH - 16))
			var cost := absf(p.x - R * 0.5) * 0.02 + absf(p.y - 300.0) * 0.01 + p.distance_to(m.player) * 0.01
			for bl in b.bullets:
				if bl.p.distance_to(m.player) > 260.0 or float(bl.life) > 12.0 - blind: continue
				for k in [0.05, 0.12, 0.2, 0.3, 0.42, 0.56]:
					var q: Vector2 = bl.p + bl.v * k
					if bl.has("g"): q.y += 0.5 * float(bl.g) * k * k
					var rr: float = (bl.r + 18.0 if bl.k == "tape" else bl.r * 0.8) + b.HERO_R + 5.0
					var c: Vector2 = m.player.lerp(p, 1.0 - pow(0.00001, k)) + Vector2(0, 4)   # where the hero will be (main.gd's lerp)
					var d := q.distance_to(c)
					if d < rr: cost += 1000.0 / (1.0 + k * 4.0)
					elif d < rr + 14.0: cost += (rr + 14.0 - d) * 2.0
			for o in b.props:                                 # v47: Patrick's lobs cross the hero's plane at their ring
				if o.k != "toss" or o.get("done", false): continue
				var left: float = float(o.t_hit) - b.t
				if left > 0.9 - blind: continue
				var af: Vector2 = b._plane_field(o.aim)
				var c2: Vector2 = m.player.lerp(p, 1.0 - pow(0.00001, maxf(0.0, left))) + Vector2(0, 4)
				var rr2: float = b.TOSS_R / b.KH * 0.6 + b.HERO_R + 6.0
				var d2 := af.distance_to(c2)
				if d2 < rr2: cost += 1000.0
				elif d2 < rr2 + 14.0: cost += (rr2 + 14.0 - d2) * 2.0
			if cost < best_cost: best_cost = cost; best = p
	m.target = best

# ---------- audio QA helpers (used by the "mix" mode) ----------
func _db(x: float) -> float:
	return linear_to_db(maxf(1e-9, x))

# Level summary of a stereo capture: peak, RMS, crest factor, hard-clip count, DC and a 3-band split.
# The bands use one-pole filters (cheap, order-1), enough to spot a mix that is bottom-heavy or top-heavy.
func _audio_report(tag: String, x: PackedVector2Array, sr: int) -> void:
	var n := x.size()
	if n == 0:
		print("%s: no frames" % tag); return
	var a_lo := 1.0 - exp(-TAU * 200.0 / sr)
	var a_hi := 1.0 - exp(-TAU * 2000.0 / sr)
	var peak := 0.0; var sumsq := 0.0; var clip := 0; var dc := 0.0
	var lo := 0.0; var hi := 0.0; var lsq := 0.0; var msq := 0.0; var hsq := 0.0
	for i in n:
		var s := (x[i].x + x[i].y) * 0.5
		var ab := absf(s)
		if ab > peak: peak = ab
		if ab >= 0.999: clip += 1
		sumsq += s * s; dc += s
		lo += a_lo * (s - lo)
		hi += a_hi * (s - hi)
		var mid := s - lo - hi
		lsq += lo * lo; msq += mid * mid; hsq += hi * hi
	var rms := sqrt(sumsq / n)
	print("%s peak=%.1f dBFS  rms=%.1f dBFS  crest=%.1f dB  clip=%d  dc=%.4f  lo/mid/hi=%.1f/%.1f/%.1f dB" % [tag, _db(peak), _db(rms), _db(peak) - _db(rms), clip, dc / n, _db(sqrt(lsq / n)), _db(sqrt(msq / n)), _db(sqrt(hsq / n))])

func _audio_wav(path: String, x: PackedVector2Array, sr: int) -> void:
	var b := PackedByteArray(); b.resize(x.size() * 4)
	var j := 0
	for i in x.size():
		b.encode_s16(j, int(clampf(x[i].x, -1.0, 1.0) * 32767.0))
		b.encode_s16(j + 2, int(clampf(x[i].y, -1.0, 1.0) * 32767.0))
		j += 4
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = sr
	w.stereo = true
	w.data = b
	print("wav: %s err=%d frames=%d" % [path, w.save_to_wav(path), x.size()])

# ---------- hipgrip: solve a hand-on-hip grip against the posed suit ----------
const HG_PALM_ANG := 88.0  # palm target angle round the hip, degrees from the front (90 = the side line)
const HG_PALM_OFF := 0.022  # the palm surface this far off the cloth: the fingers and thumb squeeze, the palm arches clear, m
const HG_FING_Z := 0.015   # every finger joint and tip at least this far in front of the side line, m
const HG_THUMB_Z := -0.04   # the thumb tip at least this far behind it, m
const HG_ABIN := 10.0      # degrees per angle bin round the pelvis axis
var _hg_prof := {}         # Vector2i(height cm, angle bin) -> max radius (m), pelvis frame
var _hg_belt := 0.0
var _hg_pinv := Transform3D.IDENTITY

func _hg_measure(hg) -> void:
	var skel: Skeleton3D = hg.rig_skel
	_hg_pinv = (hg.j.pelvis as Node3D).global_transform.affine_inverse()
	_hg_prof.clear()
	var sg := skel.global_transform
	for n in skel.get_parent().find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.skin == null or mi.mesh == null or not (String(mi.name) in ["suit_jacket", "suit_trousers"]): continue
		var sk := mi.skin
		var bx: Array = []        # per bind: [transform, torso?]
		for bi in sk.get_bind_count():
			var bone := sk.get_bind_bone(bi)
			if bone < 0: bone = skel.find_bone(sk.get_bind_name(bi))
			if bone < 0: bx.append([Transform3D.IDENTITY, false]); continue
			bx.append([sg * skel.get_bone_global_pose(bone) * sk.get_bind_pose(bi), not skel.get_bone_name(bone).begins_with("clav") and not skel.get_bone_name(bone).begins_with("shoulder") and not skel.get_bone_name(bone).begins_with("uarm") and not skel.get_bone_name(bone).begins_with("elbow") and not skel.get_bone_name(bone).begins_with("fore")])
		for s in mi.mesh.get_surface_count():
			var arr: Array = mi.mesh.surface_get_arrays(s)
			var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var B: PackedInt32Array = arr[Mesh.ARRAY_BONES]
			var W: PackedFloat32Array = arr[Mesh.ARRAY_WEIGHTS]
			if V.size() == 0 or B.size() == 0: continue
			var k := B.size() / V.size()
			for vi in V.size():
				var p := Vector3.ZERO; var best := 0.0; var torso := false
				for q in k:
					var w := W[vi * k + q]
					if w <= 0.0: continue
					var bb: Array = bx[B[vi * k + q]]
					p += (bb[0] as Transform3D) * V[vi] * w
					if w > best: best = w; torso = bb[1]
				if not torso: continue
				var lp := _hg_pinv * p
				var key := Vector2i(int(floor(lp.y * 100.0)), int(floor(fposmod(rad_to_deg(atan2(lp.x, lp.z)), 360.0) / HG_ABIN)))
				var r := Vector2(lp.x, lp.z).length()
				if r > float(_hg_prof.get(key, 0.0)): _hg_prof[key] = r
	_hg_belt = (_hg_pinv * (hg.j.spine as Node3D).to_global(Vector3(0, 0.02, 0))).y
	print("hipgrip: torso bins %d, belt y %.3f" % [_hg_prof.size(), _hg_belt])
	for yy in [-0.10, -0.05, 0.0, 0.05, 0.10, 0.15, 0.20, 0.25]:
		print("  y %.2f  front %.3f  right %.3f  back %.3f  left %.3f" % [yy, _hg_r(yy, 0), _hg_r(yy, 90), _hg_r(yy, 180), _hg_r(yy, 270)])

func _hg_r(y: float, ang_deg: float) -> float:      # torso radius at pelvis-frame height y and angle (0 = front, +90 = +x); -1 = no cloth there
	var yb := int(floor(y * 100.0)); var ab := int(floor(fposmod(ang_deg, 360.0) / HG_ABIN))
	var r := -1.0
	for dy in [-1, 0, 1]:
		for da in [-1, 0, 1]:
			r = maxf(r, float(_hg_prof.get(Vector2i(yb + dy, posmod(ab + da, int(360.0 / HG_ABIN))), -1.0)))
	return r

func _hg_inside(p: Vector3, rad: float) -> float:     # how far a sphere at p (pelvis frame) sinks into the torso, m
	var R := _hg_r(p.y, rad_to_deg(atan2(p.x, p.z)))
	if R < 0.0: return 0.0
	return maxf(0.0, R + rad - Vector2(p.x, p.z).length())

func _hg_set(hg, side: String, d: float, p: Array, curl: float) -> void:
	if p.size() > 11: curl = p[11]      # the grip's own finger curl: as much as lies the fingers on the hip
	hg._arm_set(side, d, p[0], d * p[1], d * p[2], p[3], d * p[4], p[5], d * p[6], false)
	(hg.j["uarm_" + side] as Node3D).rotation = Vector3.ZERO
	(hg.j["fore_" + side] as Node3D).rotation = Vector3(0, d * p[7], 0)
	(hg.j["thumb_" + side] as Node3D).rotation = Vector3(p[8], d * p[9], d * p[10])
	(hg.j["thtip_" + side] as Node3D).rotation = Vector3(-curl * 0.8, 0, 0)      # as _hand_joints bends it
	for f in 4:
		var aa := -(curl * 1.45)
		(hg.j["fg%d_%s" % [f, side]] as Node3D).rotation = Vector3(aa, 0, (f - 1.5) * 0.12 * (1.0 + (1.0 - curl) * 0.8) * 0.25)      # fingers together (fspr 0.25)
		(hg.j["fh%d_%s" % [f, side]] as Node3D).rotation = Vector3(aa * 1.15, 0, 0)

func _hg_cost(hg, side: String, d: float, p: Array, curl: float, part: int, rep: Dictionary) -> float:
	# part 0 = arm terms, 1 = thumb terms, 2 = both (the arm placed so the thumb can reach). An empty p measures the pose as the game set it (live).
	if part == 2: return _hg_cost(hg, side, d, p, curl, 0, rep) + _hg_cost(hg, side, d, p, curl, 1, rep)
	if not p.is_empty(): _hg_set(hg, side, d, p, curl)
	var hand := hg.j["hand_" + side] as Node3D
	var hb := _hg_pinv.basis * hand.global_basis
	var c := 0.0
	if part == 0:
		var pc := _hg_pinv * hand.to_global(Vector3(0, -0.045, 0.019))      # the palm surface (the flat code palm)
		var h := _hg_belt + 0.01
		var ang := deg_to_rad(HG_PALM_ANG)      # the palm sits on the front-side corner: the thumb web on the side, the fingers round the front
		var R := _hg_r(h, HG_PALM_ANG * d)
		var T := Vector3(d * sin(ang) * (R + HG_PALM_OFF), h, cos(ang) * (R + HG_PALM_OFF))      # the palm floats off the hip: a hand smaller than what it squeezes grips with the fingers and the thumb
		var F := (hb * Vector3(0, -1, 0)).normalized()
		var N := (hb * Vector3(0, 0, 1)).normalized()
		var E := _hg_pinv * (hg.j["elbow_" + side] as Node3D).global_position
		var Wr := _hg_pinv * hand.global_position
		var e_pos := (pc - T).length_squared() / 0.0001
		var e_f := 8.0 * (1.0 - F.dot(Vector3(0, -0.45, 1).normalized()))      # weak: the fingers' line is set by lying on the hip
		var e_n := 40.0 * (1.0 - N.dot(Vector3(-d, 0, 0)))
		var e_el := 2000.0 * pow(maxf(0.0, (pc.x * d + 0.10) - E.x * d), 2.0) + 2000.0 * pow(maxf(0.0, E.z - 0.03), 2.0)
		var pen := 0.0
		for i in 7:
			pen += _hg_inside(E.lerp(Wr, i / 6.0), 0.045 if i < 5 else 0.035)
		for f in 4:
			pen += _hg_inside(_hg_pinv * (hg.j["fh%d_%s" % [f, side]] as Node3D).to_global(Vector3(0, -0.035, 0)), 0.01)
			pen += _hg_inside(_hg_pinv * (hg.j["fh%d_%s" % [f, side]] as Node3D).global_position, 0.011)
		for q in [Vector3(0, -0.045, 0.012), Vector3(0.025, -0.06, 0.012), Vector3(-0.025, -0.06, 0.012), Vector3(0, -0.02, 0.012)]:
			pen += _hg_inside(_hg_pinv * hand.to_global(q), 0.008)      # the palm itself stays off the cloth
		var e_pen := 200000.0 * pen * pen + 2000.0 * pen      # as strong as the touch terms: the fingers press ON the cloth, not into it
		var e_touch := 0.0   # fingertips lie on the cloth (gap under 8 mm), the middle joints near it: the fingers wrap the hip
		for f in 4:
			var tip := _hg_pinv * (hg.j["fh%d_%s" % [f, side]] as Node3D).to_global(Vector3(0, -0.035, 0))
			var Rt := _hg_r(tip.y, rad_to_deg(atan2(tip.x, tip.z)))
			if Rt > 0.0: e_touch += 200000.0 * pow(maxf(0.0, Vector2(tip.x, tip.z).length() - Rt - 0.01 - 0.004), 2.0)
			var mj := _hg_pinv * (hg.j["fh%d_%s" % [f, side]] as Node3D).global_position
			var Rm := _hg_r(mj.y, rad_to_deg(atan2(mj.x, mj.z)))
			if Rm > 0.0: e_touch += 50000.0 * pow(maxf(0.0, Vector2(mj.x, mj.z).length() - Rm - 0.012 - 0.006), 2.0)
		var e_fz := 0.0      # every finger joint and tip in front of the side line: only the thumb goes behind
		for f in 4:
			var g1 := hg.j["fg%d_%s" % [f, side]] as Node3D; var g2 := hg.j["fh%d_%s" % [f, side]] as Node3D
			for q in [g1.global_position, g2.global_position, g2.to_global(Vector3(0, -0.04, 0))]:
				e_fz += 20000.0 * pow(maxf(0.0, HG_FING_Z - (_hg_pinv * q).z), 2.0)
			e_fz += 200000.0 * pow(maxf(0.0, (_hg_pinv * g2.global_position).z - (_hg_pinv * g2.to_global(Vector3(0, -0.04, 0))).z - 0.01), 2.0)      # no hook: the tip never turns back toward the side line
		var e_w: float = 0.0 if p.is_empty() else 200.0 * (pow(maxf(0.0, absf(p[5]) - 1.0), 2.0) + pow(maxf(0.0, absf(p[6]) - 0.5), 2.0)) + 12.0 * (p[5] * p[5] + p[6] * p[6])      # wrist: flexion to ~57 deg, side bend to ~29 deg, and kept near straight: the forearm turns the palm onto the hip, not the wrist
		c = e_pos + e_f + e_n + e_el + e_pen + e_w + e_fz + e_touch
		rep.merge({"pos_cm": snappedf((pc - T).length() * 100.0, 0.1), "fing_deg": snappedf(rad_to_deg(acos(clampf(F.dot(Vector3(0, -0.45, 1).normalized()), -1, 1))), 0.1),
			"palm_deg": snappedf(rad_to_deg(acos(clampf(N.dot(Vector3(-d, 0, 0)), -1, 1))), 0.1), "pen_mm": snappedf(pen * 1000.0, 0.1),
			"palm": pc, "target": T, "elbow": E, "wrist": Wr}, true)
		var fz := []      # per finger: z (cm, + = in front of the side line) of knuckle, middle joint, tip
		for f in 4:
			var g1 := hg.j["fg%d_%s" % [f, side]] as Node3D; var g2 := hg.j["fh%d_%s" % [f, side]] as Node3D
			fz.append([snappedf((_hg_pinv * g1.global_position).z * 100.0, 0.1), snappedf((_hg_pinv * g2.global_position).z * 100.0, 0.1), snappedf((_hg_pinv * g2.to_global(Vector3(0, -0.04, 0))).z * 100.0, 0.1)])
		rep["finger_z_cm"] = fz
		var tg := []      # fingertip gap to the cloth, mm (negative = pressed in)
		for f in 4:
			var tq := _hg_pinv * (hg.j["fh%d_%s" % [f, side]] as Node3D).to_global(Vector3(0, -0.035, 0))
			tg.append(snappedf((Vector2(tq.x, tq.z).length() - _hg_r(tq.y, rad_to_deg(atan2(tq.x, tq.z))) - 0.01) * 1000.0, 1.0))
		rep["tip_gap_mm"] = tg
		rep["thumb_z_cm"] = snappedf((_hg_pinv * (hg.j["thtip_" + side] as Node3D).to_global(Vector3(0, -0.03, 0))).z * 100.0, 0.1)
	else:
		var thumb := hg.j["thumb_" + side] as Node3D
		var tb := _hg_pinv * thumb.global_position
		var tt := _hg_pinv * (hg.j["thtip_" + side] as Node3D).to_global(Vector3(0, -0.03, 0))
		var Td := (tt - tb).normalized()
		var tgt := Vector3(0, -0.4, -1).normalized()
		var R := _hg_r(tt.y, rad_to_deg(atan2(tt.x, tt.z)))
		var gap := Vector2(tt.x, tt.z).length() - R
		var pen := _hg_inside(tt, 0.012)
		c = 40.0 * (1.0 - Td.dot(tgt)) + 20000.0 * pen * pen + 200000.0 * pow(maxf(0.0, gap - 0.0155), 2.0) + 200000.0 * pow(maxf(0.0, tt.z - HG_THUMB_Z), 2.0)
		rep.merge({"thumb_deg": snappedf(rad_to_deg(acos(clampf(Td.dot(tgt), -1, 1))), 0.1), "thumb_gap_mm": snappedf(gap * 1000.0, 0.1), "thumb_tip": tt}, true)
	return c

func _hg_descend(hg, side: String, d: float, p0: Array, idx: Array, lo: Array, hi: Array, curl: float, part: int) -> Array:
	var p := p0.duplicate()
	var best := _hg_cost(hg, side, d, p, curl, part, {})
	var st := 0.3
	while st > 0.002:
		var moved := false
		for i in idx:
			for sg in [1.0, -1.0]:
				var q := p.duplicate()
				q[i] = clampf(q[i] + sg * st, lo[i], hi[i])
				var cq := _hg_cost(hg, side, d, q, curl, part, {})
				if cq < best: best = cq; p = q; moved = true
		if not moved: st *= 0.5
	return [best, p]

func _hg_solve(hg, side: String, d: float, eval_only: bool, vals: String) -> Dictionary:
	_hg_measure(hg)
	var curl := 0.3
	var lo := [-0.9, -0.9, 0.1, -1.3, -2.6, -1.2, -1.2, -1.7, -3.1, -3.1, -3.1, 0.35]
	var hi := [1.2, 0.9, 1.5, 1.3, 2.6, 1.2, 1.2, 0.3, 3.1, 3.1, 3.1, 0.95]
	var p: Array = [0.2, 0.0, 0.6, 0.0, -1.9, 0.0, 0.15, 0.0, -0.27, 0.0, -0.76, 0.3]
	if not eval_only and vals != "":      # a start for the search (a[6] = "from", a[7] = the 12 values)
		p = Array(vals.split(",")).map(func(x): return float(x))
	if eval_only and vals == "live":
		p = []
	elif eval_only:
		p = Array(vals.split(",")).map(func(x): return float(x))
	else:
		var rng := RandomNumberGenerator.new(); rng.seed = 7
		var arm_idx := [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
		var bestc := INF; var bestp: Array = p
		for r in 40:
			var s0: Array = p.duplicate()
			if r > 0:
				for i in [0, 1, 2, 3, 4, 5, 6, 7, 11]: s0[i] = rng.randf_range(lo[i], hi[i])      # the thumb keeps its seed: random Euler thumbs only waste restarts
			var out := _hg_descend(hg, side, d, s0, arm_idx, lo, hi, curl, 2)
			if out[0] < bestc: bestc = out[0]; bestp = out[1]
		p = bestp
		var tb := INF; var tp: Array = p
		for r in 12:
			var s1: Array = p.duplicate()
			if r > 0:
				for i in [8, 9, 10]: s1[i] = rng.randf_range(lo[i], hi[i])
			var o2 := _hg_descend(hg, side, d, s1, [8, 9, 10], lo, hi, curl, 1)
			if o2[0] < tb: tb = o2[0]; tp = o2[1]
		p = tp
	var rep := {}
	var ca := _hg_cost(hg, side, d, p, curl, 0, rep)
	var ct := _hg_cost(hg, side, d, p, curl, 1, rep)
	rep["cost"] = [snappedf(ca, 0.01), snappedf(ct, 0.01)]
	rep["p"] = p.map(func(x): return snappedf(x, 0.001))
	rep["pelvis_x"] = snappedf((hg.root as Node3D).to_local((hg.j.pelvis as Node3D).global_position).x, 0.001)
	rep["R_side"] = snappedf(_hg_r(_hg_belt + 0.01, 90.0 * d), 0.001)
	rep["G"] = [hg._G.get("pel"), hg._G.get("ch"), hg._G.get("shl"), hg._G.get("shr")]
	return rep

# args: out_dir 0 hand
func _hand_run(a: Array, m) -> void:
	var out_dir: String = a[0]
	DirAccess.make_dir_recursive_absolute(out_dir)
	m.start_run("a2_4b", 0)
	await get_tree().process_frame
	await get_tree().process_frame
	var b = m.boss
	if b == null:
		print("hand: NO BOSS NODE"); return
	# Shot 1: calibration banner over live 3D sandbox
	b.hc.start_calibration()
	b.hc.cal_timer = 0.65
	b.hc.poll(0.016)
	m.queue_redraw()
	for _i in 6: await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png(out_dir + "/hand_3d_cal.png")
	print("hand: shot cal ", b.qa_info())
	# Shot 2: walk forward toward the first yellow crate
	b.hc.skip_calibration()
	b._touch_stick = Vector2(0.0, -1.0)
	for _i in 46:
		b.tick(1.0 / 60.0)
	m.queue_redraw()
	for _i in 6: await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png(out_dir + "/hand_3d_walk.png")
	print("hand: shot walk ", b.qa_info())
	# Shot 3: punch + jump right at the crate
	b._touch_stick = Vector2.ZERO
	b._touch_btns["a"] = true
	b._touch_btns["b"] = true
	for _i in 8:
		b.tick(1.0 / 60.0)
	m.queue_redraw()
	for _i in 6: await get_tree().process_frame
	get_viewport().get_texture().get_image().save_png(out_dir + "/hand_3d_punch.png")
	print("hand: shot punch ", b.qa_info())


