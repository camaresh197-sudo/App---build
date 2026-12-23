extends SceneTree
# The game's own hero, frozen in a pose, as a GLB for the paintings (scenes.py).
# Usage: xvfb-run -a godot --path godot/hula -s ../../tools/title/export_hero.gd -- OUT_DIR NAME:MOVE:MOOD [NAME:MOVE:MOOD ...]   MOVE = a move of hero3d.gd, or one of the x_ poses below
class Posed extends "res://scripts/hero3d.gd":
	func _move(n: String, b: float) -> Dictionary:
		if not n.begins_with("x_"): return super(n, b)
		var M := _neutral(); M.pel = Vector3(0, 0.78, 0); M.fing_l = 0.8; M.fing_r = 0.8; M.fyl = 0.3; M.fyr = 0.3; M.fl = _ft(-1.0, 0.0, 0.0, 0.05); M.fr = _ft(1.0, 0.0, 0.0, 0.05); var L := []; var A := []
		match n:
			"x_run": M.pel = Vector3(0, 0.80, 0); M.pr = Vector3(0.22, 0, 0); M.ch = Vector3(0.10, -0.35, 0); M.hd = Vector3(-0.15, 0.7, 0); M.fl = _ft(-1.0, 0.0, 0.0, 0.0, 0.34); M.fr = _ft(1.0, 0.34, 0.0, 0.0, -0.42); M.fyl = 0.0; M.fyr = 0.0; L = [0.55, 0, 0.45, -1.35, 0.1, 0, 0]; A = [-1.75, 0, 0.30, -0.75, 0.1, 0, 0]
			"x_sorry": M.hd = Vector3(0.34, 0, 0.06); M.nk = Vector3(0.12, 0, 0); M.ch = Vector3(0.08, 0, 0); L = [-0.42, 0, 0.02, -0.80, -0.62, 0, 0]; A = L; M.fing_l = 0.5; M.fing_r = 0.5
			"x_cell": M.hd = Vector3(0.02, 0.10, 0.08); L = [-0.95, 0, 0.30, -1.25, 0.0, 0, 0]; A = L; M.fing_l = 0.95; M.fing_r = 0.95
			"x_swing": M.pel = Vector3(0, 0.74, 0); M.sp = Vector3(-0.10, -0.25, 0); M.ch = Vector3(-0.15, -0.35, 0); M.hd = Vector3(0.10, 0.45, 0); M.fl = _ft(-1.0, 0.0, 0.0, 0.10, 0.22); M.fr = _ft(1.0, 0.0, 0.0, 0.14, -0.24); L = [-2.55, 0, 0.10, -0.75, -0.25, 0, 0]; A = [-2.65, 0, 0.35, -0.75, -0.1, 0, 0]; M.fing_l = 0.95; M.fing_r = 0.95
			"x_uppercut": M.pel = Vector3(0, 0.79, 0); M.ch = Vector3(-0.12, 0.55, 0); M.sp = Vector3(-0.05, 0.25, 0); M.hd = Vector3(-0.10, -0.35, 0); M.fl = _ft(-1.0, 0.0, 0.0, 0.10, 0.20); M.fr = _ft(1.0, 0.0, 0.0, 0.10, -0.24); L = [-0.60, 0, 0.55, -2.05, 0.1, 0, 0]; A = [-2.15, 0, 0.30, -0.85, 0.1, 0, 0]; M.fing_l = 1.0; M.fing_r = 1.0
			"x_drink": M.ch = Vector3(-0.12, 0, 0.05); M.hd = Vector3(-0.42, 0.1, 0.05); L = [0.05, 0, 0.75, 0, -1.35, 0, 0]; A = [-1.05, 0, 0.45, -1.95, -0.1, 0, 0]
		M.arm_l = _arm_mir(L, -1.0); M.arm_r = _arm_mir(A, 1.0); return M
func _initialize():
	var a := OS.get_cmdline_user_args(); var h = Posed.new(); root.add_child(h)
	for k in 3: await process_frame
	h.auto_blink = false; h.fixed_dt = 1.0 / 30.0; h.snap = true
	for job in a.slice(1): await one(h, a[0], job.split(":"))
	quit()
