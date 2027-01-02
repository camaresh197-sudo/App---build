extends Node3D
# Trashy Mama's neutral special: the baby. It comes out of her between her legs still on the umbilical cord (a thick
# twisted cord hanging in a loose curve from her to its belly), sits on the floor and cries at the other one. Each wail is a ring round it: whoever
# stands in it takes a hit (attacks/mama/baby_cry.tres). The cord never lets it get more than TETHER away from her:
# past that it is dragged along the floor after her.
const CRY = preload("res://scripts/fight/attacks/mama/baby_cry.tres")
const BLAST = preload("res://scripts/fight/attacks/cannon/baby_blast.tres")
const DT := 1.0 / 60.0
const LIFE := 300              # frames it sits before crawling off
const PULSE := 46              # frames between wails
const WAIL := 14               # frames each wail is held (mouth open, tears)
const REACH := 2.6             # how far a wail carries
const TETHER := 0.85           # slack length where it sits on the floor before starting to follow her
const MAX_CORD := 1.15         # hard max 2D cord length: the cord never stretches past this
const EMERGE := 11             # frames it takes to come out from between her legs
const LOOSE_TIME := 2.5        # seconds after the cord is cut: if nobody picks it up in time it crawls back inside her
const CRAWL := 6.4             # m/s it crawls back to her
const CLIMB := 20              # frames to climb back inside her
const SC := 0.92               # overall size (about 0.67 m tall sitting)
const RESCUE_V0 := 14.0         # thrown off the stage: it comes back like Superman, starting at this speed
const RESCUE_V1 := 34.0         # and topping out here
const RESCUE_ACC := 85.0        # m/s^2 of acceleration on the way back into her
const NAVEL := Vector3(0, .30, .16)   # on the baby, +z front (where the cord clips on)
# Cannon Mama's neutral special: instead of sitting on the cord, the baby is fired out like a cannonball (stage 9) and
# explodes on the first solid object or fighter it hits, hurting everybody in CANNON_RADIUS around the blast.
const CANNON := 9
const CANNON_SPEED := 17.0     # m/s it leaves her at
const CANNON_LIFT := 0.0       # no muzzle lift: it comes out low and level
const CANNON_STRAIGHT := 15    # frames it flies dead straight out of her before gravity takes it
const CANNON_GRAV := 16.0      # m/s^2 once it starts to fall
const CANNON_R := 0.32         # radius against platform tops (its body)
const CANNON_HIT_R := 0.42     # thickness against a fighter's hurtboxes
const CANNON_LIFE := 200       # frames before a shot that hit nothing is gone
const CANNON_RADIUS := 2.35    # how far the explosion reaches
var L
var active := false
var mom = null
var stage := 0                 # 0 coming out, 1 sitting on the cord, 2 loose on the floor, 3 held, 4 thrown, 5 in the crib, 6 crawling to her, 7 climbing in, 8 flying back into her (Superman), 9 cannonball shot
var cannon := false            # fired by Cannon Mama (mom.who == "cannon")
var blasts := 0                # explosions this spawn (qa)
var p := Vector2.ZERO
var rescue_t := 0              # frames into the Superman flight back into Mama
var cannon_t := 0              # frames into the cannonball shot (straight phase, then falls)
var vy := 0.0
var held = null                # who is carrying it (stage 3)
var vel := Vector2.ZERO        # thrown through the air (stage 4)
var loose_t := 0.0             # seconds left to pick it up before it crawls back inside her
var return_from_crib := false
var climb_t := 0               # frames into climbing back inside her
var crawl_from := Vector2.ZERO
var bounce := 0
var crib = null
var moving := 0.0
var f := 0
var sit := 0
var cry_t := 0
var em := 0
var blink_t := 0
var facing: Node3D
var root: Node3D
var face := 1
var head: Node3D
var arm_l: Node3D
var arm_r: Node3D
var eye_open: Array = []
var eye_shut: Array = []
var mouth_idle: MeshInstance3D
var mouth_open: Node3D
var tears: Array = []
var cord: MeshInstance3D
var cord_mesh: ImmediateMesh
var clip: Node3D
var leg_l: Node3D
var leg_r: Node3D
var super_wave: Array = []      # glowing shockwave rings around it while it flies back into her
# its mother's colours: tan skin, brown hair with a pink streak and green scrunchie, blue eyes, gold hoops,
# hot-pink and neon-green bits on a white diaper (see pillar_mama textures)
var col_skin := Color("c87f58")
var col_hair := Color("5f2e14")
var col_diaper := Color("f8f6ff")
var col_pink := Color("ef2a8b")
var col_hot := Color("e21e75")
var col_green := Color("47eb55")
var col_gold := Color("f5be2e")
var col_eye := Color("1a89b2")
var col_lip := Color("ee438b")
# Cannon Mama's alternate palette: same family remaps as her texture sheets (art/fight/palettes/make_cannon.py)
const PAL_CANNON := {
	Color("5f2e14"): Color("2d3880"),      # brown hair -> midnight indigo
	Color("ef2a8b"): Color("a035f2"),      # pink streak / tip -> violet
	Color("e21e75"): Color("9531e0"),      # hot-pink diaper waistband -> deeper violet
	Color("47eb55"): Color("30d8f2"),      # neon-green scrunchie and stitch line -> electric cyan
	Color("1a89b2"): Color("f2a724"),      # blue eyes -> amber
	Color("34cbe6"): Color("ffe6a0"),      # cyan eye glint -> pale gold
}

func _mat(c: Color, glow := 0.0, rough := .62) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = rough
	if glow > 0.0: m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = glow
	return m

func _ball(parent: Node3D, r: float, pos: Vector3, c: Color, sc := Vector3.ONE, glow := 0.0) -> MeshInstance3D:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = 20; s.rings = 10
	var mi := MeshInstance3D.new(); mi.mesh = s; mi.material_override = _mat(c, glow); mi.position = pos; mi.scale = sc; parent.add_child(mi)
	return mi

func _ring(parent: Node3D, pos: Vector3, r_in: float, r_out: float, c: Color, glow := 0.0) -> MeshInstance3D:
	var t := TorusMesh.new(); t.inner_radius = r_in; t.outer_radius = r_out; t.rings = 16; t.ring_segments = 8
	var mi := MeshInstance3D.new(); mi.mesh = t; mi.material_override = _mat(c, glow, .35); mi.position = pos; mi.rotation.x = PI * .5; parent.add_child(mi)
	return mi

