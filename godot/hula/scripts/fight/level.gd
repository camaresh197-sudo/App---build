extends Node
# Jake, round two: a platform brawl on the temple roof. Percent damage, three lives each, knock him off the screen. Same interface to main.gd as the
# other boss levels. fighter.tscn is a fighter (states/ is what he does in each state), camera_rig.gd the camera, moves_*.gd is what they can do, brain.gd plays Jake, pad.gd reads the player.
const A = preload("res://scripts/fight/anim.gd")
const FighterScene = preload("res://scripts/fight/fighter.tscn")
# the strikes that are not a move's own hitbox
const GUN_SHOT = preload("res://scripts/fight/attacks/jake/gun_shot.tres")
const BALL_ITEM = preload("res://scripts/fight/attacks/jake/ball_item.tres")
const QUAKE = preload("res://scripts/fight/attacks/hero/bellyflop_quake.tres")
const POWER_BURST = preload("res://scripts/fight/attacks/shared/power_up_burst.tres")

# ---- the contracts the fight hangs on (player_index: 0 the hero, 1 Jake)
signal hit_landed(attacker, defender, attack_data)     # a hit got through; attack_data is the AttackData as it hit, charge and all
signal fighter_ko(player_index)                        # he crossed a knock-out line
const Pad = preload("res://scripts/fight/pad.gd")
const Arena = preload("res://scripts/fight/arena.gd")
const Save = preload("res://scripts/save.gd")
const TouchArt = preload("res://scripts/fight/touch_art.gd")
const HALF := 8.6
const DEPTH := 1.7
const PLATS := Arena.PLATS
const ROUND := Arena.ROUND
func edge_x(y: float) -> float: return Arena.edge_x(y)
const DT := 1.0 / 60.0
const BLAST := Rect2(-32.0, -22.0, 64.0, 50.0)      # knock-out lines: about eight of his heights past the widest the screen gets
var rng := RandomNumberGenerator.new()      # the fight's own dice: the faces roll the engine's on the clock
var camera                              # camera_rig.gd
var owed := 0.0                           # fight time not yet posed
const FONT := "res://fonts/anton.ttf"
var m
var first_person := true
var vp: SubViewport
var world: Node3D
var arena
var fx
var pad
var brain
var hero
var jake
var both: Array = []
var bullets: Array = []
var phase := "intro"            # intro | ready | fight | end
var pt := 0.0                   # seconds in this phase
var acc := 0.0
var slow := 1.0                 # time runs this much slower
var slow_t := 0.0
var clock := 0.0
var beat := 0.0
var shake := 0.0
var flash := 0.0
var flash_c := Color.WHITE
var words: Array = []           # [text, colour, seconds left, seconds, size]
var pops: Array = []            # damage numbers: [pos, text, colour, life]
var bump := {"hero": 0.0, "jake": 0.0}
var font: Font
var finished := false
var frozen := false
var mobile := false
var cut                         # intro and outro (cut.gd)
var snd := {}
var chans: Array = []
var qa_bot = null               # test: the computer plays the hero too
var trails := {}
var puffs := 0      # marks left along an air dodge (the tests count them)
var guard_m := {}
var aura := {}
var hoop: Node3D
var puke                        # the hero's special (puke.gd)
var beam: MeshInstance3D
var mark: MeshInstance3D
var final_ko := false
var result := ""
var danger_t := 0.0
var end_t := 0.0
var practice := false           # 2-1 test level: infinite lives for both, stationary dummy Jake who only recovers

func _ready() -> void:
	mobile = OS.has_feature("mobile") or OS.has_feature("android"); font = load(FONT); rng.randomize()
	vp = SubViewport.new(); vp.own_world_3d = true; vp.msaa_3d = Viewport.MSAA_DISABLED if mobile else Viewport.MSAA_2X; vp.size = Vector2i(1280, 600) if mobile else Vector2i(1544, 720); vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; add_child(vp)
	world = Node3D.new(); vp.add_child(world)
	arena = Arena.new(); world.add_child(arena); arena.build(mobile)
	fx = preload("res://scripts/fight/fx.gd").new(); world.add_child(fx); fx.cam = arena.cam
	pad = Pad.new()
	var rh = preload("res://scripts/fight/rig_hero.gd").new(); world.add_child(rh); rh.build(self); rh.scale = Vector3.ONE * 1.10
	var rj = preload("res://scripts/fight/rig_jake.gd").new(); world.add_child(rj); rj.build(); rj.scale = Vector3.ONE * 1.12
	hero = FighterScene.instantiate(); world.add_child(hero); hero.setup(self, "hero", rh, preload("res://scripts/fight/moves_hero.gd"))
	jake = FighterScene.instantiate(); world.add_child(jake); jake.setup(self, "jake", rj, preload("res://scripts/fight/moves_jake.gd"))
	camera = preload("res://scripts/fight/camera_rig.gd").new(); world.add_child(camera); camera.setup(self, arena.cam)
	hit_landed.connect(_on_hit_landed); fighter_ko.connect(_on_fighter_ko)
	hero.foe = jake; jake.foe = hero; both = [hero, jake]
	brain = preload("res://scripts/fight/brain.gd").new(); brain.setup(self, jake, hero, int(get_meta("seed")) if has_meta("seed") else randi()); brain.dummy = practice
	puke = preload("res://scripts/fight/puke.gd").new(); world.add_child(puke); puke.build(self)
	_props(); _audio()
	hero.pos = Vector2(-4.2, 0); jake.pos = Vector2(4.2, 0); jake.face = -1
	cut = preload("res://scripts/fight/cut.gd").new(); cut.setup(self)
	if has_meta("nointro") or practice: cut.done_now()
	else: cut.start()
	camera.track(1.0, true)

