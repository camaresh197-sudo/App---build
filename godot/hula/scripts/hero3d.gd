extends Node
# Real-time 3D vaquero, built from code (no imported model) and rendered into a transparent SubViewport that the 2D game draws as a sprite.
# Skeleton = a hierarchy of Node3D joints; the hula pose is procedural (pose()).
const VW := 280
const VH := 380
var vp: SubViewport
var cam: Camera3D
var root: Node3D
var j := {}          # joints by name
var mats := {}
var hoop_mat: StandardMaterial3D
var hoop_node: MeshInstance3D
var hoop_bone: Node3D          # the hoop rides this bone, so the mesh can live in the file like the rest
var hoop_glb: MeshInstance3D   # the file's hoop, which takes the code's fade
var hat_mats: Array = []
var yaw := -0.18
var back := false   # the boss fight: the hero faces away from the camera (turned half a turn)
var look := Vector2.ZERO

func _ready() -> void:
	vp = SubViewport.new()
	vp.size = Vector2i(VW, VH)
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.world_3d = World3D.new()   # explicit, so the portrait camera can share it
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	_world(); _rig(); _build(); _layer(j.hat, 2); _load_rig(); _load_outfit(); _med_hair(); _portrait(); _load_expr()

func tex() -> Texture2D: return vp.get_texture()

# ---------- world ----------
func _world() -> void:
	cam = Camera3D.new(); cam.fov = 26.0; vp.add_child(cam); cam.look_at_from_position(Vector3(0, 2.5, 5.6), Vector3(0, 0.82, 0))
	var sun := DirectionalLight3D.new(); sun.light_energy = 1.25; sun.rotation_degrees = Vector3(-38, 32, 0); sun.shadow_enabled = false; vp.add_child(sun)
	var fill := DirectionalLight3D.new(); fill.light_energy = 0.42; fill.light_color = Color("ffdcb4"); fill.rotation_degrees = Vector3(-10, -140, 0); vp.add_child(fill)
	var env := Environment.new(); env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("ccd2e0"); env.ambient_light_energy = 0.48
	var we := WorldEnvironment.new(); we.environment = env; vp.add_child(we)

# ---------- materials / helpers ----------
func mat(col: Color, rough := 0.7, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = rough; m.metallic = metal; return m

var _skip_mesh := false   # when true, put() creates a zero-geometry placeholder node (keeps joint/name compatibility without wasting RAM/tris on hidden legacy parts)
func put(parent: Node3D, mesh: Mesh, m: Material, pos := Vector3.ZERO, scl := Vector3.ONE, rot := Vector3.ZERO) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	if _skip_mesh:
		n.visible = false; n.layers = 0
	else:
		n.mesh = mesh; n.material_override = m
	n.position = pos; n.scale = scl; n.rotation = rot
	n.name = "%s_%d" % [parent.name, parent.get_child_count()]   # stable id: the same code path names the same part the same way, so the Blender round-trip can match it
	# the rebuilt face: the separate skin blobs are kept in the tree (the expression code drives their bones) but not drawn
	for bp in HIDDEN_BLOBS:
		if parent.name.begins_with(bp): n.visible = false
	parent.add_child(n); return n

# skin blobs hidden in the rebuilt face (bones stay, so the expression code still moves them; only the drawn lumps go)
const HIDDEN_BLOBS := ["cheek_", "puff_", "mass_", "chin", "bunch", "dimple", "vein_"]

# ---------- the skeleton ----------
# The rig is declared once, here: [name, parent, rest position, rest rotation]. _rig() builds every bone from this list
# before a single mesh is added, so a bone's parent, its rest pose and its length live in exactly one place and every mesh
# then hangs off a bone. Nothing about the shape is declared here, and the choreography never names a mesh.
# Poses are deltas from this rest (see _muscle): the bones carry the pose, the muscles trail it.
# The two sides and the fingers are mirrored, so the list is built instead of written out twice.
func _declare_bones() -> Array:
	var out: Array = [
		["root", "", Vector3.ZERO],
		["pelvis", "root", Vector3(0, 0.82, 0)],
		["spine", "pelvis", Vector3(0, 0.07, 0)],
		["spine2", "spine", Vector3(0, 0.15, 0)],           # mid-spine: the back curves through three joints instead of two
		["chest", "spine2", Vector3(0, 0.15, 0)],           # upper body twists on this, above the waist joint
		["neck", "chest", Vector3(0, 0.2, 0)],
		["neck2", "neck", Vector3(0, 0.1, 0)],              # upper neck: the head turns on this, the neck bends in two places
		["head", "neck2", Vector3(0, 0.1 + HEAD_LIFT, HEAD_FWD)],   # v23: the head sits forward over the neck (the longer skull put its back 7 cm behind the shoulders)
		["jaw", "head", Vector3(0, -0.05, -0.045)],         # the jaw hinge: the mouth opens by turning this bone, not by moving the lips
		["hat", "head", Vector3(0, 0.07, -0.012)],
	]
	for s in [-1, 1]:
		var side := "l" if s < 0 else "r"
		out.append_array([
			["hip_" + side, "pelvis", Vector3(0.1 * s, -0.04, 0)],
			["thigh_" + side, "hip_" + side, Vector3.ZERO],          # thigh twist: knees and toes turn out / in
			["knee_" + side, "thigh_" + side, Vector3(0, -0.36, 0)],
			["shin_" + side, "knee_" + side, Vector3.ZERO],          # shin twist
			["ankle_" + side, "shin_" + side, Vector3(0, -0.34, 0)],
			["foot_" + side, "ankle_" + side, Vector3(0, -0.06, -0.04)],   # pivots on the heel: toe taps and flicks
			["toe_" + side, "foot_" + side, Vector3(0, 0.01, 0.13)],       # ball of the foot: heel lifts, toe taps
			["clav_" + side, "chest", Vector3(0.08 * s, 0.12, 0)],   # collarbone: shrugs and rolls the shoulder
			["shoulder_" + side, "clav_" + side, Vector3(0.14 * s, 0, 0)],
			["uarm_" + side, "shoulder_" + side, Vector3.ZERO],      # upper-arm twist
			["elbow_" + side, "uarm_" + side, Vector3(0, -0.3, 0)],
			["fore_" + side, "elbow_" + side, Vector3.ZERO],         # forearm twist (palm turns)
			["hand_" + side, "fore_" + side, Vector3(0, -0.3, 0)],   # wrist
			["thumb_" + side, "hand_" + side, Vector3(0.03 * s, -0.02, 0.01), Vector3(0, 0, 0.7 * s)],   # the thumb roots low on the palm, near the wrist
			["thtip_" + side, "thumb_" + side, Vector3(0, -0.036, 0)],      # the thumb's middle joint: the tip curls to lie along what it grips
			["hair_" + side, "head", Vector3(0.068 * s, 0.03, -0.055), Vector3(0, 0, 0.08 * s)],   # pivots at the top so the lock can swing
			# eyes: a real ball that turns inside two lids, so the iris can never slide off the eye
			["white_" + side, "head", Vector3(0.04 * s, EYE_Y, EYE_Z)],
			["iris_" + side, "white_" + side, Vector3.ZERO],
			["pupil_" + side, "iris_" + side, Vector3.ZERO],
			["lidu_" + side, "head", Vector3(0.04 * s, EYE_Y, EYE_Z)],     # upper lid
			["lidl_" + side, "head", Vector3(0.04 * s, EYE_Y, EYE_Z)],     # lower lid
			["brow_" + side, "head", Vector3(0.043 * s, 0.062, _skin_z(0.043 * s, 0.062) + 0.003)],     # brow ridge: raise and tilt live on this bone; the three brow pieces are local detail
		])
		for f in 4:            # four fingers, two joints each
			out.append(["fg%d_%s" % [f, side], "hand_" + side, Vector3(-0.03 + f * 0.02, -0.075, 0)])
			out.append(["fh%d_%s" % [f, side], "fg%d_%s" % [f, side], Vector3(0, -0.048, 0)])
	return out

var rig := {}                 # name -> {parent, rest, rot}: what _declare_bones() asked for
func _rig() -> void:
	for e in _declare_bones():
		var n := String(e[0]); var p := String(e[1])
		var nd := Node3D.new(); nd.name = n; nd.position = e[2]
		if e.size() > 3: nd.rotation = e[3]
		if p == "": root = nd; vp.add_child(nd)
		else: (j[p] as Node3D).add_child(nd)
		j[n] = nd
		rig[n] = {"parent": p, "rest": nd.position, "rot": nd.rotation}

# the bone a mesh hangs off, by name. The rig is the only thing that knows where a bone sits.
func b(name: String) -> Node3D:
	var n: Node3D = j.get(name)
	if n == null: push_error("rig: no bone named " + name)
	return n

# a face control bone: a plain Node3D the face code poses instead of posing the mesh directly. The mesh sits at local
# zero under it, so the same transform math the code already used now drives a bone - and the whole face rig is a set
# of named nodes that shows up in Blender and can be edited there.
func _fb(nm: String, parent: Node3D, pos: Vector3, rot := Vector3.ZERO) -> Node3D:
	var nd := Node3D.new(); nd.name = nm; nd.position = pos; nd.rotation = rot; parent.add_child(nd); j[nm] = nd
	rig[nm] = {"parent": parent.name, "rest": pos, "rot": rot}
	return nd

func capsule(r: float, h: float) -> CapsuleMesh:
	var c := CapsuleMesh.new(); c.radius = r; c.height = h; c.radial_segments = 24; c.rings = 8; return c
func sphere(r: float, sx := 1.0, sy := 1.0, sz := 1.0, seg := 28, rings := 14) -> SphereMesh:
	var s := SphereMesh.new(); s.radius = r; s.height = r * 2.0; s.radial_segments = seg; s.rings = rings; return s

# A rounded slab (a superellipsoid): rx, ry the outline half-sizes, rz the half-thickness; e_out < 1 squares the outline,
# e_th < 1 flattens the faces and rounds the edges. taper narrows +y (the wrist end) by that fraction. Used for the palm.
func slab(rx: float, ry: float, rz: float, e_out := 0.45, e_th := 0.6, taper := 0.0, seg := 32, rings := 12) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_smooth_group(0)
	var P := func(u: float, v: float) -> Vector3:
		var cu := signf(cos(u)) * pow(absf(cos(u)), e_th); var su := signf(sin(u)) * pow(absf(sin(u)), e_th)
		var cv := signf(cos(v)) * pow(absf(cos(v)), e_out); var sv := signf(sin(v)) * pow(absf(sin(v)), e_out)
		var y := ry * cu * sv
		return Vector3(rx * cu * cv * (1.0 - taper * clampf(y / ry, 0.0, 1.0)), y, rz * su)
	for i in rings:
		var u0 := -PI / 2 + PI * i / rings; var u1 := -PI / 2 + PI * (i + 1) / rings
		for k in seg:
			var v0 := TAU * k / seg; var v1 := TAU * (k + 1) / seg
			var a: Vector3 = P.call(u0, v0); var b: Vector3 = P.call(u0, v1); var c: Vector3 = P.call(u1, v1); var dd: Vector3 = P.call(u1, v0)
			for q in [a, c, b, a, dd, c]: st.add_vertex(q)
	st.generate_normals(); return st.commit()

# surface of revolution from [radius, y] points
func lathe(prof: Array, seg := 40, smooth := true) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if smooth: st.set_smooth_group(0)
	for i in prof.size() - 1:
		var a: Vector2 = prof[i]; var b: Vector2 = prof[i + 1]
		for k in seg:
			var t0 := TAU * k / seg; var t1 := TAU * (k + 1) / seg
			var p00 := Vector3(cos(t0) * a.x, a.y, sin(t0) * a.x); var p10 := Vector3(cos(t1) * a.x, a.y, sin(t1) * a.x)
			var p01 := Vector3(cos(t0) * b.x, b.y, sin(t0) * b.x); var p11 := Vector3(cos(t1) * b.x, b.y, sin(t1) * b.x)
			var u0 := float(k) / seg; var u1 := float(k + 1) / seg; var v0 := float(i) / (prof.size() - 1); var v1 := float(i + 1) / (prof.size() - 1)
			for tri in [[p00, p01, p11, Vector2(u0, v0), Vector2(u0, v1), Vector2(u1, v1)], [p00, p11, p10, Vector2(u0, v0), Vector2(u1, v1), Vector2(u1, v0)]]:
				for q in 3:
					st.set_uv(tri[3 + q]); st.add_vertex(tri[q])
	st.generate_normals()
	return st.commit()

func stripe_tex(c1: Color, c2: Color, n := 16) -> ImageTexture:
	var img := Image.create(128, 32, false, Image.FORMAT_RGBA8)
	for x in 128:
		var col := c1 if int(float(x) / 128.0 * n) % 2 == 0 else c2
		for y in 32: img.set_pixel(x, y, col)
	var t := ImageTexture.create_from_image(img); return t

# charro jacket cloth: red wool with gold vines
func jacket_tex() -> ImageTexture:
	var W := 256; var H := 256
	var img := Image.create(W, H, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new(); rng.seed = 7
	for y in H:
		for x in W:
			var n := 0.04 * sin(x * 1.7 + y * 0.9) * sin(y * 1.3 - x * 0.4)
			img.set_pixel(x, y, Color(0.62 + n, 0.07 + n * 0.3, 0.1 + n * 0.3))
	var gold := Color("e7b84a")
	for side in [0.2, 0.3, 0.7, 0.8]:
		for y in H:
			var cx := int((side + 0.04 * sin(y * 0.09)) * W)
			for dx in range(-2, 3): img.set_pixel(clampi(cx + dx, 0, W - 1), y, gold)
			if y % 20 == 0:
				for k in range(-7, 8):
					var lx := clampi(cx + k * (1 if side < 0.5 else -1) + 9, 0, W - 1)
					var ly := clampi(y - abs(k) / 2, 0, H - 1)
					img.set_pixel(lx, ly, gold)
	return ImageTexture.create_from_image(img)

# ---------- the model ----------
func _build() -> void:
	# the skeleton is already standing (see _rig): this only hangs meshes off it
	var skin := mat(Color("a9714b"), 0.55); skin.albedo_texture = _skin_tex(); skin.uv1_scale = Vector3(2.2, 2.2, 1.0)
	var cloth := mat(Color.WHITE, 0.85); cloth.albedo_texture = jacket_tex()
	var red := mat(Color("a3121c"), 0.85)
	var red_nc := mat(Color("a3121c"), 0.85); red_nc.cull_mode = BaseMaterial3D.CULL_DISABLED
	var gold := mat(Color("e7b84a"), 0.35, 0.8)
	var silver := mat(Color("d8dde6"), 0.25, 0.9)
	var leather := mat(Color("8a5a2b"), 0.6)
	var boot := mat(Color("1b1412"), 0.35, 0.15)
	var black := mat(Color("120c09"), 0.72)
	var white := mat(Color("f4efe6"), 0.6)
	var felt := mat(Color("efe3c3"), 0.9)
	mats = {"felt": felt, "skin": skin}
	# pelvis & legs
	var skip_legacy := OUTFIT and ResourceLoader.exists(OUTFIT_GLB)
	var pel := b("pelvis")
	_skip_mesh = skip_legacy
	if not skip_legacy:
		put(pel, capsule(0.12, 0.34), red, Vector3(0, 0.02, 0), Vector3(1.25, 0.5, 0.9), Vector3(0, 0, PI / 2))
		for s in [-1, 1]:
			var side := "l" if s < 0 else "r"
			var hip := b("hip_" + side)
			var thigh := b("thigh_" + side)          # thigh twist: knees and toes turn out / in
			put(thigh, lathe([Vector2(0.095, 0.05), Vector2(0.104, -0.02), Vector2(0.101, -0.1), Vector2(0.09, -0.21), Vector2(0.079, -0.31), Vector2(0.076, -0.37)], 32), red_nc)
			put(hip, sphere(0.097), red)
			var knee := b("knee_" + side)
			put(knee, sphere(0.08), red)
			var shin := b("shin_" + side)          # shin twist
			put(shin, lathe([Vector2(0.076, 0.02), Vector2(0.084, -0.05), Vector2(0.086, -0.11), Vector2(0.074, -0.2), Vector2(0.06, -0.29), Vector2(0.056, -0.34)], 32), red_nc)
			var ank := b("ankle_" + side)
			put(ank, capsule(0.075, 0.2), boot, Vector3(0, 0.03, 0))
			var foot := b("foot_" + side)       # pivots on the heel: toe taps and flicks
			put(foot, capsule(0.065, 0.14), boot, Vector3(0, 0.01, 0.07), Vector3(1, 1, 1.2), Vector3(PI / 2, 0, 0))
			var toe := b("toe_" + side)       # ball of the foot: heel lifts, toe taps
			put(toe, capsule(0.06, 0.12), boot, Vector3(0, 0, 0.05), Vector3(1, 1, 1.1), Vector3(PI / 2, 0, 0))
			put(toe, sphere(0.04), gold, Vector3(0, 0.02, 0.1))
			# gold trouser stripe
			put(thigh, BoxMesh.new(), gold, Vector3(0.088 * s, -0.19, 0), Vector3(0.008, 0.34, 0.02), Vector3(0, 0, -s * 0.045))
	# torso / jacket
	var spine := b("spine")
	if not skip_legacy:
		put(spine, capsule(0.18, 0.52), cloth, Vector3(0, 0.22, 0), Vector3(1.0, 1.0, 0.75))
	var spine2 := b("spine2")      # mid-spine: the back curves through three joints instead of two
	var chest := b("chest")        # upper body twists on this, above the waist joint
	if not skip_legacy:
		put(chest, capsule(0.2, 0.3), cloth, Vector3(0, 0.03, 0), Vector3(1.08, 0.8, 0.72))
		# collar & buttons
		put(chest, TorusMesh.new(), gold, Vector3(0, 0.2, 0), Vector3(0.1, 0.1, 0.1))
		# NOTE: the buttons, belt and buckle must stay the first meshes on the spine after the jacket: the suit file's spine_2..8 are matched to
		# these by name (spine_<child count>), so a put(spine, ...) placed before them shifts the names and hides the belt (it did, 12-05 to 12-10).
		for k in 4: put(spine, sphere(0.013), silver, Vector3(0, 0.4 - k * 0.07, 0.13))
		# belt + buckle
		var belt := put(spine, CylinderMesh.new(), leather, Vector3(0, 0.02, 0), Vector3(0.175, 0.045, 0.125))
		belt.mesh = (belt.mesh as CylinderMesh); (belt.mesh as CylinderMesh).radial_segments = 32
		put(spine, BoxMesh.new(), silver, Vector3(0, 0.02, 0.122), Vector3(0.07, 0.06, 0.02))
		put(spine, BoxMesh.new(), gold, Vector3(0, 0.02, 0.134), Vector3(0.04, 0.035, 0.012))
	_skip_mesh = false
	# thrust prop: a 12 in cylinder, 4 in across, held level at the chest. It spawns in when the thrust move starts (_thrust_prop_update)
	# and is hidden in every other move. It is tilted 45 degrees up and out from the chest front so its length shows from the front view:
	# the back end sits at chest z 0.16, y 0; the centre is half the 0.1524 m length along the 45-degree direction. CylinderMesh is 2 m tall and 1 m across by default, so the scale is half the length and the radius.
	_thrust_prop = put(spine, capsule(0.5, 2.0), skin, Vector3(0, 0.02, 0.268), THRUST_PROP_FULL, Vector3(PI * 0.25, 0, 0))   # capsule: rounded ends, 2 m overall height, skin colour. Parented to the spine, the belt's bone, so it moves with the hips. Centre at spine y 0.02 m (world about 0.87 m, just above the belt)
	_thrust_prop.visible = false
	# the squirt: a thin white stream from the tip, after the big held thrust. Parented to the spine (not the scaled prop) so its size is its own
	_drop_mat = mat(Color(0.97, 0.96, 0.91), 0.12)      # wet: creamy off-white, glossy
	_drop_mat.metallic_specular = 0.9
	_squirt = put(spine, capsule(0.5, 2.0), _drop_mat, Vector3.ZERO, Vector3(0.05, 0.001, 0.05), Vector3(PI * 0.25, 0, 0))
	_squirt.visible = false
	# the spray: a pool of white drops. They launch from the tip while the squirt runs, then gravity takes them down out of frame
	for k in DROP_POOL:
		var dn := put(spine, sphere(0.035, 1.0, 1.0, 1.0, 12, 6), _drop_mat, Vector3.ZERO)
		dn.top_level = true; dn.visible = false
		_drops.append(dn)
		_drop_vel.append(Vector3.ZERO); _drop_life.append(99.0); _drop_size.append(1.0)
	# head
	var neck := b("neck")
	if not skip_legacy:
		put(neck, CylinderMesh.new(), skin, Vector3(0, 0.05, -0.012), Vector3(0.100, 0.11, 0.100))   # v18 neck: slimmer (0.115->0.100) and set back 1.2 cm, behind the jaw as in the reference   # shorter and slimmer: its top ends inside the head, so no ring shows at the jaw      # the neck: runs from inside the collar up under the jaw
		put(neck, sphere(0.085), skin, Vector3(0, -0.02, 0.0), Vector3(1.0, 0.6, 0.85))      # wide base: neck flares into the shoulders
	var neck2 := b("neck2")       # upper neck: the head turns on this, the neck bends in two places
	var head := b("head"); head.scale = Vector3(1.22, 1.22, 1.22)
	var skin_head: StandardMaterial3D = skin.duplicate(); skin_head.vertex_color_use_as_albedo = true
	if ResourceLoader.exists(FACE_TEX % "face_albedo"):      # painted skin over the head's own UVs (tools/hero_outfit/face.py)
		skin_head.uv1_scale = Vector3.ONE; skin_head.albedo_texture = load(FACE_TEX % "face_albedo"); skin_head.albedo_color = Color("c4824f")
		skin_head.normal_enabled = true; skin_head.normal_texture = load(FACE_TEX % "face_normal"); skin_head.normal_scale = 1.0
		skin_head.roughness = 1.0; skin_head.roughness_texture = load(FACE_TEX % "face_rough"); skin_head.metallic_specular = 0.42
		skin_head.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP      # light wraps round soft skin: no flat dark side of the nose or underside
		_neck_mat = skin.duplicate(); _neck_mat.vertex_color_use_as_albedo = true; _neck_mat.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP
	fr.head = put(head, _head_mesh(skin), skin_head)
	_skip_mesh = HEAD_FROM_CODE
	fr.jaw = put(b("jaw"), null if HEAD_FROM_CODE else sphere(0.058), skin, Vector3(0, -0.06, 0.016) - JAW_P, Vector3(0.86, 0.72, 0.88))       # jaw, on the jaw bone
	fr.jaw.visible = false       # rebuilt face: the jaw is not a separate sphere any more; the head skin carries the lower face
	_skip_mesh = false
	_face(head, skin, white, black)
	# ears: real geometry, not skin displacement (a displaced skin reads as a painted pattern under light). Each ear is a
	# continuous rim that stands off the skull, a smaller ridge just inside it, and a solid lobe
	for ear_side in [-1.0, 1.0]: _ear(head, skin, ear_side)
	# ears: built into the skin (rim, concha, lobe) in _face_pt, so there are no separate ear parts here
	# hair: a shell that hugs the skull - high above the brows at the front, down over the nape at the back - with a long
	# flat lock falling behind each side. The old pair of rounded blobs beside the head read as ears; this reads as hair.
	var black_nc := mat(Color("120c09"), 0.78); black_nc.cull_mode = BaseMaterial3D.CULL_DISABLED
	if HAIR_ON: put(head, _hair_cap(HEAD_A + 0.006, HEAD_B + 0.004, HEAD_C + 0.006, 0.088, -0.012, -0.10), black_nc)   # hair follows the current skull, not the old width
	for s in ([-1, 1] if HAIR_ON else []):
		var lock := b("hair_" + ("l" if s < 0 else "r"))      # pivots at the top so the lock can swing
		put(lock, lathe([Vector2(0.010, 0.04), Vector2(0.030, 0.0), Vector2(0.040, -0.08), Vector2(0.042, -0.16), Vector2(0.036, -0.24), Vector2(0.024, -0.31), Vector2(0.010, -0.36), Vector2(0.001, -0.385)], 24), black_nc, Vector3.ZERO, Vector3(0.88, 1.0, 1.15))
	# sombrero
	var hat := b("hat")
	var hm := mat(Color("efe3c3"), 0.9); hm.cull_mode = BaseMaterial3D.CULL_DISABLED
	var band := mat(Color("b3121f"), 0.6); band.cull_mode = BaseMaterial3D.CULL_DISABLED
	var hm2 := mat(Color("f3d27a"), 0.3, 0.6); hm2.cull_mode = BaseMaterial3D.CULL_DISABLED
	hat_mats = [hm, band, hm2]
	if not skip_legacy:
		var brim := lathe([Vector2(0.09, 0.0), Vector2(0.20, -0.005), Vector2(0.30, 0.0), Vector2(0.40, 0.03), Vector2(0.43, 0.065), Vector2(0.425, 0.07), Vector2(0.395, 0.04), Vector2(0.30, 0.012), Vector2(0.20, 0.005), Vector2(0.09, 0.012)])
		var crown := lathe([Vector2(0.1, 0.0), Vector2(0.098, 0.06), Vector2(0.088, 0.13), Vector2(0.074, 0.178), Vector2(0.05, 0.198), Vector2(0.0, 0.205)])
		put(hat, brim, hm, Vector3.ZERO, Vector3(0.68, 1.0, 0.68)); put(hat, crown, hm, Vector3.ZERO, Vector3(0.88, 1.0, 0.88))
		put(hat, lathe([Vector2(0.1, 0.012), Vector2(0.1005, 0.05), Vector2(0.1, 0.05)]), band, Vector3.ZERO, Vector3(0.9, 1, 0.9))
		put(hat, TorusMesh.new(), hm2, Vector3(0, 0.032, 0), Vector3(0.089, 0.1, 0.089)); (hat.get_child(hat.get_child_count() - 1).mesh as TorusMesh).inner_radius = 0.96; (hat.get_child(hat.get_child_count() - 1).mesh as TorusMesh).outer_radius = 1.0
		put(hat, TorusMesh.new(), hm2, Vector3(0, 0.055, 0), Vector3(0.286, 0.43, 0.286)).mesh = _thin_torus()
	# arms (raised, waving)
	for s in [-1, 1]:
		var side := "l" if s < 0 else "r"
		var clav := b("clav_" + side)       # collarbone: shrugs and rolls the shoulder
		var sh := b("shoulder_" + side)
		var ua := b("uarm_" + side)             # upper-arm twist
		var el := b("elbow_" + side)
		var fo_ := b("fore_" + side)             # forearm twist (palm turns)
		var hd := b("hand_" + side)      # wrist
		for f in 4:            # four fingers, two joints each
			var f1 := b("fg%d_%s" % [f, side])
			f1.rotation = Vector3(0, 0, (f - 1.5) * 0.12)
			var f2 := b("fh%d_%s" % [f, side])
			if not skip_legacy:
				put(f1, capsule(0.012, 0.045 + (0.008 if f == 1 or f == 2 else 0.0)), skin, Vector3(0, -0.024, 0))
				put(f2, capsule(0.011, 0.04), skin, Vector3(0, -0.02, 0))
		var tb := b("thumb_" + side)   # thumb
		tb.rotation = Vector3(0, 0, 0.7 * s)
		if not skip_legacy:
			put(sh, sphere(0.075), cloth)
			put(sh, sphere(0.085), cloth, Vector3(0.012 * s, 0.01, 0.0), Vector3(1.0, 1.05, 1.1))                       # deltoid cap
			put(chest, sphere(0.1), cloth, Vector3(0.095 * s, 0.185, -0.005), Vector3(1.5, 0.55, 0.95), Vector3(0, 0, -0.32 * s))   # trapezius slope from neck to shoulder
			put(ua, capsule(0.062, 0.34), cloth, Vector3(0, -0.15, 0))
			put(el, sphere(0.058), cloth)
			put(fo_, capsule(0.052, 0.3), cloth, Vector3(0, -0.13, 0))
			put(fo_, CylinderMesh.new(), white, Vector3(0, -0.27, 0), Vector3(0.062, 0.04, 0.062))
			put(fo_, CylinderMesh.new(), gold, Vector3(0, -0.245, 0), Vector3(0.066, 0.012, 0.066))
			# a flat palm (about 9.2 wide, 9.2 long, 3.2 thick, a rounded rectangle), a knuckle ridge the fingers grow from, and the thumb's mound
			put(hd, slab(0.046, 0.046, 0.016, 0.45, 0.6, 0.25), skin, Vector3(0, -0.04, 0.002))      # a rounded rectangle, narrower at the wrist
			put(hd, capsule(0.015, 0.09), skin, Vector3(0, -0.072, 0), Vector3.ONE, Vector3(0, 0, PI / 2))
			put(hd, sphere(1.0), skin, Vector3(0.022 * s, -0.03, 0.007), Vector3(0.02, 0.03, 0.014))
			_web[side] = put(hd, sphere(1.0), skin)      # the web between the thumb and the index knuckle: stretched every frame by _hand_web
			put(tb, capsule(0.0125, 0.045), skin, Vector3(0, -0.02, 0))      # two segments, long enough to reach past the palm: the thumb opposes the fingers
			put(b("thtip_" + side), capsule(0.0118, 0.036), skin, Vector3(0, -0.016, 0))
	# hoop
	hoop_mat = mat(Color.WHITE, 0.35, 0.05)
	hoop_mat.albedo_texture = stripe_tex(Color("1e8449"), Color("58d68d"))
	hoop_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA       # faded by gk so it never pops when a gesture takes over
	hoop_bone = _fb("hoop", root, Vector3(0, 0.76, 0))
	if HOOP or not skip_legacy:
		var tm := TorusMesh.new(); tm.inner_radius = 0.54; tm.outer_radius = 0.63; tm.rings = 48; tm.ring_segments = 16
		hoop_node = put(hoop_bone, tm, hoop_mat, Vector3.ZERO)
	else:
		_skip_mesh = true
		hoop_node = put(hoop_bone, null, hoop_mat, Vector3.ZERO)
		_skip_mesh = false
	if not skip_legacy: _apply_glb()

# Option B: the geometry can come from a .glb authored in Blender. The code still builds the rig and every part
# (so all the posing, springs and face logic keep working), then each part's mesh is swapped for the one with the
# same name in character.glb. Parts the Blender file does not name are left procedural, so a partial edit is safe.
const GLB_PATH := "res://art/character.glb"
var glb_parts := 0            # how many part meshes came from the .glb (0 = procedural build)
func _apply_glb() -> void:
	if FileAccess.file_exists(RIG_GLB): return   # the whole rig comes from the file instead
	if not FileAccess.file_exists(GLB_PATH): return
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	if doc.append_from_file(GLB_PATH, st) != OK: return
	var src := doc.generate_scene(st)
	if src == null: return
	var by := {}
	var stack: Array = [src]
	while not stack.is_empty():
		var nd: Node = stack.pop_back()
		if nd is MeshInstance3D and (nd as MeshInstance3D).mesh != null: by[String(nd.name)] = (nd as MeshInstance3D).mesh
		for c in nd.get_children(): stack.append(c)
	var walk: Array = [root]
	while not walk.is_empty():
		var nd: Node = walk.pop_back()
		if nd is MeshInstance3D and by.has(String(nd.name)) and not (HANDS_FROM_CODE and _hand_part(String(nd.get_parent().name) + "_")):
			(nd as MeshInstance3D).mesh = by[String(nd.name)]
			glb_parts += 1
		for c in nd.get_children(): walk.append(c)
	src.free()
	print("hero3d: %d part meshes from %s" % [glb_parts, GLB_PATH])

# ---------- the rig comes from the file ----------
# When character_skinned.glb is present the character is drawn from it: its skeleton is driven by the same control rig
# the pose code already moves, so the mesh AND the rig can be authored in Blender and the game picks them up. The parts
# the code rebuilds or moves every frame (the hoop, the lip and mustache tubes) stay procedural and keep drawing from
# the control rig, because a loaded skinned mesh is static geometry.
const RIG_GLB := "res://art/character_skinned.glb"
const RIG_REF := "res://data/character_rig.json"   # the joint transforms the .glb was exported from
var rig_scene: Node3D
var rig_skel: Skeleton3D
var rig_bone := {}            # bone name -> skeleton bone index
var rig_mesh := {}            # control mesh -> the glb mesh that replaces it
var rig_c := {}               # bone name -> rest frame mapping (bone rest into the joint's rest)
var rig_cinv := {}            # bone name -> inverse of rig_c
var rig_hat_mats: Array = []  # the file's hat materials: the wardrobe recolours these on top of Blender's base
var rig_pre := {}             # bone name -> parent's rig_c inverse
var rig_parts := 0
# Teeth are switched off until they are remade: the current rows read as loose white blocks in a grin rather than
# as teeth. TEETH = false hides the file's rows and the procedural fallback both (the mouth stays a dark cavity).
# Flip it to true once the new set is in the master - nothing else needs to change.
const TEETH := false
const HOOP := false   # the hula hoop is hidden; flip to true to bring it back
# the teeth in the master: two rows bone-parented to head (upper) and jaw (lower), each with a "hide" blend shape
var rig_teeth_u: MeshInstance3D = null
var rig_teeth_l: MeshInstance3D = null

func _load_rig() -> void:
	if OUTFIT and HEAD_FROM_CODE and not HOOP and ResourceLoader.exists(OUTFIT_GLB):
		# All visible geometry comes from hero_outfit.glb + code head/face; skip loading the 10.9 MB 160-bone character_skinned.glb
		rig_scene = Node3D.new(); rig_scene.name = "RigRoot"
		root.get_parent().add_child(rig_scene)
		var hide0: Array = [root]
		while not hide0.is_empty():
			var nd0: Node = hide0.pop_back()
			if nd0 is MeshInstance3D and not _code_part(nd0): (nd0 as MeshInstance3D).layers = 0
			for c in nd0.get_children(): hide0.append(c)
		if _thrust_prop != null: _thrust_prop.layers = 1
		if _squirt != null: _squirt.layers = 1
		for dn in _drops: (dn as MeshInstance3D).layers = 1
		print("hero3d: outfit-only rig (skipped %s)" % RIG_GLB)
		return
	if FileAccess.file_exists(RIG_GLB):
		var doc := GLTFDocument.new(); var st := GLTFState.new()
		if doc.append_from_file(RIG_GLB, st) != OK: return
		rig_scene = doc.generate_scene(st)
	elif ResourceLoader.exists(RIG_GLB):
		# exported builds (the phone) pack only the imported scene, never the raw .glb: without this branch the
		# phone silently fell back to the old procedural face (code brows, tube lips, white tooth rods)
		var ps := load(RIG_GLB) as PackedScene
		if ps != null: rig_scene = ps.instantiate()
	if rig_scene == null: return
	root.get_parent().add_child(rig_scene)
	var by := {}
	var stack: Array = [rig_scene]
	while not stack.is_empty():
		var nd: Node = stack.pop_back()
		if nd is Skeleton3D:
			rig_skel = nd
			for i in rig_skel.get_bone_count(): rig_bone[rig_skel.get_bone_name(i)] = i
		elif nd is MeshInstance3D: by[String(nd.name)] = nd
		for c in nd.get_children(): stack.append(c)
	if rig_skel == null:   # no skeleton -> same story: nothing to drive, free the glb scene
		rig_scene.queue_free(); rig_scene = null
		return
	# The file is exported from a settled expression, so the rig it was built from is that pose, not the build-time
	# rest. The export writes those joint transforms to character_rig.json, and the game reads them here - no guessing.
	if not FileAccess.file_exists(RIG_REF):   # no ref -> the glb cannot be driven: free it, the procedural build stays alone
		rig_scene.queue_free(); rig_scene = null
		return
	var jf := FileAccess.open(RIG_REF, FileAccess.READ)
	var refd = JSON.parse_string(jf.get_as_text()); jf.close()
	var rest := {}
	if refd is Dictionary:
		for name in refd:
			var a: Array = refd[name]
			rest[name] = Transform3D(Basis(Vector3(a[0], a[1], a[2]), Vector3(a[3], a[4], a[5]), Vector3(a[6], a[7], a[8])), Vector3(a[9], a[10], a[11]))
	for name in rig_bone:
		if not rest.has(name): continue
		var i: int = rig_bone[name]
		var rj: Transform3D = rest[name]
		var c: Transform3D = rj.affine_inverse() * rig_skel.get_bone_global_rest(i)
		rig_c[name] = c
		rig_cinv[name] = c.affine_inverse()
		var pb := rig_skel.get_bone_parent(i)
		if pb >= 0 and rig_cinv.has(rig_skel.get_bone_name(pb)): rig_pre[name] = rig_cinv[rig_skel.get_bone_name(pb)]
	var walk: Array = [root]
	while not walk.is_empty():
		var nd: Node = walk.pop_back()
		if nd is MeshInstance3D:
			var cm := nd as MeshInstance3D
			var g := by.get(String(cm.name)) as MeshInstance3D
			if _code_part(cm):   # code head: keep the procedural skull, face skin, ears and eyes (the file's eye copies are hidden)
				if g != null and String(cm.get_parent().name) != "head": g.layers = 0
				g = null
			if g != null:
				if cm == hoop_node:
					hoop_glb = g                 # the file's hoop takes the code's fade instead of drawing the control mesh
					cm.layers = 0
					# the file's own hoop material becomes the live one: the wardrobe recolour and the spin
					# scroll write here, so Blender's texture shows until the wardrobe changes it
					if g.mesh.get_surface_count() > 0 and g.mesh.surface_get_material(0) is StandardMaterial3D:
						hoop_mat = (g.mesh.surface_get_material(0) as StandardMaterial3D).duplicate()
						hoop_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA   # faded by gk so it never pops
						g.set_surface_override_material(0, hoop_mat)
				else:
					g.layers = cm.layers         # the glb mesh inherits the control mesh's render layer (e.g. the hat)
					# the file carries the materials too: Blender's albedo textures and colours are the source of
					# truth, and no override is set here. The runtime recolours that Blender cannot author (the
					# wardrobe's hat colour, the hoop's stripe scroll) mutate the imported materials instead.
					if String(cm.name).begins_with("hat_"):
						for si in g.mesh.get_surface_count():
							var hsm: Material = g.mesh.surface_get_material(si)
							if hsm != null and not rig_hat_mats.has(hsm): rig_hat_mats.append(hsm)
					cm.layers = 0                # ...and the control mesh stops drawing
					rig_mesh[cm] = g
					rig_parts += 1
		for c in nd.get_children(): walk.append(c)
	# The file is the sole geometry source now: hide every control mesh, so a part the file merged into one of its
	# meshes (the cheeks, puffs, folds fused into the face) does not also draw as its old procedural shell.
	var hide: Array = [root]
	while not hide.is_empty():
		var nd2: Node = hide.pop_back()
		var keep_code := _code_part(nd2)
		if nd2 is MeshInstance3D and not keep_code: (nd2 as MeshInstance3D).layers = 0
		for c in nd2.get_children(): hide.append(c)
	if HANDS_FROM_CODE:      # the file's ball hands are replaced by the code's flat hands
		for nm in by:
			if _hand_part(String(nm)): (by[nm] as MeshInstance3D).layers = 0
	if _thrust_prop != null: _thrust_prop.layers = 1   # a prop, not body: the rig pass above hides every procedural mesh, so draw it again
	if _squirt != null: _squirt.layers = 1
	for dn in _drops: (dn as MeshInstance3D).layers = 1
	# the file's two tooth rows, bone-parented to head (upper) and jaw (lower)
	rig_teeth_u = by.get("teeth_u") as MeshInstance3D
	rig_teeth_l = by.get("teeth_l") as MeshInstance3D
	# while TEETH is off the rows stay in the file (so the remade set has something to match) but draw nothing:
	# their meshes go to layer 0 and the references are dropped, which also skips the per-frame hide-blendshape write
	if not TEETH:
		for t in [rig_teeth_u, rig_teeth_l]:
			if t != null: t.layers = 0
		rig_teeth_u = null
		rig_teeth_l = null
	# the procedural control teeth only draw when the file has no teeth of its own and teeth are enabled at all
	for nm in ["tooth_u", "tooth_l"]:
		for bone in fr.get(nm, []):
			for c in (bone as Node3D).get_children():
				if c is MeshInstance3D: (c as MeshInstance3D).layers = 0 if (not TEETH or (rig_teeth_u != null and rig_teeth_l != null)) else 1
	# no hair for now: the file's own hair meshes (the locks and the cap, hair_* nodes) go to layer 0 and draw nothing
	if HEAD_FROM_CODE:
		# the imported head meshes are not used: they sit under the skeleton, not on the code head, so hide them here
		for hn in vp.find_children("head_*", "MeshInstance3D", true, false):
			if hn.get_parent() != null and hn.get_parent().name != "head":
				(hn as MeshInstance3D).layers = 0
	if not HAIR_ON:
		for hn in vp.find_children("*", "MeshInstance3D", true, false):
			if String(hn.name).begins_with("hair_") or String(hn.name) == "head_118":
				(hn as MeshInstance3D).layers = 0
	print("hero3d: rig from %s: %d bones, %d parts" % [RIG_GLB, rig_skel.get_bone_count(), rig_parts])

# The hands are drawn by the code (Wren v30): the file's hands were a ball palm 7 cm thick with the fingers buried in it
# and the thumb sticking out of mid-palm. The code's hand is flat, the fingers start at the knuckles and the thumb
# roots near the wrist, so it can open into a C and grip. Flip to false to draw the file's hands again.
const HANDS_FROM_CODE := true
func _hand_part(nm: String) -> bool:      # a mesh name or bone name + "_" under a hand bone: hand_*, thumb_*, fg*, fh*
	return nm.begins_with("hand_") or nm.begins_with("thumb_") or nm.begins_with("thtip_") or (nm.length() > 3 and (nm.begins_with("fg") or nm.begins_with("fh")) and nm[2].is_valid_int())

# parts drawn by the code instead of the file: the skull, face skin and ears (parented to head) and, since v23, the eyes
# (the file's eye meshes were exported at the old eye size)
func _code_part(n: Node) -> bool:
	if n.get_parent() == null: return false
	var pn := String(n.get_parent().name)
	if HANDS_FROM_CODE and n is MeshInstance3D and _hand_part(pn + "_"): return true
	if not HEAD_FROM_CODE: return false
	if pn == "head": return true
	for pre in ["white_", "iris_", "pupil_", "lidu_", "lidl_", "shine_", "shine2_"]:
		if pn.begins_with(pre): return true
	return false

# The file's forearm (sleeve and shirt cuff) was 10-12 cm thick, wider than the 9.4 cm code palm: a wrist is ~6 cm.
# The sleeve and cuff are skinned to fore_*, so _rig_sync scales that bone across (x, z) by this; the code hand is not scaled.
const SLEEVE_K := 0.72
# ---------- the outfit (tools/hero_outfit/): charro suit, belt, boots, sombrero and one-piece hands in ONE skinned file, about
# 4 draws instead of the ~60 separate suit parts and finger capsules. Its skeleton is flat: every bone simply follows the control
# joint of the same name, so it needs no rig reference. Flip OUTFIT to false to draw the old suit and capsule hands again.
const OUTFIT := true
const OUTFIT_GLB := "res://art/hero_outfit.glb"
var fit_scene: Node3D = null
var fit_skel: Skeleton3D = null
var fit_bones: Array = []      # [skeleton bone index, control joint]
var fit_hat: MeshInstance3D = null
var fit_top: MeshInstance3D = null      # the swept-back hair on top: it would stick through the hat, so with the hat on only the hatless portrait draws it (layer 3)
func _load_outfit() -> void:
	if not OUTFIT or not ResourceLoader.exists(OUTFIT_GLB): return
	var ps := load(OUTFIT_GLB) as PackedScene
	if ps == null: return
	fit_scene = ps.instantiate(); fit_scene.name = "HeroOutfitScene"
	(rig_scene if rig_scene != null else root.get_parent()).add_child(fit_scene)      # rides with the suit file (the pillar seat moves that node)
	for n in fit_scene.find_children("*", "Skeleton3D", true, false): fit_skel = n
	if fit_skel == null: fit_scene.queue_free(); fit_scene = null; return
	for i in fit_skel.get_bone_count():
		var nd: Node3D = j.get(fit_skel.get_bone_name(i))
		if nd != null: fit_bones.append([i, nd])
	# the old suit, hat, belt, boots and hands stop drawing; the head, neck, eyes and hair stay
	for m in vp.find_children("*", "MeshInstance3D", true, false):
		if fit_scene.is_ancestor_of(m): continue
		var nm := String(m.name)
		if nm.begins_with("suit_") or _fit_replaces(nm): (m as MeshInstance3D).layers = 0
	for m in fit_scene.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if String(mi.name).begins_with("hair_top"): fit_top = mi; cam.cull_mask &= ~4
		if String(mi.name).begins_with("hair_"):
			var hm := mi.mesh.surface_get_material(0) as BaseMaterial3D      # clean cut-off: avoids pixel-dust noise on thin tips while keeping solid tapered locks
			if hm != null: hm.alpha_scissor_threshold = 0.30; hm.albedo_color = Color(0.76, 0.72, 0.72); hm.metallic_specular = 0.18; hm.roughness = 0.88
		else:
			for si in mi.mesh.get_surface_count():      # wool and felt, not vinyl: the gold keeps its shine (it is metal, this does not touch it)
				var cm := mi.mesh.surface_get_material(si) as BaseMaterial3D
				if cm != null: cm.metallic_specular = 0.22
		if String(mi.name).begins_with("sombrero"):
			fit_hat = mi; mi.layers = 2                                         # layer 2 = not in the portrait
			for si in mi.mesh.get_surface_count():
				var mt := mi.mesh.surface_get_material(si)
				if mt != null and mt.resource_name == "hat_felt": rig_hat_mats.append(mt)      # the wardrobe recolours the felt only, never the gold

func _hair_aa(m: Material) -> void:      # cut-out hairs with soft edges: the anti-aliasing decides how much of each pixel a hair covers
	if m is BaseMaterial3D: (m as BaseMaterial3D).alpha_antialiasing_mode = BaseMaterial3D.ALPHA_ANTIALIASING_ALPHA_TO_COVERAGE; (m as BaseMaterial3D).alpha_antialiasing_edge = 0.3

# the title poster's version of him: a black eye, a broken nose, somebody's blood. Drawn over his own skin and suit as a second pass
var _beat: Array = []
var _beat_eyes := {}
func beat_up(on: bool) -> void:
	for m in _beat: (m as BaseMaterial3D).next_pass = null
	_beat = []
	for m in _beat_eyes: m.emission_energy_multiplier = _beat_eyes[m][0]; m.albedo_color = _beat_eyes[m][1]      # by firelight his eyes must not shine
	_beat_eyes = {}
	for k in _lid_mats: (_lid_mats[k] as ShaderMaterial).set_shader_parameter("beat", load("res://art/title/beat_face.webp") if on else null); (_lid_mats[k] as ShaderMaterial).set_shader_parameter("beat_k", 1.0 if on else 0.0)      # the lids of the black eye are black too
	if not on: return
	var ov := {}
	for k in ["face", "suit"]:
		var o := StandardMaterial3D.new(); o.albedo_texture = load("res://art/title/beat_%s.webp" % k); o.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; o.roughness = 0.38 if k == "face" else 0.7; o.metallic_specular = 0.6 if k == "face" else 0.2; ov[k] = o
	var ft = load(FACE_TEX % "face_albedo")
	for n in vp.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null: continue
		var fit := fit_scene != null and fit_scene.is_ancestor_of(mi)
		if fit and String(mi.name).begins_with("hair"): continue
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i) as BaseMaterial3D
			if m == null or m.albedo_texture == null or m in _beat: continue
			if m.emission_enabled and m.emission_texture == m.albedo_texture and not _beat_eyes.has(m): _beat_eyes[m] = [m.emission_energy_multiplier, m.albedo_color]; m.emission_energy_multiplier = _beat_eyes[m][0] * 0.16; m.albedo_color = Color(0.44, 0.44, 0.48)
			if m.albedo_texture == ft or fit: m.next_pass = ov["face" if m.albedo_texture == ft else "suit"]; _beat.append(m)
			if fit and m.normal_texture != null and not ov.suit.normal_enabled: ov.suit.normal_enabled = true; ov.suit.normal_texture = m.normal_texture; ov.suit.normal_scale = m.normal_scale      # the stains lie in the folds of the cloth

func _fit_replaces(nm: String) -> bool:
	if _hand_part(nm) or nm.begins_with("hat_"): return true
	for pre in ["chest_", "ankle_", "foot_", "toe_", "fore_", "thigh_", "shin_", "hip_", "knee_", "pelvis_", "shoulder_", "uarm_", "elbow_"]:
		if nm.begins_with(pre): return true
	return nm.begins_with("spine_") and int(nm.get_slice("_", 1)) <= 8 and _thrust_prop != null and nm != String(_thrust_prop.name)

func _fit_sync() -> void:
	if fit_skel == null: return
	var inv := fit_skel.global_transform.affine_inverse()
	for e in fit_bones: fit_skel.set_bone_pose(e[0], inv * (e[1] as Node3D).global_transform)
	fit_skel.notification(Skeleton3D.NOTIFICATION_UPDATE_SKELETON)      # upload now, not after this frame (see _neck_skin_sync)
	if fit_hat != null: fit_hat.visible = (j.hat as Node3D).is_visible_in_tree()
	if fit_top != null and fit_hat != null:
		fit_top.visible = portrait_on or not fit_hat.visible; fit_top.layers = 4 if fit_hat.visible else 1

# copy the control rig onto the loaded skeleton, and carry each part's visibility across
func _rig_sync() -> void:
	_fit_sync()
	if not _mouth_ready: _mouth_capture()
	if _mouth_ready and _neck == null: _build_neck()
	if rig_skel == null or rig_c.is_empty(): return
	for name in rig_bone:
		var nd: Node3D = j.get(name)
		if nd == null: continue
		var i: int = rig_bone[name]
		var nt: Transform3D = nd.transform
		if name.begins_with("fore_"): nt = nt.scaled_local(Vector3(SLEEVE_K, 1.0, SLEEVE_K))      # the file's forearm sleeve and cuff, slimmed across (the bone runs along the arm)
		var pose: Transform3D = (rig_pre.get(name, Transform3D.IDENTITY) as Transform3D) * nt * (rig_c.get(name, Transform3D.IDENTITY) as Transform3D)
		rig_skel.set_bone_pose_position(i, pose.origin)
		rig_skel.set_bone_pose_rotation(i, pose.basis.get_rotation_quaternion())
		rig_skel.set_bone_pose_scale(i, pose.basis.get_scale())
	rig_skel.notification(Skeleton3D.NOTIFICATION_UPDATE_SKELETON)
	for cm in rig_mesh:
		var vis: bool = (cm as MeshInstance3D).visible
		var p: Node = (cm as Node3D).get_parent()
		while vis and p is Node3D:
			if not (p as Node3D).visible: vis = false
			p = p.get_parent()
		(rig_mesh[cm] as MeshInstance3D).visible = vis
	if hoop_glb != null:
		hoop_glb.visible = hoop_node.visible
		hoop_glb.transparency = hoop_node.transparency

# ---------- portrait: a close-up of the face (no hat) drawn in the HUD so expressions are readable ----------
const PS := 320
var pvp: SubViewport
var pcam: Camera3D
var portrait_on := false:
	set(v):
		portrait_on = v
		if pvp: pvp.render_target_update_mode = SubViewport.UPDATE_ALWAYS if v else SubViewport.UPDATE_DISABLED

func _layer(n: Node, layer: int) -> void:
	if n is VisualInstance3D: (n as VisualInstance3D).layers = layer
	for c in n.get_children(): _layer(c, layer)

func _portrait() -> void:
	pvp = SubViewport.new(); pvp.size = Vector2i(PS, PS); pvp.transparent_bg = true; pvp.msaa_3d = Viewport.MSAA_4X
	pvp.world_3d = vp.world_3d; pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(pvp)
	pcam = Camera3D.new(); pcam.fov = 25.0; pcam.cull_mask = 1 | 4; pvp.add_child(pcam)
	pcam.look_at_from_position(Vector3(0.0, 1.66, 1.12), Vector3(0, 1.615, 0))      # wide enough for the hair (it cut the head off above the brows)
func ptex() -> Texture2D: return pvp.get_texture()

# ---------- life: moods, reactions, where he looks, talking ----------
var base_expr := "grin"       # the face he returns to
var react_n := ""
var react_t := 0.0
var gaze := Vector2.ZERO      # where the eyes look: x right, y up, -1..1 (the game sets this)
var talk := 0.0               # 0..1 while he speaks: the jaw and lips flap
var sing := -1.0              # 0..1 = how open the singing mouth is right now (a mouth track); < 0 = not singing
var cue := 0.0                # the title poster's say in a move (see "guard", "puke")
var cue2 := 0.0
var fo := {}                  # extra offsets on top of the blended expression (eye darts, brow flicks, breathing, talking)
var _gz := Vector2.ZERO
var _sac := Vector2.ZERO
var _sac_t := 1.0
var _brow_t := 2.0
var _brow_k := 0.0
var _shut := 0.0              # 0..1 eyes held shut by the current move (gesture key "shut"), applied like a blink
const BLINK := {"joy": 3.2, "smug": 4.2, "anger": 5.2, "fear": 1.6, "sad": 2.6, "disgust": 2.8, "surprise": 6.5, "thought": 3.6, "fatigue": 2.4, "pain": 2.2, "calm": 3.4}

func mood(n: String) -> void:
	if n == base_expr: return
	base_expr = n
	if react_t <= 0.0: _set_target(n)

# a short reaction (pain, delight...) that falls back to the mood
func react(n: String, secs := 0.7) -> void:
	react_n = n; react_t = secs; _set_target(n)

# ---------- face ----------
# The face is a rig of named parts (fr) driven by blended parameters (fx), set with set_expr(name) and eased in pose().
# Parameter names match the HTML game's expression tables (data_expr.json): mo mw sm sk tt pu pf bo bi boL boR biL biR lid lidL lidR sq ew gx gy hr hp hy,
# plus te (tears), wet (glisten) and pd (pupil size) that only exist here.
var fr := {}           # face parts by name
var fx := {}           # current (blended) face parameters
var fx_t := {}         # target face parameters
var fx_def := {}
var expr_db := {}
var expr_fam := {}
var expr_name := "neutral"
var auto_blink := true
var _blink_t := 2.0
var _blink_k := 0.0
var _last_ms := 0
var fx_v := {}
var fixed_dt := 0.0
const SPR := {"lid": [26.0, 1.0], "lidL": [26.0, 1.0], "lidR": [26.0, 1.0], "sq": [22.0, 1.0], "gx": [30.0, 1.0], "gy": [30.0, 1.0], "ew": [24.0, 0.9], "pd": [10.0, 1.0],
	"bo": [16.0, 0.75], "bi": [16.0, 0.75], "boL": [16.0, 0.75], "boR": [16.0, 0.75], "biL": [16.0, 0.75], "biR": [16.0, 0.75], "pf": [15.0, 0.8],
	"mo": [15.0, 0.6], "mw": [13.0, 0.7], "sm": [12.0, 0.75], "sk": [12.0, 0.8], "tt": [14.0, 0.9], "pu": [13.0, 0.8], "tg": [14.0, 0.7],
	"hp": [9.0, 0.8], "hr": [9.0, 0.8], "hy": [9.0, 0.8], "ns": [18.0, 0.9], "nf": [18.0, 0.9], "ch": [16.0, 0.8], "te": [3.0, 1.0], "wet": [4.0, 1.0], "fix": [10.0, 1.0]}
var _clock := 0.0
const LIP_N := 17
# the head is an ellipsoid (these are its semi-axes in head space) and the eyes sit in a socket carved out of it, so
# EYE_R is the ball and EYE_X/Y/Z its centre: the ball is set back into the hollow instead of riding on a bump.
const HEAD_FROM_CODE := true   # the skull, face skin, ears and jaw are drawn from the code (option B): the imported head meshes are not used
const HAIR_ON := false      # no hair for now: the bare skull is the face under review (the hair bones stay, so nothing else changes)
const HEAD_A := 0.0940
const HEAD_B := 0.1755
const HEAD_C := 0.095          # depth: about 1.1x the width, as in the references (was 0.105)
const EYE_X := 0.0415        # v25: a touch wider for the larger balls
const EYE_Y := 0.045
const EYE_Z := 0.0626         # v23: set back so the lid domes sit at the skin, not 6 mm proud of it (side reference: cornea behind the brow line)
const EYE_R := 0.0250         # v25: bigger, rounder eyes (stylised reference: the eyes carry the face); was 0.0221
const EYE_R0 := 0.0221        # the v23 ball size the socket and lid constants were tuned at
#        # v23: opening width = ball diameter = 0.51 E (front reference 0.52 E; was 0.59 E)
const IRIS_R := 0.0122        # v25: iris 0.49 of the ball radius, as in the stylised reference (was 0.0100)
#       # v23: iris diameter 0.23 E (reference 0.2 E; was 0.35 E)
const PUPIL_R := 0.0045
const TOOTH_U := 5            # upper teeth in the visible row
const TOOTH_L := 5            # lower teeth (only shown when the mouth is really open)
const TOOTH_H := 0.0130       # tooth height: the row has to fill the opening, not sit in it
const TOOTH_D := 0.0055       # tooth depth (front to back)
const TOOTH_GAP := 0.80       # tooth width as a share of its pitch: the rest is dark cavity, and that gap is the structure
# The mouth is posed, not drawn: the jaw is a bone, and the parts that belong to it (lower lip, chin, tongue, its corner
# knots) hang off it. JAW_P is the hinge in head space and JAW_OPEN the angle at mo = 1, picked so the lower lip drops the
# same 0.03 the old per-part translation used to, so the mouth reads the same but the opening now comes from one bone.
const JAW_P := Vector3(0, -0.05, -0.045)
const JAW_OPEN := 0.23
# The mouth sits too low on the head: lift the whole lip/teeth/mustache assembly so the chin has room
# below it. The jaw hinge (JAW_P) stays put; only the mouth's rest line moves.
const MOUTH_DY := 0.010
const BROW_LOW := -0.9        # the lowest brow value the brow pose uses (bi / bo): below this the brows sank under the eyes
const BROW_IN_MIN := 0.026     # inner-piece centres stay this far off the midline (neutral 0.028): each piece is a 36 mm capsule, so at 0.017 they still met (unibrow)
const MOUTH_K := 0.88          # v25: the lips were too wide for the stylised face; the bead bones (and the skinned lips on them) sit 12% narrower

func _load_expr() -> void:
	var f := FileAccess.open("res://data/data_expr.json", FileAccess.READ)
	if f == null: return
	var d: Dictionary = JSON.parse_string(f.get_as_text())
	fx_def = d.def; expr_db = d.e; expr_fam = d.f
	fx_def["sm"] = 0.1    # the original static face had a lazy smile; the neutral table entry sets sm=0
	fx = fx_def.duplicate(); fx_t = fx_def.duplicate()
	set_expr("grin" if expr_db.has("grin") else "smile", true)

func expr_names() -> Array: return expr_db.keys()

func set_expr(name: String, snap := false) -> void:
	base_expr = name; react_t = 0.0
	_set_target(name, snap)

func _set_target(name: String, snap := false) -> void:
	if not expr_db.has(name): name = "neutral"
	expr_name = name
	fx_t = fx_def.duplicate()
	for k in expr_db[name]: fx_t[k] = expr_db[name][k]
	if snap:
		fx = fx_t.duplicate(); fx_v.clear()
		_cp.clear(); _fcs.clear(); fc.clear()   # snap means no trailing flesh either

# z of the head surface at (x, y) in head space (head sphere r 0.105 scaled 0.93, 1.1, 1)
func hz(x: float, y: float) -> float:
	return HEAD_C * sqrt(maxf(0.02, 1.0 - pow(x / HEAD_A, 2.0) - pow(y / HEAD_B, 2.0)))

# the head: an ellipsoid with a shallow dish carved around each eye. The dish is pushed back along the surface normal so
# its rim stays smooth and reads as a socket, which is what stops the eyeball from looking like a ball stuck on the face.
# Built as a UV sphere with shared vertices (no UVs needed - the skin has no texture) so the exported mesh stays small.
# The triangle order matches Godot's own primitives (lathe/SphereMesh) and the normals are the negated face cross
# product, which is the outward direction under that winding - the one convention that survives the glTF round-trip.
const FACE_TEX := "res://art/hero_%s.png"
var _neck_mat: StandardMaterial3D = null      # the neck has its own UVs, so it keeps the plain mottled skin
func _head_mesh(skin: StandardMaterial3D) -> ArrayMesh:
	var seg := 208; var rings := 152   # hero detail pass: 256 x 188 -> 208 x 152 (a third fewer triangles), the fine detail is in hero_face_normal now   # Wren v26 nose: 172 -> 188 so the nose band adds rows without thinning the mouth or crown   # v26 i: 216 x 140 -> 256 x 172 for the lip band, the rest of the head keeps its row spacing   # v23: 216 x 120 with the density packed at the face (about 1 x 1.8 mm there), so the nose and eyes resolve   # v23: 144 x 72 (was 96 x 48) so the crisp jawline is not cut into teeth by the grid   # v23: 72 rings (was 48) so the jaw edge and the taller crown do not facet   # v18: finer head so the ear dish edge does not show as a scallop
	var pts := PackedVector3Array(); var idx := PackedInt32Array()
	# v20 Greg: vermilion tint zone (Wren's spec, updated 2026-11-30): reaches the lip edge - the top fade starts at
	# the seam y -53.5 and is full by y -55.5; the 1.394 mm roll line at -58.5 is shading only, not a colour boundary.
	# x envelope over the mouth width, commissures slightly darker, front of the face only. Colour rides as
	# vertex colours on a duplicated skin material, so the plain skin used elsewhere is untouched.
	var skin_col := skin.albedo_color
	var lip_col := skin_col.darkened(0.24).lerp(Color("9d5748"), 0.46)
	var ratio := Color(lip_col.r / skin_col.r, lip_col.g / skin_col.g, lip_col.b / skin_col.b, 1.0)
	var cols := PackedColorArray(); cols.resize(2 + (rings - 1) * seg); cols.resize(0)
	var _lip_tint := func(x: float, y: float, z: float, w: Vector3 = Vector3(0, 1, 0)) -> Color:
		var yy := -y
		var lm := _lip_mask(w.x, w.y) * smoothstep(0.03, 0.06, w.z)
		var t := 0.0 * yy + lm   # v26 i: the red of the lips is painted on the skin that carries them (w = the finished point)
		var c := Color.WHITE.lerp(ratio, clampf(t, 0.0, 1.0))
		c *= 1.0 - 0.35 * _nostril(x, y) * smoothstep(0.05, 0.08, z)   # v23: dark nostrils (front of the face only)
		# v25 stubble: a faint shave shadow over the upper lip, chin and jaw (a man in his thirties), clear of the cheeks
		var stb := smoothstep(-0.022, -0.040, y) * smoothstep(-0.150, -0.120, y) * smoothstep(-0.03, 0.02, z)
		stb *= 1.0 - smoothstep(0.050, 0.085, absf(x)) * smoothstep(-0.075, -0.05, y)      # the cheek above the jawline stays clean
		# v26: none below the jawline (w = the finished skin point). Under the jaw and down the throat it drew a dark patch
		# hanging from the chin between the pale sides of the neck: with the shadow there it read as a turkey neck (user, 2026-12-04)
		if w.y < 0.0: stb *= 1.0 - smoothstep(0.002, 0.012, _jaw_line_xz(w.x, w.z) - w.y)
		stb *= 1.0 - lm   # v26 i: no shave shadow on the red of the lips (it greyed them)
		c = c.lerp(Color(0.74, 0.73, 0.75), 0.45 * stb)
		return c
	pts.append(_face_pt(_socket_pt(Vector3(0, HEAD_B, 0))))             # north pole
	cols.append(_lip_tint.call(0.0, HEAD_B, 0.0))
	for r in range(1, rings):
		var phi := _ring_phi(r, rings)   # v23: rings packed densely in the jaw band
		var yy := cos(phi) * HEAD_B
		var rr := pow(sin(phi), 0.75) if cos(phi) > 0.0 else sin(phi)   # flatter crown: fuller cap above the equator
		for i in seg:
			var th := _seg_th(i, seg)
			var src := Vector3(cos(th) * rr * HEAD_A, yy, sin(th) * rr * HEAD_C)
			var wp := _face_pt(_socket_pt(src))
			cols.append(_lip_tint.call(src.x, src.y, src.z, wp))
			pts.append(wp)
	var south := pts.size()
	pts.append(_face_pt(_socket_pt(Vector3(0, -HEAD_B, 0))))
	cols.append(_lip_tint.call(0.0, -HEAD_B, 0.0))
	var uvs := PackedVector2Array(); uvs.resize(pts.size())             # spherical UVs so the skin can carry a texture
	uvs[0] = Vector2(0.5, 0.0)
	for r in range(1, rings):
		for i in seg:
			uvs[1 + (r - 1) * seg + i] = Vector2(_seg_th(i, seg) / TAU, _ring_phi(r, rings) / PI)
	uvs[south] = Vector2(0.5, 1.0)
	for i in seg:
		var j := (i + 1) % seg
		idx.append(0); idx.append(1 + i); idx.append(1 + j)             # north cap
	for r in range(1, rings - 1):
		var a := 1 + (r - 1) * seg; var b := 1 + r * seg
		for i in seg:
			var j := (i + 1) % seg
			idx.append(a + i); idx.append(b + i); idx.append(b + j)
			idx.append(a + i); idx.append(b + j); idx.append(a + j)
	var last := 1 + (rings - 2) * seg
	for i in seg:
		var j := (i + 1) % seg
		idx.append(last + i); idx.append(south); idx.append(last + j)   # south cap
	var ns := PackedVector3Array(); ns.resize(pts.size())
	for i in ns.size(): ns[i] = Vector3.ZERO
	var t := 0
	while t + 2 < idx.size():
		var a: int = idx[t]; var b: int = idx[t + 1]; var c: int = idx[t + 2]
		var n := (pts[c] - pts[a]).cross(pts[b] - pts[a])
		ns[a] += n; ns[b] += n; ns[c] += n
		t += 3
	for i in ns.size():
		var L := ns[i].length()
		ns[i] = ns[i] / L if L > 0.000001 else Vector3.UP
	# tangents for the painted skin (hero_face_normal): along u, with v pointing down the face
	var tg := PackedFloat32Array(); tg.resize(pts.size() * 4)
	for i in pts.size():
		var T := Vector3(1, 0, 0); var wsg := 1.0
		if i > 0 and i < south:
			var r := (i - 1) / seg; var c := (i - 1) % seg
			T = pts[1 + r * seg + (c + 1) % seg] - pts[1 + r * seg + (c + seg - 1) % seg]
			T = (T - ns[i] * T.dot(ns[i])).normalized()
			var up: Vector3 = (pts[1 + (r - 1) * seg + c] if r > 0 else pts[0]) - (pts[1 + (r + 1) * seg + c] if r < rings - 2 else pts[south])
			wsg = 1.0 if ns[i].cross(T).dot(up) >= 0.0 else -1.0
		tg[i * 4] = T.x; tg[i * 4 + 1] = T.y; tg[i * 4 + 2] = T.z; tg[i * 4 + 3] = wsg
	# the seam: the last strip ran from u 0.996 back to 0 and squeezed the whole texture into it. Give it its own column at u = 1
	var dup := pts.size()
	for r in range(1, rings):
		var i := 1 + (r - 1) * seg
		pts.append(pts[i]); ns.append(ns[i]); cols.append(cols[i]); uvs.append(Vector2(uvs[i].x + 1.0, uvs[i].y))
		for q in 4: tg.append(tg[i * 4 + q])
	var tq := 0
	while tq + 2 < idx.size():
		var wrap := false
		for q in 3:
			if idx[tq + q] > 0 and idx[tq + q] < south and (idx[tq + q] - 1) % seg == seg - 1: wrap = true
		if wrap:
			for q in 3:
				var k: int = idx[tq + q]
				if k > 0 and k < south and (k - 1) % seg == 0: idx[tq + q] = dup + (k - 1) / seg
		tq += 3
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_TANGENT] = tg
	arr[Mesh.ARRAY_VERTEX] = pts; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_TEX_UV] = uvs; arr[Mesh.ARRAY_COLOR] = cols; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# The head is not a pure ellipsoid: below the mouth line it narrows and recedes into a jaw and a chin, so the lower
# face cannot read as a ball. Everything that sits on the lower face (chin, jaw, cheeks) is placed against this, so
# the jaw tucks under the face instead of bulging past it.
func _face_pt(p: Vector3) -> Vector3:
	return _sculpt(_skull_warp(_face_pt_raw(p)))

# the bones under the face (user, 2026-12-23: "add detail and definition to the hero model"): cheekbones with a hollow under them, temples, brow
# ridge, the corners beside the bridge, a chin with a dip under the lip, and a jaw that runs in to it. In finished head space. It leaves the
# sockets alone (the lids are fitted to them) and everything behind the ears (hair, collar). tools/hero_outfit/face.py sculpt() is the same function
func _sculpt(p: Vector3) -> Vector3:
	if p.z < -0.03: return p
	var ax := absf(p.x); var y := p.y; var q := Vector2(ax, y); var fr := smoothstep(0.0, 0.045, p.z); var sd := smoothstep(-0.02, 0.03, p.z) * smoothstep(0.030, 0.060, ax)
	var g := func(cx: float, cy: float, sx: float, sy: float) -> float: return exp(-pow((ax - cx) / sx, 2.0) - pow((y - cy) / sy, 2.0))
	var sg := func(a: Vector2, b: Vector2, w: float) -> float: return exp(-pow(_seg_dist(q, a, b) / w, 2.0))
	var off_eye := 1.0 - exp(-pow(pow((ax - 0.0415) / 0.030, 2.0) + pow((y - 0.045) / 0.022, 2.0), 2.0)); var m := fr * off_eye
	var dz: float = 0.0038 * sg.call(Vector2(0.044, 0.004), Vector2(0.074, 0.020), 0.0185) * m - 0.0062 * sg.call(Vector2(0.056, -0.034), Vector2(0.066, -0.056), 0.020) * m - 0.0024 * g.call(0.074, 0.072, 0.020, 0.022) * m
	var dx: float = 0.0034 * sg.call(Vector2(0.050, 0.010), Vector2(0.082, 0.026), 0.022) * sd - 0.0058 * g.call(0.080, -0.045, 0.030, 0.028) * sd - 0.0040 * g.call(0.090, 0.072, 0.030, 0.022) * sd
	dz += 0.0030 * sg.call(Vector2(0.016, 0.067), Vector2(0.060, 0.072), 0.011) * m - 0.0018 * g.call(0.0, 0.052, 0.012, 0.013) * fr - 0.0030 * g.call(0.021, 0.038, 0.0075, 0.012) * fr
	dz += (0.0045 * g.call(0.0, -0.103, 0.019, 0.014) + 0.0022 * g.call(0.017, -0.106, 0.011, 0.011) - 0.0030 * g.call(0.0, -0.0835, 0.024, 0.0062) - 0.0014 * g.call(0.0, -0.105, 0.0032, 0.010)) * fr
	dz += -0.0007 * sg.call(Vector2(0.0290, -0.028), Vector2(0.036, -0.048), 0.0085) * m - 0.0015 * g.call(0.0, -0.036, 0.0034, 0.008) * fr + 0.0008 * g.call(0.0055, -0.036, 0.0026, 0.008) * fr
	dx -= ax * 0.165 * smoothstep(-0.030, -0.112, y) * smoothstep(-0.02, 0.04, p.z) * smoothstep(0.012, 0.05, ax)
	dx += 0.0040 * g.call(0.074, -0.075, 0.016, 0.016) * smoothstep(-0.045, -0.01, p.z) * (1.0 - smoothstep(0.02, 0.05, p.z))
	return Vector3(p.x + signf(p.x) * dx, y, p.z + dz)

# the old head (ellipsoid + the v18/v19 features), before the v23 skull reshape
func _face_pt_raw(p: Vector3) -> Vector3:
	var t := smoothstep(0.06, 0.125, -p.y)
	if t > 0.0:
		p.x *= 1.0 - 0.15 * t * t   # v25: was 0.22 (gaunt, V-shaped lower face); v18: was 0.34; the V-shaped chin came from this lower-face taper
		p.z *= 1.0 - 0.28 * t * t
		p.y -= 0.006 * t * t
	# v19 throat: below the jaw the underside narrows into the neck (about 0.6 of its width at the bottom), so the skull
	# reads as sitting on a column instead of a flat disc
	var th := smoothstep(0.085, 0.115, -p.y)
	if th > 0.0:
		p.x *= 1.0 - 0.4 * th
		p.z *= 1.0 - 0.4 * th
	# v19 jaw angle: a crisp corner behind the jaw on each side (the jaw line ridge above only covers the front half)
	var jang := exp(-(pow((absf(p.x) - 0.078) / 0.022, 2.0) + pow((p.y + 0.065) / 0.028, 2.0) + pow((p.z + 0.01) / 0.025, 2.0)))
	p.x += signf(p.x) * 0.0035 * jang   # v25: broader and lower (0.006 over 14 mm read as a knob at each jaw corner)
	# v19 back of the skull: the bulge behind the ear is pulled in a little, so the back tapers toward the neck
	var bk := smoothstep(0.0, -0.05, p.z) * smoothstep(0.02, -0.03, p.y) * smoothstep(-0.12, -0.06, p.y)
	p.z *= 1.0 - 0.10 * bk
	# v19 jaw corner (the side that drops sharply): a wide, gentle lift that rises into the curve, not a shelf
	var jc := exp(-(pow((p.x - 0.07) / 0.05, 2.0) + pow((p.y + 0.085) / 0.06, 2.0)))
	p.y += 0.003 * jc
	# v19 skull underside: the back-lower skull narrows and curves up into the neck, instead of ending in a flat cap
	var back := smoothstep(0.0, -0.04, p.z)
	var ub := smoothstep(0.06, 0.11, -p.y) * back
	if ub > 0.0:
		p.x *= 1.0 - 0.22 * ub
		p.z *= 1.0 - 0.22 * ub
		p.y += 0.010 * ub
	# the features are part of the surface: a brow ridge, the lips and the chin are gentle bumps in the same skin, so
	# the brows, lips and mustache that sit on it (via _skin_z) move with it instead of floating off separate blobs
	if p.z > 0.0:
		var bump := 0.004 * exp(-pow(p.x / 0.05, 2.0) - pow((p.y - 0.052) / 0.018, 2.0))                          # brow ridge
		bump += 0.010 * exp(-pow(p.x / 0.03, 2.0) - pow((p.y + 0.10) / 0.022, 2.0))                                 # chin: forward, so the jaw reads in profile
		# v19 jaw line: a ridge from the ear base (x 0.075, y -0.03) down to the chin (x 0.02, y -0.105), so the jaw reads in profile
		var jd := _seg_dist(Vector2(p.x, p.y), Vector2(0.075, -0.03), Vector2(0.02, -0.105))
		bump += 0.004 * exp(-pow(jd / 0.024, 2.0)) * clampf(-p.y / 0.03, 0.0, 1.0)   # v25: 0.016 over 0.013 drew a crease down each cheek
		#  # v19: softened (was 0.026 over 0.010): the narrow ridge read as a crease
		bump += _lip_h(p.x, p.y)    # v26 i: the lips, part of the skin (were pads laid on a flat face)
		bump += _nose_h(p.x, p.y)   # v23: the nose (dorsum, tip, alar wings, nostrils), matched to the side and front references
		# nose tip and wings: part of the skin now (were stuck-on spheres at +26 mm and +10 mm), so they follow the grid
		# v23: the old philtrum groove and columns sat at the old lip line (y -0.0535); removed with the lip rebuild
		# v23: the fitted lip surface (old lip line) removed: the lips are meshes now (lip_upper / lip_lower)
		bump += 0.005 * exp(-pow((absf(p.x) - 0.055) / 0.026, 2.0) - pow((p.y + 0.075) / 0.035, 2.0))   # v25: wider and lower (was 0.012 over 0.013: a vertical line)
		#  # v18 jaw: a ridge on each side of the lower face, from below the ear to the chin
		bump += 0.004 * exp(-pow(p.x / 0.035, 2.0) - pow((p.y + 0.085) / 0.014, 2.0))                  # pad under the lower lip: fills the dent the open mouth leaves
		# v25 cheeks: soft apples under the eyes and a full pad over the cheekbone, so the mid-face is round (stylised
		# reference) instead of hollow; the hollow below the cheekbone is filled for a man in his thirties, not gaunt
		var ax := absf(p.x)
		bump += 0.0105 * exp(-pow((ax - 0.047) / 0.021, 2.0) - pow((p.y + 0.016) / 0.021, 2.0))       # cheek apple
		bump += 0.0060 * exp(-pow((ax - 0.062) / 0.022, 2.0) - pow((p.y + 0.042) / 0.026, 2.0))       # buccal fill
		p.z += bump * clampf(p.z / 0.05, 0.0, 1.0)
	return p

# distance from point p to the segment a-b, in the x/y plane
func _seg_dist(p: Vector2, a: Vector2, b: Vector2) -> float:
	var ab := b - a
	var u := clampf((p - a).dot(ab) / ab.dot(ab), 0.0, 1.0)
	return (p - (a + ab * u)).length()

# depth of the finished skin at (x, y): the raw ellipsoid pushed through _face_pt, so anything that sits on the face
# (lips, mustache) can follow the skin instead of floating where the raw ellipsoid would put it
func _skin_z(x: float, y: float) -> float:
	return _face_pt(Vector3(x, y, hz(x, y))).z


# ---- the ear (v23 rebuild; side reference 26363c1e for size and place, the user's ear topology for the parts) ----------
# The ear is laid out in its own frame (u: back -1 .. front +1, v: lobe -1.45 .. top +1), tilted back 14 degrees, on the final
# (reshaped) skin: each point of a coarse lattice is found on the skin by inverting the skull warp, so the ear sits exactly on
# the skin wherever the skull has been reshaped. Two sheets (front with the relief, back plain) close at the outline. The
# helix is a rolled tube from above the lobe, up the back, over the top and down the front, curling into the concha as the crus.
const EAR_YC := 0.0200      # centre height: top at 0.055 (just above the eye line), lobe at -0.031 (just below the nose base)
const EAR_ZC := -0.056      # centre, front to back: the canal sits at 45% of the head length from the back, as in the reference
const EAR_RY := 0.0351      # half height above the centre (the lobe reaches 1.45x below)
const EAR_RZ := 0.0235      # half width
const EAR_TILT := 0.25      # the top leans back

# the raw skin's side (x) at (y, z), exactly as the head mesh builds it (flatter crown above the equator)
func _ear_x(y: float, z: float) -> float:
	var sp := sqrt(maxf(0.0, 1.0 - pow(y / HEAD_B, 2.0)))
	var rr := pow(sp, 0.75) if y > 0.0 else sp
	return HEAD_A * sqrt(maxf(0.02, rr * rr - pow(z / HEAD_C, 2.0)))

# the final skin point on the +x side whose height and depth are (yf, zf): the skull warp inverted by Newton steps
# (the warp scales depth steeply behind the ears, so plain fixed-point steps diverge there)
func _skin_eval(y: float, z: float, dished: bool) -> Vector3:
	var q := Vector3(_ear_x(y, z), y, z)
	return _face_pt(_socket_pt(q)) if dished else _face_pt(q)

func _skin_side(yf: float, zf: float, dished := true) -> Vector3:
	var y := yf; var z := zf
	var p := _skin_eval(y, z, dished)
	var e := 0.0002
	for it in 7:
		var fy := p.y - yf; var fz := p.z - zf
		if absf(fy) + absf(fz) < 0.00001: break
		var py := _skin_eval(y + e, z, dished); var pz := _skin_eval(y, z + e, dished)
		var a := (py.y - p.y) / e; var b := (pz.y - p.y) / e
		var c := (py.z - p.z) / e; var d := (pz.z - p.z) / e
		var det := a * d - b * c
		if absf(det) < 0.000001: break
		y -= (d * fy - b * fz) / det
		z -= (a * fz - c * fy) / det
		p = _skin_eval(y, z, dished)
	return p

func _ear_frame(u: float, v: float) -> Vector2:
	var du := u * EAR_RZ; var dv := v * EAR_RY
	return Vector2(EAR_YC + dv * cos(EAR_TILT) + du * sin(EAR_TILT), EAR_ZC + du * cos(EAR_TILT) - dv * sin(EAR_TILT))

func _ear_r(u: float, v: float) -> float:
	var vv := v if v >= 0.0 else v / 1.45
	var sw := 1.0 if v >= 0.0 else lerpf(1.0, 0.82, smoothstep(0.0, -1.0, v))
	return sqrt(pow(u / sw, 2.0) + vv * vv)

func _seg_d(p: Vector2, a: Vector2, b: Vector2) -> float:
	var ab := b - a
	var t := clampf((p - a).dot(ab) / ab.dot(ab), 0.0, 1.0)
	return (p - (a + ab * t)).length()

func _g2(u: float, v: float, cu: float, cv: float, ru: float, rv: float) -> float:
	return exp(-pow((u - cu) / ru, 2.0) - pow((v - cv) / rv, 2.0))

# how far the ear stands off the head: close at the front where it joins the face, furthest at the back-top rim
func _ear_base(u: float, v: float) -> float:
	return 0.0022 + 0.0105 * smoothstep(0.35, -0.95, u) * smoothstep(-1.3, -0.35, v)

# the helix's span round the outline: from above the lobe (back-lower), up the back, over the top, to the front-top
func _ear_helix_mask(u: float, v: float) -> float:
	var vv := v if v >= 0.0 else v / 1.45
	var a := atan2(vv, u)
	if a < -0.3: a += TAU
	return smoothstep(0.35, 0.8, a) * (1.0 - smoothstep(3.6, 4.15, a))

# the relief of the ear's front face (metres, along the skin normal, on top of _ear_base)
func _ear_relief(u: float, v: float) -> float:
	var r := _ear_r(u, v)
	var p := Vector2(u, v)
	var hm := _ear_helix_mask(u, v)
	var h := 0.0025 * exp(-pow((r - 0.90) / 0.09, 2.0)) * hm                    # helix band (the tube rolls over it)
	h -= 0.0030 * exp(-pow((r - 0.72) / 0.07, 2.0)) * hm                        # scapha: the groove inside the helix
	# antihelix: from the antitragus up the back, splitting into the superior and inferior crura
	var S := Vector2(-0.42, 0.40)
	var d := minf(_seg_d(p, Vector2(-0.05, -0.62), Vector2(-0.42, -0.28)), minf(_seg_d(p, Vector2(-0.42, -0.28), Vector2(-0.55, 0.10)), _seg_d(p, Vector2(-0.55, 0.10), S)))
	h += 0.0045 * exp(-pow(d / 0.075, 2.0))
	h += 0.0032 * exp(-pow(_seg_d(p, S, Vector2(-0.08, 0.80)) / 0.075, 2.0))    # superior crus
	h += 0.0028 * exp(-pow(_seg_d(p, S, Vector2(0.42, 0.42)) / 0.07, 2.0))     # inferior crus
	h -= 0.0025 * _g2(u, v, 0.10, 0.62, 0.18, 0.13)                            # triangular fossa
	h -= 0.0085 * _ear_bowl(u, v)                                               # concha (cavum)
	h -= 0.0035 * _g2(u, v, 0.18, 0.24, 0.30, 0.16)                            # cymba concha, above the crus
	h += 0.0022 * exp(-pow(_seg_d(p, Vector2(0.62, 0.50), Vector2(0.22, 0.08)) / 0.075, 2.0))  # crus of the helix
	h += 0.0055 * _g2(u, v, 0.80, -0.14, 0.13, 0.17)                           # tragus
	h -= 0.0060 * _g2(u, v, 0.58, -0.16, 0.10, 0.12)                           # canal
	h += 0.0040 * _g2(u, v, 0.02, -0.66, 0.16, 0.12)                           # antitragus
	h -= 0.0030 * _g2(u, v, 0.48, -0.52, 0.12, 0.10)                           # intertragic notch
	h += 0.0030 * _g2(u, v, 0.05, -1.12, 0.42, 0.25)                           # lobe: soft, no cartilage
	h -= 0.006 * smoothstep(0.92, 1.2, r)                                       # the outline rolls back to the skin
	return h

func _ear_bowl(u: float, v: float) -> float:
	return _g2(u, v, 0.18, -0.18, 0.36, 0.30)

func _ear(head: Node3D, skin: StandardMaterial3D, sx: float) -> void:
	# coarse lattice of skin points and normals in the ear frame (the warp inversion is too slow to run per vertex)
	var LU := 27; var LV := 35
	var u0 := -1.3; var u1 := 1.3; var v0 := -1.75; var v1 := 1.35
	var LP: Array[Vector3] = []; var LN: Array[Vector3] = []
	for j in LV:
		for i in LU:
			var u := lerpf(u0, u1, float(i) / (LU - 1)); var v := lerpf(v0, v1, float(j) / (LV - 1))
			var f := _ear_frame(u, v)
			LP.append(_skin_side(f.x, f.y))
	for j in LV:
		for i in LU:
			var tu := LP[j * LU + mini(i + 1, LU - 1)] - LP[j * LU + maxi(i - 1, 0)]
			var tv := LP[mini(j + 1, LV - 1) * LU + i] - LP[maxi(j - 1, 0) * LU + i]
			var n := tu.cross(tv).normalized()
			if n.x < 0.0: n = -n
			LN.append(n)
	var lat := func(u: float, v: float, nrm: bool) -> Vector3:
		var fu := clampf((u - u0) / (u1 - u0) * (LU - 1), 0.0, LU - 1.001); var fv := clampf((v - v0) / (v1 - v0) * (LV - 1), 0.0, LV - 1.001)
		var i0 := int(fu); var j0 := int(fv); var a := fu - i0; var b := fv - j0
		var L: Array[Vector3] = LN if nrm else LP
		var q := L[j0 * LU + i0].lerp(L[j0 * LU + i0 + 1], a).lerp(L[(j0 + 1) * LU + i0].lerp(L[(j0 + 1) * LU + i0 + 1], a), b)
		return q.normalized() if nrm else q
	var nu := 26; var nv := 36      # audit P1/P2: 57x79 spent 35k tris on two tiny ears; 26x36 keeps identical silhouette at 5x lower cost
	var pts := PackedVector3Array(); var cols := PackedColorArray(); var inside: Array[bool] = []
	var bpts := PackedVector3Array()
	for j in nv:
		for i in nu:
			var u := lerpf(-1.25, 1.25, float(i) / (nu - 1))
			var v := lerpf(-1.6, 1.25, float(j) / (nv - 1))
			var rc := _ear_r(u, v)
			if rc > 1.15:
				u *= 1.15 / rc; v *= 1.15 / rc
			var r := _ear_r(u, v)
			var t_in := 1.0 - smoothstep(0.92, 1.15, r)
			var base := _ear_base(u, v)
			var dd := lerpf(-0.002, base + _ear_relief(u, v), t_in)
			dd = lerpf(dd, _smax(dd, 0.0022, 0.0015), smoothstep(0.5, 0.8, t_in))   # the concha and canal stay just outside the skin
			var db := lerpf(-0.002, base * 0.8, t_in)                                # the back sheet: plain, a little inside the front
			var P: Vector3 = lat.call(u, v, false); var N: Vector3 = lat.call(u, v, true)
			var pf := P + N * dd; var pb := P + N * minf(db, dd - 0.0008 * t_in)
			pts.append(Vector3(sx * pf.x, pf.y, pf.z)); bpts.append(Vector3(sx * pb.x, pb.y, pb.z))
			inside.append(r < 1.2)
			var dk := 0.28 * _ear_bowl(u, v) + 0.52 * _g2(u, v, 0.58, -0.16, 0.10, 0.12) + 0.18 * _g2(u, v, 0.18, 0.24, 0.28, 0.13) + 0.14 * _g2(u, v, 0.10, 0.62, 0.18, 0.13)
			var cw := smoothstep(0.2, 0.6, _ear_bowl(u, v))
			var lw := _g2(u, v, 0.05, -1.12, 0.42, 0.3)
			cols.append(Color((1.0 - dk - 0.05 * cw) * (1.0 + 0.06 * lw), (1.0 - dk * 1.04 - 0.13 * cw) * (1.0 + 0.06 * lw), (1.0 - dk * 1.08 - 0.16 * cw) * (1.0 + 0.06 * lw), 1.0))
	var nf := pts.size()
	var all := pts.duplicate(); all.append_array(bpts)
	var allc := cols.duplicate(); allc.append_array(cols)
	var idx := PackedInt32Array()
	for sheet in 2:
		var off := sheet * nf
		for j in nv - 1:
			for i in nu - 1:
				var a := j * nu + i; var b := a + 1; var c := a + nu; var d := c + 1
				if not (inside[a] or inside[b] or inside[c] or inside[d]): continue
				# one winding for the whole sheet, from the frame (u toward the face, v up): a per-triangle choice flips on steep ridges
				var flip := (sx > 0.0) != (sheet == 1)
				if flip: idx.append_array([off + a, off + b, off + c, off + b, off + d, off + c])
				else: idx.append_array([off + a, off + c, off + b, off + b, off + c, off + d])
	var ns := PackedVector3Array(); ns.resize(all.size())
	for k in ns.size(): ns[k] = Vector3.ZERO
	var t := 0
	while t + 2 < idx.size():
		var n2 := (all[idx[t + 2]] - all[idx[t]]).cross(all[idx[t + 1]] - all[idx[t]])
		ns[idx[t]] += n2; ns[idx[t + 1]] += n2; ns[idx[t + 2]] += n2
		t += 3
	for k in ns.size(): ns[k] = ns[k].normalized() if ns[k].length() > 0.000001 else Vector3(sx, 0, 0)
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = all; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_COLOR] = allc; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	# Match textured cheek skin tone, roughness, and wrap lighting so the ear blends seamlessly in profile
	var ear_m: StandardMaterial3D = skin.duplicate(); ear_m.albedo_texture = null; ear_m.albedo_color = Color("b6784e"); ear_m.roughness = 0.58; ear_m.metallic_specular = 0.36; ear_m.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP; ear_m.vertex_color_use_as_albedo = true
	var mi := MeshInstance3D.new(); mi.mesh = am; mi.material_override = ear_m
	head.add_child(mi)
	_ear_helix(head, skin, sx, lat)

# the helix: a rolled tube along the rim, from above the lobe (back-lower), up the back, over the top, down the front and
# curling into the concha as the crus (the numbered segments 1..10 of the reference). Thickest at the back-top, tapering at both ends.
const EAR_HELIX := [[-0.30, -0.88], [-0.60, -0.58], [-0.85, -0.14], [-0.88, 0.28], [-0.68, 0.68], [-0.30, 0.92], [0.11, 0.95], [0.47, 0.82], [0.70, 0.55], [0.72, 0.36], [0.58, 0.29], [0.40, 0.18]]
func _ear_helix(head: Node3D, skin: StandardMaterial3D, sx: float, lat: Callable) -> void:
	var n := EAR_HELIX.size()
	var NS := 64; var NR := 8
	var cen: Array[Vector3] = []; var rad: Array[float] = []
	for k in NS:
		var tt := float(k) / (NS - 1) * (n - 1)
		var i := mini(int(tt), n - 2); var f := tt - i
		var q: Array[Vector2] = []
		for m in [i - 1, i, i + 1, i + 2]:
			var e: Array = EAR_HELIX[clampi(m, 0, n - 1)]
			q.append(Vector2(float(e[0]), float(e[1])))
		var uv := 0.5 * (2.0 * q[1] + (q[2] - q[0]) * f + (2.0 * q[0] - 5.0 * q[1] + 4.0 * q[2] - q[3]) * f * f + (3.0 * q[1] - q[0] - 3.0 * q[2] + q[3]) * f * f * f)
		var s := float(k) / (NS - 1)
		var rr := 0.0024 * pow(sin(PI * s), 0.45) * lerpf(0.75, 1.0, smoothstep(0.85, 0.2, absf(s - 0.4)))
		var base := _ear_base(uv.x, uv.y) + maxf(0.0, _ear_relief(uv.x, uv.y)) + 0.0012 - 0.0025 * smoothstep(0.85, 1.0, s)
		var P: Vector3 = lat.call(uv.x, uv.y, false); var N: Vector3 = lat.call(uv.x, uv.y, true)
		var c := P + N * (base + rr * 0.35)
		cen.append(Vector3(sx * c.x, c.y, c.z)); rad.append(rr)
	var pts := PackedVector3Array(); var idx := PackedInt32Array()
	for i in NS:
		var T := (cen[mini(i + 1, NS - 1)] - cen[maxi(i - 1, 0)]).normalized()
		var ref := Vector3(sx, 0, 0)
		if absf(T.dot(ref)) > 0.7: ref = Vector3(0, 1, 0)
		var Nn := (ref - T * T.dot(ref)).normalized()
		var B := T.cross(Nn).normalized()
		for j in NR:
			var ph := TAU * float(j) / NR
			pts.append(cen[i] + rad[i] * (cos(ph) * Nn + sin(ph) * B))
	for i in NS - 1:
		for j in NR:
			var a := i * NR + j; var b := i * NR + (j + 1) % NR
			var c := (i + 1) * NR + j; var d := (i + 1) * NR + (j + 1) % NR
			idx.append(a); idx.append(c); idx.append(b)
			idx.append(b); idx.append(c); idx.append(d)
	var ns := PackedVector3Array(); ns.resize(pts.size())
	for k in ns.size(): ns[k] = Vector3.ZERO
	var q2 := 0
	while q2 + 2 < idx.size():
		var n3 := (pts[idx[q2 + 2]] - pts[idx[q2]]).cross(pts[idx[q2 + 1]] - pts[idx[q2]])
		ns[idx[q2]] += n3; ns[idx[q2 + 1]] += n3; ns[idx[q2 + 2]] += n3
		q2 += 3
	for k in ns.size(): ns[k] = ns[k].normalized() if ns[k].length() > 0.000001 else Vector3(sx, 0, 0)
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = pts; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	var rim_m: StandardMaterial3D = skin.duplicate(); rim_m.albedo_texture = null; rim_m.albedo_color = Color("b6784e"); rim_m.roughness = 0.58; rim_m.metallic_specular = 0.36; rim_m.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP; rim_m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var mi := MeshInstance3D.new(); mi.mesh = am; mi.material_override = rim_m
	head.add_child(mi)

# v23: no dish in the skin under the ear any more: the ear now sits on the true skin (the warp is inverted), and a dish there
# let the coarser skin poke through the concha floor. The concha floor stays 2.2 mm off the skin; its colour gives the depth.
func _ear_dish(p: Vector3) -> Vector3:
	return p

func _socket_pt(p: Vector3) -> Vector3:
	p = _ear_dish(p)
	if p.z <= 0.0: return p
	var dep := 0.0
	for s: float in [-1.0, 1.0]:
		var dx := (p.x - EYE_X * s) / (0.028 * EYE_R / EYE_R0)   # v23: tighter socket round the smaller ball, so the skin hugs the lids
		var dy := (p.y - EYE_Y) / (0.0205 * EYE_R / EYE_R0)
		dep = maxf(dep, 1.0 - smoothstep(0.25, 1.0, sqrt(dx * dx + dy * dy)))
	if dep <= 0.0: return p
	var n := Vector3(p.x / (HEAD_A * HEAD_A), p.y / (HEAD_B * HEAD_B), p.z / (HEAD_C * HEAD_C)).normalized()
	return p - n * (0.0090 * dep * dep)

func _face(head: Node3D, skin: StandardMaterial3D, white: StandardMaterial3D, black: StandardMaterial3D) -> void:
	var J := b("jaw")       # the lower jaw: everything below the mouth line hangs off this bone
	var skin_d := mat(skin.albedo_color.darkened(0.16), 0.7)
	var iris_m := mat(Color.WHITE, 0.3); iris_m.albedo_texture = load(FACE_TEX % "iris") if ResourceLoader.exists(FACE_TEX % "iris") else _iris_tex(); iris_m.emission_enabled = true; iris_m.emission_texture = iris_m.albedo_texture; iris_m.emission_energy_multiplier = 0.45
	iris_m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var black_nc2 := mat(Color("050303"), 0.25); black_nc2.cull_mode = BaseMaterial3D.CULL_DISABLED
	var lid_base := skin.albedo_color   # v23: same as the skin, so the lids blend into it
	var lidv_m := mat(Color.WHITE, 0.62); lidv_m.vertex_color_use_as_albedo = true; lidv_m.vertex_color_is_srgb = true; lidv_m.cull_mode = BaseMaterial3D.CULL_DISABLED; lidv_m.metallic_specular = 0.08   # v25: vertex_color_is_srgb: the lid colours are sRGB like the skin; read as linear they drew as pale patches round the eyes
	var sclera_m := mat(Color("e8e3d8"), 0.45); sclera_m.metallic_specular = 0.06
	if ResourceLoader.exists(FACE_TEX % "sclera"): sclera_m.albedo_texture = load(FACE_TEX % "sclera"); sclera_m.albedo_color = Color("f2eee6"); sclera_m.roughness = 0.22; sclera_m.metallic_specular = 0.35
	var lid_m := mat(skin.albedo_color.lightened(0.04), 0.9); lid_m.metallic_specular = 0.05
	var shine := mat(Color.WHITE, 0.1); shine.emission_enabled = true; shine.emission = Color.WHITE; shine.emission_energy_multiplier = 0.8
	var lip_m := mat(skin.albedo_color.darkened(0.34).lerp(Color("b5524a"), 0.58), 0.5)
	fr.lip_m = lip_m
	var mouth_m := mat(Color("64211a"), 0.6)
	# soft-edged skin for the cheeks, chin and jaw muscles: the shape fades out where it meets the head, so it reads as a swelling of the same skin and not a separate lump
	var soft_sh := Shader.new()
	soft_sh.code = "shader_type spatial;\nrender_mode blend_mix, depth_draw_always, cull_back;\nuniform vec4 col : source_color;\nvoid fragment() {\n\tALBEDO = col.rgb;\n\tROUGHNESS = 0.55;\n\tfloat f = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);\n\tALPHA = smoothstep(0.3, 1.0, f) * 0.9;\n}\n"
	var soft_m := ShaderMaterial.new(); soft_m.shader = soft_sh; soft_m.set_shader_parameter("col", skin.albedo_color)
	# the muscle blobs (cheeks, puffs, masseters) are swelling, not lumps: they fade out much more than the chin does, so
	# a smile reads as the skin filling rather than as a separate blob laid on the face
	var muscle_sh := Shader.new()
	muscle_sh.code = "shader_type spatial;\nrender_mode blend_mix, depth_draw_opaque, cull_back;\nuniform vec4 col : source_color;\nvoid fragment() {\n\tALBEDO = col.rgb;\n\tROUGHNESS = 0.6;\n\tfloat f = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);\n\tALPHA = smoothstep(0.0, 1.0, f) * 0.38;\n}\n"
	var muscle_m := ShaderMaterial.new(); muscle_m.shader = muscle_sh; muscle_m.set_shader_parameter("col", skin.albedo_color)
	var teeth_m := mat(Color.WHITE, 0.38); teeth_m.albedo_texture = _tooth_tex()   # one texture per tooth, v runs incisal (0) -> gum (1)
	# the outer teeth sit in the mouth's corner shadow: one step darker, so the row has a gradient across it
	var teeth_side_m := teeth_m.duplicate(); teeth_side_m.albedo_color = Color(0.84, 0.80, 0.73)
	var wet_m := mat(Color(0.78, 0.9, 1.0, 0.5), 0.04); wet_m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	wet_m.emission_enabled = true; wet_m.emission = Color(0.55, 0.75, 1.0); wet_m.emission_energy_multiplier = 0.35
	var drop_m := mat(Color(0.85, 0.94, 1.0), 0.05); drop_m.emission_enabled = true; drop_m.emission = Color(0.7, 0.85, 1.0); drop_m.emission_energy_multiplier = 0.6
	fr.skin_d = skin_d
	_skip_mesh = HEAD_FROM_CODE
	for s: float in [-1.0, 1.0]:
		var csd := "l" if s < 0 else "r"
		put(_fb("cheek_" + csd, head, Vector3(0.046 * s, -0.034, 0.054)), null if HEAD_FROM_CODE else sphere(0.026), muscle_m); fr["cheek_" + csd] = b("cheek_" + csd)
	_skip_mesh = false
	# nose
	# nose tip and wings are skin bumps now (see _face_pt); the tip sphere and wing spheres were removed   # v20 Greg: tip was r 19 mm spanning y -1.5..-36.5, below the nostril line; raised and shrunk so the base sits at the nostrils (user: nose runs too low)
	for s: float in [-1.0, 1.0]:
		var nsd := "l" if s < 0 else "r"
	# eyes: white, iris + pupil + catchlight, upper lid (moves + stretches), lash line, lower lid, wet band, tear streak and drop
	for s: float in [-1.0, 1.0]:
		var sd := "l" if s < 0 else "r"
		var ex: float = EYE_X * s
		fr["ex_" + sd] = ex
		var ec := Vector3(ex, EYE_Y, EYE_Z)         # eyeball centre: a real ball that turns inside two lids, so the iris can never slide off the eye
		fr["ec_" + sd] = ec
		# a dark liner filling the dish behind the ball, so the socket reads as shadow instead of more skin
		fr["soc_" + sd] = put(head, sphere(0.025 * EYE_R / 0.0235, 1.0, 1.0, 1.0, 14, 8), skin_d, Vector3(ex, EYE_Y, EYE_Z - 0.005), Vector3(1.05, 0.82, 0.60))
		var ball := b("white_" + sd)
		fr["white_" + sd] = ball
		put(ball, sphere(EYE_R, 1.0, 1.0, 1.0, 20, 12), sclera_m)
		var iris := b("iris_" + sd)
		fr["iris_" + sd] = iris
		put(iris, _cap(EYE_R * 1.002, asin(IRIS_R / EYE_R), true), iris_m)
		var pup := b("pupil_" + sd)
		fr["pupil_" + sd] = pup
		put(pup, _cap(EYE_R * 1.004, asin(PUPIL_R / EYE_R), false), black_nc2)
		fr["shine_" + sd] = put(_fb("shine_" + sd, head, ec), sphere(0.0019, 1.0, 1.0, 1.0, 10, 6), shine, Vector3.ZERO, Vector3(1, 1, 0.35))
		fr["shine2_" + sd] = put(_fb("shine2_" + sd, head, ec), sphere(0.0008, 1.0, 1.0, 1.0, 8, 5), shine, Vector3.ZERO, Vector3(1, 1, 0.35))
		var lu := b("lidu_" + sd); fr["lid_" + sd] = lu
		var lum: Material = _lid_mat("lidu_" + sd, true, s); var llm: Material = _lid_mat("lidl_" + sd, false, s)
		put(lu, _lidmesh(EYE_R + 0.0022, true, lid_base, skin_d.albedo_color), lum if lum != null else lidv_m)
		var ll := b("lidl_" + sd); fr["low_" + sd] = ll
		put(ll, _lidmesh(EYE_R + 0.0026, false, lid_base, skin_d.albedo_color), llm if llm != null else lidv_m)   # 0.4 mm outside the upper lid: where they overlap on a shut eye it sits in front (same radius z-fought into stripes)
		var lash_m := mat(Color("0c0705"), 0.7); lash_m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var lsh_m := StandardMaterial3D.new(); lsh_m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; lsh_m.vertex_color_use_as_albedo = true; lsh_m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; lsh_m.cull_mode = BaseMaterial3D.CULL_DISABLED
		for ex_m in [[lu, _lashes(EYE_R + 0.0022, true, s), lash_m, "lash_u_"], [ll, _lashes(EYE_R + 0.0026, false, s), lash_m, "lash_l_"], [lu, _lid_shadow(), lsh_m, "lidshade_"]]:
			var mx := MeshInstance3D.new(); mx.name = String(ex_m[3]) + sd; mx.mesh = ex_m[1]; mx.material_override = ex_m[2]
			(ex_m[0] as Node3D).add_child(mx)
		put(_fb("wet_" + sd, head, Vector3(ex, 0.006, 0.0945)), sphere(0.02, 1.0, 1.0, 1.0, 12, 6), wet_m); fr["wet_" + sd] = b("wet_" + sd)
		put(_fb("streak_" + sd, head, Vector3(ex * 1.12, -0.025, hz(ex * 1.12, -0.025) + 0.0015)), capsule(0.0024, 0.04), wet_m); fr["streak_" + sd] = b("streak_" + sd)
		put(_fb("drop_" + sd, head, Vector3(ex * 1.12, -0.03, hz(ex * 1.12, -0.03) + 0.003)), sphere(0.0048, 1.0, 1.0, 1.0, 10, 6), drop_m); fr["drop_" + sd] = b("drop_" + sd)
	var nos_m := StandardMaterial3D.new(); nos_m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; nos_m.vertex_color_use_as_albedo = true; nos_m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; nos_m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var nos := MeshInstance3D.new(); nos.name = "nostrils"; nos.mesh = _nostril_mesh(); nos.material_override = nos_m; head.add_child(nos)
	# brows: the ridge is a bone; inner / middle / outer pieces are small local offsets on it
	_skip_mesh = HEAD_FROM_CODE
	for s: float in [-1.0, 1.0]:
		var sd := "l" if s < 0 else "r"
		var br := b("brow_" + sd)
		fr["brow_" + sd] = br
		fr["bi_" + sd] = put(br, null if HEAD_FROM_CODE else capsule(0.0085, 0.036), black, Vector3(-0.015 * s, 0.001, 0.006), Vector3(1, 1, 0.6), Vector3(0, 0, PI / 2 + 0.26 * s))
		fr["bo_" + sd] = put(br, null if HEAD_FROM_CODE else capsule(0.0075, 0.036), black, Vector3(0.015 * s, -0.003, -0.007), Vector3(1, 1, 0.6), Vector3(0, 0.45 * s, PI / 2 - 0.26 * s))
		fr["bm_" + sd] = put(br, null if HEAD_FROM_CODE else capsule(0.008, 0.034), black, Vector3.ZERO, Vector3(1, 1, 0.6), Vector3(0, 0.25 * s, PI / 2))
	# charro mustache: moves with the smile, the nose and the jaw
	var must: Array = []
	fr.must = must
	for s: float in [-1.0, 1.0]:
		var n := 18
		var msd := "l" if s < 0 else "r"
		for i in n:
			var t := float(i) / (n - 1)
			var x := 0.003 + t * 0.048
			# Wren v26: the mustache follows the upper lip's top edge at its own x (same curve as _lip_up_h, cupid's bow included),
			# so it sits on the lip instead of floating above it; the charro tips still turn up past the lip corners
			var u := (x - LIP_XC) / LIP_CW
			var y := LIP_Y + _lip_up_h(u) + MUST_OFF + MUST_TIP * pow(smoothstep(0.35, 1.0, t), 1.6)   # smooth upturn (was a linear ramp from t 0.6: a corner)
			var r := lerpf(0.0130, 0.0050, pow(t, 0.85))
			var sp := _face_pt(Vector3(x * s, y, hz(x, y) - 0.0002))   # same skin the face uses, so the mustache follows the lower face
			var mn := _fb("must_%s_%d" % [msd, i], head, sp)
			put(mn, null if HEAD_FROM_CODE else sphere(r), black, Vector3.ZERO, Vector3(1.2, 0.9, 0.9))
			mn.visible = false
			mn.scale = Vector3(0.88, 0.88, 0.88)     # slightly thinner tube, tucked against the lip
			must.append([mn, mn.position, t, s])
	# mouth: dark cavity, two rows of separate teeth (laid along the mouth arc every frame), upper and lower lip
	# rows (shaped every frame), smile-line dimples
	put(_fb("mouth_cav", head, Vector3(0, -0.068 + MOUTH_DY, 0.083)), null if HEAD_FROM_CODE else sphere(0.03), mouth_m); fr.cav = b("mouth_cav")
	var tbox: CylinderMesh = null
	if not HEAD_FROM_CODE or TEETH:
		tbox = CylinderMesh.new()
		# wider at the gum than at the biting edge: a taper is what catches the light along the side of each tooth
		tbox.top_radius = 0.5; tbox.bottom_radius = 0.44; tbox.height = 1.0; tbox.radial_segments = 10; tbox.rings = 1
	fr.tooth_u = []; fr.tooth_l = []
	for i in TOOTH_U:
		var tm := teeth_side_m if i == 0 or i == TOOTH_U - 1 else teeth_m
		put(_fb("tooth_u_%d" % i, head, Vector3(0, -0.0625 + MOUTH_DY, 0.0925)), tbox, tm)
		var tu := b("tooth_u_%d" % i); tu.visible = false; fr.tooth_u.append(tu)
	for i in TOOTH_L:
		var tm2 := teeth_side_m if i == 0 or i == TOOTH_L - 1 else teeth_m
		put(_fb("tooth_l_%d" % i, J, Vector3(0, -0.0735 + MOUTH_DY, 0.0895) - JAW_P), tbox, tm2)
		var tl := b("tooth_l_%d" % i); tl.visible = false; fr.tooth_l.append(tl)
	if not HEAD_FROM_CODE:
		var tube_m := lip_m.duplicate(); tube_m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var must_m := mat(Color("0d0908"), 0.75); must_m.cull_mode = BaseMaterial3D.CULL_DISABLED; must_m.rim_enabled = true; must_m.rim = 0.25; must_m.rim_tint = 0.0
		for nm in ["lipUm", "lipLm", "mustm_l", "mustm_r"]:
			var mi := MeshInstance3D.new(); mi.mesh = ArrayMesh.new(); mi.name = nm; mi.material_override = (must_m if nm.begins_with("must") else tube_m)
			(J if nm == "lipLm" else head).add_child(mi); fr[nm] = mi
	fr.lipU = []; fr.lipL = []
	for i in LIP_N:
		var bl := _fb("lipL_%d" % i, J, Vector3.ZERO); put(bl, null if HEAD_FROM_CODE else sphere(0.0042), lip_m, Vector3.ZERO, Vector3(1.2, 0.8, 0.8)); bl.visible = false; fr.lipL.append(bl)
		var bu := _fb("lipU_%d" % i, head, Vector3.ZERO); put(bu, null if HEAD_FROM_CODE else sphere(0.0038), lip_m, Vector3.ZERO, Vector3(1.2, 0.7, 0.8)); bu.visible = false; fr.lipU.append(bu)
	# Pull the glb mouth tubes in towards their bead centres. The tubes read as thick sausages on the
	# face; a narrower cross-section keeps them sitting on the skin instead of hanging off it.
	for bu in fr.lipU: (bu as Node3D).scale = Vector3.ONE
	for bl in fr.lipL: (bl as Node3D).scale = Vector3.ONE
	put(_fb("chin", J, Vector3(0, -0.100, 0.036) - JAW_P), null if HEAD_FROM_CODE else sphere(0.025), soft_m); fr.chin = b("chin")   # chin, on the jaw bone
	put(_fb("tongue", J, Vector3(0, -0.075 + MOUTH_DY, 0.08) - JAW_P), null if HEAD_FROM_CODE else sphere(0.014), mat(Color("c0525a"), 0.45)); fr.tongue = b("tongue")

	# skin details that appear with expression: forehead lines, the furrow between the brows, crow's feet
	var line_m := mat(skin.albedo_color.darkened(0.3), 0.8)
	fr.fore = []
	for i in 3:
		var yy := 0.08 + i * 0.011
		put(_fb("fore_%d" % i, head, Vector3(0, yy, hz(0, yy) + 0.001), Vector3(0, 0, PI / 2)), null if HEAD_FROM_CODE else capsule(0.0012, 0.05), line_m)
		fr.fore.append(b("fore_%d" % i))
	fr.glab = []
	for s: float in [-1.0, 1.0]:
		var gsd := "l" if s < 0 else "r"
		put(_fb("glab_" + gsd, head, Vector3(0.007 * s, 0.054, hz(0.007 * s, 0.054) + 0.001), Vector3(0, 0, 0.12 * s)), null if HEAD_FROM_CODE else capsule(0.0012, 0.02), line_m)
		fr.glab.append(b("glab_" + gsd))
	fr.crow = []
	for s: float in [-1.0, 1.0]:
		var csd := "l" if s < 0 else "r"
		var ci := 0
		for a in [-0.55, 0.0, 0.55]:
			var cx: float = 0.066 * s + 0.007 * s * cos(a); var cy: float = 0.022 + 0.008 * sin(a)
			var cnm := "crow_%s_%d" % [csd, ci]
			put(_fb(cnm, head, Vector3(cx, cy, hz(cx, cy) + 0.001), Vector3(0, 0, atan2(-s * cos(a), sin(a)))), null if HEAD_FROM_CODE else capsule(0.0011, 0.014), line_m)
			fr.crow.append(b(cnm)); ci += 1

	# more muscles: brow bunch between the brows, cheek puffs, lip-corner knots, chin dimple, jaw (masseter) bulges, forehead vein
	var vein_m := mat(Color(0.55, 0.22, 0.2), 0.7)
	put(_fb("bunch", head, Vector3(0, 0.052, hz(0, 0.052) - 0.002)), null if HEAD_FROM_CODE else sphere(0.009), skin_d); fr.bunch = b("bunch")
	for s: float in [-1.0, 1.0]:
		var sd := "l" if s < 0 else "r"
		put(_fb("puff_" + sd, head, Vector3(0.042 * s, -0.01, 0.088)), null if HEAD_FROM_CODE else sphere(0.017), muscle_m); fr["puff_" + sd] = b("puff_" + sd)
		put(_fb("corner_" + sd, J, Vector3(0.04 * s, -0.07, 0.085) - JAW_P), null if HEAD_FROM_CODE else sphere(0.0016), skin_d); fr["corner_" + sd] = b("corner_" + sd)
		put(_fb("mass_" + sd, head, Vector3(0.073 * s, -0.052, 0.03)), null if HEAD_FROM_CODE else sphere(0.02), muscle_m); fr["mass_" + sd] = b("mass_" + sd)
		put(_fb("vein_" + sd, head, Vector3(0.06 * s, 0.092, hz(0.06 * s, 0.092) + 0.001), Vector3(0, 0, 0.5 * s)), null if HEAD_FROM_CODE else capsule(0.0013, 0.03), vein_m); fr["vein_" + sd] = b("vein_" + sd)
	put(_fb("dimple", J, Vector3(0, -0.092, 0.066) - JAW_P), null if HEAD_FROM_CODE else sphere(0.006), skin_d); fr.dimple = b("dimple")
	_skip_mesh = false
	_apply_face()

# a spherical cap facing +Z (the iris and pupil): polar-disc UVs so a round texture fits it
func _cap(r: float, ang: float, with_uv: bool, rings := 10, seg := 32) -> ArrayMesh:
	var vs := PackedVector3Array(); var ns := PackedVector3Array(); var uvs := PackedVector2Array(); var idx := PackedInt32Array()
	vs.append(Vector3(0, 0, r)); ns.append(Vector3(0, 0, 1)); uvs.append(Vector2(0.5, 0.5))
	for ri in range(1, rings + 1):
		var t := ang * ri / rings
		for si in seg:
			var f := TAU * si / seg
			var p := Vector3(sin(t) * cos(f), sin(t) * sin(f), cos(t))
			vs.append(p * r); ns.append(p)
			var rho := float(ri) / rings * 0.5
			uvs.append(Vector2(0.5 + rho * cos(f), 0.5 + rho * sin(f)))
	for si in seg:
		idx.append(0); idx.append(1 + si); idx.append(1 + (si + 1) % seg)
	for ri in range(1, rings):
		for si in seg:
			var a := 1 + (ri - 1) * seg + si; var b := 1 + (ri - 1) * seg + (si + 1) % seg
			idx.append(a); idx.append(a + seg); idx.append(b); idx.append(b); idx.append(a + seg); idx.append(b + seg)
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_TEX_UV] = uvs; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# Medium-length black hair (Wren v37, user: "Give the hero medium length black hair. Nothing super fancy. Just no clipping
# and don't make it raise face count an extremely high amount"): ~3.8k triangles built offline from the real head skin by
# tools/hero_hair/build_hair.py (the ellipsoid cap below cut through the skin: the skull sits 3.5 cm behind the head bone).
# Added after _load_rig, so its hide pass leaves it drawn and no put(head, ...) name after it shifts (see the belt, W255).
const HAIR_MED := true
func _med_hair() -> void:
	if not HAIR_MED or fit_top != null: return      # the outfit file brings its own hair
	var f := FileAccess.open("res://data/hero_hair.json", FileAccess.READ)
	if f == null: return
	var d = JSON.parse_string(f.get_as_text())
	if typeof(d) != TYPE_DICTIONARY: return
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_smooth_group(0)
	for v in d.v: st.add_vertex(Vector3(float(v[0]), float(v[1]), float(v[2])))
	for i in d.t: st.add_index(int(i))
	st.generate_normals()
	var m := mat(Color("0c0806"), 0.8); m.cull_mode = BaseMaterial3D.CULL_DISABLED      # the dark undercoat below the locks (hero_outfit.glb)
	var mi := MeshInstance3D.new(); mi.name = "medhair"; mi.mesh = st.commit(); mi.material_override = m
	(j.head as Node3D).add_child(mi)

# a hair shell that hugs the skull: it follows the head ellipsoid (A, B, C), growing a little thicker towards the crown,
# and its lower edge sits high above the brows at the front, sweeps down at the sides and runs furthest down the nape.
# Because the edge is flush with the skin at t = 0 the hairline reads as a clean line and never floats off the face.
func _hair_cap(A: float, B: float, C: float, y_front: float, y_side: float, y_back: float, thick := 0.1, seg := 48, rows := 16) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_smooth_group(0)
	for r in rows:
		var t0 := float(r) / rows; var t1 := float(r + 1) / rows
		for i in seg:
			var f0 := TAU * i / seg; var f1 := TAU * (i + 1) / seg
			var a := _hair_pt(A, B, C, y_front, y_side, y_back, thick, f0, t0)
			var b2 := _hair_pt(A, B, C, y_front, y_side, y_back, thick, f1, t0)
			var c2 := _hair_pt(A, B, C, y_front, y_side, y_back, thick, f0, t1)
			var d := _hair_pt(A, B, C, y_front, y_side, y_back, thick, f1, t1)
			st.add_vertex(a); st.add_vertex(c2); st.add_vertex(d)
			st.add_vertex(a); st.add_vertex(d); st.add_vertex(b2)
	st.generate_normals()
	return st.commit()

func _hair_pt(A: float, B: float, C: float, y_front: float, y_side: float, y_back: float, thick: float, f: float, t: float) -> Vector3:
	var sf := sin(f)                                             # +1 towards the front (+Z), -1 towards the back
	var ye := lerpf(y_side, y_front if sf >= 0.0 else y_back, absf(sf))
	var y := lerpf(ye, B, pow(t, 0.8))
	var rr := sqrt(maxf(0.0, 1.0 - (y / B) * (y / B)))
	var k := 1.006 + thick * pow(t, 0.7)                         # flush at the hairline, fullest over the crown
	return Vector3(A * k * rr * cos(f), y * k, C * k * rr * sin(f))

# an eyelid: a shell round the eyeball from its rim (the equator) up (upper) or down (lower). The rim is a great circle, so when the lid turns about the
# eye's x axis the opening becomes a natural almond. Vertex colours paint the lash line, the lid crease and the pink waterline.
# hero detail pass: the opening is an almond (the edges arch), the lid has a thickness (a rim down to the ball), and the colours are
# multipliers for the skin (LID_SHADER paints the face's own skin on it and blends into it at the socket)
func _lid_edge(upper: bool, th: float) -> float:
	var k := pow(maxf(0.0, cos(clampf(th * 0.95, -PI / 2, PI / 2))), 1.2)
	return 0.08 * k if upper else -0.09 * k

func _lidmesh(r: float, upper: bool, _base: Color, _shade: Color) -> ArrayMesh:
	var nth := 32; var nla := 16; var rim := 3
	var lmax := 1.05 if upper else 0.95
	var tmax := 1.75   # v23: the lids wrap further round the ball, so its sides never show past the corners
	var up := 1.0 if upper else -1.0
	var vs := PackedVector3Array(); var ns := PackedVector3Array(); var cs := PackedColorArray(); var idx := PackedInt32Array()
	for li in range(-rim, nla + 1):
		for ti in nth + 1:
			var th := -tmax + 2.0 * tmax * ti / nth
			var e := _lid_edge(upper, th)
			var lam := e if li <= 0 else lerpf(e, lmax * up, float(li) / nla)
			var al := absf(lam - e)
			var p := Vector3(cos(lam) * sin(th), sin(lam), cos(lam) * cos(th))
			var c := Color.WHITE
			if li < 0:                                                                    # the rim: from the ball out to the lid's front edge
				var q := float(-li) / rim
				vs.append(p * lerpf(r - 0.0003, EYE_R - 0.0004, q)); ns.append((Vector3(0, -up, 0) + p * 0.5).normalized())
				c = Color(0.30, 0.17, 0.13) if upper else Color(0.97, 0.80, 0.73)
			else:
				vs.append(p * (r - 0.0004 * (1.0 - smoothstep(0.0, 0.05, al)))); ns.append(p)
				if upper:
					c = c.lerp(Color(0.10, 0.06, 0.045), 1.0 - smoothstep(0.010, 0.042, al))               # lash line
					c = c.lerp(Color(0.55, 0.44, 0.40), exp(-pow((al - 0.36) / 0.035, 2.0)) * 0.5)       # the fold
				else:
					c = c.lerp(Color(0.86, 0.66, 0.60), 1.0 - smoothstep(0.0, 0.07, al))
			cs.append(c)
	for li in nla + rim:
		for ti in nth:
			var a := li * (nth + 1) + ti; var b := a + 1; var c2 := a + nth + 1; var d := c2 + 1
			idx.append(a); idx.append(c2); idx.append(b); idx.append(b); idx.append(c2); idx.append(d)
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_COLOR] = cs; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# the nostril openings: two soft-edged dark ovals lying on the floor of the nose (the head mesh's grid is too coarse there, painted
# on it they came out ragged). Same oval as _nostril.
func _nostril_mesh() -> ArrayMesh:
	var vs := PackedVector3Array(); var cs := PackedColorArray(); var idx := PackedInt32Array()
	var NR := 9; var NA := 28; var c := cos(NOST_ROT); var s := sin(NOST_ROT)
	for sd in [-1.0, 1.0]:
		var k0 := vs.size()
		for ri in NR + 1:
			var rr := 1.12 * ri / NR
			for ai in NA:
				var a := TAU * ai / NA
				var u := rr * cos(a) * NOST_A; var v := rr * sin(a) * NOST_B
				var ax := NOST_X + s * u + c * v; var zb := NOST_Z + c * u - s * v
				var y := _nb_floor(ax) + maxf(zb, 0.0004) * _nb_k(ax)
				var z := HEAD_C * sqrt(maxf(0.0, 1.0 - pow(ax / HEAD_A, 2.0) - pow(y / HEAD_B, 2.0)))
				var p := _face_pt(_socket_pt(Vector3(ax * sd, y, z)))
				vs.append(p + Vector3(0, -0.0004, 0.0004)); cs.append(Color(0.055, 0.022, 0.016, 0.97 * (1.0 - smoothstep(0.62, 1.08, rr))))
		for ri in NR:
			for ai in NA:
				var a := k0 + ri * NA + ai; var b := k0 + ri * NA + (ai + 1) % NA
				idx.append_array([a, a + NA, b, b, a + NA, b + NA])
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_COLOR] = cs; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# single hairs along the lid's edge, leaning outward (side = +1 right eye, -1 left)
func _lashes(r: float, upper: bool, side: float) -> ArrayMesh:
	var vs := PackedVector3Array(); var ns := PackedVector3Array(); var idx := PackedInt32Array()
	var rng := RandomNumberGenerator.new(); rng.seed = 3
	var n := 38 if upper else 22
	for i in n:
		var th := lerpf(-1.12, 1.12, (i + rng.randf_range(0.2, 0.8)) / n)
		var out := th * side                                                           # > 0 toward the temple
		var L := (0.0036 + 0.0012 * smoothstep(-0.6, 0.9, out)) * rng.randf_range(0.8, 1.1) if upper else 0.0017 * rng.randf_range(0.7, 1.1)
		var lam := _lid_edge(upper, th)
		var p := Vector3(cos(lam) * sin(th), sin(lam), cos(lam) * cos(th))
		var tn := Vector3(cos(th), 0, -sin(th))
		var lean := tn * (th * 0.45 + 0.18 * side + rng.randf_range(-0.12, 0.12))
		var a := p * (r - 0.0006)
		var m := a + (p * 0.75 + lean * 0.6 + Vector3(0, -0.30 if upper else -0.25, 0)) * L * 0.55
		var e := m + (p * 0.45 + lean * 0.8 + Vector3(0, 0.75 if upper else -0.55, 0)) * L * 0.6
		var w := 0.00026 if upper else 0.00015
		var k := vs.size()
		vs.append_array([a - tn * w, a + tn * w, m - tn * w * 0.7, m + tn * w * 0.7, e])
		for q in 5: ns.append(p)
		idx.append_array([k, k + 2, k + 1, k + 1, k + 2, k + 3, k + 2, k + 4, k + 3])
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# the upper lid's shadow on the eyeball: a thin dark shell that rides with the lid and fades out downward
func _lid_shadow() -> ArrayMesh:
	var vs := PackedVector3Array(); var cs := PackedColorArray(); var idx := PackedInt32Array()
	var nth := 24; var nl := 6
	for li in nl + 1:
		for ti in nth + 1:
			var th := -1.5 + 3.0 * ti / nth
			var f := float(li) / nl
			var lam := _lid_edge(true, th) + 0.03 - 0.34 * f
			vs.append(Vector3(cos(lam) * sin(th), sin(lam), cos(lam) * cos(th)) * (EYE_R + 0.0016)); cs.append(Color(0.10, 0.05, 0.04, 0.85 * pow(1.0 - f, 1.3)))
	for li in nl:
		for ti in nth:
			var a := li * (nth + 1) + ti; var c2 := a + nth + 1
			idx.append_array([a, a + 1, c2, a + 1, c2 + 1, c2])
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_COLOR] = cs; arr[Mesh.ARRAY_INDEX] = idx
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	return am

# the lids wear the face's own skin and take the skin's normal where they come out of the socket, so there is no edge
# round them (they were smooth balls set in the face). lid_n = the skin's normal + how far the lid stands out of it (cm)
const LID_SHADER := """
shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap;
uniform sampler2D lid_n : filter_linear, repeat_disable;
uniform sampler2D lid_uv : filter_linear, repeat_disable;
uniform sampler2D face : source_color, filter_linear_mipmap;
uniform vec4 skin : source_color;
uniform mat3 rot;
uniform sampler2D beat : source_color, filter_linear_mipmap;
uniform float beat_k = 0.0;
uniform float side = 1.0;
uniform float ext = 0.034;
uniform vec3 soft = vec3(0.0, 0.1, 0.4);
varying vec3 hp;
varying vec3 hn;
varying mat3 hv;
void vertex() {
	hp = rot * VERTEX; hn = rot * NORMAL;
	hv = mat3(MODELVIEW_MATRIX) * transpose(rot);
}
void fragment() {
	vec2 g = vec2(hp.x * side, hp.y) / ext * 0.5 + 0.5;
	vec4 m = textureLod(lid_n, g, 0.0);
	vec3 sn = vec3(m.x * side, m.y, m.z);
	float k = smoothstep(0.0, 0.42, m.w);
	vec4 uv = textureLod(lid_uv, g, 0.0);
	ALBEDO = skin.rgb * textureLod(face, side > 0.0 ? uv.xy : uv.zw, 1.0).rgb * COLOR.rgb;
	if (beat_k > 0.0) { vec4 b = textureLod(beat, side > 0.0 ? uv.xy : uv.zw, 1.0); ALBEDO = mix(ALBEDO, b.rgb, b.a * beat_k); }
	NORMAL = normalize(hv * normalize(mix(sn, normalize(normalize(hn) + soft), k)));
	ROUGHNESS = 0.55; SPECULAR = 0.4;
}
"""
var _lid_mats := {}
var _lid_tex: Array = []
func _lid_mat(key: String, upper: bool, side: float) -> Material:
	if _lid_tex.is_empty():
		var f := FileAccess.open("res://data/hero_lid.json", FileAccess.READ)
		if f == null: return null
		var d = JSON.parse_string(f.get_as_text())
		if typeof(d) != TYPE_DICTIONARY: return null
		var n := int(d.n); var a := PackedFloat32Array(); var u := PackedFloat32Array(); var v: Array = d.d
		for i in n * n:
			for q in 4: a.append(float(v[i * 8 + q])); u.append(float(v[i * 8 + 4 + q]))
		_lid_tex = [ImageTexture.create_from_image(Image.create_from_data(n, n, false, Image.FORMAT_RGBAF, a.to_byte_array())), ImageTexture.create_from_image(Image.create_from_data(n, n, false, Image.FORMAT_RGBAF, u.to_byte_array())), float(d.e)]
	var sh := Shader.new(); sh.code = LID_SHADER
	var m := ShaderMaterial.new(); m.shader = sh
	m.set_shader_parameter("lid_n", _lid_tex[0]); m.set_shader_parameter("lid_uv", _lid_tex[1]); m.set_shader_parameter("ext", _lid_tex[2])
	m.set_shader_parameter("face", load(FACE_TEX % "face_albedo")); m.set_shader_parameter("skin", Color("c4824f")); m.set_shader_parameter("side", side)
	m.set_shader_parameter("rot", Basis()); m.set_shader_parameter("soft", Vector3(0, 0.05, 0.35) if upper else Vector3(0, 0.45, 0.55))
	_lid_mats[key] = m
	return m

# a smooth tube through a list of points, radius per point (elliptical: ry scales the radius in the up direction). Replaces the old chains of beads.
func _tube(mi: MeshInstance3D, pts: Array, rad: Array, ry := 1.0, ring := 8) -> void:
	var n := pts.size()
	var vs := PackedVector3Array(); var ns := PackedVector3Array(); var idx := PackedInt32Array()
	for i in n:
		var tg: Vector3 = (pts[mini(i + 1, n - 1)] - pts[maxi(i - 1, 0)]).normalized()
		var u := Vector3(0, 0, 1).cross(tg).normalized()
		if u.length() < 0.01: u = Vector3.UP
		var v := tg.cross(u).normalized()
		for k in ring:
			var a := TAU * k / ring
			var d := u * cos(a) * 0.85 + v * sin(a) * ry
			vs.append(pts[i] + d * float(rad[i])); ns.append((u * cos(a) + v * sin(a) / maxf(ry, 0.01)).normalized())
	for i in n - 1:
		for k in ring:
			var a := i * ring + k; var b := i * ring + (k + 1) % ring
			idx.append(a); idx.append(a + ring); idx.append(b); idx.append(b); idx.append(a + ring); idx.append(b + ring)
	var arr := []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_INDEX] = idx
	var am: ArrayMesh = mi.mesh
	am.clear_surfaces(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)

# skin: faint mottling and grain so the face is not a flat plastic colour. Deliberately low contrast - it only has to
# break the surface up, not read as a pattern.
func _skin_tex() -> ImageTexture:
	var n := 256
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var rng := RandomNumberGenerator.new(); rng.seed = 11
	for y in n:
		for x in n:
			var u := float(x) / n; var v := float(y) / n
			var blotch := 0.5 + 0.5 * sin(u * TAU * 2.0 + sin(v * TAU * 3.0) * 1.4) * sin(v * TAU * 2.0 + sin(u * TAU * 3.0) * 1.1)
			var pore := rng.randf() - 0.5
			# a near-white modulation: the material multiplies this by albedo_color, so the mean must stay ~1.0
			var g := clampf(1.0 + (blotch - 0.5) * 0.07 + pore * 0.03, 0.88, 1.0)
			img.set_pixel(x, y, Color(g, g, g, 1.0))
	return ImageTexture.create_from_image(img)

func _tooth_tex() -> ImageTexture:         # a single tooth: ivory body, shaded incisal edge at v=0 (bottom), gum shadow at v=1 (top)
	var w := 12; var h := 24
	var img := Image.create(w, h, false, Image.FORMAT_RGBA8)
	for y in h:
		for x in w:
			var vy := float(y) / (h - 1)                                                       # CylinderMesh: v=0 at the bottom
			var c := Color("fbf6e8")
			c = c.lerp(Color("e6dcc2"), smoothstep(0.22, 0.0, vy) * 0.55)                      # incisal edge: a soft translucent line, not a dark smudge
			c = c.lerp(Color("c9aa7d"), smoothstep(0.76, 1.0, vy) * 0.60)                      # gum shadow: the row tucks under the lip
			var sx := absf(float(x) / (w - 1) * 2.0 - 1.0)
			c = c.lerp(Color("d9c8a6"), smoothstep(0.55, 1.0, sx) * 0.50)                      # round the sides
			img.set_pixel(x, y, c)
	return ImageTexture.create_from_image(img)

func _iris_tex() -> ImageTexture:
	var n := 128
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var dark := Color("4a2810"); var mid := Color("96592a"); var light := Color("dba24a"); var amber := Color("f2c570"); var limb := Color("2a1508")
	for y in n:
		for x in n:
			var u := (x + 0.5) / n * 2.0 - 1.0; var v := (y + 0.5) / n * 2.0 - 1.0
			var r := sqrt(u * u + v * v); var a := atan2(v, u)
			var fib := 0.5 + 0.5 * sin(a * 31.0 + sin(a * 9.0) * 1.7) * (0.55 + 0.45 * sin(a * 13.0 + r * 5.0))        # radial fibres
			var col := mid.lerp(light, clampf(fib * (1.0 - r) * 1.6, 0.0, 1.0))
			col = col.lerp(dark, smoothstep(0.6, 0.92, r) * 0.45)
			col = col.lerp(amber, (1.0 - smoothstep(0.32, 0.55, r)) * 0.75)         # amber collar round the pupil
			col = col.lerp(limb, smoothstep(0.86, 0.98, r) * 0.8)                         # dark limbal ring
			if r < 0.34: col = Color("0b0604")
			img.set_pixel(x, y, Color(col.r, col.g, col.b, 1.0))
	return ImageTexture.create_from_image(img)

var fc := {}                  # soft tissue: only a fraction of how far a coupling spring is behind its pose
var _fcs := {}                # the coupling springs' lagged values
var _cp := {}                 # exact coupling targets: part of the skeleton's pose, never a driver of it
# Soft tissue gains, per coupling: 0 would be pure bone/tendon, 1 the old full-lag pull. Cheeks (ns/nf) and the chin (ch)
# are the fleshiest and keep the most trail; the eyes and the brow bone keep very little.
const FSOFT := {"bo": 0.14, "bi": 0.14, "lid": 0.18, "sq": 0.25, "ns": 0.35, "nf": 0.3, "ch": 0.3, "mw": 0.16, "sm": 0.16, "hp": 0.1, "tt": 0.25}

# The face has the same two layers as the body. _raw() is the expression the choreography asked for; _pose_v() adds the
# exact couplings, and it is all the structural parts read: jaw, lids, eye bones, brow bones, lip row, head. _fp() adds
# the muscles on top - a small share of the lag of a spring chasing that pose. A muscle can never move a bone off the
# expression, so a blink lands on the frame it was asked for and the flesh catches up afterwards.
func _raw(k: String) -> float: return float(fx.get(k, 0.0)) + float(fo.get(k, 0.0))
func _pose_v(k: String) -> float: return _raw(k) + float(_cp.get(k, 0.0))
func _fp(k: String) -> float: return _pose_v(k) + float(fc.get(k, 0.0))

# Muscles never work alone. A smile pulls the cheeks into the eyes and drops the outer brow, an open jaw lifts the brows and flares the nose,
# a scowl wrinkles the nose, tightens the lips and pushes the chin up, sadness bunches the chin and lifts the inner brows. Those relationships
# are now part of the pose (t below); what lags is only the soft tissue riding on it.
func _couple(dt: float) -> void:
	var sm := float(fx.get("sm", 0.0)); var mo := clampf(_raw("mo"), 0.0, 1.0)
	var bi := float(fx.get("bi", 0.0)); var bo := float(fx.get("bo", 0.0)); var lid := float(fx.get("lid", 0.5))
	var pf := float(fx.get("pf", 0.0)); var pu := float(fx.get("pu", 0.0)); var sq := float(fx.get("sq", 0.0))
	var glare := maxf(pf, maxf(0.0, -bi) * 0.8)
	var up := maxf(0.0, sm); var dn := maxf(0.0, -sm)
	var brow_up := clampf((bi + bo) * 0.5, 0.0, 1.0)
	var t := {
		"bo": -up * 0.14 + mo * 0.12 + dn * 0.05,                 # smile pulls the outer brow down; a shout lifts it
		"bi": mo * 0.1 + dn * 0.3 + glare * -0.1,                 # sadness lifts the inner brow
		"lid": brow_up * 0.28 - glare * 0.1 - dn * 0.06 + mo * 0.06,    # raised brows open the eyes, scowls and sadness narrow them
		"sq": glare * 0.15,
		"ns": glare * 0.35 + dn * 0.05 + sq * 0.1,                # snarl wrinkles the nose
		"nf": mo * 0.4 + glare * 0.2 + pu * -0.1,                 # the nostrils flare when he shouts or snarls
		"ch": glare * 0.4 + dn * 0.55 + pu * 0.3 - mo * 0.2,      # chin pushes up under a scowl, a frown or a pucker
		"mw": -glare * 0.15 + up * 0.12 - pu * 0.1,
		"sm": -glare * 0.12 + mo * 0.04,
		"hp": mo * 0.025 - dn * 0.03 + brow_up * 0.015,           # the head tips back a touch when the jaw drops, forward when sad
		"tt": glare * 0.3 * (1.0 if mo > 0.1 else 0.0),
	}
	var lag := {"bo": 18.0, "bi": 18.0, "lid": 14.0, "sq": 12.0, "ns": 10.0, "nf": 10.0, "ch": 8.0, "mw": 12.0, "sm": 9.0, "hp": 6.0, "tt": 10.0}
	_cp = t
	for k in t:
		var target := float(t[k]); var rate: float = float(lag[k])
		var cur: float = _fcs.get(k, target)
		cur = lerpf(cur, target, 1.0 - exp(-dt * rate))
		_fcs[k] = cur
		fc[k] = (cur - target) * float(FSOFT.get(k, 0.2))       # trailing flesh, never the pose itself

# shapes every face part from the current parameters
func _apply_face() -> void:
	if fr.is_empty() or fx.is_empty(): return
	var blink := maxf(_blink_k, _shut)       # a move can hold the eyes shut (the thrust's strain) through the same smooth path as a blink
	for s: float in [-1.0, 1.0]:
		var sd := "l" if s < 0 else "r"
		var ex: float = fr["ex_" + sd]
		# upper lid: its lower edge sits at 0.0084 (closed) .. 0.042 (wide); below half-open it grows taller so it can cover the eye
		var bis := _pose_v("bi") + _pose_v("biL" if s < 0 else "biR")
		var bos := _pose_v("bo") + _pose_v("boL" if s < 0 else "boR")
		var pf := _pose_v("pf")
		var glare := maxf(pf, maxf(0.0, -bis) * 0.8)
		var Ls := "lidL" if s < 0 else "lidR"
		var sq := clampf(_pose_v("sq") + _pose_v("wet") * 0.15 + maxf(0.0, _pose_v("sm")) * 0.2, 0.0, 1.0)
		var lidv := clampf(_pose_v("lid") + _pose_v(Ls) - _pose_v("sq") * 0.04 - glare * 0.05 - maxf(0.0, _pose_v("sm") - 0.3) * 0.04, 0.0, 1.0)
		lidv = maxf(lidv, minf(_pose_v("lid") + _pose_v(Ls), 0.1))
		if lidv >= 0.12: lidv = maxf(lidv, 0.34)        # a half-lidded look still shows most of the iris
		lidv *= (1.0 - blink)
		var tilt := clampf(glare * 0.42 - maxf(0.0, bis) * 0.24 - maxf(0.0, -_pose_v("sm")) * 0.12, -0.22, 0.26)
		var ew := _pose_v("ew")
		var gxv := clampf(_pose_v("gx"), -1.2, 1.2); var gyv := clampf(_pose_v("gy"), -1.2, 1.2)
		# upper lid edge: elevation above the middle of the eye (radians). The lid rides down a little when he looks down.
		var shut := maxf(blink, 1.0 - smoothstep(0.0, 0.08, lidv))      # a wink holds the lid at 0 without a blink: it closes the same way
		var au := lerpf(-0.16, 0.72, pow(lidv, 0.8)) + gyv * 0.15 + ew * 0.16 - shut * 0.12   # v23: almond opening (was up to 0.82: a round, staring eye); shut, it comes further down
		var al := -0.38 + sq * 0.36 + _pose_v("wet") * 0.08 + shut * 0.55 - maxf(0.0, gyv) * 0.06
		# shut eyes: the lower lid only rises to just over the upper lid's edge. Its shell covers 0.8 rad below its top,
		# so raising it further (blink + squint put it at +0.17..+0.4) slid the whole band up and bared the bottom of the ball
		al = lerpf(al, minf(al, au + 0.24), shut)      # + 0.14 for the arched edges (_lid_edge)
		var ec: Vector3 = fr["ec_" + sd]
		(fr["lid_" + sd] as Node3D).rotation = Vector3(-au, 0, s * tilt)
		(fr["low_" + sd] as Node3D).rotation = Vector3(-al, 0, s * tilt * lerpf(0.35, 1.0, blink))   # shut, it takes the upper lid's tilt, or a scowl opens a wedge at one corner
		for lk in [["lidu_" + sd, "lid_" + sd], ["lidl_" + sd, "low_" + sd]]:
			if _lid_mats.has(lk[0]): (_lid_mats[lk[0]] as ShaderMaterial).set_shader_parameter("rot", (fr[lk[1]] as Node3D).basis.orthonormalized())
		var ball: Node3D = fr["white_" + sd]
		ball.rotation = Vector3(-clampf(gyv * 0.4, -0.5, 0.5), clampf(gxv * 0.5, -0.65, 0.65) + s * 0.02, 0)
		ball.scale = Vector3.ONE * (1.0 + ew * 0.05)
		var pd := 1.0 + _fp("pd") * 0.6 + ew * 0.35
		(fr["pupil_" + sd] as Node3D).scale = Vector3(pd, pd, 1.0)
		# catchlights sit on the cornea in front of the iris, only while the eye is open enough to show them
		var ic := Basis.from_euler(ball.rotation) * Vector3(0, 0, EYE_R)
		var rs := EYE_R + 0.0012
		var p1 := (ic + Vector3(0.40 * IRIS_R * s, minf(0.45 * IRIS_R, EYE_R * (sin(maxf(au, -0.2) - 0.115)) - ic.y), 0.0)).normalized() * rs   # v23: inside the smaller iris
		var p2 := (ic + Vector3(-0.36 * IRIS_R * s, -0.36 * IRIS_R, 0.0)).normalized() * rs
		var sh: Node3D = fr["shine_" + sd]; sh.position = p1   # its parent node already sits at the eye centre (ec); adding ec again threw the dot 13 cm out
		sh.visible = asin(clampf(p1.y / rs, -1.0, 1.0)) < au - 0.07 and p1.z > 0.0
		var sh2: Node3D = fr["shine2_" + sd]; sh2.position = p2   # same: parent is at ec
		sh2.visible = asin(clampf(p2.y / rs, -1.0, 1.0)) > al + 0.06 and p2.z > 0.0 and sh.visible
		var lwy := (EYE_R + 0.0022) * sin(al)
		var lwz := (EYE_R + 0.0022) * cos(al)
		# tears: glistening band on the lower lid, a streak down the cheek and a drop that runs along it
		var wet := _fp("wet"); var te := _fp("te")
		var wn: Node3D = fr["wet_" + sd]
		wn.visible = wet > 0.04
		wn.position = ec + Vector3(0, lwy + 0.0014, lwz - 0.0012); wn.scale = Vector3(1.0, 0.12 + wet * 0.16, 0.5)
		var st: Node3D = fr["streak_" + sd]
		var drop: Node3D = fr["drop_" + sd]
		st.visible = te > 0.08; drop.visible = te > 0.08
		if te > 0.08:
			var x := ex * (1.1 + 0.04 * te)
			var ln := 0.02 + te * 0.055
			var ym := 0.0 - ln * 0.5 - 0.004
			st.position = Vector3(x, ym, hz(x, ym) + 0.0015)
			st.scale = Vector3(1, ln / 0.04, 0.7)
			var ph := fmod(_clock * (0.35 + te * 0.4) + (0.0 if s < 0 else 0.45), 1.0)
			var dy := -0.004 - ln * ph
			drop.position = Vector3(x, dy, hz(x, dy) + 0.003)
			drop.scale = Vector3(1, 1.5, 1) * (0.7 + te * 0.5) * (1.0 - ph * 0.4)
		# brows: the ridge bone carries the raise and the tilt - those are the pose. The three pieces keep only their
		# shape, pinch (pf) and scowl overhang: small local offsets riding on the bone, never the thing that moves it.
		# a brow can only come down so far: stacked scowls (mood + a move's strain + the glare coupling) reached bi -1.65
		# and put the brows below the eyes. BROW_LOW caps the drop and the tilt at a strong scowl's worth.
		bis = clampf(bis, BROW_LOW, 0.72); bos = clampf(bos, BROW_LOW, 0.72)
		var bdrop := maxf(0.0, -bis)
		var bz := s * clampf(-0.14 + 0.36 * (bos - bis) + 0.30 * pf, -0.45, 0.45)
		var bry := 0.062 + 0.015 * bis + 0.012 * bos
		var brp := Vector3(0.043 * s, bry, 0.081 + 0.004 * glare)
		var br: Node3D = fr["brow_" + sd]
		br.rotation.z = bz; br.position = brp
		# the inner end pinches toward the nose on a scowl, but never past BROW_IN_MIN: a hard pinch plus a deep drop
		# (the thrust's strain: pf ~1.2, drop ~1.5) brought both ends to 4 mm off the midline and they met as one brow
		var bi_y := 0.063 + 0.014 * bis - 0.010 * pf
		var bo_y := 0.059 + 0.013 * bos - 0.006 * pf - 0.005 * bdrop
		var bdy := clampf(bi_y - bo_y, -0.011, 0.011)      # cap inner/outer vertical spread so pain/sad stays anatomical (never a diagonal stick into the hairline)
		var bmid := (bi_y + bo_y) * 0.5
		bi_y = bmid + bdy * 0.5; bo_y = bmid - bdy * 0.5
		var biw := Vector3(maxf(BROW_IN_MIN, 0.028 - 0.012 * pf - 0.006 * bdrop) * s, bi_y, 0.087 + 0.004 * glare)
		var bo_w := Vector3(0.058 * s - 0.005 * pf * s, bo_y, 0.074 + 0.003 * glare)
		var arch := 0.003 + 0.0035 * clampf((bos + bis) * 0.5, -0.5, 1.0) - 0.0035 * glare       # the brow arches when raised and flattens when scowling
		var bi_z := PI / 2 + s * clampf(0.1 + 0.5 * (bos - bis) + 0.35 * pf, -0.75, 0.85)
		var bo_z := PI / 2 + s * clampf(-0.42 + 0.45 * (bos - bis) + 0.30 * pf, -0.8, 0.65)
		var bm_w := Vector3(0.043 * s - 0.008 * pf * s, (biw.y + bo_w.y) * 0.5 + arch, 0.081 + 0.004 * glare)
		var bm_z := (bi_z + bo_z) * 0.5
		fr["browpts_" + sd] = [biw, bm_w, bo_w]
		# map the wanted world transforms back into bone space: the bone supplies the pose, these locals only keep the brow's shape
		var inv := Basis.from_euler(Vector3(0, 0, -bz))
		var bi: MeshInstance3D = fr["bi_" + sd]
		bi.position = inv * (biw - brp); bi.rotation = (inv * Basis.from_euler(Vector3(0, 0, bi_z))).get_euler()
		var bo: MeshInstance3D = fr["bo_" + sd]
		bo.position = inv * (bo_w - brp); bo.rotation = (inv * Basis.from_euler(Vector3(0, 0.45 * s, bo_z))).get_euler()
		var bm: MeshInstance3D = fr["bm_" + sd]
		bm.position = inv * (bm_w - brp); bm.rotation = (inv * Basis.from_euler(Vector3(0, 0.25 * s, bm_z))).get_euler()
	# mouth: half-width w, smile sm lifts corners (frown drops them), pu puckers, sk skews. The jaw bone does the opening
	# (mo), so the lower lip only carries its own shape here and the corner knots ride the jaw with it.
	var sm := _pose_v("sm"); var mo := clampf(_pose_v("mo"), 0.0, 1.0)
	var jb: Node3D = b("jaw")
	jb.rotation = Vector3(JAW_OPEN * mo, 0, 0)
	_skin_jaw(JAW_OPEN * mo)   # v23: the skin below the mouth follows the jaw
	var w := 0.036 * MOUTH_K * (1.0 + 0.5 * _pose_v("mw")) * (1.0 - 0.45 * _pose_v("pu"))
	var A := 0.010 + sm * (0.016 if sm > 0.0 else 0.022)
	var sk := _pose_v("sk")
	for i in (LIP_N if rig_skel == null and not HEAD_FROM_CODE else 0):      # the bead lips are hidden with the rig/code head: placing them cost 1 ms a frame
		var t := float(i) / (LIP_N - 1) * 2.0 - 1.0
		var t2 := t * t
		var x := t * w
		var skw := sk * 0.008 * t
		var yl := -0.0735 + MOUTH_DY + A * (t2 - 0.5) + skw - maxf(0.0, -sm) * 0.008 * t2
		var yu := -0.0635 + MOUTH_DY + A * 0.5 * (t2 - 0.5) + skw + _pose_v("ns") * 0.004 + _pose_v("ul") * 0.008
		# the lips sit on the face: their depth follows the head surface, so they curve back at the corners instead of
		# hanging in the air, and the jaw's drop keeps the lower lip on the receding chin
		var zl := _skin_z(x, yl) + 0.0030 + _pose_v("pu") * 0.006 * (1.0 - 0.5 * t2)
		var zu := _skin_z(x, yu) + 0.0008
		(fr.lipL[i] as Node3D).position = Vector3(x, yl + _pose_v("pu") * 0.003, zl) - JAW_P
		(fr.lipU[i] as Node3D).position = Vector3(x, yu, zu)
	var cav: Node3D = fr.cav
	# The mouth is the gap between the two lip tubes, and its edges are those tubes' inner edges (the jaw swing drops
	# the lower one). The dark interior, the teeth and the tongue are all sized to that gap, so nothing can spill out
	# around a lip and the lips stay the thing you read the expression from.
	var th := JAW_OPEN * mo
	var zu_c := _skin_z(0.0, -0.0635 + MOUTH_DY - 0.25 * A) + 0.0008
	var zl_c := _skin_z(0.0, -0.0735 + MOUTH_DY - 0.5 * A) + 0.0008
	var rl_c := 0.0050 + 0.0060
	var y_top := (-0.0635 + MOUTH_DY - 0.25 * A) - 0.0062 + _pose_v("ul") * 0.008                                    # upper lip's lower edge
	var y_bot := -0.05 + (-0.0735 + MOUTH_DY - 0.5 * A + 0.05) * cos(th) - (zl_c + 0.045) * sin(th) + rl_c     # lower lip's upper edge, after the jaw swing
	var h_win := maxf(0.004, y_top - y_bot)
	var zt := minf(zu_c, zl_c) + 0.0035
	cav.position = Vector3(0, (y_top + y_bot) * 0.5, minf(zu_c, zl_c))
	# cav's glb mesh (mouth_cav_0) is a sphere of radius 0.03 under a ~1.22 object scale, i.e. ~0.036 in rig
	# units - NOT the flattened cup the first draft assumed (that divisor, 0.004, made it 6x too tall and threw a
	# dark disc out under the chin whenever the jaw opened). Scale against the real radius so the cavity covers
	# the mouth window and nothing more.
	cav.scale = Vector3(w / 0.036, h_win / 0.036, 1.0)
	cav.visible = false   # v23: the rig-driven cavity is replaced by _mouth_interior (built from the real lip edges)
	_hair_meshes()
	_mouth_interior(JAW_OPEN * mo, _fp("tg"))
	# teeth: two rows of separate teeth laid along the mouth arc, the upper row hanging from the upper lip and the
	# lower row standing on the lower lip. The gaps between them (and the per-tooth texture) are what make them read
	# as teeth instead of one white plate.
	var show := maxf(_pose_v("tt") * 0.9, mo * 1.2)
	var showk := clampf(show, 0.0, 1.0)
	var t_on := show > 0.18
	var spanw := w * 0.60
	var tth := minf(TOOTH_H * (0.88 + 0.12 * showk), h_win * 0.75)      # the upper row fills most of the opening
	var tth_l := minf(TOOTH_H * 0.55, h_win * 0.4)                        # the lower row only peeks over the lower lip
	for k in TOOTH_U:
		var tu: Node3D = fr.tooth_u[k]
		tu.visible = t_on and TEETH   # TEETH off: the code rows never draw, even when the rig file did not load
		if t_on and TEETH:
			var ft := (float(k) + 0.5) / TOOTH_U * 2.0 - 1.0
			var yu := -0.0635 + MOUTH_DY + A * 0.5 * (ft * ft - 0.5) + sk * 0.008 * ft + _pose_v("ns") * 0.004
			# hang the row off the upper lip's lower edge (its tube radius tapers towards the corners), so a wide open
			# mouth shows the teeth instead of tucking them up behind the lip
			var bt := absf(ft) * 0.7
			var ru := 0.0030 + 0.0020 * (1.0 - bt) + 0.0012 * (1.0 - smoothstep(0.0, 0.35, bt))
			var ht := tth * (1.0 - 0.12 * absf(ft))             # the middle pair is longest: a straight bottom edge reads as a plate
			# the biting edge stays where the mouth opening is, and the root runs up behind the lip: a tooth that starts
			# exactly at the lip line shows its top cap and reads as a floating pill
			var root := 0.0135
			tu.position = Vector3(ft * spanw, yu - ru - ht * 0.5 + root * 0.5, zt - 0.0035 * ft * ft)
			tu.scale = Vector3(2.0 * spanw / TOOTH_U * TOOTH_GAP, ht + root, TOOTH_D)
			tu.rotation.y = ft * 0.10
	var l_on := t_on and mo > 0.45
	if rig_teeth_u != null: _set_hide(rig_teeth_u, 0.0 if t_on else 1.0)
	if rig_teeth_l != null: _set_hide(rig_teeth_l, 0.0 if l_on else 1.0)
	for k in TOOTH_L:
		var tl: Node3D = fr.tooth_l[k]
		tl.visible = l_on and TEETH
		if l_on and TEETH:
			var ft := (float(k) + 0.5) / TOOTH_L * 2.0 - 1.0
			var yl := -0.0735 + MOUTH_DY + A * (ft * ft - 0.5) + sk * 0.008 * ft - maxf(0.0, -sm) * 0.008 * ft * ft
			var rl := 0.0050 + 0.0060 * (1.0 - ft * ft)
			var ht_l := tth_l * (1.0 - 0.12 * absf(ft))
			var root_l := 0.0035
			tl.position = Vector3(ft * spanw, yl + rl + ht_l * 0.5 - root_l * 0.5, zt - 0.001 - 0.0035 * ft * ft) - JAW_P
			tl.scale = Vector3(2.0 * spanw / TOOTH_L * TOOTH_GAP, ht_l + root_l, TOOTH_D)
			tl.rotation.y = ft * 0.10

	# facial muscles. The cheeks, nose wings, folds and the nose tip are part of the merged face mesh now, so their
	# shape comes from the blendshapes (above) and the old per-blob motion is retired. The nostrils are still separate
	# dark detail and the mustache still rides the upper lip, so those keep their motion.
	var sq2 := _fp("sq"); var ns := _fp("ns"); var nf := _fp("nf"); var ch := _fp("ch"); var tg := _fp("tg")
	for m in fr.must:
		var nd: Node3D = m[0]; var b: Vector3 = m[1]; var mt: float = m[2]; var ms: float = m[3]
		var dy := maxf(0.0, sm) * 0.004 * mt * mt + ns * 0.004 - maxf(0.0, -sm) * 0.005 * mt * mt - mo * 0.005 * (1.0 - mt) + sk * 0.003 * ms * mt + _pose_v("ul") * 0.005 * (1.0 - mt)
		var dx := _fp("mw") * 0.006 * mt * ms - _fp("pu") * 0.008 * mt * ms
		nd.position = b + Vector3(dx, dy, 0.0)
	for _lm in _lip_bead_meshes():   # lip bead meshes: hidden (they drew as the red line); lips to be rebuilt
		_lm.visible = false
	for _lp in _lip_slab_meshes():   # v23: the rebuilt lips (GLB lip_upper / lip_lower) are kept visible, in a darker lip colour
		_lp.visible = false   # v26 i: the lips are part of the head skin now (_lip_h); the pads stay loaded for _mouth_capture
	_mouth_meshes()
	var jaw: Node3D = fr.jaw
	jaw.position = Vector3(0, -0.06 + ch * 0.004, 0.02) - JAW_P
	# the chin is part of the merged jaw mesh too, so it rides the jaw bone instead of being nudged on its own
	# deeper muscles: corrugator bunch, cheek puffs, zygomatic lip-corner knots, mentalis dimple, masseter, forehead vein
	var glr := maxf(_fp("pf"), maxf(0.0, -_fp("bi")) * 0.8)
	var bn: Node3D = fr.bunch
	bn.visible = glr > 0.35
	bn.scale = Vector3(0.45 + glr * 0.35, 1.0 + glr * 0.9, 0.35 + glr * 0.2)
	for s: float in [-1.0, 1.0]:
		var sd := "l" if s < 0 else "r"
		# the puffs, lip-corner knots and masseters are merged into the face/jaw meshes as well
		var vn: Node3D = fr["vein_" + sd]
		var rage := clampf(glr + sq2 * 0.5 + ns * 0.4 - 1.25, 0.0, 1.0) * 2.5
		vn.visible = rage > 0.1; vn.scale = Vector3(1, maxf(0.01, minf(1.4, rage)), 0.5)
	var dm: Node3D = fr.dimple
	var mn := clampf(maxf(0.0, -sm) * 0.6 + _fp("pu") * 0.7 + ch * 0.4 - mo * 0.7, 0.0, 1.0)
	dm.visible = mn > 0.15
	dm.position = Vector3(0, -0.092 + mn * 0.003, 0.066) - JAW_P; dm.scale = Vector3(1.4 + mn * 0.6, 0.8 + mn * 0.5, 0.3)
	# skin details: forehead lines with raised brows, the furrow with a scowl, crow's feet with a big smile or squint
	var rz := (_pose_v("bo") + _pose_v("bi") + _pose_v("boL") + _pose_v("boR") + _pose_v("biL") + _pose_v("biR")) * 0.5
	for i in 3:
		var n3: Node3D = fr.fore[i]; var am := clampf((rz - 0.25 - i * 0.14) * 3.0, 0.0, 1.0)
		n3.visible = am > 0.05; n3.scale = Vector3(1, maxf(am, 0.01) * (1.3 - i * 0.15), 0.5)
	var gl := clampf((maxf(_pose_v("pf"), maxf(0.0, -_pose_v("bi")) * 0.8) - 0.2) * 1.6, 0.0, 1.0)
	for n3 in fr.glab:
		(n3 as Node3D).visible = gl > 0.05; (n3 as Node3D).scale = Vector3(1, maxf(gl, 0.01), 0.5)
	var cr := clampf((maxf(0.0, sm) * 0.6 + sq2 * 0.8 - 0.35) * 1.6, 0.0, 1.0)
	for n3 in fr.crow:
		(n3 as Node3D).visible = cr > 0.05; (n3 as Node3D).scale = Vector3(1, maxf(cr, 0.01), 0.5)
	var tn2: Node3D = fr.tongue
	tn2.visible = false   # v23: the tongue is drawn inside the mouth interior (_mouth_interior)
	tn2.position = Vector3(0, -0.0715 + MOUTH_DY, minf(zu_c, zl_c) - 0.001) - JAW_P
	tn2.scale = Vector3(1.2, 0.5 + tg * 0.2, 0.45 + tg * 0.25)
	# The fleshy expressions come from the file's blendshapes (sculpted in Blender), riding on top of the bones. This
	# is the shape-key path: a real smile/squint sculpt instead of bone-rotated blobs.
	var hg := rig_mesh.get(fr.get("head")) as MeshInstance3D
	if hg != null:
		var si := hg.find_blend_shape_by_name("smile")
		if si >= 0: hg.set_blend_shape_value(si, clampf(sm, 0.0, 1.0))
		var qi := hg.find_blend_shape_by_name("squint")
		if qi >= 0: hg.set_blend_shape_value(qi, clampf(sq2, 0.0, 1.0))
		var fi := hg.find_blend_shape_by_name("frown")
		if fi >= 0: hg.set_blend_shape_value(fi, clampf(-sm, 0.0, 1.0))
		var pi := hg.find_blend_shape_by_name("pucker")
		if pi >= 0: hg.set_blend_shape_value(pi, clampf(_pose_v("pu"), 0.0, 1.0))
		var bi2 := hg.find_blend_shape_by_name("brow")
		if bi2 >= 0: hg.set_blend_shape_value(bi2, clampf(maxf(_pose_v("bo"), _pose_v("bi")), 0.0, 1.0))
		var ni := hg.find_blend_shape_by_name("snarl")
		if ni >= 0: hg.set_blend_shape_value(ni, clampf(_pose_v("ns"), 0.0, 1.0))
		var ui := hg.find_blend_shape_by_name("lip_up")
		if ui >= 0: hg.set_blend_shape_value(ui, clampf(_pose_v("ul"), 0.0, 1.0))

# eases the face toward its target; called from pose() (uses real time, so no extra plumbing in main.gd)
func face_update() -> void:
	if fx.is_empty(): return
	var now := Time.get_ticks_msec()
	var dt := clampf((now - _last_ms) / 1000.0, 0.001, 0.1) if _last_ms > 0 else 0.016
	if fixed_dt > 0.0: dt = fixed_dt     # recording: fixed time step
	_last_ms = now; _clock += dt
	if react_t > 0.0:
		react_t -= dt
		if react_t <= 0.0: _set_target(base_expr)
	# every muscle group is a damped spring with its own speed: eyes snap, brows and mouth follow with a little overshoot, the jaw bounces, tears build slowly
	var steps := 2
	var hh := dt / steps
	for _i in steps:
		for key in fx_t:
			var pr: Array = SPR.get(key, [12.0, 1.0])
			var x: float = fx.get(key, 0.0); var v: float = fx_v.get(key, 0.0)
			# implicit step: stable at any frame rate. The explicit one blew up to infinity below ~20 fps and took the brows and mustache with it
			var wh: float = pr[0] * hh
			v = (v + (float(fx_t[key]) - x) * pr[0] * wh) / (1.0 + 2.0 * pr[1] * wh + wh * wh)
			fx[key] = x + v * hh; fx_v[key] = v
	fo["tw1"] = sin(_clock * 3.1) * sin(_clock * 1.3 + 1.0); fo["tw2"] = sin(_clock * 2.3 + 2.0) * sin(_clock * 0.9)
	var fam: String = expr_fam.get(expr_name, "calm")
	# eyes: follow the gaze target, with small darting jumps (not while staring)
	var stare := clampf(_fp_raw("fix"), 0.0, 1.0)
	_sac_t -= dt
	if _sac_t < 0.0:
		_sac_t = randf_range(0.5, 2.2) * (1.8 if fam == "fatigue" else 1.0)
		_sac = Vector2(randf_range(-0.28, 0.28), randf_range(-0.2, 0.2)) * (1.0 - stare)
	_gz = _gz.lerp(gaze, 1.0 - exp(-dt * 14.0))
	fo["gx"] = clampf(_gz.x * 0.9 + _sac.x, -1.2, 1.2) * (1.0 - stare * 0.6)
	fo["gy"] = clampf(_gz.y * 0.8 + _sac.y, -1.2, 1.2) * (1.0 - stare * 0.6)
	# brows: now and then one lifts a little; breathing nudges the mouth and chest-driven head bob
	_brow_t -= dt
	if _brow_t < 0.0: _brow_t = randf_range(1.2, 3.5); _brow_k = randf_range(0.12, 0.3)
	_brow_k = maxf(0.0, _brow_k - dt * 0.5)
	fo["bo"] = _brow_k * (1.0 - stare); fo["bi"] = _brow_k * 0.4 * (1.0 - stare)
	fo["boL"] = sin(_clock * 0.8) * 0.03; fo["boR"] = sin(_clock * 0.8 + 2.1) * 0.03     # the two brows never quite match
	var breath := 0.5 + 0.5 * sin(_clock * 1.7)
	fo["mo"] = breath * 0.018 + talk * (0.1 + 0.3 * absf(sin(_clock * 11.0)) * (0.6 + 0.4 * sin(_clock * 4.3)))
	fo["mw"] = talk * 0.3 * sin(_clock * 6.5); fo["pu"] = talk * 0.2 * maxf(0.0, sin(_clock * 6.5 + 2.0))
	# the upper lip has to move too, or the mouth only flaps its jaw: it lifts on the open vowels and drops back onto the
	# lower lip for the closed ones (which is what makes speech read as speech and not as a hinged jaw)
	fo["ul"] = talk * (0.55 * absf(sin(_clock * 8.5)) - 0.15 + 0.2 * sin(_clock * 3.9))
	fo["bo"] += talk * 0.12 * maxf(0.0, sin(_clock * 5.0)); fo["bi"] += talk * 0.08 * maxf(0.0, sin(_clock * 5.0 + 0.6))   # speech punctuates with the brows
	fo["ch"] = talk * 0.25 * absf(sin(_clock * 11.0 + 0.5))                                                                  # and the chin bobs behind the jaw
	if sing >= 0.0:      # a real mouth track (the title song): the jaw follows the voice, not a clock
		fo["mo"] = breath * 0.018 + sing * 0.62; fo["mw"] = sing * 0.10 * sin(_clock * 3.1); fo["ul"] = sing * 0.35; fo["ch"] = sing * 0.1
	fo["bo"] -= _blink_k * 0.05; fo["bi"] -= _blink_k * 0.04          # brows dip with each blink
	# strain (a move's "strain", 0..1, e.g. the thrust at full extension): eyes squeezed, nose wrinkled, teeth clenched
	# behind stretched lips, brows hauled down, jaw set. Keys nothing else writes are assigned, so they fall back to 0.
	var stn := clampf(float(_G.get("strain", 0.0)) * gk, 0.0, 1.0)
	var shut := clampf(float(_G.get("shut", 0.0)) * gk, 0.0, 1.0)
	var wide := clampf(float(_G.get("wide", 0.0)) * gk, 0.0, 1.0)
	_shut = shut
	# The mouth closes and presses (the teeth are off, so an open clench reads as a gasp): mo cancels the mood's opening.
	# The squint only goes deep once the lids are shut (a deep squint on open eyes draws dark patches under them).
	fo["sq"] = 0.12 * stn + 0.5 * stn * shut; fo["ns"] = 0.85 * stn; fo["nf"] = 0.4 * stn; fo["pf"] = 0.6 * stn; fo["sm"] = -0.4 * stn
	fo["lid"] = 0.25 * wide * (1.0 - stn); fo["ew"] = 0.3 * wide * (1.0 - stn)
	fo["mw"] += 0.6 * stn; fo["bi"] -= 0.3 * stn; fo["bo"] -= 0.15 * stn; fo["mo"] -= 0.3 * stn; fo["ch"] += 0.6 * stn
	_couple(dt)
	# blinking: gap and length depend on the feeling (fear flutters, tiredness drags)
	if auto_blink:
		_blink_t -= dt
		var half := 0.14 if fam == "fatigue" else 0.08
		if _blink_t < 0.0: _blink_t = BLINK.get(fam, 3.4) * randf_range(0.7, 1.3)
		if _blink_t < 0.0 and _blink_t > -2.0 * half:
			var p := (_blink_t + 2.0 * half) / (2.0 * half)      # 0 at the start of the blink, 1 at the end
			# a real blink is not a symmetric ramp: the lid snaps shut in the first third and lifts back more slowly
			_blink_k = smoothstep(0.0, 0.30, p) if p < 0.30 else 1.0 - smoothstep(0.30, 1.0, p)
		else:
			_blink_k = 0.0
	else: _blink_k = 0.0
	_apply_face()

func _mouth_meshes() -> void:
	if rig_skel != null or HEAD_FROM_CODE: return          # the mouth tubes are skipped when the code head or rig file is active
	var up: Array = []; var lo: Array = []; var ru: Array = []; var rl: Array = []
	var mo := clampf(_pose_v("mo"), 0.0, 1.0)
	for i in LIP_N:
		var t := float(i) / (LIP_N - 1) * 2.0 - 1.0
		var u: Vector3 = (fr.lipU[i] as Node3D).position; var l: Vector3 = (fr.lipL[i] as Node3D).position
		var bow := 1.0 - smoothstep(0.0, 0.35, absf(t))               # the upper lip has a centre bow and tapers to the corners
		up.append(u + Vector3(0, 0.0008 * bow, 0.0004 * bow)); lo.append(l - Vector3(0, 0.0005, 0))
		ru.append(0.0030 + 0.0020 * (1.0 - absf(t)) + 0.0012 * bow); rl.append(0.0034 + 0.0042 * (1.0 - t * t))
	_tube(fr.lipUm, up, ru, 0.85); _tube(fr.lipLm, lo, rl, 0.95)
	for side in 2:
		var pts: Array = []; var rr: Array = []
		for m in fr.must:
			if (m[3] < 0.0) == (side == 0):
				var mp: Vector3 = (m[0] as Node3D).position
				if pts.is_empty(): pts.append(Vector3(-mp.x * 0.8, mp.y, mp.z)); rr.append(0.0125)        # carry on past the middle so the two halves join
				pts.append(mp); rr.append(lerpf(0.0130, 0.0050, pow(m[2], 0.85)) * 0.95)
		_tube(fr["mustm_l" if side == 0 else "mustm_r"], pts, rr, 1.0, 10)

func _set_hide(mi: MeshInstance3D, v: float) -> void:
	var m := mi.mesh
	if m == null: return
	for i in m.get_blend_shape_count():
		if m.get_blend_shape_name(i) == "hide":
			mi.set_blend_shape_value(i, v)
			return

func _fp_raw(k: String) -> float: return float(fx.get(k, 0.0))

func _thin_torus() -> TorusMesh:
	var t := TorusMesh.new(); t.inner_radius = 0.985; t.outer_radius = 1.0; t.rings = 48; t.ring_segments = 6; return t

# ---------- pose ----------
# Two layers, and only two.
#
# BONES carry the pose. A move is a "target" (pelvis, spine, chest, neck, head, shoulders, where each foot should be) and
# the bone does exactly that: a hand lands on the beat, a foot lands where it was put, and the pose he holds at the end of
# a move is the target, not something the springs drifted to. The legs are solved with two-bone IK from the pelvis down to
# the foot targets: feet stay planted on the floor, knees and hips bend around them, and steps, taps and hops are just foot
# targets that move.
#
# MUSCLES are the layer on top: flesh that trails the bone it hangs on. _muscle() springs toward the bone's exact value and
# gives back that value plus a fraction of how far the spring is behind, so the flesh only shows while he is moving and the
# bone's pose is never moved by it. That is why the dance no longer needs leads like the old CLAP_LEAD (0.1094 beat) to
# compensate for springs arriving late: the target *is* the pose. Gains are the knob, and they are per bone: 0 means the
# part is all bone and tendon (hands, feet), and anything above it is how much soft tissue shows.
const MUSCLE := {           # bone family -> [stiffness, gain]
	"pelvis": [15.0, 0.12], "spine": [16.0, 0.08], "chest": [17.0, 0.14],
	"neck": [18.0, 0.10], "head": [19.0, 0.16],
	"clav": [20.0, 0.08], "shoulder": [22.0, 0.08], "elbow": [26.0, 0.04], "hand": [30.0, 0.0],
	"ankle": [34.0, 0.0],   # the foot target the legs are solved to: a foot is put down, it does not drift
}
const L1 := 0.36            # thigh length
const L2 := 0.34            # shin length
const FOOT_Y := 0.1         # ankle height of a planted foot
const FOOT_X := 0.125       # half stance width
const BPS := 2.0            # dance tempo: beats per second (120 bpm). The fallback beat grid when no external source drives the dance
const BAR := 4.0            # beats per bar (the menu theme is 4/4): gesture phrases lock to this grid when the music gives no bar feed
const SALSA_BEATS := 16.0   # the salsa phrase: 16 beats (4 bars of 4/4), with the turn at beats 12.15-14.9 of it
const FLEX_BEATS := 8.0     # flex: one full left/right show-off cycle every 8 beats (2 bars)
const POWER_BEATS := 8.0      # two bars (was 6 beats: it never met the bar line)
const THRUST_BEATS := 8.0   # thrust: 4 hits on the beat, 4 in double time, 1 big held hit (2 bars)
const SAL_ZL := [0.17, 0.17, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]       # salsa basic, landing positions per beat (forward = +z): left forward on 1
const SAL_ZR := [0.0, 0.0, 0.0, 0.0, -0.17, -0.17, 0.0, 0.0]     # ...right back on 5
const SAL_W := [-1.0, 1.0, -1.0, -1.0, 1.0, -1.0, 1.0, 1.0]      # which foot carries the weight on each beat (-1 left, +1 right)
const CLAP_XL := [-0.195, 0.01, -0.195, -0.195]                  # step-touch (4 beats): step R, touch L, step L, touch R
const CLAP_XR := [0.195, 0.195, 0.195, -0.01]
const CLAP_W := [1.0, 1.0, -1.0, -1.0]
# the clap itself (12 values, as GRIP_*): palms facing, each palm centre 1.3 cm off the midline (0.8 cm into the other palm when
# held still: the arm's lag stops it ~0.8 cm short at speed, so in play the palms just meet). The hands cross as real ones do
# (user's video): the weight-side hand's fingers point forward (28 deg up), the other's up (75 deg), thumbs up. Solved with
# shotter clapfit at beat 0, where the weight is on the right: ON = the arm on the weight side (r), OFF = the other (l).
const CLAP_ON := [-1.022, -0.019, 0.05, -1.497, -0.444, 0.631, -0.381, -1.65, -0.03, 0.0, 0.686, 0.05]
const CLAP_OFF := [-0.95, 0.0, 0.253, -1.566, -0.447, 0.732, 0.459, -1.556, -0.03, 0.0, 0.686, 0.05]
const DISCO_A := [1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0]   # disco point, right arm (bars 1-2, freeze on 15)
const DISCO_C := [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 1.0, 1.0]   # ...left arm (bar 4)    # power: swell, then the shout, every 6 beats
var snap := false           # tests: no muscle trail at all (the bones' pose, nothing on top)
var _snap := false
var _sm := {}
var _pdt := 0.016
var _pms := 0

func _muscle(key: String, fam: String, exact: Vector3) -> Vector3:
	var pr: Array = MUSCLE.get(fam, [16.0, 0.0])
	if _snap or float(pr[1]) <= 0.0:
		_sm.erase(key)
		return exact
	var w: float = pr[0]
	var st: Array = _sm.get(key, [])
	if st.is_empty():
		_sm[key] = [exact, exact * 0.0]
		return exact
	var x = st[0]; var v = st[1]
	var n := 4; var h := _pdt / n
	for _i in n:
		var a = (exact - x) * (w * w) - v * (2.0 * 0.9 * w)
		v += a * h; x += v * h
	st[0] = x; st[1] = v
	return exact + (x - exact) * float(pr[1])

func _neutral() -> Dictionary:
	return {"pel": Vector3(0, 0.834, 0), "pr": Vector3.ZERO, "sp": Vector3(0.02, 0, 0), "ch": Vector3.ZERO, "nk": Vector3.ZERO, "hd": Vector3.ZERO, "shl": 0.0, "shr": 0.0,
		"fl": Vector3(-FOOT_X, FOOT_Y, 0), "fr": Vector3(FOOT_X, FOOT_Y, 0), "fyl": 0.08, "fyr": 0.08, "fpl": 0.0, "fpr": 0.0, "spin": 0.0}

const MKEYS := ["pel", "pr", "sp", "ch", "nk", "hd", "shl", "shr", "fl", "fr", "fyl", "fyr", "fpl", "fpr", "spin"]
func _mix(a: Dictionary, b: Dictionary, k: float) -> Dictionary:
	var o := {}
	for key in MKEYS: o[key] = lerp(a[key], b[key], k)
	return o

# from move a to move b, x = 0..1: the body flows across, and the feet step over one after the other (a foot that has to move is
# picked up while the other carries the weight; both used to slide along the floor)
func _hand_over(a: Dictionary, b: Dictionary, x: float) -> Dictionary:
	var A := a.duplicate(); A.spin = float(b.spin) + wrapf(float(a.spin) - float(b.spin), -PI, PI)      # never unwinds a finished turn
	var M := _mix(A, b, _ss(0.0, 1.0, x))
	for q in [["l", 0.05, 0.55], ["r", 0.45, 0.95]]:
		var sd: String = q[0]; var k := _ss(q[1], q[2], x)
		var p: Vector3 = a["f" + sd]; var n: Vector3 = b["f" + sd]
		var far := Vector2(p.x - n.x, p.z - n.z).length()
		var f := p.lerp(n, k); f.y += minf(0.05, far * 0.6) * pow(sin(PI * clampf((x - q[1]) / (q[2] - q[1]), 0.0, 1.0)), 1.5)
		M["f" + sd] = f
		M["fy" + sd] = lerpf(a["fy" + sd], b["fy" + sd], k); M["fp" + sd] = lerpf(a["fp" + sd], b["fp" + sd], k)
	return M

# the same for a gesture's own parts (arms, fingers, the face cues)
const GDEF := {"fing_l": 0.38, "fing_r": 0.38, "fspr_l": 1.0, "fspr_r": 1.0, "ftw": 0.0, "strain": 0.0, "shut": 0.0, "wide": 0.0, "bird_l": 0.0, "bird_r": 0.0, "up_l": 0.0, "up_r": 0.0}
func _gmix(a: Dictionary, b: Dictionary, k: float) -> Dictionary:
	var o := {}
	for sd in ["arm_l", "arm_r"]: o[sd] = _al(a[sd], b[sd], k)
	for key in GDEF:
		if a.has(key) or b.has(key): o[key] = lerpf(float(a.get(key, GDEF[key])), float(b.get(key, GDEF[key])), k)
	return o

func _move_hula(phase: float, bank: float) -> Dictionary:
	var c := cos(phase); var s := sin(phase)
	var M := _neutral()
	M.pel = Vector3(c * 0.07, 0.79 + 0.02 * sin(phase * 2.0 + 0.5), s * 0.05)      # the hip circle, with the knees kept soft under it
	M.pr = Vector3(0, s * 0.15, -c * 0.11)
	M.sp = Vector3(0.03, -s * 0.08, c * 0.09 + bank * 0.12)
	M.ch = Vector3(0, -s * 0.1, 0)
	M.nk = Vector3(0.05 * sin(phase * 2.0 + 0.8), s * 0.08, -c * 0.06)          # the neck nods with the hips and leans against the sway; the head follows a beat later
	M.hd = Vector3(0.04 * sin(phase * 2.0 + 1.5), s * 0.07, c * 0.05)
	var fl := smoothstep(0.05, 0.85, maxf(0.0, c)); var fr := smoothstep(0.05, 0.85, maxf(0.0, -c))       # the foot opposite the hip's shift unweights: the heel peels, then the foot steps out and touches back down
	M.fl = Vector3(-FOOT_X - 0.035 * fl, FOOT_Y + 0.04 * fl, 0.02 * fl); M.fpl = 0.55 * fl
	M.fr = Vector3(FOOT_X + 0.035 * fr, FOOT_Y + 0.04 * fr, 0.02 * fr); M.fpr = 0.55 * fr
	return M

func _ss(a: float, b: float, x: float) -> float:      # smootherstep: no jump in speed or in acceleration at either end
	var t := clampf((x - a) / (b - a), 0.0, 1.0)
	return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)

func _give(f: float) -> float:      # the knees' give on a beat, f = 0..1 through the beat: 1 on it, 0 between (was pow(1 - f, 2): it jumped from 0 to 1 in one frame on every beat)
	return pow(0.5 + 0.5 * cos(TAU * f), 1.35)

func _bez(a: Array, m: Array, b: Array, k: float) -> Array:      # an arm path from a to b bent toward m: one curve, no corner in the middle
	return _al(_al(a, m, k), _al(m, b, k), k)

func _kf(v: Array, b: float, tr: float) -> float:      # keyframes on whole beats (cyclic): the move to v[i+1] takes the last tr of beat i and lands on the beat
	var n := v.size(); var i := posmod(int(floorf(b)), n); var f := b - floorf(b)
	return lerpf(v[i], v[(i + 1) % n], _ss(1.0 - tr, 1.0, f))

func _kl(v: Array, b: float, tr: float) -> float:      # 0..1 lift of a foot travelling between _kf keyframes; 0 while it is planted
	var n := v.size(); var i := posmod(int(floorf(b)), n); var f := b - floorf(b)
	if absf(float(v[(i + 1) % n]) - float(v[i])) < 0.001: return 0.0
	return sin(PI * clampf((f - (1.0 - tr)) / tr, 0.0, 1.0))

func _arm_mir(a: Array, d: float) -> Array:            # right-arm values [sx, sy, sz, ex, ez, hx, hz (, twist, thumb x, y, z)] -> side d (the y and z terms mirror)
	var o := [a[0], d * a[1], d * a[2], a[3], d * a[4], a[5], d * a[6]]
	if a.size() > 7: o.append_array([d * a[7], a[8], d * a[9], d * a[10]])
	if a.size() > 11: o.append(a[11])
	return o

func _sd(i: int) -> float:       # alternating side per beat
	return 1.0 if posmod(i, 2) == 0 else -1.0

func _al(a: Array, b: Array, m: float) -> Array:      # blends two arm arrays; a 7-value arm meets an 11-value grip at the plain hand (no twist, rest thumb)
	if a.size() != b.size():
		if a.size() < b.size(): a = a + ARM_X_REST
		else: b = b + ARM_X_REST
	var o := []
	for i in a.size(): o.append(lerpf(a[i], b[i], m))
	if a.size() > 10:      # the thumb is a rotation: slerp it (two solves can sit far apart in angles and still be near as turns)
		var q := Quaternion.from_euler(Vector3(a[8], a[9], a[10])).slerp(Quaternion.from_euler(Vector3(b[8], b[9], b[10])), m).get_euler()
		o[8] = q.x; o[9] = q.y; o[10] = q.z
	return o

# Hand on the hip, right-arm values [sx, sy, sz, ex, ez, hx, hz, forearm twist, thumb x, y, z, finger curl] (fed through
# _arm_mir). Solved, not typed: `shotter hipgrip <move> <beat> <side>` skins the suit in that frame and searches for the
# open C of a grip: the palm on the side of the hip at belt height, the fingers together and curved onto the front of it
# (every finger joint in front of the side line, tips on the cloth), the thumb behind, the elbow out, nothing inside the
# body. One solve per side: the posed suit is not symmetric (the right waist sits 1-2 cm wider).
const ARM_X_REST := [0.0, -0.27, 0.0, 0.59, 0.38]       # the extras for a plain arm: no twist, the thumb at rest, the rest curl
const GRIP_HIPS_OUT := {       # hips: the popping side (r at beat 1.6, l at beat 3.6)
	"r": [-0.129, 0.827, 0.901, -0.933, -2.008, 0.958, 0.548, -1.475, -2.14, -1.571, 0.257, 0.35],
	"l": [-0.17, 0.811, 0.85, -0.825, -2.087, 1.0, -0.234, -1.7, 3.009, -3.095, 1.271, 0.35]}
const GRIP_HIPS_IN := {        # hips: the other side (r at beat 3.6, l at beat 1.6)
	"r": [0.009, 0.806, 0.738, -0.989, -1.716, 0.52, 0.551, -1.428, -2.112, -1.616, 0.229, 0.497],
	"l": [0.003, 0.785, 0.686, -0.997, -1.78, 0.584, 0.744, -1.7, -2.485, -1.382, 0.229, 0.35]}
const GRIP_FLEX := {           # flex: the resting arm (r at beat 6, l at beat 2)
	"r": [-0.299, 0.64, 0.745, -0.923, -1.905, 0.599, 0.281, -1.546, -2.091, -1.435, 0.211, 0.509],
	"l": [0.038, 0.735, 0.606, -1.127, -1.483, 0.05, 0.708, -1.7, 0.095, -1.988, 2.666, 0.35]}
const GRIP_DISCO_W := {        # disco: the weight away from the hip hand (l at beat 0.3, r at beat 12.3)
	"l": [0.062, 0.888, 0.804, -1.051, -1.865, 0.916, 0.525, -1.292, 0.859, -1.331, -3.1, 0.499],
	"r": [-0.074, 0.9, 0.866, -1.244, -1.956, 0.807, 0.503, -1.026, 0.704, -1.816, 2.401, 0.558]}
const GRIP_DISCO_A := {        # disco: the weight onto the hip hand (l at beat 1.3, r at beat 13.3)
	"l": [-0.238, 0.438, 0.79, -1.011, -1.867, 0.888, 0.696, -1.311, -3.1, 0.587, -0.717, 0.35],
	"r": [-0.19, 0.399, 0.879, -0.565, -1.896, 0.903, 0.582, -1.644, -3.095, 0.329, -0.869, 0.35]}

func _ft(d: float, lift := 0.0, out := 0.0, wide := 0.0, fwd := 0.0) -> Vector3:      # a foot target: lift = height, out = sideways, fwd = forward
	return Vector3(d * (FOOT_X + wide + out), FOOT_Y + lift, fwd)

# ---------- gestures: dance moves ----------
# gesture("dance"|"hips"|"clap"|"flex"|"power"|"disco"|"thrust"|"hula"). The move is blended over the hula (out, then in). auto_dance cycles them like the title screen.
var gest := "hula"          # what we want
var gest_cur := "hula"      # what is on screen
var gest_t := 0.0           # local time of the current move, in seconds: the fallback clock when no external beat drives the dance
var beat := 0.0             # musical beat position, in beats; set externally each frame
var beat_bpm := 120.0       # the external source's tempo (informational: the offline fallback uses BPS)
var beat_bar := 0.0         # beats into the current bar from the music (0.0 at a bar line); fed by the producer
var beat_on := false        # true when an external beat source is driving the dance
var _phrase0 := 0.0         # beat where the current gesture's phrase is anchored (snapped to a bar line when beat_on)
var gk := 0.0               # blend 0..1
var auto_dance := false
const GMOOD := {"hula": "grin", "dance": "joy", "hips": "smug", "clap": "delight", "flex": "proud", "power": "battle_cry", "disco": "cocky", "thrust": "fierce"}
var _G := {}
var _cyclic := false
var _cyc_i := 0
# [move, arm kick, beats to hold]: whole bars, so every move starts on a bar line and shows complete phrases. The whole cycle is 96 beats
# (6 x 16), so the 16-beat salsa and disco always start on the music's 4-bar phrase
const CYC := [["dance", "", 16.0], ["hips", "", 8.0], ["thrust", "", 8.0], ["clap", "", 8.0], ["flex", "", 8.0], ["hula", "cheer", 8.0], ["power", "", 8.0], ["thrust", "", 8.0], ["disco", "", 16.0], ["hula", "", 8.0]]
# changing moves (user, 2026-12-22: "smooth and fix his dance animations on, the main screen"): the old move and the new one both keep
# dancing while one hands over to the other. It was 0.2 s out to the hula and 0.2 s back in: a cut, twice
const X_BEATS := 2.0      # length of the hand-over on the title screen
const X_LEAD := 1.25      # it starts this many beats before the bar line, so the new move is there for its first beat
const X_SECS := 0.45      # anywhere else
var x_secs := X_SECS      # the title show cuts faster
var gest_prev := "hula"
var _prev_phrase0 := 0.0
var _prev_t := 0.0
var _xk := 1.0            # 0..1 through the hand-over (1 = done)
var _cyc_beat := 0.0      # the beat (a bar line) the current move of the cycle starts on
func _cyc_left() -> float:      # seconds until the cycle hands over to its next move
	return (_cyc_beat + float(CYC[_cyc_i][2]) + X_BEATS - beat) / _bps()

func gesture(n: String) -> void:
	gest = n

# Where the current gesture's phrase is anchored, in beats. Prefers the music's bar feed, so the phrase lands on the
# real bar line even when a bar is not 4 beats (the 6/8 game song has 2-beat bars); else the fallback 4/4 grid. The
# salsa also locks to its own 16-beat hypermeasure, so its turn lands on the music's 4-bar phrase rather than mid-phrase.
func _phrase_origin() -> float:
	var bar := maxf(0.0, beat_bar)                        # the producer may leave the feed at 0: clamp it
	var o := (beat - bar) if (beat_on and bar > 0.0) else floorf(beat / BAR) * BAR
	return o - fmod(o, SALSA_BEATS) if gest_cur in ["dance", "disco", "thrust"] else o

func _gstep() -> void:
	var now := Time.get_ticks_msec()
	_pdt = fixed_dt if fixed_dt > 0.0 else clampf((now - _pms) / 1000.0, 0.001, 0.05)
	_pms = now
	var dt := _pdt
	if not beat_on: beat += dt * BPS      # no music: synthesize the beat grid at the fallback tempo (BPS == beat_bpm / 60 at the default 120 bpm)
	if auto_dance:
		if not _cyclic or beat < _cyc_beat - X_BEATS - 1.0 or beat > _cyc_beat + 64.0:      # (re)start the cycle from the top whenever auto-dance comes on or the music jumps
			_cyclic = true; _cyc_i = 0; _cyc_beat = floorf(beat / BAR) * BAR; gest = CYC[0][0]
			if gest_cur == gest: _phrase0 = _cyc_beat
		var nxt: Array = CYC[(_cyc_i + 1) % CYC.size()]
		var lead := 0.0 if "thrust" in [CYC[_cyc_i][0], nxt[0]] else X_LEAD
		if beat >= _cyc_beat + float(CYC[_cyc_i][2]) - lead:
			_cyc_beat += float(CYC[_cyc_i][2]); _cyc_i = (_cyc_i + 1) % CYC.size()
			gest = nxt[0]
			if nxt[1] != "": arm_kick(nxt[1], 3.0)
	elif _cyclic:
		_cyclic = false; gest = "hula"      # back to the plain hula when auto-dance stops
	_life(dt)
	if auto_dance: mood("joy" if (arm_t > 0.0 and arm_n == "cheer") else GMOOD.get(gest, "grin"))      # title screen: face matches the move
	if gest_cur != gest and _xk >= 1.0:
		gest_prev = gest_cur; _prev_phrase0 = _phrase0; _prev_t = gest_t
		gest_cur = gest; gest_t = 0.0; _gest_serial += 1; _xk = 0.0
		_phrase0 = _cyc_beat if auto_dance else _phrase_origin()      # the move clock is beat - _phrase0 (see pose)
	if _xk < 1.0:
		_xk = minf(1.0, _xk + dt * (_bps() / X_BEATS if auto_dance else 1.0 / x_secs)); _prev_t += dt
	# gk = how much of the pose is a gesture (the rest is the hula)
	var e := _ss(0.0, 1.0, _xk)
	gk = (0.0 if gest_prev == "hula" else 1.0 - e) + (0.0 if gest_cur == "hula" else e)
	if gest_cur != "hula": gest_t += dt
	_thrust_prop_update()

var _micro_t := 2.5
const MICRO := ["wink", "cheeky", "playful", "big_grin", "laugh", "smirk", "tongue_out", "charming", "flirt", "mischief"]
func _life(dt: float) -> void:
	if auto_dance:                  # title screen: the eyes roam, he shouts on the accents, and little expressions flash across his face
		gaze = Vector2(sin(_clock * 0.9) * 0.7 + sin(_clock * 2.3) * 0.15, 0.2 * sin(_clock * 1.3))
		var bb := beat
		var accent := (int(floorf(bb)) % 4 == 0) and (bb - floorf(bb) < 0.6) and gest_cur != "hula"
		talk = lerpf(talk, 0.85 if accent else 0.0, 1.0 - exp(-dt * 14.0))
	_micro_t -= dt
	if _micro_t < 0.0:
		_micro_t = randf_range(2.2, 5.0)
		if react_t <= 0.0 and (auto_dance or base_expr == "grin"): react(MICRO[randi() % MICRO.size()], randf_range(0.6, 1.1))

func _move(n: String, b: float) -> Dictionary:       # b = the move's local beat position, off the shared beat grid
	var M := _neutral()
	M.arm_l = [A_SHX, 0, -A_SHZ, 0, -A_ELZ, 0, 0]; M.arm_r = [A_SHX, 0, A_SHZ, 0, A_ELZ, 0, 0]   # gestures start from the A-pose
	M.fing_l = 0.25; M.fing_r = 0.25
	var bi := int(floorf(b)); var bf := b - bi
	var up := sin(PI * bf)
	match n:
		"dance":       # salsa, on1. The basic is the real 8-count: 1 left steps forward, 2 rock back onto the right, 3 left closes, 4 hold;
			           # 5 right steps back, 6 rock onto the left, 7 right closes, 8 hold. Each step lands on the beat and carries the weight;
			           # the hip settles over the straightening leg (Cuban motion), the knees soften through each transfer and the chest
			           # counter-turns. Arms hold a loose frame at the waist; the hands flick on the holds while the shoulders shimmy.
			           # Bar 3 opens the right arm out to the side; beats 12-15 are a right turn with the arms tucked in to the chest.
			var bp := fmod(b, SALSA_BEATS)
			var spk := smoothstep(11.0, 12.0, bp) * (1.0 - smoothstep(15.0, 15.8, bp))
			var prep := smoothstep(10.4, 11.8, bp) * (1.0 - smoothstep(12.0, 12.6, bp))       # wind-up: the chest coils against the turn
			var land := smoothstep(15.1, 15.5, bp) * (1.0 - smoothstep(15.5, 16.0, bp))       # the last beat sinks into the knees
			var te := smoothstep(12.0, 12.3, bp) * (1.0 - smoothstep(15.0, 15.4, bp))         # the feet only leave the floor while the turn is moving
			M.spin = smoothstep(12.15, 14.9, bp) * TAU
			var pv := sin((bp - 12.0) * PI * 3.0) * te                                        # three quick pivot steps through the turn
			var nl := 0.05 * maxf(0.0, pv); var nr := 0.05 * maxf(0.0, -pv)
			var bs := 1.0 - spk                                                               # the basic fades out under the turn
			var zl := _kf(SAL_ZL, bp, 0.55) * bs; var zr := _kf(SAL_ZR, bp, 0.55) * bs
			var ll := 0.035 * _kl(SAL_ZL, bp, 0.55) * bs; var lr := 0.035 * _kl(SAL_ZR, bp, 0.55) * bs
			var ww := _kf(SAL_W, bp, 0.6) * bs                                                # -1 all weight on the left .. +1 on the right
			var ul := maxf(0.0, ww); var ur := maxf(0.0, -ww)                                 # how unweighted each foot is: its heel peels
			var hold := sin(PI * bf) if (bi % 4 == 3) else 0.0                               # 4 and 8: the hold
			var flo := smoothstep(8.5, 9.3, bp) * (1.0 - smoothstep(10.3, 11.1, bp))          # bar 3 styling: the right arm opens
			var dip := (1.0 - absf(ww)) * bs                                                  # mid-transfer both knees bend
			M.pel = Vector3(ww * 0.055, 0.772 - 0.022 * dip - 0.02 * spk - 0.02 * prep - 0.03 * land, lerpf(zl, zr, 0.5 + 0.5 * ww) * 0.7)
			M.pr = Vector3(0.0, -ww * 0.16, ww * 0.11)
			M.sp = Vector3(0.05 + 0.25 * (zl + zr), ww * 0.06, -ww * 0.04)
			M.ch = Vector3(0, ww * 0.22 - 0.18 * prep, -ww * 0.05)
			M.nk = Vector3(0.03 + 0.03 * dip, ww * 0.08, -ww * 0.04)
			var hy := -ww * 0.15 + 0.3 * flo - 0.35 * prep
			if spk > 0.001: hy += clampf(wrapf(-M.spin, -PI, PI), -1.15, 1.15) * spk       # spotting: the face holds to the front, then whips round with the body
			M.hd = Vector3(0.05 * dip + 0.05 * land - 0.07, hy, -ww * 0.07)       # chin up: he dances to the room, not the floor
			var shim := 0.07 * sin(TAU * 2.0 * bp) * hold
			M.shl = maxf(0.0, shim); M.shr = maxf(0.0, -shim)
			M.fyl = 0.1 + 0.3 * te; M.fyr = M.fyl
			M.fl = Vector3(-FOOT_X * 0.92 - 0.01 * te, FOOT_Y + ll + 0.015 * ul + nl, zl + 0.035 * te); M.fpl = 0.4 * ul + 4.0 * ll + nl * 6.0
			M.fr = Vector3(FOOT_X * 0.92 + 0.01 * te, FOOT_Y + lr + 0.015 * ur + nr, zr - 0.035 * te); M.fpr = 0.4 * ur + 4.0 * lr + nr * 6.0
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				var fr0 := [-0.48 + 0.2 * ww * d, 0, 0.28, -1.6 + 0.15 * dip - 0.12 * ww * d, -0.35, 0, 0.1 + 0.35 * hold]      # the arm on the unweighted side swings forward
				var a := _al(fr0, [-0.35, 0.3, 1.25, -0.35, 0.35, 0, -0.2], flo if sd == "r" else 0.0)
				M["arm_" + sd] = _arm_mir(_al(a, [-0.85, 0, 0.3, -1.75, -0.55, 0, 0], spk), d)
			M.fing_l = 0.42; M.fing_r = 0.42 * (1.0 - flo)
		"hips":        # sassy hip pops, one per two beats, held. The weight goes onto the popping side's leg, which locks straight; the other knee
			           # bends in on its heel-up toe. Hands sit on the hips and ride the pop, shoulders tilt against it, the chin flicks on the hit.
			           # Every fourth pop is a double bump (bump-bump on the and).
			var bh := b * 0.5 + 0.16; var bj := int(floorf(bh)); var fh := bh - bj
			var hit := _ss(0.0, 0.46, fh)                 # the pop swings through the beat and settles, instead of starting at full speed
			var wp := lerpf(_sd(bj - 1), _sd(bj), hit)
			if posmod(bj, 4) == 3: wp *= 1.0 - 0.35 * pow(sin(PI * clampf((fh - 0.48) * 2.0, 0.0, 1.0)), 2.0)      # the double bump: pull back and pop again
			var kick := pow(sin(PI * minf(1.0, fh / 0.55)), 2.0)
			var fL := maxf(0.0, wp); var fR := maxf(0.0, -wp)
			M.pel = Vector3(wp * 0.065, 0.778 - 0.018 * kick, 0); M.pr = Vector3(0, wp * 0.08, wp * 0.16)
			M.sp = Vector3(0.03, wp * 0.03, -wp * 0.06); M.ch = Vector3(0, -wp * 0.1, -wp * 0.09)
			M.nk = Vector3(0, -wp * 0.06, wp * 0.04); M.hd = Vector3(-0.08 * kick, -wp * 0.22, wp * 0.08)
			M.shl = 0.05 * fR; M.shr = 0.05 * fL
			M.fl = Vector3(-FOOT_X + 0.035 * fL, FOOT_Y + 0.025 * fL, 0.045 * fL); M.fpl = 0.6 * fL
			M.fr = Vector3(FOOT_X - 0.035 * fR, FOOT_Y + 0.025 * fR, 0.045 * fR); M.fpr = 0.6 * fR
			M.fyl = 0.15; M.fyr = 0.15
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				var hu := maxf(0.0, d * wp)                                   # this side's hip is the one popping out
				var g := _al(GRIP_HIPS_IN[sd], GRIP_HIPS_OUT[sd], hu)
				M["arm_" + sd] = _arm_mir(g, d)
				M["fing_" + sd] = g[11]
			M.fspr_l = 0.25; M.fspr_r = 0.25      # the open C of a grip: fingers together, curved onto the front of the hip
		"clap":        # step-touch with a clap on every beat: step right, touch left, step left, touch right. The knees give on each beat,
			           # the hands meet at the chest on the beat and open between, the head nods with it and the chest turns into the step.
			var q := fmod(b, 4.0)
			var xl := _kf(CLAP_XL, q, 0.5); var xr := _kf(CLAP_XR, q, 0.5)
			var ww := _kf(CLAP_W, q, 0.55)
			var ul := maxf(0.0, ww); var ur := maxf(0.0, -ww)
			var give := _give(bf)
			var op := sin(PI * smoothstep(0.07, 0.5, minf(bf, 1.0 - bf)) * 0.5)      # 0 at the clap: the palms hold together ~70 ms round the beat (the arm's lag would stop them short), open between
			M.pel = Vector3(ww * 0.07, 0.775 - 0.03 * give, 0); M.pr = Vector3(0, -ww * 0.08, ww * 0.06)
			M.sp = Vector3(0.04 + 0.03 * give, ww * 0.05, -ww * 0.03); M.ch = Vector3(0, ww * 0.12, -ww * 0.03)
			M.hd = Vector3(0.04 * give - 0.06, -ww * 0.12, ww * 0.05)
			M.shl = 0.04 + 0.05 * op; M.shr = M.shl
			M.fl = Vector3(xl, FOOT_Y + 0.04 * _kl(CLAP_XL, q, 0.5) + 0.015 * ul, 0.02 * ul); M.fpl = 0.55 * ul
			M.fr = Vector3(xr, FOOT_Y + 0.04 * _kl(CLAP_XR, q, 0.5) + 0.015 * ur, 0.02 * ur); M.fpr = 0.55 * ur
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				# + forearm twist and wrist: the palms face each other and meet, fingers up and forward (CLAP_ON / CLAP_OFF), thumb at rest
				var meet := _al(CLAP_OFF, CLAP_ON, clampf((1.0 + d * ww) * 0.5, 0.0, 1.0))      # the body leans onto the step: each arm fits its side of the lean
				M["arm_" + sd] = _arm_mir(_al(meet, [-0.88, 0, 0.5, -1.3, -0.1, 0, 0.15, -1.1, -0.03, 0, 0.686, 0.05], op), d)
			# the impact cups the hands: the fingers curl in a little and close together just after contact, then let go as the hands part
			var cup := smoothstep(0.0, 0.05, bf) * (1.0 - smoothstep(0.12, 0.4, bf))
			M.fing_l = 0.05 + 0.28 * cup; M.fing_r = M.fing_l
			M.fspr_l = 1.0 - 0.6 * cup; M.fspr_r = M.fspr_l
		"flex":        # alternating front biceps, one side per 4 beats. The working arm comes up elbow-first (hand off the hip, forearm forward,
			           # then curl up), the upper arm level, and squeezes on every beat; the other hand stays on the hip. The torso turns
			           # into the flex and leans away to present it, the weight shifts onto that leg, the head turns to admire it.
			var u := sin(TAU * b / FLEX_BEATS)
			var mr := _ss(0.0, 0.92, u); var ml := _ss(0.0, 0.92, -u); var dd := mr - ml
			var sq := _give(bf)                          # the squeeze on each beat
			M.pel = Vector3(dd * 0.03, 0.762 - 0.01 * sq, 0); M.pr = Vector3(0, -dd * 0.08, dd * 0.05)
			M.sp = Vector3(-0.02, -dd * 0.1, -dd * 0.05); M.ch = Vector3(-0.04 * sq * absf(dd), -dd * 0.28, dd * 0.04)
			M.hd = Vector3(0.06 * absf(dd), dd * 0.45, -dd * 0.14)
			M.shr = mr * (0.18 + 0.08 * sq); M.shl = ml * (0.18 + 0.08 * sq)
			M.fl = _ft(-1.0, 0.012 * mr, 0.0, 0.09); M.fr = _ft(1.0, 0.012 * ml, 0.0, 0.09); M.fyl = 0.35; M.fyr = 0.35
			M.fpl = 0.3 * mr; M.fpr = 0.3 * ml
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				var m := mr if sd == "r" else ml
				var hip: Array = GRIP_FLEX[sd]
				var mid := [-0.45, 0, 1.0, -1.3, 0.3, 0, 0]
				var bic := [0.12, 0, 0.84, 0, 1.18 + 0.06 * sq * m, 0, 0.22]      # upper arm slightly lower and wider so the raised fist clears the sombrero brim cleanly
				M["arm_" + sd] = _arm_mir(_bez(hip, mid, bic, m), d)
			M.fing_r = lerpf(GRIP_FLEX.r[11], 1.0, mr); M.fing_l = lerpf(GRIP_FLEX.l[11], 1.0, ml)      # the resting hand grips the hip: an open C, fingers together
			M.fspr_r = lerpf(0.25, 1.0, mr); M.fspr_l = lerpf(0.25, 1.0, ml)
		"power":       # a bodybuilder's routine every 6 beats: sink and gather, rise into a double biceps with the chest high and the back
			           # arched, then crash down into the crab (most muscular): fists meet at the belly, shoulders roll forward, deep squat, trembling.
			var u := fmod(b / POWER_BEATS, 1.0)
			var sw := _ss(0.10, 0.34, u) * (1.0 - _ss(0.50, 0.66, u))
			var ex := _ss(0.50, 0.66, u) * (1.0 - _ss(0.82, 1.0, u))
			var shk := sin(19.0 * b) * 0.014 * ex
			M.pel = Vector3(0, 0.758 + 0.022 * sw - 0.035 * ex, 0)
			M.sp = Vector3(-0.02 - 0.12 * sw + 0.14 * ex + shk * 0.4, 0, 0); M.ch = Vector3(-0.06 * sw + 0.06 * ex, 0, 0)
			M.nk = Vector3(-0.05 * ex, 0, 0); M.hd = Vector3(-0.12 * sw - 0.22 * ex + shk * 0.3, 0, 0)
			M.shl = 0.06 + 0.14 * sw + 0.22 * ex; M.shr = M.shl
			M.fl = _ft(-1.0, 0.0, 0.0, 0.1); M.fr = _ft(1.0, 0.0, 0.0, 0.1); M.fyl = 0.4; M.fyr = 0.4
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				var a := _al([0.05, 0, 0.45, -0.35, -0.25, 0, 0], [0.1, 0, 0.95, 0, 1.33, 0, 0.25], sw)
				a = _al(a, [-0.72 + shk, 0, 0.5, -1.3, -1.25, 0, shk], ex)
				M["arm_" + sd] = _arm_mir(a, d)
			M.fing_l = 1.0; M.fing_r = 1.0
		"disco":       # 16 beats, 4 bars. Bars 1-2: the Saturday-night point, the right arm up-and-out to the sky on the beat, then down across
			           # the body on the next, left hand on the hip; the weight and the hip go with the arm and the free knee bends in.
			           # Bar 3: a forearm roll in front of the chest over a step-touch. Bar 4: the point mirrored on the left arm,
			           # and on beat 16 a freeze: right arm high, hip out, chin up to the hand.
			var bp := fmod(b, 16.0)
			var wB := _ss(7.0, 8.1, bp) * (1.0 - _ss(11.0, 12.1, bp))
			var wC := _ss(11.0, 12.1, bp) * (1.0 - _ss(14.0, 15.1, bp))
			var wA := 1.0 - wB - wC
			var pA := _kf(DISCO_A, bp, 0.78)                                  # 1 = arm up, 0 = down across: it snaps there in the last third of the beat and lands on it
			var pC := _kf(DISCO_C, bp, 0.78)
			var q := fmod(bp, 4.0)
			var wwB := _kf(CLAP_W, q, 0.55)
			var ww := wA * (pA * 2.0 - 1.0) + wC * -(pC * 2.0 - 1.0) + wB * wwB      # the weight goes with the pointing arm
			var ul := maxf(0.0, ww); var ur := maxf(0.0, -ww)
			var give := _give(bf)
			var fz := smoothstep(15.0, 15.4, bp)
			M.pel = Vector3(ww * 0.06, 0.782 - 0.02 * give * (1.0 - fz), 0); M.pr = Vector3(0, -ww * 0.1, ww * 0.13)
			M.sp = Vector3(0.04 + 0.06 * wB, ww * 0.05, -ww * 0.05); M.ch = Vector3(0, ww * 0.16, -ww * 0.06)
			M.nk = Vector3(0.04 * give * wB, 0, 0)
			var lx := wA * (-0.14 * pA + 0.03 * (1.0 - pA)) + wC * (-0.14 * pC + 0.03 * (1.0 - pC))     # the head follows the pointing hand: up at the sky, down at the floor
			var ly := wA * (0.35 * pA - 0.2 * (1.0 - pA)) - wC * (0.35 * pC - 0.2 * (1.0 - pC))
			M.hd = Vector3(lx + 0.06 * give * wB - 0.08 * fz, ly, 0.06 * ww)
			var xl := lerpf(-FOOT_X + 0.03 * ul, _kf(CLAP_XL, q, 0.5), wB); var xr := lerpf(FOOT_X - 0.03 * ur, _kf(CLAP_XR, q, 0.5), wB)
			M.fl = Vector3(xl, FOOT_Y + 0.02 * ul + 0.04 * _kl(CLAP_XL, q, 0.5) * wB, 0.04 * ul * (1.0 - wB)); M.fpl = 0.55 * ul
			M.fr = Vector3(xr, FOOT_Y + 0.02 * ur + 0.04 * _kl(CLAP_XR, q, 0.5) * wB, 0.04 * ur * (1.0 - wB)); M.fpr = 0.55 * ur
			M.fyl = 0.15; M.fyr = 0.15
			var PT_UP := [-0.25, 0, 2.06, 0, 0, 0, 0]      # as high as clears the brim
			var PT_DN := [-0.6, 0, -0.35, -0.1, 0, 0, 0]
			var hc := {}
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				var HIP := _al(GRIP_DISCO_W[sd], GRIP_DISCO_A[sd], clampf((1.0 + d * ww) * 0.5, 0.0, 1.0))     # the hand on the hip follows the weight: away from that hip (d*ww = -1) or onto it (+1)
				var ph := 0.0 if sd == "r" else PI
				var th := TAU * bp + ph
				var roll := [-0.95 + 0.2 * sin(th), 0, 0.35, -1.55 + 0.3 * cos(th), -0.5, 0, 0]
				hc[sd] = HIP[11]
				var aA: Array = _al(PT_DN, PT_UP, pA) if sd == "r" else HIP
				var aC: Array = _al(PT_DN, PT_UP, pC) if sd == "l" else HIP
				var a := _al(_al(aA, roll, wB / maxf(0.001, wA + wB)), aC, wC)
				M["arm_" + sd] = _arm_mir(a, d)
			M.fing_r = 0.75 * (wA + wB) + float(hc.r) * wC; M.fing_l = float(hc.l) * wA + 0.75 * (wB + wC)      # the hand on the hip: an open C, fingers together
			M.fspr_r = wA + wB + 0.25 * wC; M.fspr_l = 0.25 * wA + wB + wC
		"guard":       # the title poster (title_card.gd): bloody fists up, bouncing on the beat, weaving every 2. cue = the right hand thrown, 0..1; cue2 = the left
			var gv := _give(bf); var we := sin(PI * b * 0.5); var tw := cue - cue2
			M.pel = Vector3(we * 0.030, 0.760 - 0.016 * gv, 0); M.pr = Vector3(0, -0.10 + 0.35 * tw, we * 0.04); M.sp = Vector3(0.08, 0.20 * tw, -we * 0.035); M.ch = Vector3(0.05, 0.45 * tw, -we * 0.04)
			M.nk = Vector3(0.05 * gv, 0, 0); M.hd = Vector3(-0.04 + 0.05 * gv, -0.55 * tw, we * 0.07); M.shl = 0.10 + 0.04 * gv; M.shr = 0.10 + 0.04 * gv
			M.fl = _ft(-1.0, 0.0, 0.0, 0.09, 0.07); M.fr = _ft(1.0, 0.0, 0.0, 0.09, -0.05); M.fyl = 0.35; M.fyr = 0.55
			for sd in ["l", "r"]:
				var gd := -1.0 if sd == "l" else 1.0; var k: float = cue if sd == "r" else cue2
				M["arm_" + sd] = _arm_mir(_al([-0.80 + 0.08 * gv, 0, 0.62, -2.10, 0.10, 0, 0], [-1.30, 0, 0.75, -0.06, 0.0, 0, 0], k), gd); M["fing_" + sd] = 1.0; M["fspr_" + sd] = 0.0
		"thumb":       # the title poster: "yeah, that's me". Both thumbs jab back at himself on every beat, chin up
			var gv := _give(bf); M.pel = Vector3(0.03 * sin(PI * b * 0.5), 0.785 - 0.010 * gv, 0); M.ch = Vector3(-0.10 - 0.03 * gv, 0, 0); M.hd = Vector3(-0.14 + 0.08 * gv, 0, 0.09 * sin(PI * b * 0.5)); M.shl = 0.12 + 0.05 * gv; M.shr = 0.12 + 0.05 * gv
			M.fl = _ft(-1.0, 0.0, 0.0, 0.07, 0.03); M.fr = _ft(1.0, 0.0, 0.0, 0.07); M.fyl = 0.35; M.fyr = 0.35
			for sd in ["l", "r"]: M["arm_" + sd] = _arm_mir([-0.75, 0, 0.80 - 0.08 * gv, -2.02 - 0.16 * gv, 0.12 - 0.06 * gv, 0, 0], -1.0 if sd == "l" else 1.0); M["fing_" + sd] = 1.0; M["fspr_" + sd] = 0.0; M["up_" + sd] = 1.0
			M.ftw = 2.8      # palms out, so the thumbs point at him
		"strong":      # the title poster: "what a man". A double biceps that squeezes on the beat, while he admires one, then the other
			var gv := _give(bf); var lk := sin(PI * b * 0.5 + 0.8); M.pel = Vector3(0, 0.780 - 0.012 * gv, 0); M.ch = Vector3(-0.10 - 0.05 * gv, 0, 0.03 * lk); M.hd = Vector3(-0.02, 0.42 * lk, -0.05 * lk); M.shl = 0.16 + 0.07 * gv; M.shr = 0.16 + 0.07 * gv
			M.fl = _ft(-1.0, 0.0, 0.0, 0.10); M.fr = _ft(1.0, 0.0, 0.0, 0.10); M.fyl = 0.45; M.fyr = 0.45; M.strain = 0.25 * gv
			for sd in ["l", "r"]: M["arm_" + sd] = _arm_mir([0.10, 0, 0.95, 0, 1.48 + 0.10 * gv, 0, 0.25], -1.0 if sd == "l" else 1.0); M["fing_" + sd] = 1.0; M["fspr_" + sd] = 0.0
		"birds":       # the title poster: "and I fucking can". Both middle fingers, held up to whoever is reading; they stab on the beat
			var gv := _give(bf); M.pel = Vector3(0, 0.775 - 0.014 * gv, 0); M.ch = Vector3(-0.08 * gv, 0, 0); M.hd = Vector3(-0.12 + 0.06 * gv, 0.05 * sin(PI * b), 0.05 * sin(PI * b * 0.5)); M.shl = 0.12; M.shr = 0.12
			M.fl = _ft(-1.0, 0.0, 0.0, 0.10); M.fr = _ft(1.0, 0.0, 0.0, 0.10); M.fyl = 0.45; M.fyr = 0.45
			for sd in ["l", "r"]: M["arm_" + sd] = _arm_mir([-0.72 - 0.08 * gv, 0, 0.86, -2.02 + 0.10 * gv, 0.45, 0, 0], -1.0 if sd == "l" else 1.0); M["fing_" + sd] = 1.0; M["fspr_" + sd] = 0.0; M["bird_" + sd] = 1.0
		"mourn":       # the title poster: the slow part. Hands folded, head down, rocking every 2 beats, a sob on the off-beat. cue = one middle finger comes up anyway, 0..1
			var ro := sin(PI * b * 0.5); var sb := pow(maxf(0.0, sin(PI * (b + 0.5))), 6.0); M.pel = Vector3(ro * 0.016, 0.782, 0); M.pr = Vector3(0, 0, ro * 0.02); M.sp = Vector3(0.05, 0, -ro * 0.02); M.ch = Vector3(0.09 - 0.05 * sb - 0.10 * cue, 0, -ro * 0.03); M.nk = Vector3(0.08 * (1.0 - cue), 0, 0); M.hd = Vector3(lerpf(0.10, -0.08, cue), 0.10 * ro, 0.08 * ro + 0.06); M.shl = 0.10 + 0.10 * sb; M.shr = 0.10 + 0.10 * sb
			M.fl = _ft(-1.0, 0.0, 0.0, 0.03); M.fr = _ft(1.0, 0.0, 0.0, 0.03); M.fyl = 0.25; M.fyr = 0.25; var fo := [-0.55, 0, 0.10, -1.15 - 0.05 * sb, -0.62, 0, 0]
			M.arm_l = _arm_mir(fo, -1.0); M.arm_r = _arm_mir(_al(fo, [-0.78, 0, 0.80, -2.02, 0.40, 0, 0], cue), 1.0); M.fing_l = 0.55; M.fing_r = lerpf(0.55, 1.0, cue); M.fspr_l = 0.0; M.fspr_r = 0.0; M.bird_r = cue
		"brawl":       # the title poster: the bar fight. A right hook, a left hook, each thrown on its beat from the hips, ducking between them; 3 and 4 an uppercut and a look round for who is next
			var u := fposmod(b, 4.0); var hk := func(at_: float) -> float: var x := fposmod(u - at_ + 0.45, 4.0) - 0.45; return smoothstep(-0.30, 0.0, x) * (1.0 - smoothstep(0.22, 0.75, x))
			var wu := func(at_: float) -> float: var x := fposmod(u - at_ + 0.75, 4.0) - 0.75; return smoothstep(-0.75, -0.40, x) * (1.0 - smoothstep(-0.30, -0.08, x))
			var r1: float = hk.call(0.0); var l1: float = hk.call(1.0); var up1: float = hk.call(2.0); var w0: float = wu.call(0.0); var w1: float = wu.call(1.0); var w2: float = wu.call(2.0); var tw := r1 - l1 - w0 * 0.7 + w1 * 0.7 + up1 * 0.8 - w2 * 0.6; var dk := w0 * 0.7 + w1 * 0.7 + w2
			M.pel = Vector3(-0.04 * tw, 0.765 - 0.045 * dk + 0.020 * up1, 0.02 * (r1 + l1)); M.pr = Vector3(0.04, 0.30 * tw, 0.04 * tw); M.sp = Vector3(0.08 + 0.10 * dk - 0.10 * up1, 0.25 * tw, 0.04 * tw); M.ch = Vector3(0.06 + 0.08 * dk - 0.12 * up1, 0.42 * tw, 0); M.nk = Vector3(0.04, 0, 0); M.hd = Vector3(-0.02 + 0.05 * dk - 0.10 * up1, -0.70 * tw + 0.5 * sin(PI * clampf(u - 2.8, 0.0, 1.0) * 2.0), 0.05 * tw); M.shl = 0.12; M.shr = 0.12
			M.fl = _ft(-1.0, 0.0, 0.0, 0.10, 0.08); M.fr = _ft(1.0, 0.0, 0.0, 0.10, -0.06); M.fyl = 0.35; M.fyr = 0.55; M.strain = 0.3 * maxf(maxf(r1, l1), up1)
			var gd_ := [-0.80, 0, 0.62, -2.10, 0.10, 0, 0]; var bk := [-0.20, 0, 1.05, -1.90, 0.15, 0, 0]; var hook := [-1.42, 0, 0.62, -0.95, -0.55, 0, 0]; var low := [0.20, 0, 0.55, -1.70, 0.0, 0, 0]; var upc := [-1.95, 0, 0.42, -1.35, -0.25, 0, 0]
			M.arm_r = _arm_mir(_al(_al(_al(_al(gd_, bk, w0), hook, r1), low, w2), upc, up1), 1.0); M.arm_l = _arm_mir(_al(_al(gd_, bk, w1), hook, l1), -1.0)
			for sd in ["l", "r"]: M["fing_" + sd] = 1.0; M["fspr_" + sd] = 0.0
		"glory":       # the title poster: the last chorus. Arms flung wide and up, open hands, soaking it in; a shove at the sky on the beat
			var gv := _give(bf); var sw := sin(PI * b * 0.5); M.pel = Vector3(0.025 * sw, 0.785 - 0.014 * gv, 0); M.sp = Vector3(-0.04, 0, 0); M.ch = Vector3(-0.16 - 0.05 * gv, 0, 0.04 * sw); M.hd = Vector3(-0.20 + 0.08 * gv, 0.12 * sw, 0.06 * sw); M.shl = 0.18 + 0.05 * gv; M.shr = 0.18 + 0.05 * gv
			M.fl = _ft(-1.0, 0.0, 0.0, 0.10); M.fr = _ft(1.0, 0.0, 0.0, 0.10); M.fyl = 0.45; M.fyr = 0.45
			for sd in ["l", "r"]: M["arm_" + sd] = _arm_mir([-0.35, 0, 1.55 + 0.10 * gv, 0, 0.62 - 0.22 * gv, 0, 0], -1.0 if sd == "l" else 1.0); M["fing_" + sd] = 0.12; M["fspr_" + sd] = 0.8
		"puke":        # the title poster: "he puked". cue = how far he has bent over it, 0..1
			var sh := 0.03 * cue * sin(b * 37.0); M.pel = Vector3(0, 0.755 - 0.03 * cue, -0.05 * cue); M.pr = Vector3(0.22 * cue, 0, 0); M.sp = Vector3(0.30 * cue, 0, sh); M.ch = Vector3(0.28 * cue, 0, sh); M.nk = Vector3(0.10 * cue, 0, 0); M.hd = Vector3(-0.10 * cue, 0, 0.06 * sin(b * 2.0) * (1.0 - cue) + sh); M.shl = 0.18 * cue; M.shr = 0.18 * cue
			M.fl = _ft(-1.0, 0.0, 0.0, 0.10); M.fr = _ft(1.0, 0.0, 0.0, 0.10); M.fyl = 0.35; M.fyr = 0.35
			for sd in ["l", "r"]: M["arm_" + sd] = _arm_mir([-0.60, -0.55, 0.25, -1.50, -0.45, 0, 0], -1.0 if sd == "l" else 1.0); M["fing_" + sd] = 0.7; M["fspr_" + sd] = 0.2
			M.strain = 0.6 * cue
		"thrust":      # aggressive hip thrusts, 8 beats. Beats 1-4: one hard thrust on each beat; 5-6: double time, two per beat;
			           # 7-8: one big thrust held, the head thrown back. Wide stance, knees bent, both hands gripping a partner's hips
			           # in front of him. Before each hit the hips cock back and the arms reach; on the hit the pelvis snaps through,
			           # the hands haul the hips in, the chest leans away and the chin comes up.
			var bp := fmod(b, THRUST_BEATS)
			var tw := _thrust_tw(bp)
			var t: float = tw[0]; var w: float = tw[1]; var big: float = tw[2]; var sn: float = tw[3]
			M.strain = sn                                            # read by the face (_life: squint, clench, nose)
			M.shut = smoothstep(0.2, 0.85, t)                        # eyes: shut at full thrust, open again as the hips draw back
			M.wide = w                                               # ...and wide open while the hips are cocked back
			var trem := sin(31.0 * b) * 0.006 * sn * sn              # straining muscles shake, more the harder he pushes
			var a := 1.0 + 0.35 * big                              # the held one goes further
			var shk := sin(23.0 * b) * 0.012 * t * big + trem       # it trembles at the end of its reach
			M.pel = Vector3(0, 0.765 + 0.02 * t - 0.03 * w, -0.045 * w + 0.095 * t * a + shk)
			M.pr = Vector3(-0.26 * t * a + 0.2 * w, 0, 0)            # posterior tilt on the hit (pubis forward), cocked forward on the wind-up
			M.sp = Vector3(0.04 + 0.2 * w + 0.06 * t * (1.0 - big), 0, 0)      # the spine takes back part of the pelvis tilt: the hips drive, the chest stays over them
			M.ch = Vector3(0.06 * w - 0.04 * t - 0.06 * t * big, 0, 0)
			M.nk = Vector3(0.04 * w - 0.03 * t, 0, 0)
			M.hd = Vector3(0.06 * w - 0.08 * t + 0.36 * sn + trem * 2.0, trem * 1.5, 0)      # the strain tucks the chin down into the neck (it outweighs the hit's lift at the peak)
			M.shl = 0.04 + 0.1 * t + 0.1 * sn; M.shr = M.shl            # shoulders hunch up into the strain
			M.ch.x += trem * 1.5
			M.fl = _ft(-1.0, 0.0, 0.0, 0.1); M.fr = _ft(1.0, 0.0, 0.0, 0.1); M.fyl = 0.4; M.fyr = 0.4
			# hands hold an imaginary partner's hips out in front at belt height, palms in, fingers curled round them: they
			# reach out with the wind-up and haul the hips in on each hit (less than the pelvis travels, so the gap closes)
			var HOLD := [-0.55, 0, 0.3, -1.15, -0.25, 0, -0.35]       # forearms level, hands ~shoulder width apart in front of the belt
			var REACH := [-1.4, 0, 0.28, -0.25, -0.15, 0, -0.3]       # wind-up: arms longer as the hips cock back
			var HAUL := [0.3, 0, 0.32, -1.85, -0.3, 0, -0.4]          # the hit: elbows back past the ribs, the grip pulled in
			for sd in ["l", "r"]:
				var d := -1.0 if sd == "l" else 1.0
				M["arm_" + sd] = _arm_mir(_al(_al(HOLD, REACH, w), HAUL, minf(1.0, t * (1.0 + 0.3 * big))), d)
			M.fing_l = 0.7 + 0.2 * sn; M.fing_r = M.fing_l            # gripping, not fists; the grip tightens with the strain
			M.ftw = -1.5                                             # palms turned in to face each other, thumbs up: the grip on a pair of hips
		_:
			pass
	return M

# thrust prop (see the chest build): full size is 12 in long (0.3048 m) and 4 in across (0.0508 m radius), so the mesh scale is
# 0.3048 / 2 along its axis and 0.0508 / 0.5 across it. It pops in over THRUST_PROP_SPAWN seconds from the start of the move.
const THRUST_PROP_FULL := Vector3(0.1016, 0.1524, 0.1016)
const THRUST_PROP_SPAWN := 0.25   # seconds for the spawn-in at the start of the thrust move
var _thrust_prop: MeshInstance3D = null
var _squirt: MeshInstance3D = null
const DROP_POOL := 90
const TIP_LOCAL := Vector3(0, 0.128, 0.376)   # the prop's far end, in spine space
var _drop_mat: StandardMaterial3D
var _drops: Array = []
var _drop_vel: Array = []
var _drop_life: Array = []
var _drop_next := 0
var _drop_size: Array = []
# every squirt is different (user: "Squirt size, amount, squirt pathing and length can also vary ... It should be random ... And it
# always should go straight"): one plan is rolled per thrust phrase. The stream always leaves straight along the prop (no scatter);
# its speed (so how high and far it arcs), drop size, drops a second, how long it runs and the stream's length are random. It only
# fires if the whole squirt fits inside the thrust move (the prop fully out, and done before the next move takes over).
var _sq := {"ok": false}
var _sq_key := ""
var _sq_acc := 0.0
var _gest_serial := 0
func _bps() -> float:
	return beat_bpm / 60.0 if beat_on else BPS
func _thrust_gb() -> float:
	return (beat - _phrase0) if beat_on else gest_t * BPS
func _squirt_roll(gb: float) -> void:
	var key := "%d:%d" % [_gest_serial, int(floor(gb / THRUST_BEATS))]
	if key == _sq_key: return
	_sq_key = key
	var s0 := randf_range(7.2, 7.45)                            # just as the big held hit lets go
	var dur := randf_range(0.2, 7.95 - s0)                      # and done before the phrase ends
	_sq = {"s0": s0, "dur": dur, "spd": randf_range(1.3, 2.5), "size": randf_range(0.6, 1.5), "rate": randf_range(35.0, 120.0),
		"len": randf_range(0.5, 1.5), "ok": true}
	var bp := fposmod(gb, THRUST_BEATS)
	var start := (s0 - bp) / _bps()                             # seconds from now
	var end := start + dur / _bps()
	if start < 0.0 or gest_t + start < THRUST_PROP_SPAWN + 0.3: _sq.ok = false          # the prop is not out yet (or it is already past)
	if auto_dance and gest == "thrust" and end + 0.1 > _cyc_left(): _sq.ok = false   # the next move would cut it off
const SQUIRT_LEN := 0.25   # metres: the stream's longest length
func _thrust_prop_update() -> void:
	if _thrust_prop == null: return
	# squirt: starts as the big held thrust (beat 6 to 7.3 of the 8-beat phrase) lets go, grows out of the tip, then thins away.
	# u runs 0..1 over this squirt's own window (see _squirt_roll)
	var gb := _thrust_gb()
	var u := -1.0
	if gest_cur == "thrust" and gest == "thrust":
		_squirt_roll(gb)
		if _sq.ok:
			u = (fposmod(gb, THRUST_BEATS) - float(_sq.s0)) / float(_sq.dur)
	var on := u >= 0.0 and u <= 1.0
	_drops_update(on)
	var L := 0.0
	if on: L = SQUIRT_LEN * float(_sq.len) * clampf(u / 0.3, 0.0, 1.0) * (1.0 - clampf((u - 0.6) / 0.4, 0.0, 1.0))
	if _squirt != null:
		_squirt.visible = L > 0.001
		var dir := Vector3(0, 0.7071, 0.7071)                       # the prop's axis: 45 degrees up and out
		var tip := Vector3(0, 0.02, 0.268) + dir * 0.1524            # the prop's far end, in spine space
		var th := 0.04 * (float(_sq.size) if _sq.has("size") else 1.0)
		_squirt.position = tip + dir * (L * 0.5)
		_squirt.scale = Vector3(th, maxf(L, 0.001) * 0.5, th)
	var s := smoothstep(0.0, THRUST_PROP_SPAWN, gest_t) if gest_cur == "thrust" else 0.0      # gest_t restarts when the thrust takes over
	_thrust_prop.visible = s > 0.0
	_thrust_prop.scale = THRUST_PROP_FULL * s

# drops: while the squirt runs, emit its planned number a second from the tip, straight along the prop at its planned speed; every
# drop falls under gravity and is hidden once it is below the feet
func _drops_update(on: bool) -> void:
	var dt := _pdt
	var sp := j.spine as Node3D
	if on:
		_sq_acc += float(_sq.rate) * dt
		var dirW := (sp.global_transform.basis * Vector3(0, 0.7071, 0.7071)).normalized()
		while _sq_acc >= 1.0:
			_sq_acc -= 1.0
			var k := _drop_next
			_drop_next = (_drop_next + 1) % DROP_POOL
			_drop_vel[k] = dirW * float(_sq.spd) * randf_range(0.97, 1.03)     # a hair of speed spread so the rope is not one bead
			_drop_life[k] = 0.0
			_drop_size[k] = float(_sq.size) * randf_range(0.8, 1.2)
			(_drops[k] as Node3D).global_position = sp.global_transform * TIP_LOCAL
	else:
		_sq_acc = 0.0
	for k in DROP_POOL:
		var dn := _drops[k] as MeshInstance3D
		var life := float(_drop_life[k]) + dt
		_drop_life[k] = life
		if life > 2.5:
			dn.visible = false
			continue
		var v: Vector3 = _drop_vel[k]
		v.y -= 9.8 * dt
		_drop_vel[k] = v
		var pos := dn.global_position + v * dt
		# stretched along its flight (fast drops are long streaks that overlap into a rope; slow ones near the top of the arc round up),
		# and no two the same size
		var sz := float(_drop_size[k])
		var spd := v.length()
		var st := 1.0 + clampf(spd * 0.55, 0.0, 2.2)
		var b := Basis(Quaternion(Vector3.UP, v / spd)) if spd > 0.01 else Basis()
		dn.global_transform = Transform3D(b * Basis.from_scale(Vector3(sz / sqrt(st), sz * st, sz / sqrt(st))), pos)
		dn.visible = pos.y > -0.3 and life > 0.0 and life < 2.5   # off the bottom of the frame: hidden

# where the live drops sit in the hero viewport's pixels, as [index, Vector2]; main.gd sticks them to ships
func live_drops() -> Array:
	var out: Array = []
	if cam == null: return out
	for k in DROP_POOL:
		var dn := _drops[k] as MeshInstance3D
		if not dn.visible or cam.is_position_behind(dn.global_position): continue
		out.append([k, cam.unproject_position(dn.global_position)])
	return out

# when and where this phrase's squirt comes down past a given height in the viewport: [seconds from now, viewport x] for the middle of
# the stream, or [] when no squirt is coming. The title screen times its orbiting ships by it so one is passing in front of him then.
func squirt_land(vp_y: float) -> Array:
	if gest_cur != "thrust" or gest != "thrust" or cam == null: return []
	var gb := _thrust_gb()
	_squirt_roll(gb)
	if not _sq.ok: return []
	var mid := (float(_sq.s0) + float(_sq.dur) * 0.5 - fposmod(gb, THRUST_BEATS)) / _bps()   # the middle drop leaves the tip then
	if mid < -2.0: return []
	var sp := j.spine as Node3D
	var tip := sp.global_transform * TIP_LOCAL
	var v0 := (sp.global_transform.basis * Vector3(0, 0.7071, 0.7071)).normalized() * float(_sq.spd)
	var t := 0.0
	while t < 2.5:
		t += 1.0 / 60.0
		var pos := tip + v0 * t + Vector3(0, -4.9 * t * t, 0)
		if v0.y - 9.8 * t < 0.0:                                   # coming down
			var px := cam.unproject_position(pos)
			if px.y >= vp_y: return [mid + t, px.x]
	return []

# a drop that has stuck to a ship leaves the hero
func consume_drop(k: int) -> void:
	_drop_life[k] = 99.0
	(_drops[k] as MeshInstance3D).visible = false

# thrust timing over its 8-beat phrase -> [t thrust 0..1, w wind-up 0..1, big 0..1, s strain 0..1]. Each hit lands on its beat: the hips
# cock back over the last part of the gap, snap through in 0.1 beat, then ease out. Beats 0-3 one per beat, 4-5.5 two per
# beat (8ths), 6 the big one held to 7.3, then the wind-up into the next phrase's first hit.
func _thrust_tw(bp: float) -> Array:
	var x := bp; var amp := 1.0
	if bp >= 6.0:
		var tb := smoothstep(5.9, 6.0, bp) * (1.0 - smoothstep(7.2, 7.75, bp))
		var wb := smoothstep(7.4, 7.9, bp) * (1.0 - smoothstep(7.9, 8.0, bp))
		var sb := tb * (0.55 + 0.45 * smoothstep(6.0, 7.15, bp))        # the held one: strain builds all through the hold, peaks at its end
		return [maxf(tb, smoothstep(7.9, 8.0, bp)), wb, 1.0 - smoothstep(7.2, 7.75, bp), sb]
	if bp >= 4.0: x = (bp - 4.0) * 2.0; amp = 0.8
	var f := fposmod(x + 0.1, 1.0) - 0.1                      # -0.1 .. 0.9, the hit at 0
	var t := smoothstep(-0.1, 0.0, f) * (1.0 - smoothstep(0.05, 0.7, f))
	var w := (1.0 - smoothstep(-0.1, 0.0, f)) if f < 0.0 else smoothstep(0.4, 0.9, f)      # cocked until the snap
	return [t * amp, w * amp, 0.0, t * amp]                    # strain follows the hips: most at full thrust, easing as they draw back

func _spine_set(r: Vector3) -> void:       # the bend is shared between the lumbar and the mid-spine
	(j.spine as Node3D).rotation = r * 0.5
	(j.spine2 as Node3D).rotation = r * 0.5

# two-bone leg IK: hip -> knee -> ankle reaches the foot target (in root space). Knee points forward (turned out by `out`), the foot is kept flat (pitch = toe down).
func _leg_ik(side: String, d: float, tgt: Vector3, out: float, pitch: float) -> void:
	var hip := j["hip_" + side] as Node3D
	var kn := j["knee_" + side] as Node3D
	var ank := j["ankle_" + side] as Node3D
	var hp := hip.global_position
	var v := root.to_global(tgt) - hp
	var dist := clampf(v.length(), 0.2, L1 + L2 - 0.002)
	var vh := v.normalized()
	var ang := acos(clampf((L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist), -1.0, 1.0))
	var pole := (root.global_basis * Vector3(0, 0, 1)).rotated(vh, -d * out)
	pole = (pole - vh * pole.dot(vh)).normalized()
	var dir := (vh * cos(ang) + pole * sin(ang)).normalized()
	var yv := -dir
	var zv := (pole - dir * pole.dot(dir)).normalized()
	var xv := yv.cross(zv).normalized()
	hip.global_basis = Basis(xv, yv, zv)
	var shin := ((hp + vh * dist) - (hp + dir * L1)).normalized()
	kn.rotation = Vector3(acos(clampf(dir.dot(shin), -1.0, 1.0)), 0, 0)
	ank.global_basis = root.global_basis * Basis(Vector3.UP, d * out) * Basis(Vector3.RIGHT, pitch)

func pose(phase: float, bank := 0.0, wave := 1.0, hurt := 0.0) -> void:
	var c := cos(phase); var s := sin(phase)
	_gstep()
	_snap = snap; snap = false
	if auto_dance: phase = beat * TAU / BAR; c = cos(phase); s = sin(phase)      # the title hula: one circle a bar, on the music (it ran at 3.2 rad/s and drifted off it)
	var M := _move_hula(phase, bank)
	_G = {}
	if beat_on and beat < _phrase0 - X_BEATS - 1.0: _phrase0 = _phrase_origin()       # the beat jumped back (a track change): re-anchor
	# the move runs on the shared beat grid: with an external beat, the phrase clock is beat - _phrase0 (bar-locked);
	# without one, it is the exact legacy gesture clock (gest_t seconds at BPS), so offline renders are unchanged.
	var on_grid := beat_on or auto_dance
	var N: Dictionary = M if gest_cur == "hula" else _move(gest_cur, (beat - _phrase0) if on_grid else gest_t * BPS)
	if _xk < 1.0:
		var O: Dictionary = M if gest_prev == "hula" else _move(gest_prev, minf((beat - _prev_phrase0) if on_grid else _prev_t * BPS, THRUST_BEATS - 0.001 if gest_prev == "thrust" and auto_dance else INF))      # the thrust ends with its phrase instead of starting another during the hand-over
		_G = O if gest_cur == "hula" else (N if gest_prev == "hula" else _gmix(O, N, _ss(0.0, 1.0, _xk)))
		M = _hand_over(O, N, _xk)
	else:
		if gest_cur != "hula": _G = N
		M = N
	root.rotation.y = yaw + bank * 0.35 + float(M.spin) + (PI if back else 0.0)
	var pel: Node3D = j.pelvis
	var pp: Vector3 = _muscle("pel", "pelvis", M.pel)
	pel.position = pp
	pel.rotation = _muscle("pr", "pelvis", M.pr)
	_spine_set(_muscle("sp", "spine", M.sp))
	(j.chest as Node3D).rotation = _muscle("ch", "chest", M.ch)
	(j.neck as Node3D).rotation = _muscle("nk", "neck", M.nk)
	var hd: Vector3 = _muscle("hd", "head", M.hd + Vector3(sin(_clock * 0.7) * 0.05, sin(_clock * 0.45) * 0.1, sin(_clock * 0.6) * 0.03) * (1.0 - gk * 0.5))       # idle: the head is never quite still
	var tors: Vector3 = (j.chest as Node3D).rotation + pel.rotation * 0.5
	var stab := Vector3(-tors.x * 0.35, -tors.y * 0.4, -tors.z * 0.45) * (0.6 + 0.4 * gk)       # the head fights to stay level while the torso sways under it
	hd += stab
	(j.chest as Node3D).scale = Vector3.ONE * (1.0 + 0.012 * sin(_clock * 1.7)) + Vector3(0.0, 0.01 * sin(_clock * 1.7), 0.01 * sin(_clock * 1.7))
	(j.neck2 as Node3D).rotation = hd * 0.4
	(j.head as Node3D).rotation = Vector3(0.04 + _pose_v("hp") * 1.0 + hd.x * 0.6, look.x * 0.4 + _pose_v("hy") * 0.6 + hd.y * 0.6, _pose_v("hr") * 0.8 + hd.z * 0.6)
	_secondary(phase, c)
	for side in ["l", "r"]:
		var d := -1.0 if side == "l" else 1.0
		var ft: Vector3 = _muscle("f" + side, "ankle", M["f" + side])
		_leg_ik(side, d, ft, float(M["fy" + side]), float(M["fp" + side]))
		(j["thigh_" + side] as Node3D).rotation = Vector3.ZERO
		(j["shin_" + side] as Node3D).rotation = Vector3.ZERO
		(j["foot_" + side] as Node3D).rotation = Vector3.ZERO
		(j["toe_" + side] as Node3D).rotation = Vector3(-float(M["fp" + side]) * 0.6, 0, 0)
		_shb[side] = float(M["sh" + side])
		_arm(side, d, phase, bank, wave, hurt)
	hoop_node.visible = HOOP and gk < 0.999
	hoop_node.transparency = gk
	hoop_bone.position = Vector3(pp.x + c * 0.06, pp.y - 0.06, pp.z + s * 0.08)
	hoop_bone.rotation = Vector3(-s * 0.16, 0, c * 0.16)
	hoop_mat.uv1_offset.x = -phase / TAU * 3.0
	face_update()
	_rig_sync()
	_neck_skin_sync()

# Temple-Run athletic runner poses for the Jake Disco Jungle level:
# act in ["run", "jump", "slide", "stumble", "boost", "celebrate"], act_t = 0..1 progress, lane_bank in -1..1.
func pose_runner(run_phase: float, act: String = "run", act_t: float = 0.0, lane_bank: float = 0.0, speed_k: float = 1.0) -> void:
	var s := sin(run_phase)
	var c := cos(run_phase)
	var l_up := maxf(0.0, s)
	var r_up := maxf(0.0, -s)
	var pel: Node3D = j.pelvis
	var pp := Vector3(0.0, 0.72 + 0.055 * absf(s) * speed_k, 0.0)
	var pr := Vector3(0.08, 0.16 * c, -0.07 * c - lane_bank * 0.24)
	var sp := Vector3(0.28 * speed_k, -0.14 * c, 0.05 * c - lane_bank * 0.14)
	var ch := Vector3(0.10 * speed_k, -0.20 * c, 0.04 * c)
	var nk := Vector3(-0.14, 0.10 * c, lane_bank * 0.10)
	var hd := Vector3(-0.16, 0.12 * c, lane_bank * 0.10)
	var fl := Vector3(-FOOT_X * 0.92, FOOT_Y + 0.24 * pow(l_up, 1.3), 0.34 * c)
	var fr := Vector3(FOOT_X * 0.92, FOOT_Y + 0.24 * pow(r_up, 1.3), -0.34 * c)
	var fpl := 0.55 * l_up - 0.28 * maxf(0.0, c)
	var fpr := 0.55 * r_up - 0.28 * maxf(0.0, -c)
	var arm_curl := 0.85
	var arm_mode := 0   # 0=sprint, 1=jump, 2=slide, 3=stumble, 4=celebrate
	if act == "boost":
		sp.x = 0.42; ch.x = 0.16; hd.x = -0.28
		pp.y = 0.69 + 0.065 * absf(s)
		fl.z = 0.40 * c; fr.z = -0.40 * c
		fl.y = FOOT_Y + 0.27 * pow(l_up, 1.2); fr.y = FOOT_Y + 0.27 * pow(r_up, 1.2)
	elif act == "jump":
		var a := sin(clampf(act_t, 0.0, 1.0) * PI)
		pp = Vector3(0.0, 0.78 + 0.06 * a, 0.0)
		pr = Vector3(0.16 * a, 0.10, -lane_bank * 0.22)
		sp = Vector3(0.30 * a + 0.10, -0.06, -lane_bank * 0.12)
		ch = Vector3(0.12 * a, -0.08, 0.0)
		hd = Vector3(-0.22 * a, 0.0, 0.0)
		fl = Vector3(-FOOT_X, FOOT_Y + 0.30 * a, 0.30 * a)
		fr = Vector3(FOOT_X, FOOT_Y + 0.24 * a, -0.30 * a)
		fpl = 0.35 * a; fpr = 0.65 * a
		arm_mode = 1; arm_curl = 0.45
	elif act == "slide":
		var k := smoothstep(0.0, 0.14, act_t) * (1.0 - smoothstep(0.82, 1.0, act_t))
		pp = pp.lerp(Vector3(0.0, 0.34, -0.05), k)
		pr = pr.lerp(Vector3(-0.84, 0.14, -lane_bank * 0.18), k)
		sp = sp.lerp(Vector3(-0.28, -0.10, 0.0), k)
		ch = ch.lerp(Vector3(0.18, -0.08, 0.0), k)
		nk = nk.lerp(Vector3(0.32, 0.0, 0.0), k)
		hd = hd.lerp(Vector3(0.40, 0.0, 0.0), k)
		fl = fl.lerp(Vector3(-FOOT_X * 0.85, 0.13, 0.46), k)
		fr = fr.lerp(Vector3(FOOT_X * 1.15, 0.15, -0.04), k)
		fpl = lerpf(fpl, -0.35, k); fpr = lerpf(fpr, 0.40, k)
		arm_mode = 2; arm_curl = 0.25
	elif act == "stumble":
		var k := sin(clampf(act_t, 0.0, 1.0) * PI)
		pp = Vector3(0.04 * sin(act_t * TAU * 2.0), 0.70 - 0.06 * k, -0.06 * k)
		pr = Vector3(-0.22 * k, 0.20 * sin(act_t * TAU), 0.18 * k)
		sp = Vector3(-0.34 * k, -0.18 * k, 0.14 * sin(act_t * TAU * 2.0))
		ch = Vector3(-0.22 * k, 0.16 * k, 0.0)
		hd = Vector3(0.24 * k, -0.22 * k, 0.18 * k)
		arm_mode = 3; arm_curl = 0.15
	elif act == "celebrate":
		var hop := absf(sin(run_phase * 0.65))
		pp = Vector3(0.0, 0.78 + 0.12 * hop, 0.0)
		pr = Vector3(-0.06, 0.10 * sin(run_phase * 0.35), 0.06 * sin(run_phase * 0.35))
		sp = Vector3(-0.10, -0.08 * sin(run_phase * 0.35), -0.05 * sin(run_phase * 0.35))
		ch = Vector3(-0.08, 0.0, 0.0)
		hd = Vector3(-0.14, 0.0, 0.0)
		fl = Vector3(-FOOT_X * 1.1, FOOT_Y + 0.10 * hop, 0.04)
		fr = Vector3(FOOT_X * 1.1, FOOT_Y + 0.10 * hop, -0.04)
		fpl = 0.3 * hop; fpr = 0.3 * hop
		arm_mode = 4; arm_curl = 0.08

	root.rotation.y = yaw + lane_bank * 0.28 + (PI if back else 0.0)
	pel.position = pp
	pel.rotation = pr
	_spine_set(sp)
	(j.chest as Node3D).rotation = ch
	(j.chest as Node3D).scale = Vector3.ONE
	(j.neck as Node3D).rotation = nk
	(j.neck2 as Node3D).rotation = hd * 0.4
	(j.head as Node3D).rotation = Vector3(0.04 + hd.x * 0.6, look.x * 0.35 + hd.y * 0.6, hd.z * 0.6)
	for side in ["l", "r"]:
		var d := -1.0 if side == "l" else 1.0
		var ft: Vector3 = fl if side == "l" else fr
		var fp: float = fpl if side == "l" else fpr
		_leg_ik(side, d, ft, 0.08, fp)
		(j["thigh_" + side] as Node3D).rotation = Vector3.ZERO
		(j["shin_" + side] as Node3D).rotation = Vector3.ZERO
		(j["foot_" + side] as Node3D).rotation = Vector3.ZERO
		(j["toe_" + side] as Node3D).rotation = Vector3(-fp * 0.55, 0, 0)
		# Athletic arms
		var opp := -c if side == "l" else c   # opposite leg swing!
		var sx := -0.95 * opp - 0.10
		var sy := d * (0.14 + 0.14 * opp)
		var sz := d * (0.26 + 0.08 * absf(opp))
		var ex := -1.52 - 0.28 * maxf(0.0, opp)
		var ez := d * 0.08
		var hx := 0.06
		var hz := d * 0.04
		if arm_mode == 1:      # athletic hurdle jump arms bent & driving
			sx = -1.05 if side == "l" else 0.35; sz = d * 0.55; ex = -1.35; ez = d * 0.14
		elif arm_mode == 2:    # slide arms back/out for balance
			sx = 0.50; sz = d * 0.72; ex = -0.55; ez = d * 0.12
		elif arm_mode == 3:    # stumble flail
			sx = -0.45; sz = d * 1.15; ex = -0.70; ez = d * 0.30
		elif arm_mode == 4:    # celebrate arms high pumping
			var pump := sin(run_phase * 1.3 + (0.0 if side == "l" else PI)) * 0.18
			sx = -0.20; sz = d * (2.05 + pump); ex = -0.35; ez = d * 0.15
		_shb[side] = 0.0
		_arm_set(side, d, sx, sy, sz, ex, ez, hx, hz, false)
		(j["uarm_" + side] as Node3D).rotation = Vector3.ZERO
		(j["fore_" + side] as Node3D).rotation = Vector3(0.0, d * 0.22, 0.0)
		for f in 4:
			var a := -arm_curl * 1.45
			(j["fg%d_%s" % [f, side]] as Node3D).rotation = Vector3(a, 0, (f - 1.5) * 0.10)
			(j["fh%d_%s" % [f, side]] as Node3D).rotation = Vector3(a * 1.15, 0, 0)
		(j["thumb_" + side] as Node3D).rotation = Vector3(-arm_curl * 0.6, 0, 0.7 * d * (1.0 - arm_curl * 0.4))
		(j["thtip_" + side] as Node3D).rotation = Vector3(-arm_curl * 0.8, 0, 0)
		_hand_web(side)
	# Dynamic runner hair: trails backward with speed/stride bounce and tilts with gravity on slide
	var h_pitch := 0.24 * speed_k + 0.08 * absf(s)
	var h_roll := lane_bank * 0.22 + 0.05 * c
	if act == "slide":
		var sk := smoothstep(0.0, 0.14, act_t) * (1.0 - smoothstep(0.82, 1.0, act_t))
		h_pitch = lerpf(h_pitch, 0.58, sk)
	elif act == "jump":
		h_pitch = lerpf(h_pitch, 0.40, sin(clampf(act_t, 0.0, 1.0) * PI))
	(j.hair_l as Node3D).rotation = Vector3(h_pitch, 0.0, 0.08 + h_roll - 0.06 * absf(s))
	(j.hair_r as Node3D).rotation = Vector3(h_pitch, 0.0, -0.08 + h_roll + 0.06 * absf(s))
	if hoop_node: hoop_node.visible = false
	if hoop_glb: hoop_glb.visible = false
	face_update()
	_rig_sync()
	_neck_skin_sync()


# upper-arm / forearm twist and the fingers. Fingers ripple in the hula (a wave runs across them); gestures set a curl (0 open .. 1 fist).
func _hand_joints(side: String, d: float, ph: float, wave: float) -> void:
	var tw := wave * (1.0 - gk)
	(j["uarm_" + side] as Node3D).rotation = Vector3(0, d * 0.35 * sin(ph - 0.3) * tw, 0)
	(j["fore_" + side] as Node3D).rotation = Vector3(0, d * 0.7 * sin(ph - 1.0) * tw, 0)
	if gk > 0.001 and _G.has("ftw"): (j["fore_" + side] as Node3D).rotation.y += d * float(_G.ftw) * gk      # a gesture's forearm twist (palm turn), mirrored
	var curl := 0.38
	if gk > 0.001 and _G.has("fing_" + side): curl = lerpf(curl, _G["fing_" + side], gk)
	var spr := 1.0         # finger spread: a gesture's grip holds the fingers together (fspr_l / fspr_r)
	if gk > 0.001 and _G.has("fspr_" + side): spr = lerpf(1.0, _G["fspr_" + side], gk)
	if arm_k > 0.001 and arm_n == "cheer": curl = lerpf(curl, 0.0, arm_k)        # cheering: hands wide open
	elif arm_k > 0.001 and arm_n == "flinch": curl = lerpf(curl, 0.7, arm_k)
	for f in 4:
		var rip := (sin(ph * 2.0 - f * 0.55) * 0.5 + 0.5) * (1.0 - curl) * 0.5 * (1.0 - gk * 0.5) if wave > 0.01 else 0.0
		var a := -(curl * 1.45 + rip)       # negative x curls toward the front
		if gk > 0.001 and f == (2 if side == "r" else 1) and _G.has("bird_" + side): a = lerpf(a, 0.02, float(_G["bird_" + side]) * gk)      # the finger that says it all
		(j["fg%d_%s" % [f, side]] as Node3D).rotation = Vector3(a, 0, (f - 1.5) * 0.12 * (1.0 + (1.0 - curl) * 0.8) * spr)
		(j["fh%d_%s" % [f, side]] as Node3D).rotation = Vector3(a * 1.15, 0, 0)
	(j["thumb_" + side] as Node3D).rotation = Vector3(-curl * 0.6, 0, 0.7 * d * (1.0 - curl * 0.4))
	(j["thtip_" + side] as Node3D).rotation = Vector3(-curl * 0.8, 0, 0)      # the tip bends with the grip, toward the palm side
	if gk > 0.001 and _G.has("up_" + side):      # thumbs up out of a fist
		var k := float(_G["up_" + side]) * gk; var th := j["thumb_" + side] as Node3D; th.rotation = th.rotation.lerp(Vector3(0.10, 0, 1.15 * d), k); (j["thtip_" + side] as Node3D).rotation.x *= 1.0 - k

# The thumb web: a thin skin edge low in the fork, from a third up the thumb to the index knuckle's base, re-fitted each frame so it
# stretches when the thumb opens (a C grip) and folds when it closes. Without it the thumb reads as a separate stick.
var _web := {}
func _hand_web(side: String) -> void:
	var w := _web.get(side) as MeshInstance3D
	if w == null: return
	var th := j["thumb_" + side] as Node3D
	var ix := j["fg%d_%s" % [3 if side == "r" else 0, side]] as Node3D      # the index finger is the one on the thumb's side
	var A := th.transform * Vector3(0, -0.022, 0)       # a third up the thumb
	var B := ix.transform * Vector3(0, 0.012, 0)        # just behind the index knuckle, in the palm's edge
	var C := th.transform * Vector3(0, 0.004, 0)        # the thumb's root
	var O := (A + B) * 0.5 * 0.55 + C * 0.45            # low in the fork: the web is a thin edge, the gap above it stays open
	var u := B - A
	if u.length() < 0.001: return
	var ux := u.normalized()
	var vy := (C - O) - ux * (C - O).dot(ux)
	if vy.length() < 0.001: vy = ux.cross(Vector3(0, 0, 1))
	var uy := vy.normalized()
	w.transform = Transform3D(Basis(ux * (u.length() * 0.55), uy * maxf(vy.length() * 0.9, 0.008), ux.cross(uy).normalized() * 0.006), O)

# ---------- arms ----------
# The A-pose: the stance every animation is built from. The arms hang about 40 degrees out from the body with a
# soft elbow and the palms in; the hula and every gesture are deviations from this, so nothing starts from a T and
# nothing has to hold a raised, jazz-hands pose at rest. Change these four numbers to re-pose the whole character.
const A_SHZ := 0.70      # shoulder abduction: how far the arm swings out from the body, radians (~40 deg)
const A_SHX := 0.06      # a little forward carry, so the arm clears the torso instead of grinding into it
const A_ELZ := 0.12      # soft elbow bend, out from the body: a dead-straight arm reads as a mannequin
const A_ELX := -0.16     # ...and a little forward, so the forearm hangs instead of splaying outward
const A_HDZ := 0.05      # relaxed wrist, a touch in from the forearm
# Flowing hula arms: a wave travels shoulder -> elbow -> wrist (each joint lags the one before), arms in counter-phase, with fore/aft swing and a little twist.
# arm_kick(name, secs) layers a reaction on top: "flinch" (guard up), "cheer" (arms high, pumping), "limp" (arms drop). secs >= 99 holds it until arm_kick("", 0).
var _shb := {"l": 0.0, "r": 0.0}
var arm_n := ""
var arm_t := 0.0
var arm_k := 0.0
func arm_kick(n: String, secs := 0.6) -> void:
	arm_n = n; arm_t = secs
func arm_clear() -> void:
	arm_t = 0.0

# reaction targets: [shoulder z, shoulder x, shoulder y, elbow z, elbow x, hand z, hand x, sway amount]
const ARM_K := {
	"flinch": [0.75, -0.5, 0.0, 2.3, 0.0, 0.0, 0.0, 0.0],
	"cheer": [2.55, 0.0, 0.0, 0.3, 0.0, 0.2, 0.0, 1.0],
	"limp": [0.28, 0.1, 0.0, 0.12, 0.1, 0.0, 0.1, 0.25],
}
func _arm(side: String, d: float, phase: float, bank: float, wave: float, hurt: float) -> void:
	var ph := phase + (0.0 if side == "l" else PI)
	var a_sw := sin(ph); var a_el := sin(ph - 0.7); var a_hd := sin(ph - 1.4)
	var sz_a := A_SHZ + 0.14 * a_sw * wave - bank * 0.25 * d
	var sx := A_SHX + 0.14 * sin(ph - 0.5) * wave + 0.03 * sin(_clock * 1.6 + (0.0 if side == "l" else 1.0))
	var sy := d * 0.16 * cos(ph) * wave
	var ez_a := A_ELZ + 0.10 * (0.5 + 0.5 * a_el) * wave
	ez_a = minf(ez_a, (PI - sz_a) - 0.1)       # forearm never leans in past vertical: keeps the hands outside the hat brim
	var sz := d * sz_a
	var ez := d * ez_a
	var ex := A_ELX + 0.25 * hurt + 0.10 * a_el * wave
	var hz := d * (A_HDZ + 0.18 * a_hd * wave)
	var hx := 0.12 * sin(ph - 2.0) * wave
	if gk > 0.001 and _G.has("arm_" + side):       # gesture arms
		var ga: Array = _G["arm_" + side]       # [shoulder x, y, z, elbow x, z, hand x, z (, forearm twist, thumb x, y, z)]
		sx = lerpf(sx, ga[0], gk); sy = lerpf(sy, ga[1], gk); sz = lerpf(sz, ga[2], gk); ex = lerpf(ex, ga[3], gk); ez = lerpf(ez, ga[4], gk); hx = lerpf(hx, ga[5], gk); hz = lerpf(hz, ga[6], gk)
	_hand_joints(side, d, ph, wave)
	if gk > 0.001 and _G.has("arm_" + side) and (_G["arm_" + side] as Array).size() > 7:      # a grip: the forearm turns the palm onto the body, the thumb takes its own angle
		var gx: Array = _G["arm_" + side]
		(j["fore_" + side] as Node3D).rotation.y += float(gx[7]) * gk
		var th := j["thumb_" + side] as Node3D
		th.quaternion = th.quaternion.slerp(Quaternion.from_euler(Vector3(gx[8], gx[9], gx[10])), gk)
	_hand_web(side)
	# reaction blend
	var dt := clampf(fixed_dt if fixed_dt > 0.0 else 0.016, 0.001, 0.1)
	if side == "l":                     # advance once per frame
		if arm_t > 0.0: arm_t -= dt if arm_t < 99.0 else 0.0
		var tgt := 1.0 if arm_t > 0.0 and ARM_K.has(arm_n) else 0.0
		arm_k = move_toward(arm_k, tgt, dt * ((1.5 if auto_dance else 9.0) if tgt > arm_k else (1.5 if auto_dance else 3.5)))
	if arm_k > 0.001 and ARM_K.has(arm_n):
		var k: Array = ARM_K[arm_n]
		var arm_k := _ss(0.0, 1.0, arm_k)
		var sway: float = k[7]
		var pump := (sin(beat * PI + (0.0 if side == "l" else PI)) * 0.16 if auto_dance else sin(_clock * 11.0 + (0.0 if side == "l" else PI)) * 0.18) if arm_n == "cheer" else sin(_clock * 1.4 + (0.0 if side == "l" else PI)) * 0.06
		var kz: float = d * ((1.93 if auto_dance and arm_n == "cheer" else float(k[0])) + pump * (0.6 if auto_dance else 1.0))      # title: as high as clears the brim
		sz = lerpf(sz, kz, arm_k); sx = lerpf(sx, k[1] + sx * sway, arm_k); sy = lerpf(sy, d * k[2] + sy * sway, arm_k)
		ez = lerpf(ez, d * k[3], arm_k); ex = lerpf(ex, k[4] + ex * sway, arm_k)
		hz = lerpf(hz, d * k[5] + hz * sway, arm_k); hx = lerpf(hx, k[6] + hx * sway, arm_k)
	if HAT_CLEAR and j.hat.visible:
		var sol := _hat_clear(side, d, sx, sy, sz, ex, ez, hx, hz)
		sz = sol.x; ez = sol.y
	_arm_set(side, d, sx, sy, sz, ex, ez, hx, hz, true)

# scapulohumeral rhythm: the collarbone rises with the arm (about a third of the lift past 30 degrees), swings forward when the arm reaches ahead and back when it pulls behind,
# and the whole girdle breathes. The shoulder joint rides on it, so arm and shoulder blade move as one chain.
# smooth = false sets the exact pose with no muscle lag (the hat-clearance search tries poses this way).
func _arm_set(side: String, d: float, sx: float, sy: float, sz: float, ex: float, ez: float, hx: float, hz: float, smooth: bool) -> void:
	var elev := clampf(absf(sz) - 0.5, 0.0, 2.4)
	var cl := Vector3(clampf(-absf(sx) * 0.0 - sx * 0.0, -1.0, 1.0), -d * clampf(-sx * 0.28 - absf(sy) * 0.08, -0.25, 0.3), d * (_shb[side] * 2.0 + elev * 0.27 + sin(_clock * 1.7) * 0.012))
	cl.x = clampf(-sx * 0.06, -0.08, 0.08)
	if not smooth:
		(j["clav_" + side] as Node3D).rotation = cl
		(j["shoulder_" + side] as Node3D).rotation = Vector3(sx, sy, sz)
		(j["elbow_" + side] as Node3D).rotation = Vector3(ex, 0, ez)
		(j["hand_" + side] as Node3D).rotation = Vector3(hx, 0, hz)
		return
	(j["clav_" + side] as Node3D).rotation = _muscle("cl" + side, "clav", cl)
	(j["shoulder_" + side] as Node3D).rotation = _muscle("as" + side, "shoulder", Vector3(sx, sy, sz))
	(j["elbow_" + side] as Node3D).rotation = _muscle("ae" + side, "elbow", Vector3(ex, 0, ez))
	(j["hand_" + side] as Node3D).rotation = _muscle("ah" + side, "hand", Vector3(hx, 0, hz))

# ---------- the arms go round the sombrero, not through it ----------
# v24: the brim is ~0.9 m across at forehead height, so every raised arm (salsa styling arm and turn, cheer, flex,
# power) went through it: 59% of title-screen frames clipped, up to 6.8 cm deep (measured on the drawn glb hat).
# The hat is a solid here. After a pose is chosen, the sleeve (shoulder -> elbow -> hand -> fingertips) is tested
# against the brim and crown in the hat's own frame (the glb hat matches the code lathe profile there). If it would go
# in, the smallest change that clears is found by bisection along one path: first the elbow opens (the forearm stops
# folding back over the brim), then the shoulder lowers toward HC_SZ. Poses that already clear are not touched.
const HAT_CLEAR := true
const HC_SZ := 1.35                   # the lowest shoulder raise the search goes to (~13 deg below horizontal); the brim edge
                                      # tilts with the hat's sway, so 1.75 still caught it in the salsa
const HC_EZ := 0.15                   # the open elbow the search goes to (the A-pose's soft bend)
const HC_R := [0.072, 0.052, 0.038]   # sleeve radii in metres: upper arm, forearm, hand (build_suit: 0.081-0.055, 0.061-0.034)
const HC_BRIM_R := 0.294              # brim outer radius, hat-local (code lathe 0.43 x 0.68; glb measured 0.29)
const HC_BRIM_FLAT := 0.204           # the brim is flat to here, then turns up to HC_BRIM_UP at the edge
const HC_BRIM_UP := 0.066
const HC_BRIM_T := 0.009              # brim half-thickness, hat-local
const HC_CROWN_R := 0.09
const HC_CROWN_H := 0.206

# signed clearance of world point p (sleeve radius r, metres) from the hat, in hat-local units: < 0 = inside
func _hat_gap(hn: Node3D, sc: float, p: Vector3, r: float) -> float:
	var q := hn.to_local(p)
	var m := r / sc
	var rr := Vector2(q.x, q.z).length()
	var ym := 0.0 if rr <= HC_BRIM_FLAT else HC_BRIM_UP * clampf((rr - HC_BRIM_FLAT) / (HC_BRIM_R - HC_BRIM_FLAT), 0.0, 1.0)
	var brim := maxf(absf(q.y - ym) - HC_BRIM_T, rr - HC_BRIM_R)
	var crown := maxf(maxf(rr - HC_CROWN_R, q.y - HC_CROWN_H), -q.y)
	return minf(brim, crown) - m

func _arm_gap(side: String, hn: Node3D, sc: float) -> float:
	var p0 := (j["shoulder_" + side] as Node3D).global_position
	var p1 := (j["elbow_" + side] as Node3D).global_position
	var p2 := (j["hand_" + side] as Node3D).global_position
	var pk := (j["fh1_" + side] as Node3D).global_position
	var p3 := p2 + (pk - p2) * 1.8                        # the fingertips (or a fist's knuckles), along the middle finger
	var g := 1e9
	for k in 3:
		var a: Vector3 = [p0, p1, p2][k]; var b: Vector3 = [p1, p2, p3][k]
		var n := 8 if k < 2 else 4
		for i in n + 1:
			g = minf(g, _hat_gap(hn, sc, a.lerp(b, float(i) / n), HC_R[k]))
	return g

func _hat_clear(side: String, d: float, sx: float, sy: float, sz: float, ex: float, ez: float, hx: float, hz: float) -> Vector2:
	var hn := j.hat as Node3D
	var bs := hn.global_basis.get_scale()
	var sc := minf(bs.x, minf(bs.y, bs.z))
	var ez_o := d * HC_EZ
	var sz_lo := d * minf(absf(sz), HC_SZ)
	var lo := 0.0; var hi := 1.0
	var out := Vector2(sz, ez)
	for it in 9:
		var t := 0.0 if it == 0 else (lo + hi) * 0.5
		var e2 := lerpf(ez, ez_o, clampf(t * 2.0, 0.0, 1.0)) if d * ez > HC_EZ else ez     # only an inward fold is opened
		var s2 := lerpf(sz, sz_lo, clampf(t * 2.0 - 1.0, 0.0, 1.0))
		_arm_set(side, d, sx, sy, s2, ex, e2, hx, hz, false)
		var ok := _arm_gap(side, hn, sc) >= 0.0
		if it == 0:
			if ok: return out
			continue
		if ok: hi = t; out = Vector2(s2, e2)
		else: lo = t
	if hi >= 1.0:                    # nothing on the path cleared: take its end
		out = Vector2(sz_lo, ez_o if d * ez > HC_EZ else ez)
	return out

# ---------- secondary motion: the hat and the hair lag behind the body and get thrown by the arms ----------
var _hs := [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]    # spring positions: hat x, hat z, hair l, hair r, hat lift, (spare)
var _hv := [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
func _secondary(phase: float, c: float) -> void:
	var dt := clampf(fixed_dt if fixed_dt > 0.0 else 0.016, 0.001, 0.05)
	var sway := sin(phase)
	var tx := -0.16 - 0.05 * sin(phase * 2.0 - 0.8)       # nods with the hips
	var tz := c * 0.05 - 0.13 * sway                         # leans against the sway
	var hl := 0.0; var hr := 0.0; var lift := 0.0
	hl = 0.08 * -1.0 + 0.16 * sway + 0.06 * sin(phase * 2.0)
	hr = 0.08 * 1.0 + 0.16 * sway - 0.06 * sin(phase * 2.0)
	var kk := arm_k
	if kk > 0.001:
		match arm_n:
			"flinch": tx += -0.2 * kk; lift += 0.03 * kk; hl += -0.35 * kk; hr += 0.35 * kk          # hat tips back and pops up, hair flares
			"cheer": tx += 0.15 * kk; tz += 0.1 * sin(_clock * 11.0) * kk; lift += 0.06 * kk; hl += -0.2 * kk; hr += 0.2 * kk    # tilt back + lift to clear arm swings
			"limp": tx += 0.22 * kk; hl += 0.1 * kk; hr += -0.1 * kk
	var tg := [tx, tz, hl, hr, lift, 0.0]
	var K := [34.0, 34.0, 20.0, 20.0, 60.0, 1.0]
	var Z := [0.45, 0.45, 0.35, 0.35, 0.4, 1.0]
	var sub := 6
	for _s in sub:
		for i in 5:
			var w: float = K[i]
			var a: float = w * w * (tg[i] - _hs[i]) - 2.0 * Z[i] * w * _hv[i]
			_hv[i] += a * dt / sub; _hs[i] += _hv[i] * dt / sub
	(j.hat as Node3D).rotation = Vector3(_hs[0], 0, _hs[1])
	(j.hat as Node3D).position = Vector3(0, 0.07 + HAT_LIFT + _hs[4], HAT_BACK)   # v23: moved back and up with the longer skull
	(j.hat as Node3D).scale = HAT_FIT
	(j.hair_l as Node3D).rotation = Vector3(0, 0, _hs[2])
	(j.hair_r as Node3D).rotation = Vector3(0, 0, _hs[3])

func set_hoop(col_a: Color, col_b: Color) -> void:
	hoop_mat.albedo_texture = stripe_tex(col_a, col_b)

const HAT_COL := ["efe3c3", "2b2b30", "c0392b", "f7f7f7", "f1c40f", "ff6bd5"]
var _cos_key := ""
func set_cos(hat_i: int, hoop_i: int, defs: Dictionary) -> void:
	var k := "%d_%d" % [hat_i, hoop_i]
	if k == _cos_key: return
	_cos_key = k
	var col := Color(HAT_COL[clampi(hat_i, 0, HAT_COL.size() - 1)])
	(hat_mats[0] as StandardMaterial3D).albedo_color = col          # the procedural fallback build
	for m in rig_hat_mats: (m as StandardMaterial3D).albedo_color = col   # the file's hat: recolour, don't replace
	var h: Dictionary = defs.hoop[clampi(hoop_i, 0, defs.hoop.size() - 1)]
	if h.get("c") != null: set_hoop(Color(h.c[0]), Color(h.c[1]))
	else: set_hoop(Color("ff4fa3"), Color("48dbfb"))

var _lip_cache: Array = []
# the GLB lip bead meshes (lipL_*, lipU_*): kept hidden until the lips are rebuilt
func _lip_bead_meshes() -> Array:
	if _lip_cache.is_empty() and rig_skel != null:
		for n in rig_skel.get_parent().find_children("lip*", "MeshInstance3D", true, false): _lip_cache.append(n)
	return _lip_cache

var _lip_slab_cache: Array = []
func _lip_slab_meshes() -> Array:
	if _lip_slab_cache.is_empty() and rig_skel != null:
		for n in rig_skel.get_parent().find_children("lip_*", "MeshInstance3D", true, false): _lip_slab_cache.append(n)
	return _lip_slab_cache

var _lip_mat_cache: StandardMaterial3D = null
var _lip_sm: ShaderMaterial = null
func _lip_mat() -> Material:
	# v25: the lips were a flat dark red with hard rims (two sausages). Now the colour runs from the skin at the rim
	# to a muted rose-brown at the middle of each lip, so they read as part of the face; slightly glossy in the middle.
	if _lip_sm == null:
		var sh := Shader.new()
		sh.code = "shader_type spatial;\nrender_mode cull_disabled;\nuniform vec4 skin : source_color;\nuniform vec4 lip : source_color;\nvoid fragment() {\n\tfloat f = clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0);\n\tfloat k = smoothstep(0.15, 0.75, f);\n\tALBEDO = mix(skin.rgb, lip.rgb, k);\n\tROUGHNESS = mix(0.62, 0.42, k);\n\tSPECULAR = 0.35;\n}\n"
		_lip_sm = ShaderMaterial.new(); _lip_sm.shader = sh
		var sk: Color = (mats.get("skin") as StandardMaterial3D).albedo_color if mats.has("skin") else Color("a9714b")
		_lip_sm.set_shader_parameter("skin", sk.darkened(0.06))
		_lip_sm.set_shader_parameter("lip", sk.darkened(0.26).lerp(Color("9a463f"), 0.55))
	return _lip_sm

# ---------- v23 mouth: lips, skin and interior share one jaw-weight rule ----------
# The mouth line, centre and corner half-width come from the lip mesh itself (_mouth_capture), so nothing here is guessed.
# Weights are in units of the corner half-width: xn = |x - centre| / cw, dn = distance below the mouth line / cw.
# _mouth_lat is 1 at the middle of the mouth and 0 at the corners, and fans out further below the line (chin and jaw).
# The lower lip uses the same rule (vertex groups jaw/head, tools: build_lips), so lip and skin move together and the
# corners stay closed: the upper and lower lip corners are the same point and both have zero jaw weight there.
var _mouth_ready := false
var _mouth_U: Array = []        # the upper lip's inner edge (head-local), sorted by x; the lower inner edge is the same curve at rest
var _mouth_xc := 0.0
var _mouth_cw := 0.03
var _mouth_y := -0.042

func _mouth_lat(xn: float, dn: float) -> float:
	# rounded across the mouth ((1 - x^2)^0.8: an oval opening that tapers into the corners), wider further below the line
	var t := clampf(dn, 0.0, 1.0)
	var xs := xn / (1.0 + 1.6 * t)
	return pow(maxf(0.0, 1.0 - xs * xs), 0.8)

func _mouth_capture() -> void:
	if rig_skel == null:
		# Sample the mouth line directly from the procedural head mesh (no character_skinned.glb dependency)
		var N := 33
		var row: Array = []
		for i in N:
			var t := float(i) / (N - 1) * 2.0 - 1.0
			var x := LIP_XC + t * LIP_CW
			var fz := _front_z(x, LIP_Y)
			if fz < 0.0: fz = _skin_z(x, LIP_Y)
			row.append(Vector3(x, LIP_Y, fz - 0.0012))
		_mouth_U = row
		_mouth_xc = LIP_XC
		_mouth_cw = LIP_CW
		_mouth_y = LIP_Y
		_mouth_ready = true
		print("hero3d: mouth line (code) y %.4f, centre x %.4f, corner half-width %.4f, %d edge points" % [_mouth_y, _mouth_xc, _mouth_cw, row.size()])
		return
	var up: MeshInstance3D = null
	for lp in _lip_slab_meshes():
		if String((lp as Node).name) == "lip_upper": up = lp
	if up == null or up.skin == null or up.mesh == null: return
	var hb := rig_skel.find_bone("head")
	var bind := Transform3D.IDENTITY; var found := false
	for k in up.skin.get_bind_count():
		if up.skin.get_bind_bone(k) == hb or String(up.skin.get_bind_name(k)) == "head":
			bind = up.skin.get_bind_pose(k); found = true
	if not found or hb < 0: return
	var V: PackedVector3Array = up.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var ymin := INF
	for v in V: ymin = minf(ymin, v.y)
	var M := (fr.head as Node3D).global_transform.affine_inverse() * rig_skel.global_transform * rig_skel.get_bone_global_pose(hb) * bind
	var pts: Array = []
	for v in V:
		if v.y < ymin + 0.0001: pts.append(M * v)
	pts.sort_custom(func(a, b): return a.x < b.x)
	var row: Array = []
	for q in pts:
		if row.is_empty() or absf((q as Vector3).x - (row[-1] as Vector3).x) > 0.00001: row.append(q)
	if row.size() < 3: return
	_mouth_U = row
	_mouth_xc = ((row[0] as Vector3).x + (row[-1] as Vector3).x) * 0.5
	_mouth_cw = ((row[-1] as Vector3).x - (row[0] as Vector3).x) * 0.5
	var ys := 0.0
	for q in row: ys += (q as Vector3).y
	_mouth_y = ys / row.size()
	_mouth_ready = true
	print("hero3d: mouth line y %.4f, centre x %.4f, corner half-width %.4f, %d edge points" % [_mouth_y, _mouth_xc, _mouth_cw, row.size()])

# the head skin follows the jaw: below the mouth line it rotates about the hinge by the shared weight, with a sharp step
# at the line inside the mouth (the stretched band there is what the interior covers) and the corners pinned
var _skin_rest: Array = []
var _skin_idx := PackedInt32Array()     # the skin vertices the jaw moves, and their weights (computed once)
var _skin_w := PackedFloat32Array()
var _skin_bs := false
var _skin_shapes: Array = []            # the jaw blend shapes, for the drawn copy (_build_neck_skin)
var _head_drawn: MeshInstance3D = null
# the jaw's pull on the skin is baked into two blend shapes (half open, fully open) and mixed piecewise on the GPU:
# within 0.2 mm of the true rotation, and nothing is rebuilt per frame
func _skin_shape(V: PackedVector3Array, N0: PackedVector3Array, th: float) -> Array:
	# relative blend shapes: positions are offsets from the base, normals are the shape's own (as Godot 4 blends them)
	var NV := PackedVector3Array(); NV.resize(V.size()); NV.fill(Vector3.ZERO)
	var NN := N0.duplicate()
	var R := Basis.from_euler(Vector3(th, 0.0, 0.0))
	for k in _skin_idx.size():
		var i := _skin_idx[k]; var w := _skin_w[k]
		NV[i] = V[i].lerp(JAW_P + R * (V[i] - JAW_P), w) - V[i]
		NN[i] = N0[i].lerp(R * N0[i], w).normalized()
	var arr: Array = []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = NV; arr[Mesh.ARRAY_NORMAL] = NN
	if _skin_rest[Mesh.ARRAY_TANGENT] != null: arr[Mesh.ARRAY_TANGENT] = _skin_rest[Mesh.ARRAY_TANGENT]
	return arr

func _skin_jaw(th: float) -> void:
	var mi := fr.head as MeshInstance3D
	if mi == null or mi.mesh == null or not _mouth_ready: return
	if not _skin_bs:
		_skin_bs = true
		_skin_rest = (mi.mesh as ArrayMesh).surface_get_arrays(0)
		var V0: PackedVector3Array = _skin_rest[Mesh.ARRAY_VERTEX]
		var N0: PackedVector3Array = _skin_rest[Mesh.ARRAY_NORMAL]
		for i in V0.size():
			var p: Vector3 = V0[i]
			var dn := (_mouth_y - p.y) / _mouth_cw
			if dn <= 0.0: continue
			var w := smoothstep(0.0, 0.07, dn) * _mouth_lat(absf(p.x - _mouth_xc) / _mouth_cw, dn) * smoothstep(0.0, 0.04, p.z)
			w *= 1.0 - smoothstep(0.004, 0.024, _jaw_line_xz(p.x, p.z) - p.y)      # the throat below the jaw stays with the neck
			if w > 0.0: _skin_idx.append(i); _skin_w.append(w)
		var am := ArrayMesh.new()
		am.blend_shape_mode = Mesh.BLEND_SHAPE_MODE_RELATIVE
		_skin_shapes = [_skin_shape(V0, N0, JAW_OPEN * 0.5), _skin_shape(V0, N0, JAW_OPEN)]
		am.add_blend_shape("jaw_half"); am.add_blend_shape("jaw_full")
		am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _skin_rest, _skin_shapes)
		mi.mesh = am
	var t := clampf(th / JAW_OPEN, 0.0, 1.0)
	for m in [mi, _head_drawn]:
		if m == null: continue
		(m as MeshInstance3D).set_blend_shape_value(0, 2.0 * t if t <= 0.5 else 2.0 - 2.0 * t)
		(m as MeshInstance3D).set_blend_shape_value(1, 0.0 if t <= 0.5 else 2.0 * t - 1.0)

# the mouth interior: a strip between the upper lip's inner edge and the lower lip's inner edge (the same curve turned by
# the jaw with the shared weight), so it closes exactly at the corners. Draws curved shaded upper/lower teeth + tongue
# inside the opening so wide expressions (grin, roar, shock, pain) never show an empty black hole and never clip the lips.
const MOUTH_SHADER := """
shader_type spatial;
render_mode unshaded, cull_disabled, skip_vertex_transform;
uniform float bias = 0.006;
uniform float gap = 0.01;
uniform float tg = 0.0;
void vertex() {
	VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	if (PROJECTION_MATRIX[3][3] == 1.0) { VERTEX.z += bias; } else { VERTEX -= normalize(VERTEX) * bias; }
}
void fragment() {
	float u = UV.x * 2.0 - 1.0;
	float au = abs(u);
	float f = UV.y;
	float y_top = f * gap;
	float y_bot = (1.0 - f) * gap;
	vec3 cav = vec3(0.075, 0.022, 0.024);
	// Curved tongue resting behind lower teeth
	float tw = smoothstep(0.46 - 0.14 * tg, 0.88, f) * (1.0 - smoothstep(0.30, 0.78 + 0.14 * tg, au));
	float sulcus = 1.0 - 0.18 * exp(-pow(u / 0.08, 2.0));
	vec3 col = mix(cav, vec3(0.44, 0.14, 0.15) * sulcus * (0.72 + 0.28 * f), tw);
	// Subtle upper roof shadow
	col *= mix(0.45, 1.0, smoothstep(0.0, 0.28, f));
	// Upper dental arch (6 front teeth visible, curved biting edge, warm ivory shaded into corners)
	float arch_u = 0.0078 * (1.0 - 0.22 * au * au) - 0.00045 * pow(abs(sin(u * 3.14159265 * 3.2)), 4.0);
	float u_h = min(arch_u, gap * 0.56);
	float t_u = smoothstep(0.0005, 0.0014, y_top) * (1.0 - smoothstep(u_h - 0.0008, u_h + 0.0004, y_top));
	t_u *= (1.0 - smoothstep(0.62, 0.84, au)) * smoothstep(0.0032, 0.0065, gap);
	float sep_u = 1.0 - 0.26 * exp(-pow(sin(u * 3.14159265 * 3.2) / 0.11, 2.0));
	float gum_u = smoothstep(0.0004, 0.0022, y_top);
	float shade_u = (0.58 + 0.42 * cos(au * 1.45)) * (0.76 + 0.24 * gum_u) * sep_u;
	vec3 tooth_col_u = vec3(0.84, 0.80, 0.73) * shade_u;
	col = mix(col, tooth_col_u, t_u);
	// Lower dental arch (peeks cleanly on wider openings like roar/shock)
	float arch_l = 0.0046 * (1.0 - 0.20 * au * au);
	float l_h = min(arch_l, gap * 0.24);
	float t_l = smoothstep(0.0004, 0.0012, y_bot) * (1.0 - smoothstep(l_h - 0.0007, l_h + 0.0004, y_bot));
	t_l *= (1.0 - smoothstep(0.50, 0.70, au)) * smoothstep(0.011, 0.018, gap);
	float sep_l = 1.0 - 0.24 * exp(-pow(sin(u * 3.14159265 * 3.8) / 0.12, 2.0));
	float shade_l = (0.50 + 0.36 * cos(au * 1.5)) * sep_l;
	vec3 tooth_col_l = vec3(0.75, 0.70, 0.63) * shade_l;
	col = mix(col, tooth_col_l, t_l);
	// Soft inner lip border shadow so opening sits recessed behind sculpted lips
	float rim = smoothstep(0.0, 0.08, f) * smoothstep(0.0, 0.08, 1.0 - f) * (1.0 - smoothstep(0.84, 1.0, au));
	ALBEDO = col * (0.55 + 0.45 * rim);
}
"""
var _interior: MeshInstance3D = null
var _interior_key := Vector2(-1.0, -1.0)
func _mouth_interior(th: float, tg: float) -> void:
	if not _mouth_ready: return
	if _interior == null:
		_interior = MeshInstance3D.new(); _interior.name = "mouth_interior"
		var sh := Shader.new(); sh.code = MOUTH_SHADER
		var sm := ShaderMaterial.new(); sm.shader = sh
		_interior.material_override = sm
		(fr.head as Node3D).add_child(_interior)
	var sc := (fr.head as Node3D).global_transform.basis.get_scale().x
	var imat := _interior.material_override as ShaderMaterial
	imat.set_shader_parameter("bias", 0.006 * sc)
	var key := Vector2(snappedf(th, 0.0005), snappedf(tg, 0.01))
	if key == _interior_key: return
	_interior_key = key
	var R := Basis.from_euler(Vector3(th, 0.0, 0.0))
	var U := _mouth_U
	var L: Array = []
	var gmax := 0.0
	for q in U:
		var u: Vector3 = q
		var wl := _mouth_lat(absf(u.x - _mouth_xc) / _mouth_cw, 0.0)
		var l := u.lerp(JAW_P + R * (u - JAW_P), wl)
		gmax = maxf(gmax, u.y - l.y)
		L.append(l - Vector3(0.0, 0.0006 * wl, 0.0))   # tucks under the lower lip edge: no skin seam between interior and lip
	_interior.visible = gmax > 0.0012
	if not _interior.visible: return
	imat.set_shader_parameter("gap", gmax)
	imat.set_shader_parameter("tg", tg)
	var ROWS := 12
	var V := PackedVector3Array(); var UV := PackedVector2Array(); var I := PackedInt32Array()
	for k in U.size():
		var ux := clampf(((U[k] as Vector3).x - _mouth_xc) / _mouth_cw * 0.5 + 0.5, 0.0, 1.0)
		for r in ROWS + 1:
			var f := float(r) / ROWS
			V.append((U[k] as Vector3).lerp(L[k], f))
			UV.append(Vector2(ux, f))
	for k in U.size() - 1:
		for r in ROWS:
			var a := k * (ROWS + 1) + r; var b := a + 1; var c := a + ROWS + 1; var d := c + 1
			I.append_array([a, c, b, b, c, d])
	var arrs: Array = []; arrs.resize(Mesh.ARRAY_MAX)
	arrs[Mesh.ARRAY_VERTEX] = V; arrs[Mesh.ARRAY_TEX_UV] = UV; arrs[Mesh.ARRAY_INDEX] = I
	var m := ArrayMesh.new(); m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrs)
	_interior.mesh = m

# ---------- v23 skull shape (front: 231f403e; side and back: the user's profile references; units: head space, E = 0.08) ----------
# The front of the face (eyes, nose, mouth, lips, brows) is held where it is by a mask; around it the skull is rebuilt:
# - width: the front reference, a round dome (1 - u^3.3)^0.5 from 1.25 E at the eye line to the crown at 1.82 E
# - side profile: the back of the skull and the forehead/crown follow the side reference (crown point behind the face,
#   back of the skull bulging furthest just above the eye line, one smooth arc down into the neck: no S-curve)
# - jaw: a crisp jawline from the jaw angle (below the ear) to the chin; below and behind it the skin tucks into the neck
# The old head's own outline is tabulated exactly (_skull_tabs), so the reshape replaces it instead of stacking on it.
# Everything that sits on the skull goes through _face_pt, so the skin, the features and the ears all follow this.
const HAT_FIT := Vector3(1.24, 1.24, 1.40)   # the sombrero is sized to the reshaped skull: an oval crown for the longer head (fitted: skull stays inside, 1.6 mm min)
const HAT_BACK := -0.037     # hat bone z (was -0.012)
const HAT_LIFT := 0.010      # hat bone raised
const HEAD_FWD := 0.04          # head forward on the neck, metres (0.033 in head space)
const HEAD_LIFT := 0.03         # v26: head raised on the neck, metres (about 0.025 in head space). The shirt's front edge sat 1.7 cm under the chin, so
#   only the dark underside of the jaw showed above the collar: a turkey neck (user, 2026-12-03/04). ANSUR 1988 men: top of head to the
#   sternal notch = 2.61 +- 0.17 face lengths (menton to nasal root); before 2.36, now about 2.54, the collar about 4.2 cm under the chin
# the chin at the midline (side reference 26363c1e): [y, front z]; the groove under the lower lip, the chin forward, the menton
# v26 b: pulled back up to 8 mm and rounded under: the chin stood 7 mm proud of the lower lip and, with the flat underside behind
# it, read as a beak (user markup 2026-12-04). Now the chin sits on the lip line, as in a male profile. Was
# [[-0.135, 0.050], [-0.125, 0.060], [-0.120, 0.070], [-0.116, 0.080], [-0.111, 0.088], [-0.104, 0.095], [-0.096, 0.098], [-0.088, 0.096], [-0.080, 0.092], [-0.072, 0.088], [-0.062, 0.088]]
const CHIN_T := [[-0.135, 0.048], [-0.125, 0.057], [-0.120, 0.065], [-0.116, 0.073], [-0.111, 0.080], [-0.104, 0.088], [-0.096, 0.093], [-0.088, 0.094], [-0.080, 0.092], [-0.072, 0.088], [-0.062, 0.088]]   # v26 f: the chin 4-5 mm forward at y -0.08..-0.096, just proud of the lower lip (user: "a less weak jaw and chin"; the cut leaves no shelf under it now)
const SKULL_TOP := 0.1906      # crown height (head space): eye line + 1.82 E
const SKULL_W := 0.100         # half width at the eye line: 1.25 E
# width ratio (new / old) below the equator: constant over the ear plate (y -0.040 .. 0.029; a changing ratio there tears
# the ear), then the reference jaw taper below the lobe
const SKULL_LOW := [[0.0, 1.072], [-0.02, 1.062], [-0.04, 1.02], [-0.055, 0.975], [-0.068, 0.945], [-0.082, 0.93], [-0.095, 0.925], [-0.105, 0.925]]   # v25: narrows steadily into the jaw (was a pinch to 0.89 at -0.08 then back out to 1.0: a lump under the jawline)
# back of the skull at the midline: [y, z]. From y -0.0014 up: the side reference; below: one convex arc into the neck
const SKULL_BACK_T := [[-0.17, -0.06668], [-0.164, -0.07092], [-0.158, -0.07713], [-0.152, -0.08393], [-0.146, -0.08933], [-0.14, -0.09275], [-0.134, -0.09493], [-0.128, -0.09666], [-0.122, -0.09826], [-0.116, -0.09979], [-0.11, -0.10133], [-0.104, -0.10294], [-0.098, -0.10464], [-0.092, -0.10642], [-0.086, -0.10824], [-0.08, -0.10999], [-0.074, -0.11172], [-0.068, -0.11354], [-0.062, -0.11557], [-0.056, -0.11784], [-0.05, -0.12024], [-0.044, -0.12259], [-0.038, -0.12478], [-0.032, -0.12679], [-0.026, -0.12875], [-0.02, -0.13074], [-0.014, -0.13282], [-0.008, -0.13506], [-0.002, -0.13763], [0.004, -0.1406], [0.01, -0.14373], [0.016, -0.14674], [0.022, -0.1495], [0.028, -0.15197], [0.034, -0.15411], [0.04, -0.15586], [0.046, -0.15722], [0.052, -0.15821], [0.058, -0.15888], [0.064, -0.15927], [0.07, -0.15941], [0.076, -0.15932], [0.082, -0.15902], [0.088, -0.15851], [0.094, -0.15777], [0.1, -0.15677], [0.106, -0.15547], [0.112, -0.1538], [0.118, -0.15171], [0.124, -0.14916], [0.13, -0.1461], [0.136, -0.1425], [0.142, -0.13834], [0.148, -0.13361], [0.154, -0.1284], [0.16, -0.12269], [0.166, -0.1161], [0.1687, -0.1134], [0.1778, -0.1], [0.187, -0.0763], [0.1906, -0.0441]]   # v23: side reference above the nape, then straight down into the neck
# forehead and crown at the midline, from the side reference: [y, z]; the two profiles meet at the crown point (z -0.044)
const SKULL_FRONT_T := [[0.0954, 0.0858], [0.1045, 0.0858], [0.1137, 0.0844], [0.1229, 0.0813], [0.132, 0.0777], [0.1412, 0.0719], [0.1503, 0.0643], [0.1595, 0.0549], [0.1687, 0.0428], [0.1778, 0.0249], [0.187, -0.0118], [0.1906, -0.0441]]
# the reference's front half widths (E at E above the eye line), kept as the record of the width fit
const SKULL_UP := [[0.0, 1.25], [0.28, 1.27], [0.57, 1.25], [0.87, 1.20], [1.07, 1.17], [1.26, 1.06], [1.46, 0.92], [1.66, 0.58], [1.82, 0.0]]
# jaw: the jaw angle (gonion) below the ear and the underside of the chin, as [z, y] in the side view; the neck it tucks into
const JAW_G := Vector2(-0.020, -0.073)   # the jaw angle (gonion), 2 cm under the lobe (reference only: the border is JAW_ANG_T)
const JAW_C := Vector2(0.070, -0.118)   # v23 side reference: the underside of the chin (menton)
# v26 c: the jaw's lower border, [angle round the face in degrees, y], after anatomy plates (user, 2026-12-04): flat under the
# chin (+-20 deg), rising about 25 deg in profile to the angle (gonion, 105 deg, 2 cm under the lobe), then the ramus edge climbs to
# the lobe and the neck runs up to the skull behind it. v26 b's line (angle at -0.090, low behind it) left head hanging under the ear
const JAW_ANG_T := [[0.0, -0.092], [20.0, -0.092], [32.0, -0.091], [45.0, -0.088], [60.0, -0.083], [75.0, -0.078], [90.0, -0.074], [105.0, -0.070], [115.0, -0.062], [125.0, -0.054], [140.0, -0.048], [180.0, -0.047]]   # v26 g: flat only under the chin (+-30 deg), then rising to the jaw angles, so the front view has chin corners and angles, not a flat ledge across. v26 e: under the chin the border is cut level with the jaw line the user traced (-0.092, was -0.118 then -0.100): the chin bottom sagged below it (user circled it twice: "remove it")
const NAPE_Y := -0.048                   # the base of the skull at the back
const JAW_D := 0.012          # v26 c: depth of the taut turn under the jaw (was 0.045 with a slow start: the underside hung, "turkey neck")
const JAW_D_CHIN := 0.005     # v26 e: a sharp turn under the chin, nothing rounds down below the cut (0.010 left a stub, user circled it)
const JAW_R := 0.004         # v26 f: the jaw edge is rounded over 4 mm above the line (user: "smooth it out")
#                    # depth of the jaw's underside plane (jawline to neck)
const NAPE_D := 0.055                    # the softer turn at the base of the skull

# ring angles for the head mesh: evenly spaced, except about 2.8x denser across the jaw band (raw phi about 1.95 .. 2.3),
# so the crisp jawline is not cut into steps by the rings
var _ring_tab := PackedFloat32Array()
func _ring_phi(r: int, rings: int) -> float:
	if _ring_tab.size() != rings + 1:
		_ring_tab.resize(rings + 1)
		var M := 2000; var cum := PackedFloat32Array(); cum.resize(M + 1); cum[0] = 0.0
		for k in M:
			var ph := PI * (float(k) + 0.5) / M
			cum[k + 1] = cum[k] + 1.0 + 2.6 * exp(-pow((ph - 2.15) / 0.22, 2.0)) + 3.0 * exp(-pow((ph - 1.48) / 0.26, 2.0)) + 6.0 * exp(-pow((ph - 1.833) / 0.055, 2.0)) + 2.5 * exp(-pow((ph - 1.68) / 0.12, 2.0))   # Wren v26 nose: + the lower nose, y -27..-8 (rows 1.2-1.3 mm, were 1.7-2.5);  jaw band, the face (eyes to mouth), v26 i: the lips (rows 0.8 mm apart at the mouth line, were 3.7)
		var j := 0
		for i in rings + 1:
			var target := cum[M] * float(i) / rings
			while j < M and cum[j + 1] < target: j += 1
			var f := (target - cum[j]) / maxf(0.000001, cum[j + 1] - cum[j]) if j < M else 0.0
			_ring_tab[i] = PI * (float(j) + f) / M
	return _ring_tab[r]

# segment angles around the head: about 3.5x denser over the front of the face (th = pi/2), so the nose resolves
var _seg_tab := PackedFloat32Array()
func _seg_th(i: int, seg: int) -> float:
	if _seg_tab.size() != seg + 1:
		_seg_tab.resize(seg + 1)
		var M := 4000; var cum := PackedFloat32Array(); cum.resize(M + 1); cum[0] = 0.0
		for k in M:
			var th := TAU * (float(k) + 0.5) / M
			cum[k + 1] = cum[k] + 1.0 + 2.5 * exp(-pow((th - PI * 0.5) / 0.36, 2.0)) + 1.5 * exp(-pow((th - PI * 0.5) / 0.42, 4.0))   # v26 i: + a flat-topped band over the mouth, corners included
		var j := 0
		for n in seg + 1:
			var target := cum[M] * float(n) / seg
			while j < M and cum[j + 1] < target: j += 1
			var f := (target - cum[j]) / maxf(0.000001, cum[j + 1] - cum[j]) if j < M else 0.0
			_seg_tab[n] = TAU * (float(j) + f) / M
	return _seg_tab[i]

# exact outline of the old head (back z, front z, side x at the midlines) by height, sampled once
var _sk_y_b := PackedFloat32Array(); var _sk_b := PackedFloat32Array()
var _sk_y_f := PackedFloat32Array(); var _sk_f := PackedFloat32Array()
var _sk_y_s := PackedFloat32Array(); var _sk_s := PackedFloat32Array()
func _skull_tabs() -> void:
	if _sk_b.size() > 0: return
	var N := 1200
	for k in range(1, N):
		var phi := PI * float(k) / N
		var yy := cos(phi) * HEAD_B
		var rr := pow(sin(phi), 0.75) if cos(phi) > 0.0 else sin(phi)
		var pb := _face_pt_raw(_socket_pt(Vector3(0.0, yy, -rr * HEAD_C)))
		var pf := _face_pt_raw(_socket_pt(Vector3(0.0, yy, rr * HEAD_C)))
		var ps := _face_pt_raw(_socket_pt(Vector3(rr * HEAD_A, yy, 0.0)))
		_sk_y_b.append(pb.y); _sk_b.append(pb.z)
		_sk_y_f.append(pf.y); _sk_f.append(pf.z)
		_sk_y_s.append(ps.y); _sk_s.append(ps.x)

# value at height y from a table sampled top-down (y decreasing)
func _tab_at(ys: PackedFloat32Array, vs: PackedFloat32Array, y: float) -> float:
	var n := ys.size()
	if y >= ys[0]: return vs[0]
	if y <= ys[n - 1]: return vs[n - 1]
	var lo := 0; var hi := n - 1
	while hi - lo > 1:
		var mid := (lo + hi) >> 1
		if ys[mid] > y: lo = mid
		else: hi = mid
	var t := (ys[lo] - y) / maxf(0.0000001, ys[lo] - ys[hi])
	return lerpf(vs[lo], vs[hi], t)

# smooth (Catmull-Rom) through a table of [x, value] pairs, x ascending
func _cr_table(tab: Array, x: float) -> float:
	var n := tab.size()
	if x <= float(tab[0][0]): return float(tab[0][1])
	if x >= float(tab[n - 1][0]): return float(tab[n - 1][1])
	for k in n - 1:
		var x0: float = tab[k][0]; var x1: float = tab[k + 1][0]
		if x >= x0 and x <= x1:
			var t := (x - x0) / (x1 - x0)
			var p0: float = tab[maxi(k - 1, 0)][1]; var p1: float = tab[k][1]
			var p2: float = tab[k + 1][1]; var p3: float = tab[mini(k + 2, n - 1)][1]
			return 0.5 * (2.0 * p1 + (p2 - p0) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t + (3.0 * p1 - p0 - 3.0 * p2 + p3) * t * t * t)
	return float(tab[n - 1][1])

var _skull_low_asc: Array = []
func _skull_low(y: float) -> float:
	if _skull_low_asc.is_empty():
		_skull_low_asc = SKULL_LOW.duplicate(); _skull_low_asc.reverse()
	return _cr_table(_skull_low_asc, y)

# the front reference's width profile above the eye line, 1 at the eye line: a round dome (fit rms 0.027 E)
func _skull_dome(y_new: float) -> float:
	var u := clampf((y_new - EYE_Y) / (SKULL_TOP - EYE_Y), 0.0, 1.0)
	return sqrt(maxf(0.0, 1.0 - pow(u, 3.3)))

func _skull_s(y_old: float, y_new: float) -> float:
	if y_old >= 0.0:
		var sd := clampf(SKULL_W * _skull_dome(y_new) / maxf(0.004, _tab_at(_sk_y_s, _sk_s, y_old)), 0.3, 3.0)
		return lerpf(1.072, sd, smoothstep(-0.01, 0.10, y_old))   # eased over a wide band: a narrow blend reads as a ring
	return _skull_low(y_old)

# the jawline in the side view: [z] -> y. Flat behind the jaw angle (the base of the skull), sloping down to the chin
# the jawline seen from the front: flat under the chin (the mental protuberance, +-18 mm), rising round to the jaw angles.
# The front half of the head uses this; the sides and back use the profile line (_jaw_line), blended between them.
func _jaw_line_xz(x: float, z: float) -> float:
	# v26 c: one border for every view, by the angle round a vertical axis through the jaw (0 = chin, 105 deg = the angle,
	# 180 = nape). Centered at x=0 for clean left/right jaw symmetry.
	var th := rad_to_deg(atan2(absf(x), z))
	return _cr_table(JAW_ANG_T, th)

func _jaw_line(z: float) -> float:
	return _jaw_line_xz(0.075, z)

func _skull_warp(p: Vector3) -> Vector3:
	_skull_tabs()
	var y0 := p.y
	var y1 := y0 + (SKULL_TOP - HEAD_B) * smoothstep(0.07, HEAD_B, y0)          # crown raised; nothing below 0.07 moves
	var s := _skull_s(y0, y1)
	# below the eye sockets the mask is narrower, so the cheek in front of the ear widens with the skull (it keeps hiding the ear canal)
	var ey := smoothstep(-0.01, 0.02, y0)
	var face := smoothstep(0.0, 0.04, p.z) * (1.0 - smoothstep(lerpf(0.035, 0.05, ey), lerpf(0.098, 0.105, ey), absf(p.x))) * (1.0 - smoothstep(0.08, 0.14, y0))   # v25: wider x blend (was 0.05-0.072 below the eyes: a ridge down each cheek)
	p.x *= 1.0 + (s - 1.0) * (1.0 - face)                                        # width, except the front of the face
	# behind the ears the lower skull narrows into the neck (back view), clear of the ear plate (z > -0.02)
	p.x *= 1.0 - 0.16 * smoothstep(0.0, -0.07, y0) * smoothstep(-0.03, -0.07, p.z)
	# depth. Lower head: the back half scales to the target back profile (kept off the ears); the face front is untouched.
	# Cranium (above the brows): the whole depth is remapped between the target back and front, so the crown moves back.
	var zb0 := _tab_at(_sk_y_b, _sk_b, y0); var zf0 := _tab_at(_sk_y_f, _sk_f, y0)
	var zbt := _cr_table(SKULL_BACK_T, y1)
	# chin (side reference): below the lower lip the front of the face follows CHIN_T; the whole front half moves, easing
	# out round the sides (by how far round the front it is), so the chin keeps the face's own curvature across
	if p.z > 0.0 and y0 < -0.045 and y0 > -0.135:
		var ct := _cr_table(CHIN_T, y0)
		var r := clampf(ct / maxf(0.01, zf0), 1.0, 2.6)
		var gf := smoothstep(0.05, 0.7, p.z / maxf(0.01, zf0)) * (1.0 - smoothstep(0.03, 0.085, absf(p.x)))   # v25: wider x blend (0.045-0.075 left a fold either side of the chin)
		p.z *= 1.0 + (r - 1.0) * gf * smoothstep(-0.045, -0.085, y0)   # v25: eased in over 40 mm (was 12 mm: a crease across the chin)
	var z_low := p.z
	if p.z < 0.0:
		# how far round toward the back midline this point is (1 at the midline, 0 at the sides): the reshape eases out round the sides
		var g := maxf(smoothstep(0.03, 0.55, p.z / minf(-0.004, zb0)), smoothstep(0.025, 0.06, y0))
		z_low = p.z * (1.0 + (zbt / minf(-0.004, zb0) - 1.0) * g)
	var top := smoothstep(0.085, 0.14, y0)
	if top > 0.0:
		var zft := _cr_table(SKULL_FRONT_T, y1)
		var zn := (p.z - zb0) / maxf(0.002, zf0 - zb0)
		p.z = lerpf(z_low, zbt + zn * (zft - zbt), top)
	else:
		p.z = z_low
	p.y = y1
	# v26 f: a square jaw. Below the mouth the egg-shaped head narrows toward its bottom (at z 4 cm the half-width falls 75 -> 62 mm
	# from y -0.07 to -0.09), so the jaw read weak and tapered. The sides of the lower face (not the mouth or the chin centre) widen
	# back out a little toward the jaw edge: x1.015 at y -0.08, x1.085 at -0.09 (x1.2 made the front view a box, user: "No")
	if p.y < -0.06 and p.z > -0.03:
		p.x *= 1.0 + 0.1 * pow(smoothstep(-0.072, -0.095, p.y), 1.5) * smoothstep(-0.03, 0.02, p.z) * smoothstep(0.015, 0.045, absf(p.x))   # just under the natural taper, so the sides run straight down and never flare (a flare lit as a pale band)
	# jaw: below the jawline the skin turns under, along a sloped underside plane, into the neck. At the jaw the turn starts
	# with a corner (ease-out over JAW_D: a crisp jawline); toward the nape it is a soft curve (smoothstep over NAPE_D)
	if p.y < 0.0:
		var dj := _jaw_line_xz(p.x, p.z) - p.y
		if dj > -0.03:
			var jw := smoothstep(-0.10, -0.065, p.z)           # 1 along the jaw and the side of the neck, 0 at the nape. v26 c: was -0.07..0.0, so behind the jaw angle the 5.5 cm nape turn let skin hang (a knob at the angle)
			var tj := clampf((dj + JAW_R) / (lerpf(JAW_D_CHIN, JAW_D, smoothstep(0.015, 0.05, absf(p.x))) + JAW_R), 0.0, 1.0)   # v26 f: the turn starts JAW_R above the line: a rounded jaw edge, not a cut
			var tn := clampf(dj / NAPE_D, 0.0, 1.0)
			var k := lerpf(tn * tn * tn * (tn * (6.0 * tn - 15.0) + 10.0), tj * tj * tj * (tj * (6.0 * tj - 15.0) + 10.0), jw)   # v26 f: smootherstep again over JAW_R + JAW_D (1-1.6 cm, so nothing hangs): smooth at both ends   # v26 c: the jaw turn eases OUT (turns in at once, lands softly on the neck): a taut underside sloping to the throat. Smootherstep started slowly, so the skin first kept going down: a pouch   # v25: smootherstep (no curvature jump where the turn starts: that jump drew the jawline as a crease)
			#   # v23: rounded at the jaw too (a hard corner shaded as steps across the triangles)   # crisp under the jaw, soft at the nape
			# the skin flows onto the neck: each point slides, along its direction from the neck axis, to the neck surface
			# (1 mm outside the code neck, which only fills in below the head inside the collar). One skin, no seam.
			var cx := _neck_row(p.y, 1); var cz := _neck_row(p.y, 2); var hw := _neck_row(p.y, 3); var hd := _neck_row(p.y, 4)
			var q := Vector2(p.x - cx, p.z - cz)
			var r := q.length()
			if r > 0.0001:
				var dn := q / r
				var rn := 1.0 / pow(pow(absf(dn.x) / hw, 2.4) + pow(absf(dn.y) / hd, 2.4), 1.0 / 2.4) + 0.001 + _neck_relief(p.y, dn)
				if rn > r:
					# v26 b: skin inside the neck (behind the jaw angle the skull base is narrower than the neck) eases OUT onto it
					# from 3 cm above the jawline to 1 cm below, so the side of the neck runs up into the skull behind the ear. A
					# crisp turn there was an outward step, and the code neck's open top showed as a cup behind the jaw
					var to := clampf((dj + 0.03) / 0.04, 0.0, 1.0)
					k = to * to * to * (to * (6.0 * to - 15.0) + 10.0)
				elif dj <= -JAW_R:
					k = 0.0
				q = q * lerpf(1.0, rn / r, k)
				p.x = cx + q.x; p.z = cz + q.y
	return p

# ---------- v23 nose (side reference 26363c1e, front reference 231f403e; head space) ----------
# Heights are measured off the face without a nose. The side reference sets the profile: nasion at the eye line, a straight
# dorsum, the tip 21.5 mm proud at y -0.010, and the underside running back to the subnasale at y -0.025 (so the nose no longer
# spills over the upper lip). The front reference sets the widths: bridge 0.27 E, alar wings 0.52 E across.
const NOSE_P := [[-0.0275, 0.0], [-0.024, 0.0028], [-0.021, 0.0092], [-0.017, 0.0172], [-0.0125, 0.0212], [-0.008, 0.0218], [-0.0014, 0.0204], [0.0089, 0.0162], [0.0192, 0.0114], [0.0295, 0.0072], [0.040, 0.0022], [0.052, 0.0]]
const NOSE_W := [[-0.026, 0.0060], [-0.016, 0.0125], [-0.008, 0.0172], [0.004, 0.0155], [0.020, 0.0128], [0.036, 0.0118], [0.052, 0.0140]]   # Wren v26 (user: "That nose is so thin"): about 1.3-1.6x wider along its length, down to the tip; below the tip (y < -0.008) it narrows to the columella, so the ridge's steep underside does not spread a dark plane across the wings (the lower nose shape carries the bottom). Was (8d37ffa) [-0.026,0.0105],[-0.016,0.0135],[-0.008,0.0135],[0.004,0.0108],[0.020,0.0080],[0.036,0.0074],[0.052,0.0110]; before that [-0.026,0.0090],[-0.016,0.0118],[-0.008,0.0122],...,[0.020,0.0086],[0.036,0.0092],[0.052,0.0140]

func _smax(a: float, b: float, k: float) -> float:
	var h := clampf(0.5 + 0.5 * (a - b) / k, 0.0, 1.0)
	return lerpf(b, a, h) + k * h * (1.0 - h)

# ---------- v26 i lips: sculpted into the head skin (user, 2026-12-04: "The lips suck too", with reference face meshes) ----------
# Were two pad meshes (GLB lip_upper / lip_lower) laid flat on a face with no mouth shape: hard outlines, square-cut corners,
# nothing standing out in profile. Now the skin carries them, as in the references: the mouth mound (orbicularis), the upper
# lip with a cupid's bow and philtrum, a fuller lower lip, the lips rolling in to a mouth-line crease, and the corners tucked
# into small pits. Mesh space; the mouth line, centre and corner half-width are the captured ones (_mouth_capture prints them).
const LIP_Y := -0.0455
const LIP_XC := 0.0
const LIP_CW := 0.0307
const MUST_TIP := 0.013   # Wren v26: how far the charro tips turn up
const MUST_OFF := 0.0062  # audit P0: lifted 1.2 mm so upper lip edge reads cleanly under mustache

# the vermilion's top (upper lip) and bottom (lower lip) edges at u = (x - LIP_XC) / LIP_CW, as heights from the mouth line
func _lip_up_h(u: float) -> float:
	var au := absf(u)
	var h := 0.0060 * pow(maxf(0.0, 1.0 - au * au), 0.55)
	h += 0.0013 * exp(-pow((au - 0.20) / 0.10, 2.0)) - 0.0011 * exp(-pow(u / 0.075, 2.0))   # cupid's bow: two peaks, a dip at the middle
	return h

func _lip_lo_h(u: float) -> float:
	return 0.0090 * pow(maxf(0.0, 1.0 - u * u), 0.65)

# 0..1: how far inside the red of the lips (x, y) is; soft over 1.3 mm at the border
func _lip_mask(x: float, y: float) -> float:
	var u := (x - LIP_XC) / LIP_CW
	if absf(u) > 1.05: return 0.0
	var d := y - LIP_Y
	var e := (_lip_up_h(u) - d) if d >= 0.0 else (d + _lip_lo_h(u))
	return smoothstep(-0.0007, 0.0006, e)

func _lip_h(x: float, y: float) -> float:
	var dx := x - LIP_XC
	var d := y - LIP_Y
	if absf(dx) > 0.08 or d > 0.055 or d < -0.06: return 0.0   # Wren v26: was d > 0.03 / < -0.04, where the mouth mound was still 0.3 / 0.1 mm high: a step line across the face at y -0.0155
	var u := dx / LIP_CW
	var au := absf(u)
	# the mouth mound: the muzzle the lips sit on stands forward of the cheeks
	var h := 0.0055 * exp(-pow(dx / 0.036, 2.0) - pow((d + 0.002) / 0.019, 2.0))
	if au < 1.15:
		var fall := 1.0 - smoothstep(0.82, 1.12, au)        # the lips thin out into the corners
		if d >= 0.0:
			var hu := maxf(0.0012, _lip_up_h(u))
			var v := d / hu                                  # 0 at the mouth line, 1 at the vermilion border
			var body := smoothstep(0.0, 0.55, v) * (1.0 - smoothstep(0.85, 1.9, v))   # rolls in at the line, full at the border, eases into the philtrum (no edge for the grid to step)
			h += 0.0045 * body * fall
			h += 0.0007 * exp(-pow((v - 1.0) / 0.18, 2.0)) * fall   # the white roll along the vermilion border
		else:
			var hl := maxf(0.0015, _lip_lo_h(u))
			var v := -d / hl
			var body := smoothstep(0.0, 0.4, v) * (1.0 - smoothstep(0.55, 1.55, v))   # full just below the line, rounds off into the sulcus
			h += 0.0058 * body * fall
		# the crease where the lips meet, deepest at the corners
		h -= (0.0022 + 0.0018 * smoothstep(0.6, 1.0, au)) * exp(-pow(d / 0.0011, 2.0)) * (1.0 - smoothstep(1.0, 1.15, au))
	# the corner pits (commissures)
	h -= 0.0024 * exp(-pow((au - 1.02) / 0.10, 2.0) - pow(d / 0.0035, 2.0))
	# the groove under the lower lip (mentolabial sulcus), so the lip and the chin read as two forms in profile
	h -= 0.0018 * exp(-pow(dx / 0.022, 2.0) - pow((d + 0.0155) / 0.0035, 2.0))
	# philtrum: two columns from the nose down to the bow's peaks, a shallow groove between
	var ph := smoothstep(0.004, 0.009, d) * (1.0 - smoothstep(0.018, 0.024, d))
	h += ph * (0.0010 * exp(-pow((absf(dx) - 0.0055) / 0.0022, 2.0)) - 0.0006 * exp(-pow(dx / 0.0028, 2.0)))
	return h

# Wren v26 lower nose (user, 2026-12-04: "the nostrils are in the wrong spot", with a photo from below). The tip lobule
# and the alar wings are one mass: seen from below a rounded triangle (tip forward, wings at the back corners) whose floor
# slopes up toward the tip; the nostrils are two ovals on that floor, either side of the columella, their long axes
# converging toward the tip. Seen from the front each wing is a dome with the alar groove round its top and outer edge.
# Was: two round wing lobes at x 15 mm beside a narrow tip, with 2.6 x 1.9 mm nostril dents low by the columella.
const NB_Y := -0.0245     # floor height at the columella and the alar base (head space y)
const NB_K := 0.30        # floor slope: it rises 0.30 mm for every mm toward the tip
const NB_D0 := 0.0175     # depth of the lower nose at the midline (seen from below)
const NB_FW := 0.0205     # half-width of the lower nose at the alar base (was 0.0175: no flare once the dorsum was widened)
const NB_HT := 0.0190     # top of the wing dome above the floor (was 0.0145: the dome ended in a 2-3 mm trench under the side of the nose, whose upper side read as a dark band, user markup)
const NB_WC := 0.0070     # dome centre above the floor (was 0.0050) (rounds the bottom corners of the wings)
const NB_GULL := 0.0030   # the nostril rims sit higher than the columella and the alar base, so the openings show from the front (user photos; was 0.0018)
const NB_KU := 0.0025     # rounds the floor into the lower nose
const NB_KUN := 0.006     # smooth union of the lower nose with the ridge (was 0.0025: the seam made a dark valley from the side of the nose down under the tip, user markup)
const NOST_X := 0.0090    # nostril centre: about half way out to the wing edge, as in the user's front photo (was 0.0072): across, and depth on the floor
const NOST_Z := 0.0080
const NOST_A := 0.0036    # half-depth (front to back) and half-width: wider than deep, as in the user's photos (were 5.0 / 2.9 mm)
const NOST_B := 0.0045
const NOST_ROT := 0.45    # the front ends lean in toward the midline (was 0.35)
const NOST_AMP := 0.0016  # how far the nostril floor is recessed
const ALAR_CREASE := 0.0012

# floor slope: steep under the tip and columella, gentler toward the outer wing so the alar base curves into the cheek
func _nb_k(ax: float) -> float:
	return NB_K + 0.30 * exp(-pow((ax - NOST_X) / 0.0045, 2.0)) * (1.0 - smoothstep(0.010, 0.019, ax)) + 0.2 * smoothstep(0.010, 0.019, ax)   # + the floor tilts toward the camera under each nostril, so the opening shows from the front (user photos)   # was + 0.5: the outer floor tilted toward the camera and read as a dark plane under the tip (user markup)

func _nb_floor(ax: float) -> float:
	return NB_Y + NB_GULL * exp(-pow((ax - 0.008) / 0.0055, 2.0))

# half-width of the lower nose at height eta above the floor: the front outline of the wings
func _nb_w(eta: float) -> float:
	return NB_FW * sqrt(maxf(0.0, 1.0 - pow((eta - NB_WC) / (NB_HT - NB_WC), 2.0)))

# 0..1 inside a nostril (on the floor only, never on the front of the tip): drives the dent and the dark colour
func _nostril(x: float, y: float) -> float:
	var ax := absf(x)
	var zb := (y - _nb_floor(ax)) / _nb_k(ax)
	var foot := NB_D0 * maxf(0.0, 1.0 - pow(minf(ax / NB_FW, 1.0), 2.2))
	var on_floor := smoothstep(-0.0015, 0.0005, foot - maxf(0.0, zb) - 0.0008)
	var dx := ax - NOST_X; var dz := zb - NOST_Z
	var c := cos(NOST_ROT); var s := sin(NOST_ROT)
	var u := (c * dz + s * dx) / NOST_A; var v := (-s * dz + c * dx) / NOST_B
	return (1.0 - smoothstep(0.35, 1.25, u * u + v * v)) * on_floor   # soft edge: a 0.55-1.0 edge drew ragged on the ~1.2 mm grid

func _nose_h(x: float, y: float) -> float:
	if y < -0.04 or y > 0.06 or absf(x) > 0.04: return 0.0
	var ax := absf(x)
	# dorsum and tip: a rounded ridge (1 - t^2)^1.6 across, the reference profile along
	var w := _cr_table(NOSE_W, y)
	var t := ax / w
	var dors := _cr_table(NOSE_P, y) * pow(maxf(0.0, 1.0 - t * t), 1.6)   # Wren v26: ^1.6 kept (a ^1.25 round top made a soft, wandering highlight that read as a bent nose, user 2026-12-05)
	# the tip lobule reads as its own rounded mass: a little fuller across at the tip
	dors += 0.0030 * exp(-pow(x / 0.0135, 2.0) - pow((y + 0.0120) / 0.0050, 2.0))
	# the lower nose (tip lobule and wings, one mass on a sloped floor)
	var eta := y - _nb_floor(ax)
	var low := 0.0
	if eta > 0.0:
		var W := _nb_w(eta)
		if ax < W:
			var dep := NB_D0 * pow(maxf(0.0, 1.0 - pow(ax / W, 2.2)), 1.5)   # ^1.5: the wing eases into the cheek at its outline (^1 left a hard, stair-stepped edge)
			low = maxf(0.0, -_smax(-dep, -eta / _nb_k(ax), NB_KU))
	var h := _smax(dors, low, NB_KUN) - NB_KUN * 0.25 * (1.0 - smoothstep(0.0, 0.002, maxf(dors, low)))   # cancels _smax's k/4 floor
	# alar groove: round the top and outer edge of each wing
	if eta > 0.0:
		var top := (eta - NB_WC) / (NB_HT - NB_WC)   # 0 at the dome's widest, 1 at its top
		h -= ALAR_CREASE * exp(-pow((ax - _nb_w(eta)) / 0.0016, 2.0)) * smoothstep(0.002, 0.005, eta) * smoothstep(0.008, 0.012, ax) * (1.0 - smoothstep(0.35, 0.75, top))   # round the outer side and back only: across the top it cut a dark stripe where the wing meets the side of the nose (user markup)
	# supratip: the small dip above the tip lobule
	h -= 0.0008 * exp(-pow(x / 0.006, 2.0) - pow((y + 0.0045) / 0.003, 2.0))
	# nostrils: recessed into the floor
	h -= NOST_AMP * _nostril(x, y)
	return maxf(0.0, h)

# ---------- v23 neck, eyebrows and mustache (drawn by the code) ----------
# The neck: an elliptical column under the head (front reference: half width 0.69 E; side reference: deep, with the back
# running straight down from the skull and curving forward into the collar). It rides the head bone, so the head-neck join
# never opens; its bottom ends inside the shirt collar. The file's neck meshes are hidden.
# Rows: [y, centre x, centre z, half width, half depth] in head space.
const NECK_T := [[-0.04, 0.0, -0.026, 0.052, 0.072], [-0.08, 0.0, -0.028, 0.06, 0.075], [-0.1, 0.0, -0.029, 0.061, 0.071], [-0.12, 0.0, -0.031, 0.062, 0.065], [-0.135, 0.0, -0.032, 0.062, 0.062], [-0.15, 0.0, -0.033, 0.062, 0.060], [-0.17, 0.0, -0.031, 0.062, 0.059], [-0.2, 0.0, -0.028, 0.06, 0.056], [-0.235, 0.0, -0.025, 0.052, 0.052], [-0.265, 0.0, -0.025, 0.05, 0.052]]   # audit P1: centered at x=0 and trimmed front throat at y=-0.10..-0.135 to remove double-chin bulge in profile
var _neck: MeshInstance3D = null

# v26 h: the neck's surface forms (anatomy plates and reference head meshes, user 2026-12-04: "That neck needs some work"). Was a
# plain tube. dn = direction from the neck axis (x, z); angle 0 = front, 90 = side. Faded out by y -0.16, under the shirt collar.
#  - sternomastoid: a ridge either side running from behind the ear (110 deg at y -0.07) to the front of the collarbone (25 deg at
#    y -0.20), so the neck reads as the V of two muscles from the front and a diagonal cord from the side
#  - Adam's apple: a subtle bump on the throat below the chin cut, with a shallow groove each side of the windpipe
func _neck_relief(y: float, dn: Vector2) -> float:
	var a := rad_to_deg(atan2(absf(dn.x), dn.y))
	var fade := smoothstep(-0.165, -0.145, y) * (1.0 - smoothstep(-0.085, -0.065, y))
	var sa := lerpf(110.0, 25.0, clampf((-0.07 - y) / 0.13, 0.0, 1.0))
	var scm := 0.0048 * exp(-pow((a - sa) / 18.0, 2.0))
	var lar := 0.0022 * exp(-pow(a / 12.0, 2.0) - pow((y + 0.132) / 0.010, 2.0))
	var grv := -0.0022 * exp(-pow((a - 30.0) / 10.0, 2.0)) * smoothstep(-0.10, -0.12, y)
	return (scm + lar + grv) * fade

func _neck_row(y: float, col: int) -> float:
	var tab: Array = []
	for i in range(NECK_T.size() - 1, -1, -1): tab.append([NECK_T[i][0], NECK_T[i][col]])
	return _cr_table(tab, y)

func _build_neck() -> void:
	var rows := 32; var seg := 48
	var vs := PackedVector3Array(); var idx := PackedInt32Array()
	var y0: float = NECK_T[0][0]; var y1: float = NECK_T[NECK_T.size() - 1][0]
	var e := 2.0 / 2.4                                                             # a slightly squared ellipse: the neck has sides
	for r in rows + 1:
		var y := lerpf(y0, y1, float(r) / rows)
		var cx := _neck_row(y, 1); var cz := _neck_row(y, 2); var hw := _neck_row(y, 3) - 0.005; var hd := _neck_row(y, 4) - 0.005   # 5 mm inside the skin: the skin is the neck, this only backs it
		for i in seg:
			var a := TAU * float(i) / seg
			var ca := cos(a); var sa := sin(a)
			vs.append(Vector3(cx + hw * signf(ca) * pow(absf(ca), e), y, cz + hd * signf(sa) * pow(absf(sa), e)))
	for r in rows:
		for i in seg:
			var j := (i + 1) % seg
			var a := r * seg + i; var b := r * seg + j; var c := (r + 1) * seg + i; var d := (r + 1) * seg + j
			idx.append_array([a, b, c, b, d, c])
	var ns := PackedVector3Array(); ns.resize(vs.size()); ns.fill(Vector3.ZERO)
	var t := 0
	while t + 2 < idx.size():
		var n := (vs[idx[t + 2]] - vs[idx[t]]).cross(vs[idx[t + 1]] - vs[idx[t]])
		ns[idx[t]] += n; ns[idx[t + 1]] += n; ns[idx[t + 2]] += n
		t += 3
	for k in ns.size(): ns[k] = ns[k].normalized()
	# outward normals point away from the axis: flip the winding if this build came out inward
	if ns[seg * 10].dot(Vector3(vs[seg * 10].x - _neck_row(vs[seg * 10].y, 1), 0.0, vs[seg * 10].z - _neck_row(vs[seg * 10].y, 2))) < 0.0:
		for k in range(0, idx.size(), 3):
			var tmp := idx[k + 1]; idx[k + 1] = idx[k + 2]; idx[k + 2] = tmp
		for k in ns.size(): ns[k] = -ns[k]
	var cs := PackedColorArray(); cs.resize(vs.size()); cs.fill(Color.WHITE)
	var uv := PackedVector2Array(); uv.resize(vs.size())
	for k in vs.size(): uv[k] = Vector2(float(k % seg) / seg, 0.6 + float(k / seg) / rows * 0.2)
	var arr: Array = []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_INDEX] = idx; arr[Mesh.ARRAY_COLOR] = cs; arr[Mesh.ARRAY_TEX_UV] = uv
	var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
	_neck = MeshInstance3D.new(); _neck.name = "neck_code"; _neck.mesh = am
	var hm := (fr.head as MeshInstance3D).material_override as StandardMaterial3D
	_neck.material_override = _neck_mat if _neck_mat != null else hm
	(fr.head as Node3D).get_parent().add_child(_neck)
	_neck.transform = (fr.head as Node3D).transform
	# the file's neck, brows and mustache give way to the code's
	if rig_skel != null and rig_skel.get_parent() != null:
		for n in rig_skel.get_parent().find_children("*", "MeshInstance3D", true, false):
			var nmn := String(n.name)
			if nmn.begins_with("neck_") or nmn.begins_with("brow_") or nmn.begins_with("mustm_"):
				(n as MeshInstance3D).layers = 0
	_build_neck_skin()
	_hair_meshes()      # a hero posed only once (the pillar seat) still gets his brows and mustache

# ---------- v23 neck skin: the neck bends between the chest and the head ----------
# The head mesh's skin runs down onto the neck (to y -0.181) and the code neck reaches into the collar (y -0.235), and both
# rode the head bone rigidly. The head turns about a point at ear level, so every nod or tilt swung the lower neck 5-9 cm
# against the chest: in flex, power and dance it came out through the collar (Wren v23, title-screen dance). Both meshes are
# now drawn as skinned copies on a 4-bone skeleton that copies chest, neck, neck2 and head each frame: above the jawline (and
# the base of the skull at the back) the skin is the head's; below it, the skin blends down through neck2 and neck to the
# chest, so the bottom of the neck stays inside the collar. The originals stay in place (layer 0) for every lookup of fr.head.
const NECK_SKIN_DRIVERS := ["chest", "neck", "neck2", "head"]
const NECK_SKIN_HEAD_PITCH := 0.10   # rest pitch: at the neutral 0.04 the neck base sat 6.9 cm forward and showed under the collar ring; at 0.10 (the dance's usual pitch) it sits 4 cm forward, inside the shirt
const NECK_SKIN_JAW := 0.05     # head -> neck blend depth below the jawline, metres in head space
var _nskel: Skeleton3D = null
var _nskin_rest: Array = []      # per driver: rest transform in chest space (rotations zero)

func _chest_rest(nd: Node3D) -> Transform3D:
	# the node's rest transform in chest space: positions and scales of the chain up to the chest, no rotations
	var t := Transform3D.IDENTITY
	var n := nd
	while n != null and n != j.chest:
		var bs := Basis.from_scale(n.scale)
		if n == j.head: bs = Basis.from_euler(Vector3(NECK_SKIN_HEAD_PITCH, 0.0, 0.0)) * bs   # the head's neutral pitch (pose(): 0.04 + hp)
		t = Transform3D(bs, n.position) * t
		n = n.get_parent() as Node3D
	return t

func _build_neck_skin() -> void:
	var chest: Node3D = j.chest
	_nskel = Skeleton3D.new(); _nskel.name = "neck_skin_skel"
	chest.add_child(_nskel)
	_nskin_rest.clear()
	for nm in NECK_SKIN_DRIVERS:
		_nskel.add_bone(nm)
		_nskin_rest.append(_chest_rest(j[nm] as Node3D))
	var ys: Array = []
	for t in _nskin_rest: ys.append((t as Transform3D).origin.y)   # joint heights in chest space: chest 0, neck, neck2, head
	var bottom := 0.13                                               # at and below this the skin is the chest's (the collar)
	_skin_jaw(0.0)      # the jaw blend shapes have to exist before the copy is made: without them the drawn lower lip and chin never moved
	for mi in [fr.head as MeshInstance3D, _neck]:
		var mrest: Transform3D = _chest_rest(mi.get_parent() as Node3D) * mi.transform
		var arr: Array = (mi.mesh as ArrayMesh).surface_get_arrays(0)
		var V: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var bones := PackedInt32Array(); bones.resize(V.size() * 4)
		var wts := PackedFloat32Array(); wts.resize(V.size() * 4)
		for k in V.size():
			var v: Vector3 = V[k]
			var wh := 1.0
			if v.y < 0.0:
				wh = 1.0 - smoothstep(0.0, NECK_SKIN_JAW, _jaw_line_xz(v.x, v.z) - v.y)
			var py: float = (mrest * v).y
			# the neck's share: chest below the collar line, then neck, then neck2 up to the head joint
			var wc := 0.0; var wn := 0.0; var wn2 := 0.0
			if py <= bottom: wc = 1.0
			elif py < float(ys[1]):
				var u := (py - bottom) / (float(ys[1]) - bottom); wc = 1.0 - u; wn = u
			elif py < float(ys[2]):
				var u2 := (py - float(ys[1])) / (float(ys[2]) - float(ys[1])); wn = 1.0 - u2; wn2 = u2
			else: wn2 = 1.0
			var r := 1.0 - wh
			bones[k * 4] = 0; bones[k * 4 + 1] = 1; bones[k * 4 + 2] = 2; bones[k * 4 + 3] = 3
			wts[k * 4] = wc * r; wts[k * 4 + 1] = wn * r; wts[k * 4 + 2] = wn2 * r; wts[k * 4 + 3] = wh
		arr[Mesh.ARRAY_BONES] = bones; arr[Mesh.ARRAY_WEIGHTS] = wts
		var src := mi.mesh as ArrayMesh
		var am := ArrayMesh.new()
		if src.get_blend_shape_count() > 0:
			am.blend_shape_mode = src.blend_shape_mode
			for bs in src.get_blend_shape_count(): am.add_blend_shape(src.get_blend_shape_name(bs))
			am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr, _skin_shapes)
		else: am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var sk := Skin.new()
		for bi in NECK_SKIN_DRIVERS.size(): sk.add_bind(bi, mrest)
		var cp := MeshInstance3D.new(); cp.name = String(mi.name) + "_skinned"; cp.mesh = am
		cp.material_override = mi.material_override; cp.layers = mi.layers
		_nskel.add_child(cp)
		if mi == fr.head: _head_drawn = cp
		cp.skin = sk; cp.skeleton = NodePath("..")
		mi.layers = 0
	_neck_skin_sync()

func _neck_skin_sync() -> void:
	if _nskel == null: return
	var cinv: Transform3D = (j.chest as Node3D).global_transform.affine_inverse()
	for bi in NECK_SKIN_DRIVERS.size():
		var now: Transform3D = cinv * (j[NECK_SKIN_DRIVERS[bi]] as Node3D).global_transform
		var p: Transform3D = now * (_nskin_rest[bi] as Transform3D).affine_inverse()
		_nskel.set_bone_pose_position(bi, p.origin)
		_nskel.set_bone_pose_rotation(bi, p.basis.get_rotation_quaternion())
		_nskel.set_bone_pose_scale(bi, p.basis.get_scale())
	_nskel.notification(Skeleton3D.NOTIFICATION_UPDATE_SKELETON)      # upload the bones now: the engine does it after this frame is drawn (pose() runs inside _draw), and a skin one frame behind the head swallowed the brows, the eyes and the hair

# depth of the front of the finished skin at (x, y), from the head mesh itself (sampled once on a 1.5 mm grid)
var _fz := PackedFloat32Array()
const FZ_X0 := -0.10
const FZ_Y0 := -0.10
const FZ_D := 0.0015
const FZ_NX := 134
const FZ_NY := 154
func _front_z(x: float, y: float) -> float:
	if _fz.is_empty():
		_fz.resize(FZ_NX * FZ_NY); _fz.fill(-1.0)
		var V: PackedVector3Array = ((fr.head as MeshInstance3D).mesh as ArrayMesh).surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		for v in V:
			if v.z < 0.02: continue
			var i := int(round((v.x - FZ_X0) / FZ_D)); var j := int(round((v.y - FZ_Y0) / FZ_D))
			if i < 0 or j < 0 or i >= FZ_NX or j >= FZ_NY: continue
			_fz[j * FZ_NX + i] = maxf(_fz[j * FZ_NX + i], v.z)
		for pass_i in 6:                                                             # fill the gaps between vertices
			var cp := _fz.duplicate()
			for j in FZ_NY:
				for i in FZ_NX:
					if cp[j * FZ_NX + i] >= 0.0: continue
					var sm := 0.0; var n := 0
					for dj in [-1, 0, 1]:
						for di in [-1, 0, 1]:
							var ii: int = i + di; var jj: int = j + dj
							if ii < 0 or jj < 0 or ii >= FZ_NX or jj >= FZ_NY: continue
							if cp[jj * FZ_NX + ii] >= 0.0:
								sm += cp[jj * FZ_NX + ii]; n += 1
					if n > 0: _fz[j * FZ_NX + i] = sm / n
	var fx := clampf((x - FZ_X0) / FZ_D, 0.0, FZ_NX - 1.001); var fy := clampf((y - FZ_Y0) / FZ_D, 0.0, FZ_NY - 1.001)
	var i0 := int(fx); var j0 := int(fy); var a := fx - i0; var b := fy - j0
	var z00 := _fz[j0 * FZ_NX + i0]; var z10 := _fz[j0 * FZ_NX + i0 + 1]; var z01 := _fz[(j0 + 1) * FZ_NX + i0]; var z11 := _fz[(j0 + 1) * FZ_NX + i0 + 1]
	return lerpf(lerpf(z00, z10, a), lerpf(z01, z11, a), b)

# a flat strand lying on the skin: points along it (only x, y are used), half-heights across it; the cross-section is a
# lens up to 'th' thick with its back face on the skin, so it reads as hair laid on the face, not a tube stuck to it
func _strand(mi: MeshInstance3D, pts: Array, hh: Array, th: float) -> void:
	var n := pts.size(); var ring := 10
	var vs := PackedVector3Array(); var idx := PackedInt32Array(); var uv := PackedVector2Array(); var tn := PackedFloat32Array()
	var sgx := 1.0 if (pts[n - 1] as Vector3).x > (pts[0] as Vector3).x else -1.0      # the texture's top edge is up on both sides of the face
	for k in n:
		var p: Vector3 = pts[k]
		var tg: Vector3 = ((pts[mini(k + 1, n - 1)] as Vector3) - (pts[maxi(k - 1, 0)] as Vector3))
		var up := Vector2(-tg.y, tg.x).normalized()                               # across the strand, in the face plane
		var h: float = hh[k]
		for r in ring:
			var a := TAU * float(r) / ring
			var w := cos(a)                                                         # -1 .. 1 across
			var q := Vector2(p.x, p.y) + up * h * w
			var lift := 0.0
			if sin(a) > 0.0: lift = sin(a) * minf(th, h * 1.2)                      # the top face bulges out, the bottom lies on the skin
			vs.append(Vector3(q.x, q.y, _front_z(q.x, q.y) - 0.0003 + lift))
			uv.append(Vector2(float(k) / (n - 1), 0.5 - 0.5 * w * sgx)); tn.append_array([up.y, -up.x, 0.0, sgx])
	for k in n - 1:
		for r in ring:
			var a := k * ring + r; var b := k * ring + (r + 1) % ring
			idx.append_array([a, a + ring, b, b, a + ring, b + ring])
	var ns := PackedVector3Array(); ns.resize(vs.size()); ns.fill(Vector3.ZERO)
	var t := 0
	while t + 2 < idx.size():
		var nn := (vs[idx[t + 2]] - vs[idx[t]]).cross(vs[idx[t + 1]] - vs[idx[t]])
		ns[idx[t]] += nn; ns[idx[t + 1]] += nn; ns[idx[t + 2]] += nn
		t += 3
	for k in ns.size():
		var nk := ns[k]
		if nk.z < 0.0: nk = -nk                                                    # facing the viewer (the strand is seen from the front)
		ns[k] = nk.normalized() if nk.length() > 0.0000001 else Vector3(0, 0, 1)
	var arr: Array = []; arr.resize(Mesh.ARRAY_MAX)
	arr[Mesh.ARRAY_VERTEX] = vs; arr[Mesh.ARRAY_NORMAL] = ns; arr[Mesh.ARRAY_INDEX] = idx; arr[Mesh.ARRAY_TEX_UV] = uv; arr[Mesh.ARRAY_TANGENT] = tn
	var am := mi.mesh as ArrayMesh
	am.clear_surfaces(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)

# Catmull-Rom through control points, n samples
func _cr_pts(cps: Array, n: int) -> Array:
	var out: Array = []
	var m := cps.size()
	for k in n:
		var tt := float(k) / (n - 1) * (m - 1)
		var i := mini(int(tt), m - 2); var f := tt - i
		var p0: Vector3 = cps[maxi(i - 1, 0)]; var p1: Vector3 = cps[i]; var p2: Vector3 = cps[i + 1]; var p3: Vector3 = cps[mini(i + 2, m - 1)]
		out.append(0.5 * (2.0 * p1 + (p2 - p0) * f + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f * f + (3.0 * p1 - p0 - 3.0 * p2 + p3) * f * f * f))
	return out

const BROW_DY := 0.0135       # the brow line sits above the raised eyes (the expression maths still uses the old heights)
var _hair: Dictionary = {}
# the brows and the mustache are only rebuilt when their line has moved (0.15 mm), and at most two of the four a frame, the most
# out of date first: rebuilding all four every frame was half the cost of the whole pose
var _hair_was := {}
const HAIR_EPS := 0.00015
const HAIR_PER_FRAME := 2
func _hair_err(nm: String, pts: Array) -> float:
	if not _hair_was.has(nm): return 1.0
	var was: Array = _hair_was[nm]; var e := 0.0
	for q in pts:
		if not (q as Vector3).is_finite(): return 0.0
	for k in pts.size(): e = maxf(e, (pts[k] as Vector3).distance_to(was[k]))
	return e

var _hair_wide := false       # the hair textures are on: the ribbons get wider so the loose hairs have room round the solid middle
func _hair_mi(nm: String) -> MeshInstance3D:
	if not _hair.has(nm):
		var mi := MeshInstance3D.new(); mi.name = nm; mi.mesh = ArrayMesh.new()
		var m := StandardMaterial3D.new(); m.albedo_color = Color("1c130d"); m.roughness = 0.85; m.cull_mode = BaseMaterial3D.CULL_DISABLED
		var tx := "brow" if nm.begins_with("brow") else "must"
		if ResourceLoader.exists(FACE_TEX % tx):                                    # real hairs: a solid middle, loose hairs cut out at the edges
			m.albedo_texture = load(FACE_TEX % tx); m.roughness = 0.62; m.metallic_specular = 0.22; m.albedo_color = Color(0.86, 0.74, 0.66)
			m.normal_enabled = true; m.normal_texture = load(FACE_TEX % (tx + "_n"))
			m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR; m.alpha_scissor_threshold = 0.35
			_hair_aa(m)
			_hair_wide = true
		mi.material_override = m
		(fr.head as Node3D).add_child(mi)
		_hair[nm] = mi
	return _hair[nm]

func _hair_meshes() -> void:
	if not _mouth_ready: return
	var due: Array = []        # [error, mesh name, line points]
	for sd in ["l", "r"]:
		if not fr.has("browpts_" + sd): continue
		var bp: Array = fr["browpts_" + sd]
		due.append([_hair_err("browc_" + sd, bp), "browc_" + sd, bp.duplicate()])
	for side in 2:
		var pts: Array = []
		for m in fr.must:
			if (m[3] < 0.0) == (side == 0): pts.append((m[0] as Node3D).position)
		if pts.size() >= 3: due.append([_hair_err("mustc_" + str(side), pts), "mustc_" + str(side), pts])
	due.sort_custom(func(a, b): return a[0] > b[0])
	var n := 0
	for d in due:
		var first: bool = float(d[0]) >= 1.0
		if float(d[0]) < HAIR_EPS or (n >= HAIR_PER_FRAME and not first and not _snap): break
		n += 1; _hair_was[d[1]] = (d[2] as Array).duplicate()
		if String(d[1]).begins_with("brow"): _brow_mesh(d[1], d[2])
		else: _must_mesh(d[1], d[2])

func _brow_mesh(nm: String, bp: Array) -> void:
	var dy := Vector3(0.0, BROW_DY, 0.0)
	var bi: Vector3 = (bp[0] as Vector3) + dy; var bm: Vector3 = (bp[1] as Vector3) + dy; var bo: Vector3 = (bp[2] as Vector3) + dy
	var dh := (bi - bm) * 0.55; dh.y = clampf(dh.y, -0.004, 0.004)
	var dt2 := (bo - bm) * 0.65; dt2.y = clampf(dt2.y, -0.006, 0.004)
	var head_end := bi + dh                                                     # the brow's head, near the nose (clamped vertical extrapolation)
	var tail := bo + dt2                                                        # the tail, past the outer corner of the eye
	tail.y -= 0.003
	var pts := _cr_pts([head_end, bi, bm, bo, tail], 18)
	var mi := _hair_mi(nm); var wide := 1.60 if _hair_wide else 1.0
	var hh: Array = []
	for k in pts.size():
		var t := float(k) / (pts.size() - 1)
		# feathered at the head, full across the inner-mid arch, thinning steadily to a fine tail
		hh.append((0.0056 * pow(smoothstep(0.0, 0.16, t), 0.65) * lerpf(1.0, 0.24, pow(t, 1.3)) + 0.0004) * wide)
	_strand(mi, pts, hh, 0.0020)

# the mustache: full under the nose, tapering out along the bead line to fine, upturned charro tips
func _must_mesh(nm: String, line: Array) -> void:
	var pts := line.duplicate()
	var mid: Vector3 = pts[0]; mid.x = -0.0025 * signf((pts[0] as Vector3).x)   # Wren v26: each half crosses the midline, so no crack between them
	pts.push_front(mid)
	var sm := _cr_pts(pts, 24)
	var mi := _hair_mi(nm); var wide := 1.45 if _hair_wide else 1.0
	var hh: Array = []
	for k in sm.size():
		var t := float(k) / (sm.size() - 1)
		hh.append((0.0072 * pow(1.0 - t, 0.7) + 0.0005) * wide)
	_strand(mi, sm, hh, 0.0032)
