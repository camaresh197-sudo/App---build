extends SceneTree
# Batch QA renderer for fight fighters that extend scripts/fight/rig_glb.gd
# (autori, jeff, mama, patrick): every FACES expression, the idle blink from
# dress(), and side / three-quarter views of "yell", all in ONE windowed Godot
# run (~10 s instead of minutes of Blender Cycles renders).
# Run through tools/quickrig/shots.py (it copies this file into the project,
# runs Godot, deletes it and tiles the PNGs into one contact sheet).
# user args after "--": <key> <outdir> [face1,face2,...]

class FakeCut:
	var on := false
class FakeL:
	var cut := FakeCut.new()
	var clock := 0.0
class FakeMe:
	var st := "idle"
	var mv := {}
	var cf := 0.0
	var clip := "idle"

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() < 2:
		print("SHOTS usage: <key> <outdir> [faces]")
		quit(2); return
	var key := args[0]
	var out := args[1]
	DirAccess.make_dir_recursive_absolute(out)
	var r = load("res://scripts/fight/rig_%s.gd" % key).new()
	root.add_child(r)
	await process_frame
	r.build()
	root.size = Vector2i(520, 520)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.22, 0.23, 0.26)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.95, 0.95, 1.0)
	env.ambient_light_energy = 0.75
	var we := WorldEnvironment.new(); we.environment = env; root.add_child(we)
	var dl := DirectionalLight3D.new(); dl.light_energy = 1.6
	dl.rotation_degrees = Vector3(-38, 18, 0); root.add_child(dl)
	var cam := Camera3D.new(); cam.fov = 20.0; cam.near = 0.02; cam.far = 50.0
	root.add_child(cam); cam.current = true
	var a := PackedFloat32Array(); a.resize(50); a[41] = 1.0
	r.apply(a, 0.016); r.apply(a, 0.016)
	var hd: Vector3 = r.pts.get("HD", Vector3(0, 1.55, 0))
	var tgt := Vector3(hd.x, hd.y + 0.005, hd.z)
	cam.look_at_from_position(tgt + Vector3(0.0, -0.02, 0.92), tgt, Vector3.UP)
	var faces := ["calm", "angry", "grin", "happy", "yell", "hurt", "pain", "shock", "sad", "laugh"]
	if args.size() > 2 and args[2] != "":
		faces = args[2].split(",")
	var n := 0
	for nm in faces:
		r.face(nm)
		for i in 14:
			r.apply(a, 0.0333)
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("%s/%02d_%s.png" % [out, n, nm])
		print("SHOTS face ", nm, " jaw=", r.jaw)
		n += 1
	# idle blink via dress(): clock 1.0 = eyes open, 3.35 = in the blink window
	var me := FakeMe.new(); var L := FakeL.new()
	L.clock = 1.0
	for i in 14:
		r.dress(me, L, 0.0333); r.apply(a, 0.0333); await process_frame
	L.clock = 3.35
	for i in 4:
		r.dress(me, L, 0.0333); r.apply(a, 0.0333); await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%02d_blink_idle.png" % [out, n]); n += 1
	# side and three-quarter views with the mouth open
	r.face("yell")
	cam.look_at_from_position(tgt + Vector3(0.80, -0.02, 0.45), tgt, Vector3.UP)
	for i in 14:
		r.apply(a, 0.0333); await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%02d_yell_side.png" % [out, n]); n += 1
	cam.look_at_from_position(tgt + Vector3(0.45, -0.02, 0.80), tgt, Vector3.UP)
	for i in 4:
		r.apply(a, 0.0333); await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("%s/%02d_yell_q.png" % [out, n]); n += 1
	print("SHOTS DONE ", n, " -> ", out)
	quit()
