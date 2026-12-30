extends RefCounted
# Before and after the fight. Jake is a mess on the floor; the mess wants another go. He pulls himself together, puts his chili dogs away, opens his
# pouch, straps the visor on, slides the Pretendo Bitch 2 into it and pulls a controller off each side. All on a clock, so it can be skipped or stopped at any second.
const A = preload("res://scripts/fight/anim.gd")
var L
var on := false
var kind := ""
var t := 0.0
var cam := false
var cam_p := Vector3.ZERO
var cam_l := Vector3.ZERO
var cam_f := 30.0
var cam_k := 5.0
var snap := false
var did := {}
var bits: Array = []
var beam: MeshInstance3D
var C := {}
const LEN := 18.55
static func V(x: float, y: float, z: float) -> Vector3: return Vector3(x, y, z)

func setup(level) -> void:
	L = level; var S: PackedFloat32Array = load("res://scripts/fight/moves_jake.gd").stance()
	var stand := {"p": V(0, -.03, 0), "pr": V(0, -8, 0), "sp": V(0, 0, 0), "ch": V(4, 0, 0), "hd": V(4, -6, 0), "lh": V(.16, -.88, .10), "rh": V(.16, -.88, .10), "el": .2, "er": .2, "tl": 0, "tr": 0, "gl": .4, "gr": .6, "lf": V(.06, 0, .05), "rf": V(.08, 0, -.05), "ar": 0, "yl": 12, "yr": 18}
	# the whole get-ready, in seconds * 60
	var K: Array = [
		[0, {"p": V(0, -.62, 0), "pr": V(30, -10, 0), "sp": V(40, 0, 0), "ch": V(20, 0, 0), "hd": V(50, 0, 0), "lh": V(.1, -.6, .5), "rh": V(.1, -.6, .5), "lf": V(.1, 0, .2), "rf": V(.1, .02, -.3), "ar": 60, "gr": .6, "gl": .4}],
		[36, {}], [62, stand, "b"],
		[70, {"p": V(0, -.045, 0), "sp": V(2, -2, 0), "hd": V(6, -9, 0)}],
		# looks at the dog in his hand; one bite
		[78, {"rh": V(-.15, -.18, .62), "er": .3, "tr": .2, "hd": V(24, -8, 0), "p": V(0, -.03, 0), "sp": V(0, 0, 0)}], [100, {"hd": V(8, -34, 0)}], [110, {"rh": V(-.17, -.14, .62), "hd": V(11, -30, 0)}], [122, {"rh": V(-.15, -.18, .62), "hd": V(8, -34, 0)}],      # ...then at him
		[132, {"rh": V(-.17, -.02, .52), "er": .2, "tr": .28, "hd": V(15, -26, 0)}], [143, {"rh": V(-.155, .26, .31), "er": .08, "tr": .32, "hd": V(4, -8, 0)}, "o"], [153, {"hd": V(7, -8, 0)}, "o"],
		[162, {"rh": V(-.16, .245, .292), "er": .1, "tr": .4, "hd": V(3, -13, 0)}], [171, {"rh": V(-.15, .262, .312), "hd": V(1, -18, 0)}], [180, {"rh": V(-.165, .246, .294), "hd": V(4, -14, 0)}], [189, {"rh": V(-.152, .258, .31), "hd": V(2, -17, 0)}], [200, {"rh": V(-.15, .01, .5), "er": .2, "tr": .2, "hd": V(8, -12, 0)}],      # the end of the dog goes in his mouth; chewing bobs
		[214, {"rh": V(-.12, -.20, .54), "er": .3, "tr": .15, "hd": V(10, -8, 0)}],      # savours it on the way down
		# the big one goes in his coat, a pat on the pocket for the other
		[226, {"rh": V(-.02, -.62, .22), "er": .9, "tr": 0, "sp": V(8, -10, -6), "hd": V(34, 14, 0)}], [246, {"rh": V(-.04, -.78, .12)}, "i"], [258, {"rh": V(.10, -.60, .30), "gr": .1}], [268, {"rh": V(.02, -.70, .18)}, "i"], [278, {"rh": V(.10, -.58, .30)}], [288, {"rh": V(.02, -.70, .18)}, "i"],
		# (from here "lh" is his left, the pouch side) flips the pouch open, digs, out comes the visor
		[310, {"lh": V(.15, -.46, .06), "rh": V(.16, -.82, .12), "el": .5, "er": .2, "gl": .3, "gr": .4, "sp": V(10, 0, 0), "hd": V(50, -26, 0)}], [328, {"lh": V(.11, -.36, -.04)}, "o"], [342, {"lh": V(.13, -.57, .05), "gl": .8}], [349, {"lh": V(.16, -.61, .03)}], [356, {"lh": V(.13, -.57, .05)}],
		[384, {"lh": V(.24, -.23, .33), "sp": V(4, 0, 0), "hd": V(30, -18, 0)}], [404, {"lh": V(.06, -.02, .62), "rh": V(.06, -.02, .62), "el": .3, "er": .3, "gl": .55, "gr": .55, "sp": V(0, 0, 0), "hd": V(16, 0, 0)}, "b"], [420, {}],
		# up and on
		[432, {"hd": V(23, 0, 0), "sp": V(3, 0, 0)}],
		[440, {"lh": V(.02, .56, .34), "rh": V(.02, .56, .34), "el": 1.1, "er": 1.1, "hd": V(8, 0, 0), "sp": V(-6, 0, 0)}], [456, {"lh": V(.12, .54, -.10), "rh": V(.12, .54, -.10), "hd": V(22, 0, 0)}], [466, {"lh": V(.06, .52, -.24), "rh": V(.06, .52, -.24), "hd": V(26, 0, 0)}, "i"], [478, {"hd": V(-2, -6, 0), "sp": V(-4, 0, 0)}],
		# back in the pouch for the console, controllers still on its sides
		[504, {"lh": V(.15, -.46, .06), "rh": V(.16, -.82, .12), "el": .5, "er": .2, "gl": .3, "gr": .4, "sp": V(10, 0, 0), "hd": V(50, -26, 0)}], [516, {"lh": V(.13, -.57, .05), "gl": .8}], [523, {"lh": V(.16, -.61, .03)}], [530, {"lh": V(.13, -.57, .05)}],
		[558, {"lh": V(.24, -.23, .33), "sp": V(4, 0, 0), "hd": V(30, -18, 0)}], [578, {"lh": V(.06, -.02, .62), "rh": V(.06, -.02, .62), "el": .3, "er": .3, "gl": .55, "gr": .55, "sp": V(0, 0, 0), "hd": V(16, 0, 0)}, "b"],
		# up to the visor and in: click
		[604, {"lh": V(-.02, .46, .46), "rh": V(-.02, .46, .46), "el": 1.1, "er": 1.1, "hd": V(0, 0, 0)}], [622, {"lh": V(-.02, .48, .34), "rh": V(-.02, .48, .34)}, "i"], [632, {}],
		[646, {"lh": V(.20, -.80, .16), "rh": V(.20, -.80, .16), "el": .3, "er": .3, "hd": V(-6, 0, 0), "sp": V(-2, 0, 0)}],
		# waiting on the load: peeks left, then right
		[666, {"hd": V(3, -14, 3), "sp": V(-1, -3, 0)}], [688, {"hd": V(-4, 11, -3), "sp": V(-2, 3, 0)}], [704, {"hd": V(1, -3, 1), "sp": V(-2, -1, 0)}], [720, {"hd": V(0, -4, 0), "sp": V(-2, 0, 0)}],
		# hands to the sides of his face, a controller off each
		[748, {"lh": V(-.02, .50, .36), "rh": V(-.02, .50, .36), "el": 1.2, "er": 1.2, "gl": .8, "gr": .8}], [764, {}], [776, {"lh": V(.86, .10, .30), "rh": V(.86, .10, .30), "el": 1, "er": 1, "hd": V(0, -4, 0), "p": V(0, -.09, 0), "lf": V(.14, 0, .12), "rf": V(.16, 0, -.12)}, "x"], [804, {}],
		# one two, and a crack of the neck
		[818, {"lh": V(-.02, .02, .58), "rh": V(-.08, -.02, .46), "el": .45, "er": .5, "pr": V(2, -30, 0), "lf": V(.08, 0, .22), "rf": V(.10, 0, -.22)}], [826, {"lh": V(-.1, .08, 1.0), "pr": V(8, -52, 0)}, "x"], [834, {"lh": V(-.02, .02, .58)}], [842, {"rh": V(-.1, .08, 1.0), "pr": V(8, 26, 0), "ch": V(8, 14, 0)}, "x"], [852, {"rh": V(-.08, -.02, .46), "pr": V(2, -30, 0), "ch": V(8, -4, 0)}], [858, {}],
		# one hand over the top of his head, the other on his chin, and one hard twist: pop
		[864, {"lh": V(-.174, .154, .13), "rh": V(-.375, .67, .158), "el": .3, "er": 1.5, "tl": .22, "tr": .93, "gl": .15, "gr": .08, "pr": V(2, -12, 0), "ch": V(2, 0, 0), "hd": V(2, -6, 0)}], [873, {"hd": V(2, 5, -5)}], [878, {}],
		[881, {"hd": V(6, -46, 30), "lh": V(-.45, .10, .28), "rh": V(-.18, .52, .24)}, "x"], [890, {}], [902, {"lh": V(-.05, -.30, .45), "rh": V(-.08, -.20, .45), "el": .5, "er": .5, "hd": V(6, -14, 0), "gl": .8, "gr": .8}], [904, {}], [926, {"rh": V(-.10, .12, .98), "tr": .6, "er": .6}, "b"], [966, {}], [986, {"rh": V(-.08, -.02, .46), "er": .5, "tr": .1}], [1120, {}]]
	for k in K:      # the dogs are in the hand on his far side, the bag on the near one
		if k[0] < 640: k[1] = _swap(k[1])
	C = A.clip(S, K, false, 1.0)

