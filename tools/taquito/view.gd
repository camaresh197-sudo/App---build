extends SceneTree
# xvfb-run -a godot --path EMPTY_PROJECT --rendering-method gl_compatibility -s view.gd -- MODEL.glb|res://MODEL.glb SHOTS.json OUTDIR
# shot: {"n": name, "cam": [x,y,z], "at": [x,y,z], "fov": 30, "pose": {bone: [x,y,z] deg}, "move": {bone: [x,y,z]}, "face": {shape: w}, "hat": true}
var shots: Array; var i := -1; var wait := 0; var sk: Skeleton3D; var ms: Array; var cam: Camera3D; var out: String
func _initialize() -> void:
	var a := OS.get_cmdline_user_args(); shots = JSON.parse_string(FileAccess.get_file_as_string(a[1])); out = a[2]
	var m: Node
	if a[0].begins_with("res://"): m = load(a[0]).instantiate()
	else: var st := GLTFState.new(); var doc := GLTFDocument.new(); doc.append_from_file(a[0], st); m = doc.generate_scene(st)
	root.add_child(m)
	sk = m.find_children("*", "Skeleton3D", true, false)[0]; ms = m.find_children("*", "MeshInstance3D", true, false)
	for q in ms: print(q.name, " surfaces ", q.mesh.get_surface_count(), " shapes ", q.mesh.get_blend_shape_count())
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED; root.size = Vector2i(900, 900); root.msaa_3d = Viewport.MSAA_4X; cam = Camera3D.new(); root.add_child(cam); cam.near = .02
	var we := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color("6f7f8c"); e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color("cfd8e6"); e.ambient_light_energy = .42; e.tonemap_mode = Environment.TONE_MAPPER_FILMIC; we.environment = e; root.add_child(we)
	for l in [[Vector3(-35, 35, 0), .60, Color("fff1dc"), true], [Vector3(-15, -60, 0), .18, Color("bcd2ff"), false], [Vector3(-30, 170, 0), .35, Color("ffffff"), false]]: var d := DirectionalLight3D.new(); d.rotation_degrees = l[0]; d.light_energy = l[1]; d.light_color = l[2]; d.shadow_enabled = l[3]; d.directional_shadow_max_distance = 5; d.shadow_normal_bias = .6; d.set_meta("key", l[3]); root.add_child(d)
	var f := MeshInstance3D.new(); f.mesh = PlaneMesh.new(); f.mesh.size = Vector2(8, 8); var fm := StandardMaterial3D.new(); fm.albedo_color = Color("3c454d"); f.material_override = fm; root.add_child(f)
func V(x) -> Vector3: return Vector3(x[0], x[1], x[2])
func _process(_d: float) -> bool:
	if wait > 0: wait -= 1; return false
	if i >= 0: root.get_texture().get_image().save_png(out + "/" + str(shots[i].n) + ".png")
	i += 1
	if i >= shots.size(): return true
	var s = shots[i]; sk.reset_bone_poses(); cam.fov = s.get("fov", 30); cam.position = V(s.cam); cam.look_at(V(s.at))
	for l in root.find_children("*", "DirectionalLight3D", true, false):
		if l.get_meta("key"): l.shadow_enabled = s.get("shadow", true); l.rotation_degrees = V(s.get("sun", [-35, 35, 0]))
	for b in s.get("pose", {}): sk.set_bone_pose_rotation(sk.find_bone(b), Basis.from_euler(V(s.pose[b]) * PI / 180.0).get_rotation_quaternion())
	for b in s.get("move", {}): var k := sk.find_bone(b); sk.set_bone_pose_position(k, sk.get_bone_rest(k).origin + V(s.move[b]))
	for q in ms:
		if "hat" in str(q.name): q.visible = s.get("hat", true)
		for k in q.mesh.get_blend_shape_count(): q.set_blend_shape_value(k, float(s.get("face", {}).get(str(q.mesh.get_blend_shape_name(k)), 0.0)))
	wait = 3; return false