func _limb(parent: Node3D, a: Vector3, b: Vector3, r: float, c: Color) -> MeshInstance3D:
	var d := b - a; var ln := d.length()
	var m := CapsuleMesh.new(); m.radius = r; m.height = ln + r * 2.0; m.radial_segments = 14; m.rings = 5
	var mi := MeshInstance3D.new(); mi.mesh = m; mi.material_override = _mat(c); mi.position = (a + b) * .5
	var y := d.normalized(); var x := y.cross(Vector3(0, 0, 1))
	if x.length() < 0.01: x = Vector3.RIGHT
	else: x = x.normalized()
	var z := x.cross(y); mi.basis = Basis(x, y, z); parent.add_child(mi)
	return mi

func build(level) -> void:
	L = level
	facing = Node3D.new(); add_child(facing)
	root = Node3D.new(); facing.add_child(root)
	# ---- body: chubby tummy and bottom in a thick diaper with pins, bare arms and legs stuck out in front
	_ball(root, .20, Vector3(0, .185, 0), col_diaper, Vector3(1.02, .88, .92))             # diaper
	_ball(root, .195, Vector3(0, .272, .005), col_hot, Vector3(.94, .34, .86))            # hot-pink waistband
	_ball(root, .195, Vector3(0, .300, .005), col_green, Vector3(.93, .11, .85))          # green stitch line
	for sd in [-1.0, 1.0]: _ball(root, .024, Vector3(sd * .105, .262, .160), col_gold)    # gold pin heads
	_ball(root, .175, Vector3(0, .32, .01), col_skin, Vector3(.98, 1.02, .88))            # tummy
	_ball(root, .016, Vector3(0, .305, .166), Color("9c5f42"), Vector3(1, 1, .6))         # belly button
	# its little studded choker (like her belt)
	_ball(root, .092, Vector3(0, .412, .015), Color("1e1e23"), Vector3(1.08, .24, .94))
	for sd in [-1.0, 0.0, 1.0]: _ball(root, .012, Vector3(sd * .052, .414, .096 - absf(sd) * .022), col_gold, Vector3.ONE, .3)
	for sd in [-1.0, 1.0]:
		# legs on hip pivots so the Superman flight can straighten them out behind it
		var leg := Node3D.new(); leg.position = Vector3(sd * .10, .18, .05); root.add_child(leg)
		_limb(leg, Vector3.ZERO, Vector3(sd * .07, -.035, .19), .070, col_skin)                # thigh
		_limb(leg, Vector3(sd * .07, -.035, .19), Vector3(sd * .06, -.105, .315), .058, col_skin) # calf
		_ball(leg, .064, Vector3(sd * .06, -.12, .345), col_skin, Vector3(1.0, .74, 1.25))       # foot
		_ball(leg, .024, Vector3(sd * .06 - .036, -.102, .405), col_skin, Vector3(.9, .8, .8))   # toes
		_ball(leg, .024, Vector3(sd * .06 + .004, -.10, .412), col_skin, Vector3(.9, .8, .8))
		_ball(leg, .024, Vector3(sd * .06 + .042, -.104, .402), col_skin, Vector3(.9, .8, .8))
		if sd < 0.0: leg_l = leg
		else: leg_r = leg
	# ---- arms: little fists in front, on separate pivots so they can wave while it cries
	for sd in [-1.0, 1.0]:
		var arm := Node3D.new(); arm.position = Vector3(sd * .145, .36, .03); root.add_child(arm)
		_limb(arm, Vector3.ZERO, Vector3(sd * .07, -.095, .075), .054, col_skin)
		_limb(arm, Vector3(sd * .07, -.095, .075), Vector3(-sd * .025, -.16, .195), .047, col_skin)
		_ball(arm, .052, Vector3(-sd * .03, -.17, .205), col_skin, Vector3(1.0, .92, 1.0))
		if sd < 0.0: arm_l = arm
		else: arm_r = arm
	# ---- head: oversized, round, big eyes looking out, button nose, rosy cheeks
	head = Node3D.new(); head.position = Vector3(0, .43, 0); root.add_child(head)
	_ball(head, .192, Vector3(0, .115, .025), col_skin, Vector3(1.0, .98, .94))
	for sd in [-1.0, 1.0]:
		_ball(head, .042, Vector3(sd * .188, .10, .02), col_skin, Vector3(.55, 1.0, .78))   # ears
		_ring(head, Vector3(sd * .206, .058, .03), .022, .034, col_gold, .25)                # tiny gold hoop earrings
	_ball(head, 0.019, Vector3(0, .092, .205), Color("b06c4c"), Vector3(1.0, .95, .9))     # nose
	for sd in [-1.0, 1.0]: _ball(head, .034, Vector3(sd * .112, .072, .158), Color("f08a8a"), Vector3(1.0, .85, .45), .18)  # cheeks
	# eyes: open (white + blue iris + cyan glint), shut (squeezed arc when crying)
	for sd in [-1.0, 1.0]:
		var w := _ball(head, .047, Vector3(sd * .073, .14, .162), Color("fffdf8"), Vector3(.92, 1.06, .56)); eye_open.append(w)
		var ir := _ball(head, .029, Vector3(sd * .073, .137, .195), col_eye, Vector3(1, 1, .45)); eye_open.append(ir)
		var gl := _ball(head, .010, Vector3(sd * .073 + .011, .15, .206), Color("34cbe6"), Vector3.ONE, .6); eye_open.append(gl)
		var sh := _ball(head, .042, Vector3(sd * .073, .135, .186), Color("3a2418"), Vector3(.95, .17, .4)); eye_shut.append(sh)
		_ball(head, .032, Vector3(sd * .073, .202, .165), col_hair, Vector3(1.0, .22, .34))                     # brow
	# mouth: pouty pink at rest, wide open with tongue when wailing
	mouth_idle = _ball(head, .027, Vector3(0, .043, .196), col_lip, Vector3(1.15, .52, .45))
	mouth_open = Node3D.new(); mouth_open.position = Vector3(0, .04, .198); head.add_child(mouth_open)
	_ball(mouth_open, .036, Vector3.ZERO, Color("7a1e28"), Vector3(1.0, 1.3, .55))
	_ball(mouth_open, .022, Vector3(0, -.014, .012), col_lip, Vector3(1.05, .7, .5))
	for sd in [-1.0, 1.0]: tears.append(_ball(head, .022, Vector3(sd * .093, .116, .194), Color("9fdcff"), Vector3(1, 1.35, .6), .85))
	# ---- hair / accessory: echoes hers (set by _hair)
	_hair()
	# ---- the cord: a thick twisted tube drawn between her and its tummy
	cord_mesh = ImmediateMesh.new(); cord = MeshInstance3D.new(); cord.mesh = cord_mesh
	var cm := StandardMaterial3D.new(); cm.vertex_color_use_as_albedo = true; cm.roughness = .36; cm.metallic_specular = .55
	cm.cull_mode = BaseMaterial3D.CULL_DISABLED; cm.rim_enabled = true; cm.rim = .28; cm.rim_tint = .55
	cord.material_override = cm; cord.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(cord)
	cord.top_level = true      # vertices are in world space (it runs from her to the baby)
	# the pale plastic clamp where it meets its tummy: two rounded bars crossed on a little hinge
	clip = Node3D.new(); add_child(clip); clip.top_level = true
	for q in [[.013, .086, Vector3.ZERO, Color("f6f1e2")], [.009, .066, Vector3(0, .015, .004), Color("d9d2c2")], [.009, .026, Vector3(0, 0, -.013), Color("b3ab9c")]]:
		var cm2 := CapsuleMesh.new(); cm2.radius = q[0]; cm2.height = q[1]; cm2.radial_segments = 12; cm2.rings = 4
		var cq := MeshInstance3D.new(); cq.mesh = cm2; cq.material_override = _mat(q[3], 0.0, .32); cq.position = q[2]; cq.rotation.z = PI * .5
		cq.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; clip.add_child(cq)
	# ---- shockwave rings around the baby while it flies back into Mama (shown only in stage 8)
	for i in 2:
		var w := _ring(self, Vector3.ZERO, .20, .245, Color("9fe8ff"), 1.0)
		var wm := StandardMaterial3D.new()
		wm.albedo_color = Color(0.72, 0.95, 1.0, 0.9); wm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		wm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; wm.cull_mode = BaseMaterial3D.CULL_DISABLED
		wm.emission_enabled = true; wm.emission = Color("9fe8ff"); wm.emission_energy_multiplier = 1.6
		w.material_override = wm; w.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; w.visible = false
		super_wave.append(w)
	visible = false
	set_process(false)