func _swap(d: Dictionary) -> Dictionary:
	var o := {}
	for k in d: o[{"lh": "rh", "rh": "lh", "el": "er", "er": "el", "tl": "tr", "tr": "tl", "gl": "gr", "gr": "gl"}.get(k, k)] = d[k]
	return o
func start() -> void:
	cam_p = V(-1.6, 1.7, 9.6); cam_l = V(.2, .9, 0)
	on = true; kind = "intro"; t = 0.0; did = {}; cam = true; snap = true; L.phase = "intro"; L.pt = 0.0
	var h = L.hero; var j = L.jake; for b in L.fighters: b.act("scene", "idle"); b.hidden = b != h and b != j
	h.act("scene", "face"); j.act("scene", "idle"); j.hidden = true; j.pos = Vector2(3.0, 0); h.pos = Vector2(-3.4, 0); j.C["cut"] = C; j.shown = A.sample(C, 0.0)
	h.rig.face("grin"); j.rig.hold = {"PadL": "", "PadR": "", "GunL": "", "GunR": "", "Visor": "", "Console": ""}; j.rig.hide_bones = {}; j.rig.screen("boot", 0.0); j.rig.ins = 0.0; j.rig.wear = 0.0; j.rig.bag = 0.0; j.rig.carry = 0.0; j.rig.flap = 0.0
	# what is left of him
	var K := [["GutsSausage", null], ["GutsCoil", L.arena.mat(Color("e65470"), .16, .05, Color("5a1020"), .25)], ["GutsChunk", null], ["GutsBun", null], ["GutsChunk", L.arena.mat(Color("ffd000"), .2, 0, Color("a87000"), .4)]]; var r := RandomNumberGenerator.new(); r.seed = 5
	for i in 44:
		var q: Array = K[i % 5]; if not L.arena.kit.has(q[0]): continue
		var a := r.randf() * TAU; var d := pow(r.randf(), .7) * 2.3; var home := Vector3(3.0 + cos(a) * d, .08 + maxf(0.0, .42 - d * .3) * r.randf(), sin(a) * d * .8); bits.append([L.arena.put(L.world, L.arena.kit[q[0]], q[1], home, Vector3(r.randf() * 360, r.randf() * 360, 0), Vector3.ONE * r.randf_range(.8, 1.35)), home, r.randf(), a])
	beam = MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = 1.1; cm.bottom_radius = 1.1; cm.height = 16.0; beam.mesh = cm; beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled;\nuniform float k = 0.0;\nvoid fragment(){ float e = pow(abs(dot(NORMAL, VIEW)), 1.6); float l = 0.7 + 0.3 * sin(UV.y * 90.0 - TIME * 30.0); ALBEDO = vec3(0.45, 1.0, 0.55) * 1.6; ALPHA = e * k * l * 0.65; }"; var sm := ShaderMaterial.new(); sm.shader = s; beam.material_override = sm; beam.position = Vector3(3.0, 8.0, 0); L.world.add_child(beam)