func _props() -> void:
	for b in both:
		var col := pcol(b); trails[b.who] = {}
		for j in ["LH", "RH", "LF", "RF", "RK"]: trails[b.who][j] = fx.ribbon(col)
		var g := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = 1.0; sm.height = 2.0; sm.radial_segments = 32; sm.rings = 16; g.mesh = sm; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.visible = false
		var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, shadows_disabled;\nuniform vec3 col = vec3(0.3, 0.8, 1.0);\nuniform float hp = 1.0;\nuniform float hit = 0.0;\nvoid fragment(){ float f = pow(1.0 - abs(dot(NORMAL, VIEW)), 1.6); vec2 h = UV * vec2(26.0, 15.0); h.x += step(1.0, mod(h.y, 2.0)) * 0.5; vec2 c = abs(fract(h) - 0.5); float hex = smoothstep(0.40, 0.48, max(c.x, c.y)); vec3 k = mix(vec3(1.0, 0.2, 0.15), col, hp); ALBEDO = k * (0.6 + f * 1.5 + hit); ALPHA = clamp(0.10 + f * 0.75 + hex * 0.16 + hit * 0.4, 0.0, 0.9); }"
		var mt := ShaderMaterial.new(); mt.shader = s; mt.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); g.material_override = mt; world.add_child(g); guard_m[b.who] = g
		var a := MeshInstance3D.new(); var cm := CapsuleMesh.new(); cm.radius = .72; cm.height = 2.7; a.mesh = cm; a.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; a.visible = false
		var s2 := Shader.new(); s2.code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, cull_front, shadows_disabled;\nuniform vec3 col = vec3(1.0, 0.7, 0.1);\nvoid vertex(){ float w = sin(VERTEX.y * 7.0 - TIME * 14.0 + VERTEX.x * 5.0) * 0.07; VERTEX += NORMAL * w * (0.5 + VERTEX.y * 0.5); }\nvoid fragment(){ float f = abs(dot(NORMAL, VIEW)); float fl = 0.65 + 0.35 * sin(UV.x * 38.0 + TIME * 9.0) * sin(UV.y * 16.0 + TIME * 17.0); ALBEDO = col * 1.5; ALPHA = pow(1.0 - f, 1.3) * 0.0 + pow(f, 2.0) * 0.30 * fl; }"
		var m2 := ShaderMaterial.new(); m2.shader = s2; m2.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); a.material_override = m2; world.add_child(a); aura[b.who] = a
	# his hula hoop, while he is powered up
	hoop = Node3D.new(); world.add_child(hoop); hoop.visible = false
	for i in 24: var tm := CapsuleMesh.new(); tm.radius = .045; tm.height = .30; tm.radial_segments = 8; tm.rings = 2; var a := TAU * i / 24.0; var mi: MeshInstance3D = arena.put(hoop, tm, arena.mat(Color.WHITE, .3, 0.0, Color("ff3fa8") if i % 2 else Color("35e8ff"), 1.0), Vector3(cos(a), 0, sin(a)) * .98, Vector3.ZERO, Vector3.ONE, false); mi.basis = Basis(Quaternion(Vector3.UP, Vector3(-sin(a), 0, cos(a))))
	beam = MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(1, .035, .035); beam.mesh = bm; beam.material_override = arena.mat(Color(1, .1, .1), .3, 0, Color("ff2020"), 4.0); beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; beam.visible = false; world.add_child(beam)
	# the mark on the floor that shows how far a held smash will carry
	mark = MeshInstance3D.new(); var pm := PrismMesh.new(); pm.size = Vector3(.5, .42, .06); mark.mesh = pm; mark.material_override = arena.mat(Color("ffe066"), .3, 0, Color("ffc020"), 2.6); mark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mark.visible = false; world.add_child(mark)

func pcol(b) -> Color: return Color("ffcf3a") if b.who == "hero" else Color("ff4a5e")

# ---------------------------------------------------------------- sound
func _audio() -> void:
	for f in ["whoosh_s", "whoosh_m", "whoosh_h", "hit_l", "hit_m", "hit_h", "ko", "jump", "djump", "land", "land_h", "thud", "dash", "step", "dodge", "roll", "tech", "perfect", "guard", "shield_break", "smash_charge", "smash_go", "charge", "power_up", "power_end", "hoop", "slide", "quake", "draw", "gun", "bullet_hit", "reflect", "ledge", "respawn", "count", "go", "game", "boot", "click", "strap", "bite", "pocket", "reform", "fall_out", "heave", "puke", "splat", "slip", "neck"]:
		var p := "res://audio/fight/%s.ogg" % f
		if ResourceLoader.exists(p): snd[f] = load(p)
	for i in 14: var a := AudioStreamPlayer.new(); a.bus = "SFX" if AudioServer.get_bus_index("SFX") >= 0 else "Master"; add_child(a); chans.append(a)
func sfx(n: String, b = null, vol := 1.0) -> void:
	if not snd.has(n): return
	var pick: AudioStreamPlayer = chans[0]
	for c in chans:
		if not c.playing: pick = c; break
	pick.stream = snd[n]; pick.set_meta("n", n); pick.volume_db = linear_to_db(clampf(vol, .01, 2.0) * _vol()); pick.pitch_scale = randf_range(.94, 1.06) * (.88 if b == jake and n.begins_with("whoosh") else 1.0) * (1.0 if n in ["count", "go", "game", "boot", "power_up"] else 1.0); pick.play()
func _vol() -> float: return 1.0 if AudioServer.get_bus_index("SFX") >= 0 else clampf(float(Save.data.opt.sfx) / 10.0, 0.0, 1.0)
func stop_sfx(n: String) -> void:
	for c in chans: if c.playing and c.get_meta("n", "") == n: c.stop()

# ---------------------------------------------------------------- main loop
func tick(dt: float) -> void:
	if frozen or finished: return
	pt += dt; clock += dt; flash = maxf(0.0, flash - dt * 3.0)
	if slow_t > 0.0: slow_t -= dt; if slow_t <= 0.0: slow = 1.0
	beat = clock / BEAT      # the lights pulse; there is no song here yet
	acc = minf(acc + dt * slow, DT * 4.0)
	owed += dt * slow
	while acc >= DT: acc -= DT; _step()
	if cut.on: cut.tick(dt)
	for b in _held_first(): b.draw_pose(owed, acc / DT)
	owed = 0.0
	_dress(dt); fx.tick(dt * slow); arena.tick(dt, beat); camera.track(dt)
	for w in words: w[2] -= dt
	words = words.filter(func(w): return w[2] > 0.0)
	for p in pops: p[3] -= dt; p[0] += Vector2(0, dt * 1.6)
	pops = pops.filter(func(p): return p[3] > 0.0)
	for k in bump: bump[k] = maxf(0.0, bump[k] - dt * 4.0)
	if phase == "ready":
		if pt > 0.0 and int(pt / .7) != int((pt - dt) / .7) and pt < 2.1: sfx("count")
		if pt >= 2.1:
			phase = "fight"; pt = 0.0; say("FIGHT!", Color("ffe066"), 1.0, 74); sfx("go"); pad.clear()
			for b in both: b.act("idle")
	elif phase == "end":
		end_t += dt; _ending(dt)
		if end_t > 6.6: finished = true; m.hp = [0.0, 30.0, 60.0, 100.0][clampi(hero.stocks, 0, 3)] if result == "win" else 0.0; m.score = int(hero.stats.dealt * 10.0) + hero.stocks * 1000; m._finish(result == "win")
# the winner takes a bow in the middle of the roof
var drop: Node3D
var drop_v := Vector3.ZERO
func _ending(dt: float) -> void:
	var w = hero if result == "win" else jake
	if end_t >= 1.9 and end_t - dt < 1.9:
		w.ground = true; w.plat = 0; w.pos = Vector2(-.5 if w == hero else -1.5, 0); w.vel = Vector2.ZERO; w.push = Vector2.ZERO; w.powered = 0.0; on_power(w, false); w.hidden = false; w.face = 1; w.front = 1.0; w.yaw = .28; w.act("scene", "win"); flash = 1.0; flash_c = Color.WHITE
		for q in bullets: (q.n as Node).queue_free()
		bullets = []; puke.clear(); clear_item(); camera.track(1.0, true)
		if w == hero:      # what is left of the console comes back down
			drop = Node3D.new(); world.add_child(drop); drop.position = Vector3(1.25, 9.0, .5); drop_v = Vector3(0, -4.0, 0); jake.rig.screen("low")
			for q in [["Visor", Vector3.ZERO], ["Console", Vector3(0, 0, .066)], ["PadL", Vector3(.15, -.02, .05)], ["PadR", Vector3(-.128, 0, .066)]]:
				var src := jake.rig.props[q[0]] as MeshInstance3D; var mi := MeshInstance3D.new(); mi.mesh = src.mesh; mi.position = q[1]; drop.add_child(mi)
				for s in src.mesh.get_surface_count(): mi.set_surface_override_material(s, src.get_surface_override_material(s))
			drop.scale = Vector3.ONE * 1.5
		else: say("GG EZ", Color("ff4a5e"), 4.4, 64)
	if w == jake and end_t > 3.9 and w.clip == "win": w.act("scene", "taunt"); w.front = .55
	if w == jake and w.clip == "taunt" and w.cf > 42.0: w.cf = 0.0; sfx("step", w)
	if drop:
		drop_v.y -= 26.0 * dt; drop.position += drop_v * dt; drop.rotation += Vector3(drop_v.y * .5, .6, drop_v.x) * dt * (1.0 if drop.position.y > .2 else 0.0)
		if drop.position.y < .17 and drop_v.y < 0.0:
			drop.position.y = .17
			if drop_v.y < -2.2: sfx("thud" if drop_v.y < -8.0 else "click"); fx.burst(Vector2(drop.position.x, .2), Color("ffb040"), int(-drop_v.y * 1.4), 6.0); fx.dust(Vector2(drop.position.x, 0), 0, 5); cam_kick(-drop_v.y * .02); drop_v = Vector3(.5, -drop_v.y * .34, .1)
			else: drop_v = Vector3.ZERO; drop.rotation = drop.rotation.lerp(Vector3(-.25, .15, .1), minf(1.0, dt * 14.0))
		if end_t > 3.4 and randf() < dt * 7.0: fx.burst(Vector2(drop.position.x + randf_range(-.2, .2), .3), Color("7fe8ff"), 4, 3.5); fx.smoke(Vector2(drop.position.x, .4), .14)
		jake.rig.screen("low", 1.0 if int(clock * (9.0 if end_t < 5.0 else 3.0)) % 2 == 0 else 0.1)