func _hair() -> void:
	# its mother's hair: brown cap with a swept fringe, a high side ponytail (brown, pink tip) in a neon-green scrunchie
	_ball(head, .105, Vector3(0, .25, -.02), col_hair, Vector3(1.62, .62, 1.42))              # hair cap
	_ball(head, .058, Vector3(-.095, .252, .115), col_hair, Vector3(1.05, .52, .58))          # side-swept fringe
	_ball(head, .050, Vector3(.075, .268, .125), col_hair, Vector3(1.0, .46, .52))
	_ball(head, .048, Vector3(.140, .278, -.02), col_hair, Vector3(1.1, .9, .95))             # ponytail root
	_ring(head, Vector3(.175, .292, -.015), .034, .058, col_green, .22)                        # green scrunchie
	_ball(head, .052, Vector3(.210, .328, -.02), col_hair)                                     # ponytail
	_ball(head, .050, Vector3(.248, .386, -.02), col_hair)
	_ball(head, .044, Vector3(.256, .444, -.02), col_pink)                                     # pink streak / tip
	_ball(head, .032, Vector3(.228, .486, -.02), col_pink, Vector3(1, 1.25, 1))

func spawn(b) -> void:
	mom = b; active = true; stage = 0; f = 0; sit = 0; cry_t = 0; em = 0; blink_t = 60; vy = 0.0; moving = 0.0; blasts = 0
	held = null; vel = Vector2.ZERO; loose_t = 0.0; return_from_crib = false; climb_t = 0; bounce = 0; crib = null
	rescue_t = 0
	cannon = b.who == "cannon"
	if leg_l != null: leg_l.rotation = Vector3.ZERO
	if leg_r != null: leg_r.rotation = Vector3.ZERO
	for w in super_wave: w.visible = false
	root.position = Vector3.ZERO; root.rotation = Vector3.ZERO
	face = b.face; facing.rotation.y = PI * .5 * face
	if b.rig != null: b.rig.set("belly_flat", 1.0)
	_paint(cannon)
	cord_mesh.clear_surfaces(); visible = true
	if cannon:
		# Cannon Mama: straight out of her like a cannonball, no cord, no waiting
		stage = CANNON; cannon_t = 0
		cord.visible = false; clip.visible = false
		# low down between her legs (her cooch, from the rig), not her head
		var a := _anchor()
		var gy := _floor(a.x + b.face * .2, a.y)
		var y0: float = maxf(a.y + .02, (gy + CANNON_R + .02) if gy > -50.0 else a.y)
		p = Vector2(a.x + b.face * .2, y0)
		vel = Vector2(b.face * CANNON_SPEED, CANNON_LIFT)
		root.scale = Vector3.ONE * SC
		_faces("cry")
		_place()
		L.sfx("cannon", b, 1.05); L.sfx("birth_pop", b, .55)
		L.fx.goo_shot(p, b.face, _floor(p.x, p.y))
		L.fx.ring(p, 1.9, Color("a035f2"), true); L.fx.ring(p, 1.25, Color("30d8f2"), true)
		L.fx.burst(p + Vector2(b.face * .2, .25), Color("30d8f2"), 14, 7.5)
		L.cam_kick(.22)
		if b.ground: b.vel.x -= b.face * 7.0      # artillery recoil pushes her back on the ground
		else: b.vel.y = maxf(b.vel.y, 0.0) + 5.5; b.fast = false      # ...and kicks her up in the air: recoil recovery
		L.fx.dust(b.pos, -b.face, 7)
		return
	cord.visible = true; clip.visible = true
	root.scale = Vector3.ONE * (SC * .15)
	_faces("calm")
	_place()

# Cannon Mama's baby in her alternate violet / cyan palette (or back to Mama's when she fires next)
func _paint(cannon_on: bool) -> void:
	var mp: Dictionary = PAL_CANNON if cannon_on else {}
	for mi in find_children("*", "MeshInstance3D", true, false):
		var mt := (mi as MeshInstance3D).material_override as StandardMaterial3D
		if mt == null: continue
		if not mt.has_meta("base"): mt.set_meta("base", mt.albedo_color)
		var base: Color = mt.get_meta("base")
		var to: Color = mp.get(base, base)
		mt.albedo_color = to
		if mt.emission_enabled: mt.emission = to