func one(h, dir: String, a: PackedStringArray):
	for k in 24: h.gesture(a[1]); h.cue = 1.0; h.mood(a[2]); h.pose(PI); await process_frame
	h.root.rotation = Vector3.ZERO; h._rig_sync(); h._neck_skin_sync(); await process_frame
	var out := Node3D.new(); var n := 0; var seen := {}
	for m in h.vp.find_children("*", "MeshInstance3D", true, false):
		if not m.is_visible_in_tree() or m.layers == 0 or m.mesh == null: continue
		var me: Mesh = m.mesh
		if m.skin != null: me = m.bake_mesh_from_current_skeleton_pose()
		if not (me is ArrayMesh): var q := ArrayMesh.new(); q.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, me.get_mesh_arrays() if me is PrimitiveMesh else me.surface_get_arrays(0)); me = q
		if me.get_surface_count() == 0: continue
		var c := MeshInstance3D.new(); c.mesh = me; c.name = "%s_%d" % [m.name, n]; n += 1; out.add_child(c); c.transform = m.global_transform
		for i in me.get_surface_count():
			var mt: Material = m.get_active_material(i); var s: StandardMaterial3D
			if mt is StandardMaterial3D: s = mt.duplicate(); s.next_pass = null
			else:
				s = StandardMaterial3D.new(); s.albedo_color = Color(0.72, 0.48, 0.34)
				if mt is ShaderMaterial:
					var tag := ""
					for u in mt.shader.get_shader_uniform_list():
						var val = mt.get_shader_parameter(u.name)
						if val == null: continue
						if val is Texture2D: tag += " " + u.name + ":T"; if s.albedo_texture == null and not ("nor" in u.name or "rough" in u.name): s.albedo_texture = val; s.albedo_color = Color.WHITE
						elif val is Color: tag += " " + u.name + ":" + val.to_html(); if u.name in ["col", "skin", "base"]: s.albedo_color = val
					if mt.get_shader_parameter("lid_uv") != null: me = lid(me, mt); c.mesh = me; s.albedo_texture = mt.get_shader_parameter("face"); s.albedo_color = mt.get_shader_parameter("skin")
					if not seen.has(mt): seen[mt] = 1; print("SHADER ", m.name, tag)
			c.set_surface_override_material(i, s); me.surface_set_material(i, s) if me is ArrayMesh else null
	root.add_child(out); var d := GLTFDocument.new(); var st := GLTFState.new(); print("append ", d.append_from_scene(out, st)); print("write ", d.write_to_filesystem(st, dir + "/" + a[0] + ".glb"), " ", a[0], " meshes ", n); out.queue_free()
func lid(me: Mesh, mt: ShaderMaterial) -> ArrayMesh:      # the lids look their skin up through a map (LID_SHADER): do the same look-up per vertex, so they are plain skin in the GLB
	var im: Image = (mt.get_shader_parameter("lid_uv") as Texture2D).get_image(); var N := im.get_width(); var a: Array = me.surface_get_arrays(0); var uv := PackedVector2Array(); var rot: Basis = mt.get_shader_parameter("rot"); var sd := float(mt.get_shader_parameter("side")); var ext := float(mt.get_shader_parameter("ext"))
	for v in a[Mesh.ARRAY_VERTEX]:
		var hp: Vector3 = rot * v; var g := (Vector2(hp.x * sd, hp.y) / ext * 0.5 + Vector2(0.5, 0.5)) * N - Vector2(0.5, 0.5); g = g.clamp(Vector2.ZERO, Vector2(N - 1.001, N - 1.001)); var x := int(g.x); var y := int(g.y); var c := im.get_pixel(x, y).lerp(im.get_pixel(x + 1, y), g.x - x).lerp(im.get_pixel(x, y + 1).lerp(im.get_pixel(x + 1, y + 1), g.x - x), g.y - y); uv.append(Vector2(c.r, c.g) if sd > 0.0 else Vector2(c.b, c.a))
	a[Mesh.ARRAY_TEX_UV] = uv; var o := ArrayMesh.new(); o.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a); return o