const BEAT := 60.0 / 150.0

func _step() -> void:
	if phase == "fight" or (phase == "end" and not cut.on):
		if qa_bot: qa_bot.step()
		else: pad.feed(hero.cmd)
		if phase == "fight":
			brain.lv = clampf(.65 + .15 * (3 - jake.stocks) + (.10 if jake.powered > 0 else 0.0), 0.0, 1.0); brain.step()
		else: for b in both: b.cmd.stick = Vector2.ZERO; b.cmd.held = {}; b.cmd.buf = {}
	for b in both: b.step()
	if phase == "intro": return
	# anything that can hit is tested against them as they are this step, not as they were last drawn
	if not (hero.active().is_empty() and jake.active().is_empty() and bullets.is_empty() and puke.drops.is_empty() and puke.globs.is_empty()):
		for b in _held_first(): b.draw_pose(minf(owed, DT), 0.0)
		owed = maxf(0.0, owed - DT)
	_hits(); _bullets(); puke.step(); _item_step()
	for b in both:
		if phase == "end" or b.st in ["dead", "scene", "float"]: continue      # it is over: the winner cannot lose a life any more
		if not BLAST.has_point(b.pos + Vector2(0, 1)): fighter_ko.emit(both.find(b))
	# they do not stand inside each other
	var d: float = hero.pos.x - jake.pos.x
	if absf(d) < BODY_W and absf(hero.pos.y - jake.pos.y) < BODY_H and not (hero.st in THROUGH) and not (jake.st in THROUGH):
		var p: float = (BODY_W - absf(d)) * .25 * (signf(d) if d != 0.0 else -float(hero.face)); _nudge(hero, p); _nudge(jake, -p)
# how wide a body is, how much of its height counts, and what passes through another one
const BODY_W := .72
const BODY_H := 1.3
const THROUGH := ["roll", "pdash", "dodge", "airdodge", "ledge", "ledgeup", "hold", "pummel", "throw", "held", "dead", "scene", "float"]
func _nudge(b, x: float) -> void:
	b.pos.x += x
	if b.ground: b.pos.x = clampf(b.pos.x, PLATS[b.plat][0], PLATS[b.plat][1])

func _held_first() -> Array: return [jake, hero] if hero.st in ["hold", "pummel", "throw"] else both      # the hands are laid on where the body is now
func _2(v: Vector3) -> Vector2: return Vector2(v.x, v.y)
func _hits() -> void:
	var landed := []      # found first and dealt after, so two hits on the same frame both count
	for b in both:
		var o = b.foe
		if o.st in ["dead", "scene", "float"]: continue
		o.hurtbox.refresh(o.rig.pts)
		for q in b.active():
			var h = q[1]; var at: String = b.nm(h.bone)
			if not b.rig.pts.has(at): continue
			var p := _2(b.rig.pts[at]); var r: float = h.radius * (1.12 if b.powered > 0.0 else 1.0)
			if b.mv.get("smash", false) and b.sdir.x == 0.0: r *= lerpf(.85, 1.25, b.reach)
			# the whole end of the limb strikes, and the path it took since the last step: nothing slips through him
			var core: String = "PE" if at.ends_with("F") or at.ends_with("K") or at == "PE" else "CH"
			var inner: Vector2 = p.lerp(_2(b.rig.pts.get(core, b.rig.pts[at])), .45); var was: Vector2 = b.sweep.get(at, p); b.sweep[at] = p
			b.hitbox.place(q[0], inner, p, r)
			var where = o.hurtbox.touch(inner, p, r)
			if where == null: where = o.hurtbox.touch(was, p, r)
			if where == null and o.st == "guard" and Geometry2D.get_closest_point_to_segment(o._mid(), inner, p).distance_to(o._mid()) < r + _bubble(o): where = p
			if where != null and not b.did.has(h.id):      # both feet of one kick are one hit
				if o.inv == 0 and not (o.st in ["guard", "guardhit"]) and maxf(o.hurtbox.depth(inner, p, r), o.hurtbox.depth(was, p, r)) < PHANTOM: b.did[h.id] = true; landed.append([b, o, h, where, {}])
				else: landed.append([b, o, h, where, o.weigh(b, h)])
	for q in landed:
		if q[4].is_empty(): phantom(q[0], q[1], q[2], q[3])
		else: q[1].take_hit(q[0], q[4], q[3])
	# his shots can be knocked back
	for q in bullets:
		for b in both:
			if q.by == b: continue
			for x in b.active():
				var at: String = b.nm(x[1].bone)
				if b.rig.pts.has(at) and _2(b.rig.pts[at]).distance_to(q.p) < x[1].radius + .4: _return_shot(q, b); break
func _bubble(b) -> float: return 1.18 * lerpf(.55, 1.0, b.shield / 50.0)

func strike(b, o, atk, dir: int, p: Vector2, how := "", freeze := true) -> void:
	atk = atk.duplicate(); atk.at = p; atk.how = how
	var d: float = atk.damage; var kind: String = atk.effect; var a: float = atk.launch_angle
	var ang := deg_to_rad(a); var v := Vector2(cos(ang) * dir, sin(ang))
	if o.st == "guard" and o.ps > 0: powershield(b, o, p, freeze); return
	# a worn shield no longer covers all of him: a hit outside it goes in
	if o.st in ["guard", "guardhit"] and not (how == "" and p.distance_to(o._mid()) > _bubble(o) + .12):
		o.guard_hit(d, dir); (guard_m[o.who].material_override as ShaderMaterial).set_shader_parameter("hit", 1.0); sfx("guard", o); fx.star(p, .6, Color("9fe8ff")); fx.burst(p, Color("9fe8ff"), 8, 6.0)
		if freeze: b.lag = 5; o.lag = 5
		o.meter = minf(100.0, o.meter + d * .3); return
	var ducked: bool = o.st == "crouch"
	o.hurt(atk, dir, b, how); hit_landed.emit(b, o, atk)
	if how == "goo": puke.burst(Vector3(p.x, p.y, .25), 4 if kind == "l" else 10, 3.5)
	else: fx.hit(p, kind, v, pcol(b).lerp(Color("ffb030"), .4))
	if how != "goo" or kind != "l": sfx("hit_" + kind, b, clampf(.6 + d * .035, .6, 1.3)); o.rig.react("pain", .5)
	var l := int(clampf(3.0 + d * .62, 4.0, 15.0)) if freeze else (3 if how != "goo" else 0)
	var flies: bool = o.st == "tumble" and o.push.length() > 27.0
	if flies: l += 5; flash = maxf(flash, .35); flash_c = Color.WHITE; cam_kick(.5)
	b.lag = maxi(b.lag, l); o.lag = int((l + 1) * .67) if ducked else l + 1; cam_kick(.05 + d * .012)
	# is this the one? the last life, and he is not coming back from it
	if not practice and o.stocks == 1 and flies and not final_ko and _dies(o): final_ko = true; slow = .16; slow_t = .85; flash = 1.0; flash_c = Color("ff2030"); sfx("ko", b); say("FINISH!", Color("ff4040"), .8, 60)