func stop() -> void:
	active = false; stage = -1; visible = false; cord.visible = false; clip.visible = false
	for w in super_wave: w.visible = false
	held = null; vel = Vector2.ZERO; crib = null
	if mom != null and mom.rig != null: mom.rig.set("belly_flat", 0.0)      # with the baby gone she is pregnant again
	mom = null
	cord_mesh.clear_surfaces()

# down-B while it is still on the cord: the cord is snipped and it is loose on the floor (pickup-able)
func cut() -> bool:
	if not active or stage != 1: return false
	stage = 2; sit = 0; loose_t = LOOSE_TIME; vel = Vector2.ZERO; held = null; bounce = 0; f = 0
	vy = 0.0; cord.visible = false; clip.visible = false; cord_mesh.clear_surfaces(); _faces("calm")
	return true

func pick_up(b) -> bool:
	if not active or stage != 2: return false
	held = b; stage = 3; vel = Vector2.ZERO; bounce = 0
	return true

func throw_from(b, dir: Vector2) -> void:
	if stage != 3: return
	held = null; stage = 4; bounce = 0
	vel = dir * 15.0 + Vector2(0, 3.5)
	p = Vector2(b.pos.x + dir.x * .55, b.pos.y + 1.18)
	root.rotation = Vector3.ZERO

func drop(b) -> void:
	if stage != 3: return
	held = null; stage = 2; vel = Vector2.ZERO; sit = 0; vy = 0.0
	var fx_: float = b.pos.x + b.face * .25
	var fy := _floor(fx_, b.pos.y + .3)
	p = Vector2(fx_, fy if fy > -50.0 else 0.0)

func recall() -> bool:      # Mama pressed B after the birth: crawl out of the crib and back inside her
	if not active or stage != 5: return false
	if crib != null: p = Vector2(crib.x, crib.y)
	_begin_return(crib != null)
	return true

func _begin_return(from_crib: bool) -> void:
	return_from_crib = from_crib
	stage = 6; sit = 0; held = null; vel = Vector2.ZERO; vy = 0.0
	root.scale = Vector3.ONE * SC
	L.sfx("baby_cry", mom, .75)

func _faces(m: String) -> void:
	var cry := m == "cry"
	for e in eye_open: e.visible = not cry
	for e in eye_shut: e.visible = cry
	mouth_idle.visible = not cry
	mouth_open.visible = cry
	for t in tears: t.visible = cry

func _anchor() -> Vector2:
	# between her legs / low on her belly, from the skeleton (she may be squatting, knocked about, facing either way)
	var pel := Vector2(mom.pos.x + mom.face * .08, mom.pos.y + .84 * float(mom.ST.get("scale", 1.0)))
	var rig = mom.rig
	if rig and rig.get("pts") and rig.pts.has("PE") and rig.pts.has("BE"):
		var a: Vector3 = rig.pts["PE"]; var b: Vector3 = rig.pts["BE"]
		var p_rig := Vector2(lerpf(a.x, b.x, .35) + mom.face * .08, lerpf(a.y, b.y, .15) - .11)
		if absf(p_rig.x - mom.pos.x) <= 0.45 and absf(p_rig.y - pel.y) <= 0.85:      # includes sitting right down on the floor
			return p_rig
	return pel

func _place() -> void:
	if stage == 5 and crib != null: position = Vector3(crib.x - 0.06 * face, crib.y + .30, 0.02)
	else: position = Vector3(p.x, p.y, 0.0)

func _floor(x: float, y: float) -> float: return L.puke.floor_at(x, y)

func _wail() -> void:
	L.sfx("baby_cry", mom, 1.0)
	var c := Vector2(p.x, p.y + .3)
	L.fx.ring(c, 1.15, Color("ffb0d8"))
	var foe = mom.foe
	if foe == null or foe.st in ["dead", "scene", "float"]: return
	if c.distance_to(foe._mid()) > REACH + CRY.radius: return
	if foe.inv > 0: foe.dodged(); return
	L.strike(mom, foe, CRY, 1 if foe.pos.x >= p.x else -1, foe._mid(), "", false)

func step() -> void:
	if not active: return
	f += 1
	if mom != null and mom.rig != null: mom.rig.set("belly_flat", 1.0)      # the baby is outside her: her bump stays down (rig_glb)
	match stage:
		0: _emerge()
		1: _sit_step()
		2: _loose_step()
		3: _held_step()
		4: _fly_step()
		5: _crib_step()
		6: _crawl_step()
		7: _climb_step()
		8: _rescue_step()
		CANNON: _cannon_step()
	if not active: return
	_place()
	_animate()
	if stage in [0, 1]: _cord()
	elif cord.visible: cord_mesh.clear_surfaces(); cord.visible = false; clip.visible = false

func _emerge() -> void:
	if mom != null: face = mom.face
	em += 1
	var a := _anchor()
	# it slides down and out from between her legs onto the floor right there, still on the cord
	var fx: float = mom.pos.x + mom.face * .38
	var fy: float = _floor(fx, a.y)
	if fy < -50.0: fy = 0.0
	var k := clampf(float(em) / float(EMERGE), 0.0, 1.0); var e := k * k * (3.0 - 2.0 * k)
	var ex: float = lerpf(a.x, fx, e); var ey: float = lerpf(a.y, fy, e * e)
	p = Vector2(ex, ey)
	root.scale = Vector3.ONE * lerpf(SC * .12, SC, clampf(k * 1.35, 0.0, 1.0))
	if em >= EMERGE:
		stage = 1; sit = 0; p = Vector2(fx, fy); vy = 0.0; cry_t = 8
		L.sfx("thud", mom, .35); L.fx.dust(p, 0, 3)