func once(k: String, at: float) -> bool:
	if t >= at and not did.has(k): did[k] = true; return true
	return false
func shot(p: Vector3, l: Vector3, f: float, k := 3.0, cutto := false) -> void:
	cam_p = p; cam_l = l; cam_f = f; cam_k = k
	if cutto: snap = true

const BORN := 3.0      # when he is whole again; the get-ready clip starts here
func tick(dt: float) -> void:
	t += dt
	if kind != "intro": return
	var j = L.jake; var r = j.rig; var h = L.hero; var c := t - BORN; var X := 3.0
	# --- the mess stirs, a beam comes down, it all goes up and spins together
	if once("a", 0.0): shot(V(-1.6, 1.7, 9.6), V(.2, .9, 0), 30, 2.0, true)
	if once("b", 1.1): shot(V(3.0, 1.0, 5.4), V(3.0, .55, 0), 34, 2.4, true); L.sfx("count")
	for i in 3: if once("n%d" % i, 1.1 + i * .33): if i > 0: L.sfx("count")
	if once("ins", 2.05): L.sfx("reform"); shot(V(3.0, 1.5, 6.8), V(3.0, 1.1, 0), 34, 2.6)
	var g := smoothstep(2.05, 3.0, t)
	(beam.material_override as ShaderMaterial).set_shader_parameter("k", smoothstep(1.95, 2.2, t) * (1.0 - smoothstep(3.1, 3.7, t)))
	for b in bits:
		var n: Node3D = b[0]; var hm: Vector3 = b[1]
		if g <= 0.0: n.position = hm + Vector3(0, absf(sin(t * 9.0 + float(b[2]) * 20.0)) * .05 * smoothstep(.4, 1.6, t), 0)
		else: var a := float(b[3]) + t * 11.0 * g; var rr := lerpf(Vector2(hm.x - X, hm.z).length(), .16, g); n.position = Vector3(X + cos(a) * rr, lerpf(hm.y, .35 + float(b[2]) * 1.4, g), sin(a) * rr); n.rotation += Vector3(9, 7, 0) * dt; n.scale = Vector3.ONE * lerpf(1.1, .5, g)
	if once("born", BORN):
		j.hidden = false; j.clip = "cut"; j.cf = 0.0; j.bt = 99.0; j.face = -1; j.yaw = -1.0
		for b in bits: (b[0] as Node3D).visible = false
		L.flash = 1.0; L.flash_c = Color("a0ffb0"); L.fx.ring(Vector2(X, 1), 3.4, Color("8dffa0")); L.fx.burst(Vector2(X, 1), Color("8dffa0"), 40, 11.0); L.cam_kick(.8); L.sfx("land_h"); h.rig.face("shock")
	if c < 0.0: return
	j.st = "scene"; j.rate = 0.0; j.cf = minf(c * 60.0, float(C.n)); j.clip = "cut"
	var f: float = j.cf
	# --- cameras
	if once("c1", BORN + 1.15): shot(V(1.15, 1.75, 3.7), V(2.85, 1.42, 0), 30, 2.0, true)
	if once("c2", BORN + 3.45): shot(V(1.3, 1.35, 3.9), V(2.9, 1.22, 0), 32, 2.0, true)
	if once("c3", BORN + 4.93): shot(V(1.55, 1.68, 2.55), V(2.9, 1.24, .08), 34, 2.0, true)      # the pouch
	if once("c3b", BORN + 6.5): shot(V(1.3, 1.65, 3.2), V(2.75, 1.45, 0), 32, 2.0, true)         # visor on
	if once("c3c", BORN + 8.27): shot(V(1.55, 1.68, 2.55), V(2.9, 1.24, .08), 34, 2.0, true)      # the pouch again
	if once("c3d", BORN + 9.45): shot(V(1.2, 1.7, 2.9), V(2.75, 1.55, 0), 32, 2.0, true)         # console in
	if once("c4", BORN + 10.75): shot(V(.75, 1.80, 1.5), V(2.8, 1.78, 0), 28, 1.2, true)
	if once("c5", BORN + 12.33): shot(V(.9, 1.6, 4.6), V(2.7, 1.35, 0), 32, 2.0, true)
	if once("c5n", BORN + 14.28): shot(V(.75, 1.55, 2.9), V(2.95, 1.34, 0), 31, 2.0, true)       # close for the neck crack
	if once("c6", BORN + 15.0): shot(V(-.6, 1.5, 9.8), V(.2, 1.3, 0), 30, 3.0)
	if once("neck", BORN + 14.65): L.sfx("neck", null, 1.4)
	# --- faces, sounds, props
	r.hide_bones["prop_chest_pistol"] = 1.0; r.hide_bones["prop_chili_dog"] = 0.0 if f > 243.0 else (1.0 if f < 226.0 else lerpf(1.0, .5, (f - 226.0) / 17.0)); r.hide_bones["prop_console"] = 0.0 if f > 530.0 else 1.0
	var fc := "shock" if f < 60 else ("calm" if f < 120 else ("yell" if f < 153 else ("chew" if f < 202 else ("happy" if f < 224 else ("calm" if f < 370 else ("grin" if f < 646 else ("smug" if f < 730 else "angry")))))))
	for w in [[96, 104], [206, 213], [336, 343], [490, 497], [908, 915]]:
		if f >= float(w[0]) and f < float(w[1]): fc = "blink"
	r.face(fc)
	if once("chew1", BORN + 2.78): L.sfx("jk_chew")
	if once("chew2", BORN + 3.18): L.sfx("jk_chew")
	if once("gulp", BORN + 3.40): L.sfx("jk_gulp")
	if once("burp", BORN + 3.62): L.sfx("jk_burp", null, .8)
	if once("bite", BORN + 2.45): L.sfx("jk_munch", null, 1.2); for i in 9: L.fx.add(L.fx.H, r.pts.get("HD", V(X, 1.8, .2)) + V(-.1, -.05, .2), V(randf_range(-1.4, .2), randf_range(.2, 1.4), randf_range(0, .8)), .6, .035, 0.0, Color(.45, .16, .06, 1.0), 0, 0.0, .5, -7.0)
	if once("look", BORN + 2.0): h.rig.face("disgust")
	if once("pk", BORN + 4.05): L.sfx("pocket")
	if once("pk2", BORN + 4.5): L.sfx("pocket")
	if once("pk3", BORN + 4.82): L.sfx("pocket")
	if once("open", BORN + 5.2): L.sfx("strap")
	if once("dig", BORN + 5.7): L.sfx("pocket")
	if once("on", BORN + 7.7): L.sfx("strap")
	if once("dig2", BORN + 8.6): L.sfx("pocket")
	var H: Dictionary = r.hold
	H["Visor"] = "" if f < 356 else ("front" if f < 462 else "head"); H["Console"] = "" if f < 530 else ("front" if f < 622 else "head")
	for q in ["L", "R"]: H["Pad" + q] = "" if f < 530 else (("front" if f < 622 else ("head" if f < 766 else "")) + q if f < 766 else "hand")
	if f > 856.0 and f < 899.0: H["PadL"] = ""; H["PadR"] = ""      # hands on his head and jaw: the pads hang out of the shot
	r.flap = smoothstep(312.0, 328.0, f) * (1.0 - smoothstep(562.0, 578.0, f))
	r.bag = smoothstep(356.0, 384.0, f) if f < 500.0 else smoothstep(530.0, 558.0, f)      # out of the pouch
	r.carry = smoothstep(384.0, 404.0, f) if f < 500.0 else smoothstep(558.0, 578.0, f)    # from one hand to two
	r.wear = smoothstep(432.0, 462.0, f); r.ins = smoothstep(604.0, 622.0, f)
	if once("dock", BORN + 10.37): L.sfx("click"); L.fx.star(Vector2(X - .5, 2.05), .1, Color.WHITE); L.cam_kick(.15)
	r.screen("boot" if f < 720 else ("fire" if f > 920 and f < 970 else "angry"), 0.0 if f < 646 else (1.0 if f > 670 or int(t * 24.0) % 2 == 0 else .25))
	r.game(1.0 if f >= 530 else 0.0)
	if once("boot", BORN + 10.78): L.sfx("boot")
	if once("eyes", BORN + 12.0): L.sfx("smash_go"); L.flash = .35; L.flash_c = Color("ffcf3a"); h.rig.face("determined")
	if once("snap", BORN + 12.78): L.sfx("click"); L.sfx("whoosh_m"); L.fx.star(Vector2(X - .2, 2.0), .7, Color("ffcf3a")); L.cam_kick(.2)
	if once("j1", BORN + 13.73): L.sfx("whoosh_s")
	if once("j2", BORN + 13.98): L.sfx("whoosh_s")
	if once("pt", BORN + 15.33): L.sfx("whoosh_m"); h.act("scene", "idle")
	if t >= LEN: done_now()