# the shield raised just as it landed: nothing lost, no push, free at once
func powershield(b, o, p: Vector2, freeze := true) -> void:
	o.ps = 1; o.psc = 24; o.tap_guard = false; o.meter = minf(100.0, o.meter + 6.0)
	if freeze: b.lag = 9; o.lag = 3
	sfx("reflect", o); fx.ring(p, 1.2, Color.WHITE); fx.star(p, .9, Color.WHITE); say_at(o._mid() + Vector2(0, 1.4), "POWERSHIELD!", Color.WHITE)
# the very tip of a swing: half the damage and nothing else
const PHANTOM := .015
func phantom(b, o, atk, p: Vector2) -> void:
	b.did[atk.id] = true
	var d: float = atk.damage * .5 * (1.0 if b == hero else 1.08); o.pct = minf(o.pct + d, 999.0); b.stats.dealt += d
	pops.append([p + Vector2(0, .5), "%d" % int(round(d)), Color(.7, .7, .75), .5]); fx.star(p, .35, Color.WHITE)
# the meters, the numbers that pop off him, the controller shaking
func _on_hit_landed(b, o, atk) -> void:
	var d: float = atk.damage
	b.meter = minf(100.0, b.meter + d * (1.35 if b == hero else 1.0) * (0.0 if b.powered > 0.0 else 1.0)); o.meter = minf(100.0, o.meter + d * .55 * (0.0 if o.powered > 0.0 else 1.0))
	bump[o.who] = 1.0; pops.append([atk.at + Vector2(0, .5), "%d" % int(round(d)), Color.WHITE if d < 9 else (Color("ffd23a") if d < 15 else Color("ff5a3a")), .7])
	if o == hero: pad.rumble(.3 + d * .04, .2 + d * .05, .08 + d * .012)
	else: pad.rumble(.1 + d * .02, .1 + d * .03, .05 + d * .008)
	if b == hero and b.combo >= 3 and atk.how != "goo": say_at(o._mid() + Vector2(0, 1.7), "%d HITS" % b.combo, Color("ffe066"))
func _on_fighter_ko(player_index: int) -> void: _ko(both[player_index])
func _dies(o) -> bool:      # fly him ahead and see
	var p: Vector2 = o.pos; var v := Vector2.ZERO; var k: Vector2 = o.push; var hv: float = o.heavy()
	for i in int(minf(o.stun + 8.0, 100.0)):
		v.y = maxf(v.y - float(o.ST.grav) * hv * DT, -float(o.ST.fall) * hv); k = k.normalized() * maxf(k.length() - 27.0 * DT, 0.0); p += (v + k) * DT
		if not BLAST.has_point(p + Vector2(0, 1)): return true
		if p.y < 0.0 and absf(p.x) < HALF: return false
	return false

func _ko(b) -> void:
	var p: Vector2 = b.pos + Vector2(0, 1); var c := p.clamp(camera.view.position + Vector2(.6, .6), camera.view.end - Vector2(.6, .6)); var to := Vector2(0, 2.5) - c
	fx.blast(c, to.normalized(), pcol(b.foe)); sfx("ko", b); sfx("fall_out", b, .8); cam_kick(1.0); flash = .7; flash_c = pcol(b.foe); pad.rumble(1.0, 1.0, .45 if b == hero else .25)
	if not practice: b.stocks -= 1
	b.foe.stats.kos += 1; b.powered = 0.0; on_power(b, false); b.act("dead", "tumble"); b.hidden = true; b.dead_t = 70.0; b.pct = 0.0; b.push = Vector2.ZERO; b.vel = Vector2.ZERO; b.ground = false; b.meter = minf(b.meter, 60.0); b.combo = 0; bump[b.who] = 1.0
	if practice: say_at(Vector2(0, 7.5), "%s: RESPAWN" % ("YOU" if b == hero else "JAKE"), pcol(b))
	elif b.stocks <= 0 and phase == "fight":
		phase = "end"; pt = 0.0; end_t = 0.0; result = "win" if b == jake else "lose"; slow = .3; slow_t = .9; say("GAME!", Color("ffe066"), 1.8, 88); sfx("game"); b.foe.inv = 9999
	elif b.stocks > 0: say_at(Vector2(0, 7.5), "%s: %d LEFT" % ["YOU" if b == hero else "JAKE", b.stocks], pcol(b))
func tile_off(b) -> void: arena.hover[0 if b == hero else 1].visible = false
func ledge_taken(s: int, b) -> bool: return b.foe.ledge == s and b.foe.st in ["ledge", "ledgeup"]

# ---------------------------------------------------------------- shots sent back
func _return_shot(q: Dictionary, b) -> void:
	q.by = b; q.v = Vector2(-q.v.x * 1.5, rng.randf_range(-.5, 1.5)); q.atk.damage *= 1.6; q.life = 2.0; sfx("reflect", b); fx.ring(q.p, 1.0, Color.WHITE); say_at(q.p, "RETURNED!", Color("7fe8ff"))

# ---------------------------------------------------------------- guns, quakes, power
func shoot(b, n: int) -> void:
	var g: String = "GunR"
	if b.mv.get("gun", "R") == "LR": g = "GunR" if (b.mv.shots as Array).find(n) % 2 == 0 else "GunL"
	var p: Vector3 = b.rig.pts.get(b.nm(g), Vector3(b.pos.x + b.face, b.pos.y + 1.4, 0)); var d := Vector2(b.face, 0.0)
	if b.move == "gunair": d = Vector2(b.face, -.42).normalized()
	elif b.mv.get("gun", "R") == "LR": d = Vector2(b.face, rng.randf_range(-.03, .10)).normalized()
	var mi: MeshInstance3D = arena.put(world, arena.kit.get("GutsSausage", SphereMesh.new()), null, p, Vector3(0, 0, 0), Vector3.ONE * 1.1, false)
	bullets.append({"p": _2(p), "v": d * 17.0, "by": b, "n": mi, "life": 1.8, "atk": GUN_SHOT.duplicate()}); fx.shot(p, d); sfx("gun", b); cam_kick(.10); b.vel.x -= b.face * 1.3