func _sit_step() -> void:
	if mom != null: face = mom.face      # it faces the same way as its mother (the way the players face)
	sit += 1
	cry_t -= 1
	if cry_t <= 0:
		cry_t = PULSE + WAIL; _wail()
	var old_x := p.x
	# once Mama moves past slack length, the baby actively follows her and the cord NEVER stretches past MAX_CORD in 2D
	if mom != null and mom.st != "dead":
		var a := _anchor()
		var nav_y := NAVEL.y * SC
		var dx: float = p.x - mom.pos.x
		if absf(dx) > TETHER:
			var want_x: float = mom.pos.x + signf(dx) * (TETHER * 0.88)
			p.x = move_toward(p.x, want_x, maxf(absf(want_x - p.x) * 16.0, 9.5) * DT)
		# gravity & floor settling
		vy = maxf(vy - 28.0 * DT, -16.0)
		p.y += vy * DT
		var fy := _floor(p.x, p.y + 0.18)
		if fy > -50.0 and p.y <= fy:
			p.y = fy; vy = 0.0
		# hard 2D cord constraint: never let the umbilical cord grow past MAX_CORD
		var nb := Vector2(p.x, p.y + nav_y)
		var d := nb - a
		if d.length() > MAX_CORD:
			var cl := a + d.normalized() * MAX_CORD
			p.x = cl.x
			p.y = cl.y - nav_y
			var fy2 := _floor(p.x, p.y + 0.18)
			if fy2 > -50.0 and p.y < fy2:
				p.y = fy2
				var dy_f := (p.y + nav_y) - a.y
				if absf(dy_f) < MAX_CORD:
					var max_dx := sqrt(maxf(0.0, MAX_CORD * MAX_CORD - dy_f * dy_f))
					p.x = clampf(p.x, a.x - max_dx, a.x + max_dx)
			if vy < 0.0: vy = 0.0
	moving = move_toward(moving, clampf(absf(p.x - old_x) / (6.0 * DT), 0.0, 1.0), 8.0 * DT)
	if moving > 0.45 and int(sit) % 10 == 0: L.fx.dust(p, -int(signf(p.x - old_x)), 2)
	# off the stage: it goes down with her (the cord follows)
	if p.y < -12.0: stop(); return
	if sit >= LIFE:
		L.fx.dust(Vector2(p.x, p.y), 0, 5); stop()

# ---------------------------------------------------------------- after the cord is cut
func _loose_step() -> void:
	if mom != null: face = mom.face
	sit += 1
	vy = maxf(vy - 28.0 * DT, -16.0); p.y += vy * DT
	var fy := _floor(p.x, p.y + 0.18)
	if fy > -50.0 and p.y <= fy: p.y = fy; vy = 0.0
	if _off_stage(): _begin_superman(); return
	loose_t = maxf(0.0, loose_t - DT)
	if loose_t <= 0.0: _begin_return(false)      # nobody picked it up in time: it crawls back inside her

func _held_step() -> void:
	var h = held
	if h == null or h.st in ["dead", "float", "scene"]:
		if h != null: drop(h)
		return
	face = h.face
	p = Vector2(h.pos.x + h.face * .30, h.pos.y + h.body_h() * .54)

func _fly_step() -> void:
	var old := p
	vel.y -= 30.0 * DT; p += vel * DT
	face = 1 if vel.x >= 0.0 else -1
	var cr = L.crib
	if cr != null and cr.is_open() and absf(p.x - cr.x) < 0.72 and p.y > cr.y + 0.02 and p.y < cr.y + 2.15:
		_enter_crib(cr); return
	var fy := _floor(p.x, old.y)
	if vel.y < 0.0 and fy > -50.0 and p.y <= fy + .12:
		p.y = fy
		if vel.y < -7.0 and bounce == 0:
			bounce += 1; vel = Vector2(vel.x * .45, -vel.y * .38); L.sfx("thud", mom, .35)
		else:
			vel = Vector2.ZERO; stage = 2; sit = 0; vy = 0.0
			L.fx.dust(p, 0, 4); L.sfx("thud", mom, .35); return
	if _off_stage(): _begin_superman()

# ---------------------------------------------------------------- Cannon Mama: shot out like a cannonball, explodes on solids or fighters
func _cannon_step() -> void:
	var old := p
	cannon_t += 1
	if cannon_t > CANNON_STRAIGHT: vel.y -= CANNON_GRAV * DT     # straight shot first, then it drops
	p += vel * DT
	face = 1 if vel.x >= 0.0 else -1
	var glow: Color = Color("30d8f2") if int(f / 2) % 2 == 0 else Color("a035f2")
	L.fx.add(L.fx.G, Vector3(p.x, p.y + .34, .05), Vector3.ZERO, .24, .26, -.35, glow, 0)
	# fighters: touching any hurtbox sets it off
	if mom != null:
		var a := old + Vector2(0, .34); var c := p + Vector2(0, .34)
		for o in L.foes(mom):
			if o.st in ["dead", "scene", "float"]: continue
			o.hurtbox.refresh(o.rig.pts)
			if o.hurtbox.touch(a, c, CANNON_HIT_R) == null: continue
			if o.inv > 0:
				o.dodged(); continue
			_explode(c, signf(vel.x)); return
	# the stage floor and any platform top it comes down on
	if vel.y < 0.0:
		var fy := -99.0
		for pl in L.PLATS:
			var top: float = float(pl[2]) + CANNON_R
			if p.x > float(pl[0]) - .02 and p.x < float(pl[1]) + .02 and old.y >= top - .001 and p.y <= top:
				fy = maxf(fy, top)
		if fy > -50.0:
			_explode(Vector2(p.x, fy + .03), signf(vel.x)); return
	# flew off the arena without hitting anything, or lived too long: gone without a blast
	if not L.BLAST.has_point(p + Vector2(0, .34)) or f > CANNON_LIFE:
		L.fx.burst(p + Vector2(0, .34), Color("a035f2"), 8, 4.0)
		stop()

func _explode(at: Vector2, dirx: float) -> void:
	if not active: return
	blasts += 1
	var b = mom
	var live: bool = b != null and not (b.st in ["dead", "scene", "float"])
	# it bursts: blood, guts and bits of the baby fly everywhere, and a puddle stays behind
	L.fx.gibs(at, dirx, _floor(at.x, at.y))
	L.sfx("cannon", b, 1.15); L.sfx("baby_die", b, 1.15); L.sfx("birth_pop", b, .8); L.sfx("thud", b, 1.0); L.sfx("quake", b, .5)
	L.fx.ring(at, 2.6, Color("d41522"), true); L.fx.ring(at, 1.5, Color.WHITE, true)
	L.fx.star(at, .95, Color("ffd8d8"))
	L.fx.burst(at, Color("a035f2"), 8, 9.0, -6.0)
	for i in 3: L.fx.smoke(at + Vector2(cos(float(i) * 2.09) * .45, sin(float(i) * 2.09) * .3 + .1), .30)
	L.cam_kick(.7)
	L.flash = maxf(L.flash, .22); L.flash_c = Color("b3121d")
	if live:
		for o in L.foes(b):
			if o.st in ["dead", "scene", "float"] or o.inv > 0: continue
			if o._mid().distance_to(at) > CANNON_RADIUS: continue
			var away: float = o.pos.x - at.x
			var d: int = int(signf(away)) if absf(away) > 0.05 else (int(signf(dirx)) if dirx != 0.0 else 1)
			L.strike(b, o, BLAST.duplicate(), d, o._mid(), "", false)
	stop()