func skip() -> void: done_now()
func done_now() -> void:
	on = false; cam = false; kind = ""
	for b in bits: (b[0] as Node).queue_free()
	bits = []; if beam: beam.queue_free(); beam = null
	for b in L.fighters: b.rig.outfit(b.skin); b.act("scene", "idle"); b.rate = 1.0
	L.place()
	L.stop_sfx("boot"); L.stop_sfx("reform"); L.phase = "ready"; L.pt = 0.0

func draw(R: float, H: float) -> void:
	if kind != "intro": return
	var bar := 26.0; L.m.draw_rect(Rect2(0, 0, R, bar), Color.BLACK); L.m.draw_rect(Rect2(0, H - bar, R, bar), Color.BLACK)
	if t < 1.1: L.txt(Vector2(R * .5, 92), "JAKE HAS EXPLODED", 34, Color("ffd84a"), 1, 9)
	elif t < 2.1: L.txt(Vector2(R * .5, 84), "CONTINUE?", 40, Color("ffd84a"), 1, 10); L.txt(Vector2(R * .5, 140), str(9 - int((t - 1.1) / .33)), 54, Color.WHITE, 1, 10)
	elif t < BORN + .9: L.txt(Vector2(R * .5, 96), "+1 LIFE", 46, Color("8dffa0") if int(t * 10.0) % 2 else Color.WHITE, 1, 10)
	var c := t - BORN
	if c > 10.83 and c < 12.03: L.txt(Vector2(R * .5, H - 44), "PRETENDO BITCH 2  -  LOADING...", 18, Color("6fe8ff"), 1, 5)
	if c > 13.93: var k := clampf((c - 13.93) * 5.0, 0.0, 1.0); L.m.draw_rect(Rect2(0, H - 104, R * k, 64), Color(.80, .10, .14, .92)); L.m.draw_rect(Rect2(0, H - 104, R * k, 4), Color("ffcf3a")); L.txt(Vector2(R * .5 + (1.0 - k) * 300.0, H - 58), "JAKE: SECOND HELPING", 42, Color(1, .96, .86, k), 1, 10, .12)
	if t > .6: L.txt(Vector2(R - 60, H - 8), "TAP TO SKIP" if L.pad.used == "touch" else "ANY BUTTON: SKIP", 11, Color(1, 1, 1, .55), 2, 0)