func _bullets() -> void:
	for q in bullets:
		q.life -= DT; q.p += q.v * DT; (q.n as Node3D).position = Vector3(q.p.x, q.p.y, 0); (q.n as Node3D).rotation = Vector3(clock * 25.0, 0, (q.v as Vector2).angle())
		if int(q.life * 60.0) % 2 == 0: fx.add(fx.G, Vector3(q.p.x, q.p.y, 0), Vector3.ZERO, .16, .16, -.5, Color("ffa040"), 0)
		var o = q.by.foe
		if o.st in ["dead", "scene", "float"]: continue
		if o.st == "guard" and o.ps >= 3 and q.p.distance_to(o._mid()) < _bubble(o) + .25: powershield(q.by, o, q.p, false); q.atk.damage *= .3125; _return_shot(q, o); continue      # the first two frames send it straight back, at half strength
		if o.st in ["guard", "guardhit"] and q.p.distance_to(o._mid()) < _bubble(o) + .1: strike(q.by, o, q.atk, int(signf(q.v.x)), q.p, "", false); q.life = -1.0; continue
		o.hurtbox.refresh(o.rig.pts)
		if o.hurtbox.touch(q.p - q.v * DT, q.p, q.atk.radius) != null:
				if o.inv > 0:
					o.dodged()
					continue
				strike(q.by, o, q.atk, int(signf(q.v.x)), q.p, "", false); sfx("bullet_hit", o); q.life = -1.0; continue
		if q.p.y < .05 and absf(q.p.x) < HALF: q.life = -1.0; fx.burst(q.p, Color("ffa040"), 6, 5.0)
	for q in bullets: if q.life <= 0.0: (q.n as Node).queue_free()
	bullets = bullets.filter(func(q): return q.life > 0.0)
func quake(b) -> void:      # the belly flop shakes the floor
	sfx("quake", b); cam_kick(.7); fx.ring(b.pos + Vector2(0, .1), 3.0, pcol(b), true); fx.dust(b.pos, 1, 9); fx.dust(b.pos, -1, 9)
	if b.foe.ground and b.foe.plat == b.plat and absf(b.foe.pos.x - b.pos.x) < QUAKE.radius and b.foe.inv == 0 and not (b.foe.st in ["dead", "float", "scene"]): strike(b, b.foe, QUAKE, 1 if b.foe.pos.x > b.pos.x else -1, b.foe.pos + Vector2(0, .3))
# the dropped item: a red-and-white ball on the floor that goes off under the hero's feet
var item = null                 # {x, y, t, n, held: who carries it, v: velocity in flight, by: who threw it}
func holding(b) -> bool: return item != null and item.held == b
func can_take(b, air := false) -> bool:      # standing by it, or grabbing for it from the air
	return item != null and item.held == null and item.by == null and b.ground != air and absf(b.pos.y - item.y) < (.9 if air else .1) and absf(b.pos.x - item.x) < BALL_ITEM.radius + .75
func take_item(b) -> void: item.held = b; item.t = maxf(item.t, 5.0); sfx("click", b)
func throw_item(b) -> void:
	var s: Vector2 = b.cmd.stick
	if s.length() < .35: s = Vector2(b.face, 0)
	elif absf(s.x) > .35: b.face = int(signf(s.x))
	s = s.normalized(); item.held = null; item.by = b; item.v = s * 15.0 + Vector2(0, 3.5); item.x = b.pos.x + s.x * .7; item.y = b.pos.y + 1.3; sfx("whoosh_m", b)
func drop_held(b) -> void:
	if holding(b): item.held = null; item.by = null; item.v = Vector2(0, 2.0)
# pressing attack or grab just before it gets there, or air dodging through it, catches it (a spot dodge does not)
func _catches(o) -> bool: return int(o.cmd.last.get("attack", 99)) <= 6 or int(o.cmd.last.get("grab", 99)) <= 6 or (o.st == "airdodge" and o.f <= 14.0)
func _fly_item() -> void:
	var was := Vector2(item.x, item.y); item.v.y -= 30.0 * DT; var p: Vector2 = was + item.v * DT
	var o = item.by.foe if item.by else null
	if o and not (o.st in ["dead", "float", "scene"]):
		o.hurtbox.refresh(o.rig.pts)
		if _catches(o) and p.distance_to(o._mid()) < 1.5:
			o.cmd.take("attack"); o.cmd.take("grab"); item.by = null; take_item(o)
			if o.st in ["attack", "grab"] and o.f < 9.0: o.act("idle") if o.ground else o._air("fall")      # the press was the catch, not a swing
			say_at(p + Vector2(0, 1.0), "CAUGHT!", Color("7fe8ff")); return
		if o.hurtbox.touch(was, p, .18) != null:
			var by = item.by; clear_item()
			if o.inv > 0: o.dodged(); return
			_boom(by, o, p); return
	var f: float = puke.floor_at(p.x, was.y)
	if item.v.y < 0.0 and f > -50.0 and p.y <= f + .18:
		p.y = f + .18
		if item.v.y < -6.0: item.v = Vector2(item.v.x * .45, -item.v.y * .4); sfx("thud", item.by if item.by else hero, .5)      # one bounce: it can be caught off it
		else: item.v = Vector2.ZERO; item.by = null; item.y = f; item.x = p.x; (item.n as Node3D).position = Vector3(p.x, f + .18, 0); return
	item.x = p.x; item.y = p.y; var n: Node3D = item.n; n.position = Vector3(p.x, p.y, 0); n.rotation.z += 14.0 * DT
	if p.y < -12.0: clear_item()
func _boom(by, o, p: Vector2) -> void:
	sfx("ko", o, 1.6); fx.ring(p, 1.6, Color("ff5a3a")); fx.burst(p, Color.WHITE, 18, 8.0); say_at(p + Vector2(0, 2.0), "ITEM!", Color("ffcf3a"))
	strike(by, o, BALL_ITEM, 1 if o.pos.x >= by.pos.x else -1, p)
func drop_item(b) -> void:
	var f: float = puke.floor_at(b.pos.x + b.face * .7, b.pos.y)
	if f < -50.0: return
	clear_item(); var n := Node3D.new(); world.add_child(n)
	for q in [[1.0, Color("e8241c")], [-1.0, Color("f4f4f8")]]:
		var s := SphereMesh.new(); s.radius = .17; s.height = .17; s.is_hemisphere = true; s.radial_segments = 16; s.rings = 6
		var m := StandardMaterial3D.new(); m.albedo_color = q[1]; m.roughness = .25; m.emission_enabled = true; m.emission = q[1]; m.emission_energy_multiplier = .25
		var h := MeshInstance3D.new(); h.mesh = s; h.material_override = m; h.position.y = .014 * q[0]; h.rotation.x = 0.0 if q[0] > 0 else PI; n.add_child(h)
	for q in [[.175, .03, Color("14121a"), 0.0], [.055, .05, Color.WHITE, .165]]:
		var c := CylinderMesh.new(); c.top_radius = q[0]; c.bottom_radius = q[0]; c.height = q[1]; var m := StandardMaterial3D.new(); m.albedo_color = q[2]; var h := MeshInstance3D.new(); h.mesh = c; h.material_override = m; h.position.z = q[3]; h.rotation.x = 0.0 if q[3] == 0.0 else PI * .5; n.add_child(h)
	n.position = Vector3(b.pos.x + b.face * .7, f + .18, 0); item = {"x": n.position.x, "y": f, "t": 8.0, "n": n, "held": null, "v": Vector2.ZERO, "by": null}; sfx("land", b)
func clear_item() -> void:
	if item: (item.n as Node).queue_free()
	item = null