# ---------------------------------------------------------------- thrown anywhere: off the stage it flies back into Mama (Superman)
func _off_stage() -> bool:
	var B: Rect2 = L.BLAST
	if p.x < B.position.x or p.x > B.end.x or p.y < B.position.y or p.y > B.end.y: return true
	return p.y < -2.2 and _floor(p.x, p.y) < -50.0      # fell past the stage floor into the pit

func _begin_superman() -> void:
	if mom == null or mom.st in ["dead", "scene", "float"]:
		if mom != null: L.baby_lost(mom)
		else: stop()
		return
	stage = 8; rescue_t = 0; sit = 0; held = null; crib = null; bounce = 0; vy = 0.0
	vel = Vector2.ZERO
	var a := _anchor()
	face = 1 if a.x >= p.x else -1
	root.scale = Vector3.ONE * SC
	L.sfx("whoosh_m", mom, 1.1)
	# the sonic boom: a bright shockwave around the baby as it turns back
	var c := Vector2(p.x, p.y)
	L.fx.ring(c, 2.2, Color("9fe8ff"), true)
	L.fx.ring(c, 1.3, Color.WHITE)
	L.fx.burst(c, Color("dff8ff"), 12, 7.5, -2.0)

func _rescue_step() -> void:
	rescue_t += 1
	if mom == null or mom.st in ["dead", "scene", "float"]:
		stop(); return
	var tgt := _anchor() + Vector2(0, 0.05)
	var d := tgt - p
	var dist := d.length()
	var sp := minf(RESCUE_V1, RESCUE_V0 + float(rescue_t) * RESCUE_ACC * DT)
	if dist <= sp * DT + 0.26:
		_slam_into_mama(tgt); return
	var dir := d / maxf(dist, 0.0001)
	face = 1 if dir.x >= 0.0 else -1
	vel = dir * sp
	p += dir * sp * DT
	if rescue_t % 5 == 2:
		L.fx.ring(p, 1.15, Color("9fe8ff"), true)
	if rescue_t % 3 == 1:
		L.fx.dust(p + Vector2(0, .08), -face, 1)

func _slam_into_mama(tgt: Vector2) -> void:
	p = tgt
	var c := Vector2(tgt.x, tgt.y)
	L.sfx("birth_pop", mom, 1.0)
	# shockwave around the baby as it goes back inside her
	L.fx.ring(c, 3.0, Color("9fe8ff"), true)
	L.fx.ring(c, 1.7, Color.WHITE)
	L.fx.ring(c, 1.15, Color("ffb0d8"))
	L.fx.burst(c, Color("dff8ff"), 24, 10.0, -4.0)
	L.fx.dust(Vector2(c.x, c.y - .55), 0, 6)
	L.cam_kick(0.45)
	L.baby_returned(mom)

func _enter_crib(cr) -> void:
	crib = cr; stage = 5; sit = 0; vel = Vector2.ZERO; held = null; bounce = 0; vy = 0.0
	p = Vector2(cr.x, cr.y); root.scale = Vector3.ONE * SC
	L.sfx("plop", mom, .6); L.fx.dust(Vector2(cr.x, cr.y), 0, 4)
	L.baby_entered_crib(mom, cr)

func _crib_step() -> void:
	if mom != null: face = mom.face
	sit += 1

func _crawl_step() -> void:
	if mom == null or mom.st in ["dead", "scene", "float"]: return
	sit += 1
	var dx: float = mom.pos.x - p.x; var adx := absf(dx)
	if adx > 0.34 or absf(p.y - mom.pos.y) > 0.6:
		if adx > 0.05: face = 1 if dx > 0.0 else -1
		var sp := CRAWL + clampf((adx - 2.0) * 2.0, 0.0, 9.0)      # hurries to catch up if she walked off
		p.x = move_toward(p.x, mom.pos.x - signf(dx) * 0.24, sp * DT)
		var fy := _floor(p.x, p.y + 0.18)
		if fy > -50.0: p.y = move_toward(p.y, fy, 22.0 * DT)
		if int(sit) % 11 == 0 and adx > 1.0: L.fx.dust(p, -face, 2)
	if adx <= 0.38 and absf(p.y - mom.pos.y) <= 0.65:
		stage = 7; climb_t = 0; crawl_from = p; face = mom.face
		L.sfx("grip", mom, .5)

func _climb_step() -> void:
	climb_t += 1
	var k := clampf(float(climb_t) / float(CLIMB), 0.0, 1.0)
	var a := _anchor() if mom != null else p
	var e := k * k * (3.0 - 2.0 * k)
	p = crawl_from.lerp(a, e)
	root.scale = Vector3.ONE * SC * maxf(0.04, 1.0 - e * .94)
	if climb_t >= CLIMB:
		var m = mom
		L.baby_returned(m)

