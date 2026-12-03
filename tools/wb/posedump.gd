# Dump the game's dance poses for tools/wb/wb.py sweep (Blender clip check).
# The dances live in code (scripts/hero3d.gd), not in the .blend, so this runs the real game,
# steps each gesture and writes every bone's pose as a delta from rest, in skeleton space.
#   POSEDUMP="OUT.json [gestures] [frames] [fps]" xvfb-run -a godot --path godot/hula --rendering-driver opengl3 -s /abs/path/tools/wb/posedump.gd
# POSEDUMP_SHOT="gesture:frame:/out.png" also saves the game's render of that frame (to compare with wb.py sweep --render).
# Arguments go in the POSEDUMP environment variable: user args after "--" are taken by the shotter autoload.
# defaults: gestures hula,cheer,disco,dance,power,hips,flex,clap; 48 frames at 12 fps (4 s each)
extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var a := OS.get_environment("POSEDUMP").split(" ", false)
	var out: String = a[0] if a.size() > 0 else "/tmp/poses.json"
	var gests: PackedStringArray = (a[1] if a.size() > 1 else "hula,cheer,disco,dance,power,hips,flex,clap").split(",")
	var frames: int = int(a[2]) if a.size() > 2 else 48
	var fps: float = float(a[3]) if a.size() > 3 else 12.0
	var m = load("res://main.tscn").instantiate()
	root.add_child(m)
	for i in 10:
		await process_frame
	var h = m.hero3d
	m.set_process(false)
	h.fixed_dt = 1.0 / 60.0   # the face springs blow up (lips to 1e11 m, then NaN) at 1/12 s steps; step at 60 Hz
	var sub: int = maxi(1, int(round(60.0 / fps)))
	var skel: Skeleton3D = h.rig_skel
	if skel == null:
		push_error("posedump: no glb skeleton (character_skinned.glb not loaded)"); quit(1); return
	var shot := OS.get_environment("POSEDUMP_SHOT").split(":")   # gesture:frame:/out.png -> the game's own render of that frame
	if shot.size() == 3:
		h.vp.size = Vector2i(600, 800)
	var names := []
	var rest_inv := []
	for b in skel.get_bone_count():
		names.append(skel.get_bone_name(b))
		rest_inv.append(skel.get_bone_global_rest(b).affine_inverse())
	var data := {"bones": names, "fps": fps, "gestures": {}, "check": {}}
	for g in gests:
		h.gesture(g); h.gest_cur = g; h.gk = 1.0 if g != "hula" else 0.0
		var fr := []
		for k in frames:
			for j in sub:
				var t := (k * sub + j) / 60.0
				h._clock = t
				h.snap = k == 0 and j == 0
				h.pose(t * 3.2)
			var row := []
			for b in skel.get_bone_count():
				var d: Transform3D = skel.get_bone_global_pose(b) * rest_inv[b]
				var bs := d.basis
				row.append([bs.x.x, bs.y.x, bs.z.x, d.origin.x, bs.x.y, bs.y.y, bs.z.y, d.origin.y, bs.x.z, bs.y.z, bs.z.z, d.origin.z])
			fr.append(row)
			if shot.size() == 3 and shot[0] == g and int(shot[1]) == k:
				await process_frame
				await process_frame
				h.tex().get_image().save_png(shot[2])
				print("posedump: shot ", shot[2])
			if k == 0:  # bone heads in skeleton space, so wb.py can prove the transfer (mm agreement)
				var hd := []
				for b in skel.get_bone_count():
					var o := skel.get_bone_global_pose(b).origin
					hd.append([o.x, o.y, o.z])
				data["check"][g] = hd
		data["gestures"][g] = fr
		print("posedump: ", g, " ", frames, " frames")
	var f := FileAccess.open(out, FileAccess.WRITE)
	f.store_string(JSON.stringify(data))
	f.close()
	print("posedump: wrote ", out)
	quit(0)