func _item_step() -> void:
	if not item: return
	item.t -= DT; var n: Node3D = item.n; n.rotation.z = sin(clock * (22.0 if item.t < 2.0 else 6.0)) * .2
	if item.t <= 0.0: clear_item(); return
	if item.held:      # in his hand
		var b = item.held; var q: Vector3 = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x, b.pos.y + 1.0, 0))
		item.x = q.x; item.y = q.y; n.position = q + Vector3(0, .06, .12)
		if b.st in ["dead", "float", "scene"]: clear_item()
		return
	if item.v != Vector2.ZERO: _fly_item(); return
	var h = hero
	if item.t < 7.6 and h.ground and h.inv == 0 and not (h.st in ["dead", "float", "scene"]) and absf(h.pos.y - item.y) < .1 and absf(h.pos.x - item.x) < BALL_ITEM.radius:
		var p := Vector2(item.x, item.y + .2); clear_item(); sfx("ko", h, 1.6); fx.ring(p, 1.6, Color("ff5a3a")); fx.burst(p, Color.WHITE, 18, 8.0); say_at(p + Vector2(0, 2.0), "ITEM!", Color("ffcf3a")); strike(jake, h, BALL_ITEM, jake.face, p)

func on_power(b, on: bool) -> void:
	aura[b.who].visible = on
	if on:
		fx.ring(b._mid(), 4.0, pcol(b)); fx.ring(b._mid(), 2.2, Color.WHITE); fx.burst(b._mid(), pcol(b), 34, 15.0); flash = .5; flash_c = pcol(b); cam_kick(.8); say("POWERED UP!" if b == hero else "JAKE: TURBO MODE!", pcol(b), 1.1, 40); pad.rumble(.8, .8, .3)
		if b.foe.pos.distance_to(b.pos) < POWER_BURST.radius and b.foe.inv == 0 and not (b.foe.st in ["dead", "float", "scene"]): strike(b, b.foe, POWER_BURST, 1 if b.foe.pos.x > b.pos.x else -1, b.foe._mid())
	elif b.powered <= 0.0 and phase == "fight" and b.st != "dead": sfx("power_end", b)
	jake_state(b, "")
func jake_state(_b, _s: String) -> void: pass
func cam_kick(v: float) -> void: if Save.data.opt.shake: shake = minf(1.2, maxf(shake, v))
func say(s: String, c: Color, secs := 1.2, size := 46) -> void: words = words.filter(func(w): return w[4] < 30); words.append([s, c, secs, secs, size])
func say_at(p: Vector2, s: String, c: Color) -> void: pops.append([p, s, c, .9])

# ---------------------------------------------------------------- what hangs off the fighters this frame
func _dress(dt: float) -> void:
	for b in both:
		# come back after a knock-out
		if b.st == "dead" and b.stocks > 0 and phase == "fight":
			b.dead_t -= dt * 60.0
			if b.dead_t <= 0: b.hidden = false; b.pos = Vector2(-2.6 if b == hero else 2.6, 7.4); b.face = 1 if b == hero else -1; b.act("float", "idle"); b.inv = 60; b.shield = 50.0; sfx("respawn", b); fx.ring(b._mid(), 2.0, pcol(b))
		var hv: Node3D = arena.hover[0 if b == hero else 1]
		if b.st == "float": hv.visible = true; hv.position = Vector3(b.pos.x, b.pos.y, 0)
		elif hv.visible: hv.visible = false
		var n := int(b.cf)
		for j in trails[b.who]:
			var on := false
			if b.st == "attack" and b.lag == 0: for q in b.mv.get("tr", []): if b.nm(q[0]) == j and n >= q[1] and n <= q[2]: on = true
			if on:
				var a: Vector3 = b.rig.pts[j]; var c: Vector3 = b.rig.pts["CH" if j.ends_with("H") else "PE"]; trails[b.who][j].push(a + (c - a) * .36, a + (a - c).normalized() * .10)
		var g: MeshInstance3D = guard_m[b.who]; g.visible = b.st in ["guard", "guardhit"]
		if g.visible:
			g.position = Vector3(b.pos.x, b.pos.y + b.body_h() * .5, 0); g.scale = Vector3(1, 1.08, 1) * _bubble(b); var sm := g.material_override as ShaderMaterial; sm.set_shader_parameter("hp", clampf(b.shield / 40.0, 0, 1)); sm.set_shader_parameter("hit", maxf(0.0, float(sm.get_shader_parameter("hit") if sm.get_shader_parameter("hit") != null else 0.0) - dt * 6.0))
		var au: MeshInstance3D = aura[b.who]
		if au.visible: au.position = Vector3(b.pos.x, b.pos.y + 1.15, -.1); if int(clock * 30.0) % 3 == 0: fx.rise_dot(b.pos + Vector2(randf_range(-.6, .6), randf_range(0, 1.2)), pcol(b))
		if b.st == "airdodge":      # first one round flash that says only "he dodged"; the line he took is drawn after that
			if b.f <= 1.0 and not b.mask_lit: b.mask_lit = true; var go := Vector3(b.vel.x, b.vel.y, 0) * .85; var at := Vector3(b._mid().x, b._mid().y, .3); fx.add(fx.G, at, go, .13, .4, 2.6, Color(pcol(b), .7), 2); fx.add(fx.G, at, go, .13, .9, 1.4, Color(pcol(b), .8), 3)      # it goes with him: left behind, it would point the way
			elif not b.masked() and b.f < 20.0 and b.vel.length() > 2.0 and int(b.f) % 3 == 0: puffs += 1; fx.add(fx.G, Vector3(b.pos.x, b.pos.y + 1.0, -.2), Vector3.ZERO, .22, .7, .2, Color(pcol(b), .28), 0)
		else: b.mask_lit = false
		if b.st in ["dodge", "roll"] and b.inv > 0 and int(clock * 60.0) % 4 == 0: fx.add(fx.G, Vector3(b.pos.x, b.pos.y + 1.0, -.2), Vector3.ZERO, .2, .75, .2, Color(pcol(b), .28), 0)
		b.rig.tilt.visible = not (b.inv > 0 and b.st in ["air", "idle", "walk", "run", "dash"] and phase == "fight" and int(clock * 20.0) % 2 == 0)
	# his hoop, while he is powered up
	hoop.visible = hero.powered > 0.0 and not hero.hidden
	if hoop.visible:
		var c: Vector3 = hero.rig.pts.get("PE", Vector3.ZERO); hoop.position = c + Vector3(cos(clock * 16.0) * .10, .05, sin(clock * 16.0) * .10); hoop.rotation = Vector3(sin(clock * 16.0) * .18, clock * 9.0, cos(clock * 16.0) * .18); hoop.scale = Vector3.ONE * .72
	puke.show_all()
	# Jake's hands: a controller hangs by its strap while a gun is out
	var r = jake.rig; var gn: String = ""
	if jake.st == "attack" and jake.mv.has("gun"): var q: Array = jake.mv.draw; if jake.cf >= q[0] and jake.cf < q[1]: gn = jake.mv.gun
	if not cut.on:
		for s in ["L", "R"]: var k: String = jake.nm("Gun" + s).right(1); r.hold["Gun" + k] = "hand" if s in gn else ""; r.hold["Pad" + k] = "hang" if s in gn or jake.st in ["grab", "hold", "pummel", "throw"] else "hand"      # hands free to grab with
		r.hide_bones["prop_chest_pistol"] = 0.0 if gn != "" else 1.0
		# the eyes on the visor follow how the fight is going for him
		var want := "calm"
		if jake.st == "hurt": want = "hurt"
		elif jake.st == "tumble": want = "shock"
		elif jake.st in ["down", "stun"]: want = "dizzy"
		elif gn != "": want = "aim"
		elif jake.st == "held": want = "shock"
		elif jake.st in ["hold", "pummel", "throw"]: want = "smug"
		elif jake.move == "trap": want = "smug"
		elif jake.st == "taunt" or jake.clip == "win": want = "gg" if phase == "end" and int(clock * 1.4) % 3 < 2 else "happy"
		elif jake.st == "float": want = "sad"
		elif jake.st in ["power", "charge"] or (jake.st == "attack" and jake.mv.get("smash", false)): want = "yell"
		elif jake.powered > 0.0: want = "fire"
		elif hero.st == "dead": want = "happy"
		elif hero.st in ["hurt", "tumble", "down", "stun"]: want = "smug"
		elif hero.st == "charge" and absf(hero.pos.x - jake.pos.x) < 3.5: want = "shock"
		elif jake.pct > 110.0: want = "low" if int(clock * 1.5) % 2 == 0 else "sad"
		elif jake.st == "attack" or absf(hero.pos.x - jake.pos.x) < 2.6: want = "angry"
		if want in ["calm", "angry", "smug"] and fmod(clock, 3.1) < .12: want = "blink"
		if phase != "end" or end_t < 1.9 or result == "lose": r.screen(want)
		r.face("hurt" if want == "hurt" else ("yell" if jake.st in ["power", "charge"] or (jake.st == "attack" and jake.mv.get("smash", false)) else ("grin" if want in ["happy", "gg", "aim"] else "angry")))
		var sick: bool = hero.st == "attack" and hero.mv.has("sick"); hero.rig.gape(1.0 if sick and hero.cf >= hero.mv.sick[0] and hero.cf <= hero.mv.sick[1] else -1.0)
		hero.rig.face("disgust" if sick else ("pain" if hero.st in ["hurt", "tumble", "down", "stun", "held"] else ("battle_cry" if hero.st in ["power", "charge"] or (hero.st == "attack" and hero.mv.get("smash", false)) else ("triumph" if hero.clip == "win" else ("sorrow" if hero.clip == "lose" else "determined")))))
	# belly swells for his belly moves
	var bl: Array = jake.mv.get("belly", []) if jake.st == "attack" else []
	r.fat = move_toward(r.fat, .42 if bl and jake.cf >= bl[0] and jake.cf <= bl[1] else 0.0, dt * 6.0)
	# red line: where the next shot goes
	beam.visible = false
	if jake.st == "attack" and jake.mv.has("aim") and jake.cf >= jake.mv.aim[0] and jake.cf < jake.mv.aim[1] and gn != "":
		var g0: Vector3 = r.pts.get(jake.nm("GunR"), Vector3.ZERO); var d := Vector2(jake.face, 0) if jake.move != "gunair" else Vector2(jake.face, -.42).normalized(); var len := 20.0
		if d.y < 0.0: len = minf(20.0, g0.y / -d.y) if absf(g0.x + d.x * g0.y / -d.y) < HALF else 20.0
		beam.visible = int(clock * (12.0 + jake.cf * .6)) % 3 != 0; beam.position = g0 + Vector3(d.x, d.y, 0) * len * .5; beam.rotation = Vector3(0, 0, d.angle()); beam.scale = Vector3(len, 1.0 + jake.cf * .03, 1.0)
	# where a held smash will reach
	mark.visible = hero.st == "attack" and hero.mv.get("smash", false) and hero.charge > 3.0
	if mark.visible:
		if hero.sdir.x != 0.0: mark.position = Vector3(hero.pos.x + hero.face * (1.25 + 1.3 * hero.reach), hero.pos.y + .55 + sin(clock * 14.0) * .06, .9); mark.rotation = Vector3(0, 0, -PI * .5 * hero.face)
		elif hero.sdir.y > 0.0: mark.position = Vector3(hero.pos.x, hero.pos.y + 2.7 + .9 * hero.reach, .9); mark.rotation = Vector3.ZERO
		else: mark.position = Vector3(hero.pos.x + 1.2 + .5 * hero.reach, hero.pos.y + .4, .9); mark.rotation = Vector3(0, 0, -PI * .5)
		mark.scale = Vector3.ONE * (1.0 + hero.charge * .008); (mark.material_override as StandardMaterial3D).emission = Color("ffc020").lerp(Color("ff2010"), hero.charge / 60.0)