func _animate() -> void:
	facing.rotation.y = PI * .5 * face
	root.position = Vector3.ZERO
	if leg_l != null: leg_l.rotation = Vector3.ZERO
	if leg_r != null: leg_r.rotation = Vector3.ZERO
	if stage != 8:
		for w in super_wave: w.visible = false
	match stage:
		0:
			_faces("calm"); root.rotation = Vector3(0, 0, 0); root.position.y = 0.0
			var a := _anchor()
			root.rotation.x = clampf((p.x - a.x) * 1.2 * face, -.5, .5)
			# arms reach out towards the floor while coming out
			arm_l.rotation = Vector3(-.55, 0, 0); arm_r.rotation = Vector3(-.55, 0, 0)
			return
		3, 4:
			_air_anim(); return
		5:
			_crib_anim(); return
		6:
			_crawl_anim(); return
		7:
			_climb_anim(); return
		8:
			_rescue_anim(); return
		CANNON:
			_cannon_anim(); return
	root.position.y = absf(sin(float(f) * 0.42)) * 0.055 * moving
	if stage == 2:
		_loose_anim(); return
	var crying: bool = cry_t > PULSE
	_faces("cry" if crying else "calm")
	if crying:
		var w := 1.0 - float(cry_t - PULSE) / float(WAIL)      # 0 at the start of a wail → 1 at its end
		root.rotation = Vector3(-sin(float(f) * 1.6) * .09 * face, 0, 0)     # rocks forward and back in profile
		root.scale = Vector3.ONE * SC * (1.0 + .05 * (1.0 - w))
		head.rotation = Vector3(-.10 - .07 * sin(w * 9.0) + sin(float(f) * 1.3) * .05, 0, sin(float(f) * 1.3) * .07)
		mouth_open.scale = Vector3(1.0, 1.18 + .28 * sin(minf(w * 3.2, 1.0) * PI), 1.0)
		arm_l.rotation = Vector3(-.42 + .30 * sin(float(f) * 1.9), 0, .10 * sin(float(f) * 1.3))
		arm_r.rotation = Vector3(-.42 + .30 * sin(float(f) * 1.9 + 1.1), 0, -.10 * sin(float(f) * 1.3))
		for i in tears.size():
			var t: MeshInstance3D = tears[i]
			var drip := fmod(float(sit + i * 7) * .045, 1.0)
			t.position = Vector3(t.position.x, .116 - drip * .085, .194 + drip * .02)
			t.scale = Vector3(1, 1.35, .6) * (1.0 - .35 * drip)
	else:
		root.rotation = Vector3(-sin(float(f) * .10) * .03 * face, 0, 0)
		root.scale = Vector3.ONE * SC
		head.rotation = Vector3(sin(float(f) * .11) * .04, sin(float(f) * .07) * .06, sin(float(f) * .13) * .05)
		mouth_open.scale = Vector3.ONE
		arm_l.rotation = Vector3(sin(float(f) * .11) * .05 - moving * .25, 0, 0)
		arm_r.rotation = Vector3(sin(float(f) * .11) * .05 - moving * .25, 0, 0)
		# a blink now and then
		blink_t -= 1
		if blink_t <= 0: blink_t = 110
		var shut: bool = blink_t < 5
		for e in eye_open: e.scale.y = 1.0 * (.14 if shut else 1.0) if e.scale.z != .45 else (.2 if shut else 1.0)

func _loose_anim() -> void:
	root.position.y = 0.0
	root.scale = Vector3.ONE * SC
	root.rotation = Vector3(-sin(float(f) * .12) * .04 * face, 0, 0)
	var late: bool = loose_t < 0.8
	if late:
		_faces("cry")
		head.rotation = Vector3(sin(float(f) * 2.0) * .07, sin(float(f) * 1.4) * .10, sin(float(f) * 1.8) * .08)
		mouth_open.scale = Vector3(1.0, 1.06 + .12 * sin(float(f) * 1.9), 1.0)
		arm_l.rotation = Vector3(-1.35 + .28 * sin(float(f) * 1.8), 0, .14)
		arm_r.rotation = Vector3(-1.35 + .28 * sin(float(f) * 1.8 + 1.4), 0, -.14)
	else:
		_faces("calm")
		head.rotation = Vector3(sin(float(f) * .13) * .08, sin(float(f) * .09) * .24, sin(float(f) * .15) * .06)
		mouth_open.scale = Vector3.ONE
		arm_l.rotation = Vector3(-1.50 + .26 * sin(float(f) * .30), 0, .18 + .10 * sin(float(f) * .30))
		arm_r.rotation = Vector3(-1.50 + .26 * sin(float(f) * .30 + .5), 0, -.18 - .10 * sin(float(f) * .30 + .5))

func _air_anim() -> void:
	root.position.y = 0.0
	root.scale = Vector3.ONE * SC
	if stage == 3:
		_faces("calm"); root.rotation = Vector3.ZERO
		head.rotation = Vector3(sin(float(f) * .1) * .05, .16 * face, 0)
		mouth_open.scale = Vector3.ONE
		arm_l.rotation = Vector3(-1.15 + .12 * sin(float(f) * .4), 0, .10)
		arm_r.rotation = Vector3(-1.15 + .12 * sin(float(f) * .4 + .6), 0, -.10)
	else:
		_faces("cry"); root.rotation = Vector3(-clampf(vel.y * .03, -.5, .5) * face, 0, 0)
		head.rotation = Vector3.ZERO
		mouth_open.scale = Vector3(1.0, 1.15, 1.0)
		arm_l.rotation = Vector3(-1.2 + .35 * sin(float(f) * 1.6), 0, .15)
		arm_r.rotation = Vector3(-1.2 + .35 * sin(float(f) * 1.6 + 1.2), 0, -.15)

func _crib_anim() -> void:
	root.position.y = 0.0
	root.rotation = Vector3.ZERO
	root.scale = Vector3.ONE * SC
	_faces("calm")
	head.rotation = Vector3(sin(float(f) * .09) * .05, sin(float(f) * .05) * .12, sin(float(f) * .11) * .05)
	mouth_open.scale = Vector3.ONE
	var asleep: bool = int(f / 80) % 3 == 2
	for e in eye_open: e.visible = not asleep
	for e in eye_shut: e.visible = asleep
	arm_l.rotation = Vector3(-.35 + sin(float(f) * .09) * .06, 0, .05)
	arm_r.rotation = Vector3(-.35 + sin(float(f) * .09 + .5) * .06, 0, -.05)

func _crawl_anim() -> void:
	root.position.y = absf(sin(float(f) * .42)) * .045
	root.rotation = Vector3(.42 * face, 0, 0)
	root.scale = Vector3.ONE * SC
	_faces("calm")
	head.rotation = Vector3(-.30, 0, 0)
	mouth_open.scale = Vector3.ONE
	arm_l.rotation = Vector3(-1.0 + .55 * sin(float(f) * .42), 0, .10)
	arm_r.rotation = Vector3(-1.0 + .55 * sin(float(f) * .42 + PI), 0, -.10)

func _climb_anim() -> void:
	root.position.y = 0.0
	root.rotation = Vector3(.30 * face, 0, 0)
	_faces("calm")
	head.rotation = Vector3(-.2, 0, 0)
	mouth_open.scale = Vector3.ONE
	arm_l.rotation = Vector3(-1.4 + .2 * sin(float(f) * .9), 0, .10)
	arm_r.rotation = Vector3(-1.4 + .2 * sin(float(f) * .9 + .8), 0, -.10)

# Cannonball: curled up, arms and legs tucked in, spinning forward around its middle
func _cannon_anim() -> void:
	_faces("cry")
	root.scale = Vector3.ONE * SC
	var c := .36 * SC
	var th := float(f) * .62
	root.rotation = Vector3(th, 0, 0)
	root.position = Vector3(0, c - c * cos(th), -c * sin(th))
	head.rotation = Vector3(-.22, 0, 0)
	mouth_open.scale = Vector3(1.0, 1.2, 1.0)
	arm_l.rotation = Vector3(-1.35, 0, .22); arm_r.rotation = Vector3(-1.35, 0, -.22)
	if leg_l != null: leg_l.rotation = Vector3(-.85, 0, .10)
	if leg_r != null: leg_r.rotation = Vector3(-.85, 0, -.10)