# ---------------------------------------------------------------- input
func _input(e: InputEvent) -> void:
	if finished or frozen or m == null or m.paused or m.state != m.S.PLAY: return
	if not (e is InputEventKey or e is InputEventJoypadButton or e is InputEventJoypadMotion): return
	if cut.on and cut.kind == "intro":
		if (e is InputEventJoypadButton or e is InputEventKey) and e.pressed and not (e is InputEventKey and e.echo) and pt > .5: cut.skip()
		pad.event(e); return
	pad.event(e)
	if "pause" in pad.edges: pad.edges.erase("pause"); m.set_paused(true); get_viewport().set_input_as_handled()
func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	if finished or m == null or m.paused: return false
	if e is InputEventScreenTouch and e.pressed and pos.x > m._right() - 54.0 and pos.y < 46.0: return false
	if cut.on and cut.kind == "intro":
		if e is InputEventScreenTouch and e.pressed and pt > .5: cut.skip()
		return true
	return pad.touch(e, pos, m._right())
func tap(_p: Vector2) -> bool: return true
func look_by(_r: Vector2) -> void: pass
func hud_hidden() -> bool: return true
func set_viewports_frozen(on: bool) -> void:
	frozen = on; pad.clear(); pad.reload(); if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	for c in chans: c.stream_paused = on
func on_finish() -> void:
	if arena and arena.sun: arena.sun.shadow_enabled = false
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED      # the last picture stays behind the result

# ---------------------------------------------------------------- picture
func draw_bg(R: float) -> void:
	var sc: float = get_meta("scale", 1.65 if mobile else 2.0); var s := Vector2i(clampi(int(R * sc), 480, 1544), clampi(int(m.FH * sc), 270, 720)); if vp.size != s and not finished: vp.size = s
	m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, m.FH), false)
func draw_field(_R: float) -> void: pass
func to_screen(p: Vector2, R: float) -> Vector2:
	var v: Vector2 = arena.cam.unproject_position(Vector3(p.x, p.y, 0)); return Vector2(v.x / vp.size.x * R, v.y / vp.size.y * m.FH)
func txt(p: Vector2, s: String, size: int, c: Color, al := 0, ol := 6, slant := 0.0) -> void:
	var w := font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x; var q := Vector2(p.x - (w * .5 if al == 1 else (w if al == 2 else 0.0)), p.y)
	if slant != 0.0: m.draw_set_transform_matrix(Transform2D(Vector2(1, 0), Vector2(-slant, 1), Vector2(slant * q.y, 0)) * Transform2D.IDENTITY)
	if ol > 0: m.draw_string_outline(font, q, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, ol, Color(.05, .02, .09, c.a))
	m.draw_string(font, q, s, HORIZONTAL_ALIGNMENT_LEFT, -1, size, c)
	if slant != 0.0: m.draw_set_transform_matrix(Transform2D.IDENTITY)
func pcol_pct(p: float) -> Color:
	if p < 50.0: return Color.WHITE.lerp(Color("ffd84a"), p / 50.0)
	if p < 110.0: return Color("ffd84a").lerp(Color("ff4a2a"), (p - 50.0) / 60.0)
	return Color("ff4a2a").lerp(Color("a80f1e"), clampf((p - 110.0) / 90.0, 0.0, 1.0))
func draw_hud(R: float) -> void:
	var H: float = m.FH
	if flash > 0.0: m.draw_rect(Rect2(0, 0, R, H), Color(flash_c, flash * .45))
	if cut.on: cut.draw(R, H)
	if (phase in ["ready", "fight"] or (phase == "end" and end_t < 1.9)) and not cut.on:
		var py := 70.0 if pad.used == "touch" and qa_bot == null else H; _panel(hero, R * .5 - 118.0, py, "VAQUERO", R); _panel(jake, R * .5 + 118.0, py, "JAKE", R)
		for b in both:      # who has flown out of sight
			if b.hidden or b.st == "dead": continue
			var s := to_screen(b.pos + Vector2(0, 1), R)
			if s.x < 6 or s.x > R - 6 or s.y < 2 or s.y > H - 2:
				var c := Vector2(clampf(s.x, 30, R - 30), clampf(s.y, 30, H - 30)); m.draw_circle(c, 17, Color(.05, .02, .1, .8)); m.draw_arc(c, 17, 0, TAU, 26, pcol(b), 2.5, true); var d := (s - c).normalized(); m.draw_colored_polygon(PackedVector2Array([c + d * 25, c + d.rotated(.5) * 17, c + d.rotated(-.5) * 17]), pcol(b)); txt(c + Vector2(0, 6), "YOU" if b == hero else "JAKE", 12, Color.WHITE, 1, 3)
	if (phase == "ready" or (phase == "fight" and pt < 5.0)) and not cut.on and qa_bot == null:      # the buttons as they are set now
		var a := 1.0 if phase == "ready" else clampf(5.0 - pt, 0.0, 1.0); var s := "DRAG OFF HIT = SMASH, FURTHER = LONGER REACH      HOLD DODGE = SHIELD      SHIELD + DIRECTION = DODGE      HIT THE STICK FAST TO RUN"
		if pad.used != "touch":
			var b: Dictionary = pad.c[pad.used]; var o := PackedStringArray(); var key := func(n: String) -> String: return Pad.label(b[n][0] if b[n][0] != "" else b[n][1])
			for q in [["attack", "HIT"], ["special", "SPECIAL"], ["jump", "JUMP"], ["grab", "GRAB"], ["dodge", "DODGE"], ["power", "POWER"]]: o.append("%s %s" % [key.call(q[0]), q[1]])
			txt(Vector2(R * .5, 28), "    ".join(o), 15, Color(1, 1, 1, a), 1, 5); s = "FLICK + %s = SMASH      TILT + %s = TILT ATTACK      HIT THE STICK FAST TO RUN" % [key.call("attack"), key.call("attack")]
			if pad.used == "key": s = "DIRECTION AND %s TOGETHER = SMASH      HOLD THEN %s = TILT      DOUBLE TAP TO RUN" % [key.call("attack"), key.call("attack")]
		txt(Vector2(R * .5, 47 if pad.used != "touch" else 108), s, 12, Color(1, .9, .5, a), 1, 4)
	for p in pops: var s := to_screen(p[0], R); var a := clampf(p[3] * 3.0, 0.0, 1.0); txt(s, p[1], 20 if (p[1] as String).length() < 4 else 15, Color(p[2], a), 1, 5)
	if phase == "ready":
		var n := 3 - int(pt / .7); var f := fposmod(pt, .7) / .7; txt(Vector2(R * .5, H * .46 + 20), str(maxi(n, 1)), int(lerpf(120, 76, minf(f * 3.0, 1.0))), Color(1, .88, .3, 1.0 - maxf(0, f - .7) * 3.0), 1, 14)
	for w in words: var k := 1.0 - float(w[2]) / float(w[3]); var z := int(float(w[4]) * (1.0 + .7 * pow(1.0 - minf(k * 7.0, 1.0), 2.0))); txt(Vector2(R * .5, H * .40 + w[4] * .3), w[0], z, Color(w[1], minf(1.0, float(w[2]) * 5.0)), 1, 12, .12)
	if phase in ["fight", "ready"] and pad.used == "touch" and not cut.on and qa_bot == null: draw_touch(R)
	if m.state == m.S.PLAY and not m.paused: m._pause_btn(R)

func _panel(b, x: float, H: float, nm: String, _R: float) -> void:
	var c := pcol(b); var k: float = bump[b.who]; var y := H - 16.0; var j := Vector2(randf_range(-1, 1), randf_range(-1, 1)) * k * 5.0
	var w := 86.0; m.draw_colored_polygon(PackedVector2Array([Vector2(x - w, y - 44), Vector2(x + w + 10, y - 44), Vector2(x + w, y + 8), Vector2(x - w - 10, y + 8)]), Color(.05, .02, .10, .62)); m.draw_line(Vector2(x - w - 10, y + 8), Vector2(x + w, y + 8), c, 2.5)
	txt(Vector2(x + 48, y - 6) + j, "%d" % int(b.pct), int(44 + 12 * k), pcol_pct(b.pct), 2, 9, .10); txt(Vector2(x + 52, y - 6) + j * .6, "%", 22, pcol_pct(b.pct), 0, 7, .10)
	txt(Vector2(x - w + 2, y - 28), nm, 13, c, 0, 4)
	if practice: txt(Vector2(x - w + 4, y - 10), "∞", 18, c, 0, 4)
	else:
		for i in 3: var q := Vector2(x - w + 9 + i * 15, y - 16); m.draw_circle(q, 5.5, Color(0, 0, 0, .6)); if i < b.stocks: m.draw_circle(q, 4.4, c); m.draw_circle(q + Vector2(-1.2, -1.4), 1.4, Color(1, 1, 1, .8))
	# power
	var r := Rect2(x - w - 4, y - 1, w * 2.0, 6); m.draw_rect(r, Color(0, 0, 0, .65)); var v: float = b.powered / 600.0 if b.powered > 0.0 else b.meter / 100.0; var full: bool = b.meter >= 100.0 or b.powered > 0.0
	m.draw_rect(Rect2(r.position, Vector2(r.size.x * v, r.size.y)), Color.WHITE.lerp(c, .5 + .5 * sin(clock * 12.0)) if full else c.darkened(.25))
	if b.meter >= 100.0 and b == hero and phase == "fight": txt(Vector2(x, y - 50 if H > 100.0 else y + 26), "%s: POWER UP" % power_key(), 13, Color.WHITE.lerp(c, .5 + .5 * sin(clock * 10.0)), 1, 5)
func power_key() -> String:
	if pad.used == "touch": return "POWER"
	return Pad.label(pad.c["pad" if pad.used == "pad" else "key"].power[0])

func draw_touch(R: float) -> void: TouchArt.paint(m, pad, R, "", hero.powered / 600.0 if hero.powered > 0.0 else hero.meter / 100.0, font)
func over_title(won: bool) -> String: return "JAKE IS TOAST. AGAIN!" if won else "JAKE WINS. GROSS."

func qa_info() -> String: return "phase=%s t=%.1f hero[%s %s %.1f,%.1f %d%% x%d m%d] jake[%s %s %.1f,%.1f %d%% x%d m%d]" % [phase, clock, hero.st, hero.move, hero.pos.x, hero.pos.y, hero.pct, hero.stocks, hero.meter, jake.st, jake.move, jake.pos.x, jake.pos.y, jake.pct, jake.stocks, jake.meter]