# Full on Superman pose: flat out on its tummy, one fist punched straight ahead, the other arm at its side,
# legs straightened out behind it, chin up, and a pulsing shockwave ring around it.
func _rescue_anim() -> void:
	_faces("calm")
	root.scale = Vector3.ONE * SC
	root.position = Vector3(0, .12, -.42)
	root.rotation = Vector3(PI * .5, 0, 0)
	head.rotation = Vector3(-.52, 0, 0)
	mouth_open.scale = Vector3.ONE
	var wob := sin(float(rescue_t) * .50)
	arm_r.rotation = Vector3(-2.18 + wob * .04, 0, -.44)      # right fist straight out front
	arm_l.rotation = Vector3(.42 + wob * .05, 0, .16)         # left arm tucked back along its side
	if leg_l != null: leg_l.rotation = Vector3(1.32, 0, .04)
	if leg_r != null: leg_r.rotation = Vector3(1.32, 0, -.04)
	for i in super_wave.size():
		var w: MeshInstance3D = super_wave[i]
		w.visible = true
		var k := fmod(float(rescue_t) * 0.135 + float(i) * 0.5, 1.0)
		var s := 0.42 + 1.85 * k
		w.scale = Vector3(s, s, s)
		w.rotation.z = float(face) * k * 0.9
		var wm: StandardMaterial3D = w.material_override
		wm.albedo_color.a = (1.0 - k) * 0.9

func _cord() -> void:
	# a thick, twisted umbilical cord: a pearly three-strand rope with a purple-red vessel spiralling round it, hanging in
	# a loose curve from her to its tummy. It droops low when there is slack and pulls nearly straight as she walks off.
	cord_mesh.clear_surfaces()
	if mom == null or not visible: return
	var a := _anchor()
	# its navel, where the cord clips on, in the world (it is turned to face sideways like the fighters)
	var navel3: Vector3 = facing.transform.basis * (root.transform.basis * (NAVEL * root.scale)) + position
	var b := Vector2(navel3.x, navel3.y)
	var len := b.distance_to(a)
	if len < 0.004: return
	var R := .025                                           # thick: about 5 cm across
	var fy: float = _floor(b.x, a.y); if fy < -50.0: fy = 0.0
	var slack := maxf(0.0, TETHER - len)                    # spare cord while it sits close to her
	# the cord hangs from both ends: it drops away from her and from its navel, and with slack pools down near the floor
	var hang := .05 + slack * .95 + len * .03
	var d1: float = clampf(hang, .05, maxf(.05, a.y - fy - R - .02)); var d2: float = clampf(hang, .05, maxf(.05, b.y - fy - R - .02))
	var bow := (.03 + slack * .07) * sin(float(f) * .04)    # the loop swings gently in depth
	var z := 0.30
	var p0 := Vector3(a.x, a.y, z); var p3 := Vector3(b.x, b.y, z)
	var p1 := Vector3(a.x, a.y - d1, z + bow); var p2 := Vector3(b.x, b.y - d2, z + bow * .6)
	var N := clampi(int(len * 70.0) + 14, 24, 64)          # samples along the cord
	var SIDES := 12                                        # around it
	var turns := clampf(len / .12, 2.0, 6.0)               # how many rope twists show over its length
	# centre line: a hanging cubic curve (leaves her going down, hangs, rises into its navel) with a lazy sway
	var cen: Array = []
	for i in N + 1:
		var t := float(i) / float(N); var u := 1.0 - t
		var q: Vector3 = p0 * (u * u * u) + p1 * (3.0 * u * u * t) + p2 * (3.0 * u * t * t) + p3 * (t * t * t)
		q.z += sin(t * PI) * .012 * sin(float(f) * .07 + t * 3.0)
		cen.append(q)
	# a cross-section ring at every sample: [position, normal, colour]
	var base_col := Color("efc0b0"); var groove_col := Color("b56a7a"); var vein_col := Color("8f3450"); var vein_hi := Color("c0505e")
	var rings: Array = []
	for i in N + 1:
		var t := float(i) / float(N)
		var p0c: Vector3 = cen[maxi(i - 1, 0)]; var p1c: Vector3 = cen[mini(i + 1, N)]
		var tan := (p1c - p0c).normalized()
		var uu := tan.cross(Vector3(0, 0, 1))
		if uu.length() < .01: uu = Vector3(1, 0, 0)
		uu = uu.normalized(); var vv := tan.cross(uu).normalized()
		var tw := t * TAU * turns + float(f) * .018
		var ring: Array = []
		for j in SIDES:
			var ang := TAU * float(j) / float(SIDES)
			var ridge := cos(3.0 * (ang + tw))                  # three strands twisting round each other
			var rr := R * (.80 + .22 * pow(sin(t * PI), .5)) * (1.0 + .14 * ridge) * (1.0 + .05 * sin(t * 9.0))
			var nrm := uu * cos(ang) + vv * sin(ang)
			var col := base_col.lerp(groove_col, clampf(-ridge, 0.0, 1.0) * .65)
			var vein := cos(ang + tw * .5 + .9)                # one purple-red vessel snaking round it
			if vein > .45: col = col.lerp(vein_col.lerp(vein_hi, .5 + .5 * sin(t * 34.0)), smoothstep(.45, .9, vein) * .85)
			ring.append([(cen[i] as Vector3) + nrm * rr, nrm, col])
		rings.append(ring)
	cord_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in N:
		var ra: Array = rings[i]; var rb: Array = rings[i + 1]
		for j in SIDES:
			var k2 := (j + 1) % SIDES
			for q in [[ra[j], ra[k2], rb[k2]], [ra[j], rb[k2], rb[j]]]:
				for vv in q:
					cord_mesh.surface_set_normal(vv[1]); cord_mesh.surface_set_color(vv[2]); cord_mesh.surface_add_vertex(vv[0])
	cord_mesh.surface_end()
	# the clamp, set across the cord where it meets its tummy
	var t3: Vector3 = ((cen[N] as Vector3) - (cen[N - 1] as Vector3)).normalized()
	clip.position = Vector3(navel3.x, navel3.y, z + .03)
	clip.rotation = Vector3(t3.y * .35, -t3.x * .35, atan2(t3.y, t3.x) + PI * .5)
	clip.visible = true
