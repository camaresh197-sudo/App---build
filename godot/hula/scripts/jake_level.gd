extends Node
# Jake Techno Rave Disco Jungle Runner (3/4 side view, Temple Run style, medium-hard).
# Song: res://audio/jake/jake_song.ogg (119.25 s, ~128 BPM, G minor) on clean AnthemMusic bus.
# Core rules:
# - 3/4 side view: Hero chases Jake (+X), 3 lanes along Z (-LANE_W, 0, +LANE_W).
# - Hitting an obstacle or Jake's chili-dog shot loses 1 step of ground (gap_step += 1).
# - 3 unrecovered fails (gap_step >= 3) = fail. Sparse boosters pull hero 1 step closer (gap_step -= 1).
# - No heart icons anywhere: gap is shown diegetically in 3D spacing + subtle silhouette distance strip.
# - Jake eats chili dogs the whole song, getting fatter and fatter, shoots backward with his chest pistol,
#   and explodes into 3D guts, chili, buns & props at 116.75 s right at the song finale.

const SONG_PATH := "res://audio/jake/jake_song.ogg"
const JAKE_GLB := "res://art/jake.glb"
const SONG_LEN := 119.25
const EXPLODE_T := 116.75
const SWELL_T := 114.20
const BPM := 128.0
const BEAT := 60.0 / BPM             # 0.46875 s
const BEAT_PHASE := 0.376            # measured kick phase from jake_chili_dogs_final.mp3

const LANE_W := 2.05                 # lane Z positions: -2.05 (far/left), 0.0 (mid), +2.05 (near/right)
const RUN_SPD := 15.6                # base world forward speed (m/s)
const GAP_DISTS := [4.9, 7.8, 11.2, 15.6]   # crisp 3D chase spacing behind Jake for gap_step 0, 1, 2, 3 (fail)
const CHUNK_LEN := 16.0
const NUM_CHUNKS := 8

const JUMP_DUR := 0.62
const JUMP_H := 2.05
const SLIDE_DUR := 0.64
const STUMBLE_DUR := 0.50
const INVULN_DUR := 1.20
const BOOST_DUR := 0.95

var m: Node2D
var first_person := true             # hides main.gd's default portrait & 2D hero viewport
var finished := false
var t := 0.0                         # song / level clock (s)
var world_x := 0.0                   # continuous track distance scrolled (m)
var beat_f := 0.0
var _frozen := false

# Runner state
var lane := 1                        # 0 = far (-Z), 1 = mid (0), 2 = near (+Z)
var lane_z := 0.0
var lane_vel := 0.0
var gap_step := 0                    # 0=close, 1=back, 2=danger, 3=fail
var gap_dist := 4.9
var hero_y := 0.0
var jump_t := 0.0
var slide_t := 0.0
var stumble_t := 0.0
var invuln_t := 0.0
var boost_t := 0.0
var run_phase := 0.0
var _step_cd := 0.0
var score := 0
var dodged := 0
var hits_taken := 0
var shots_taken := 0
var boosts_got := 0
var hit_flash := 0.0
var boost_flash := 0.0

# Jake state
var jake_lane := 1
var jake_z := 0.0
var jake_y := 0.0
var jake_hop_t := 0.0
var jake_lane_cd := 2.4
var jake_fat := 0.0
var jake_clip := ""
var jake_shoot_state := "idle"       # idle -> aim -> fire
var jake_shoot_t := 0.0
var jake_shoot_cd := 7.2
var jake_shoot_lane := 1
var jake_exploded := false
var explode_t := 0.0
var _crumb_cd := 0.18

# Touch swipe tracking
var _swipe_id := -1
var _swipe_start := Vector2.ZERO
var _swipe_fired := false

# 3D scene nodes
var vp: SubViewport
var cam: Camera3D
var env: Environment
var sun: DirectionalLight3D
var fill_l: DirectionalLight3D
var disco_spot: SpotLight3D
var jake_spot: SpotLight3D
var world: Node3D
var track_root: Node3D
var obs_root: Node3D
var fx_root: Node3D
var disco_dots_piv: Node3D

# Hero & Jake 3D instances
var hero_h3d = null
var hero_pivot: Node3D
var hero_shadow: MeshInstance3D
var jake_pivot: Node3D
var jake_model: Node3D
var jake_ap: AnimationPlayer
var jake_skel: Skeleton3D
var jake_head_mi: MeshInstance3D
var jake_fat_bs := -1
var jake_shadow: MeshInstance3D
var jake_bones := {}                 # name -> bone_idx
var jake_rest_pos := {}              # name -> Vector3

# Dynamic environment refs
var chunks: Array = []               # Array of Dictionary {root, eq, palms, ball, vines}
var lasers: Array = []               # Array of Dictionary {pivot, mat, base_col, dx, z, spd, ph}
var obstacles: Array = []            # Array of Dictionary {node, kind, x, lane, hit, passed, pulse_nodes}
var boosters: Array = []             # Array of Dictionary {node, x, lane, taken, spin}
var bullets: Array = []              # Array of Dictionary {node, x, lane, vx, hit}
var telegraph_beam: MeshInstance3D
var telegraph_mat: StandardMaterial3D
var telegraph_ring: MeshInstance3D
var muzzle_flash: MeshInstance3D
var guts: Array = []                 # Array of Dictionary {node, vel, rot_vel, radius, landed}
var sparks: Array = []               # Crumbs, run dust, boost sparks, swell steam
var exp_flash_sph: MeshInstance3D
var exp_flash_mat: StandardMaterial3D
var splat_decal: MeshInstance3D

# Spawn scheduler
var _next_obs_x := 30.0
var _next_boost_x := 68.0
var _pattern_idx := 0
var _rng := RandomNumberGenerator.new()

# Audio
var song_p: AudioStreamPlayer
var sfx_hit_p: AudioStreamPlayer
var sfx_boost_p: AudioStreamPlayer
var sfx_shot_p: AudioStreamPlayer
var sfx_boom_p: AudioStreamPlayer
var _song_started := false

# Shared materials
var _mat_rail: StandardMaterial3D
var _mat_tile_a: StandardMaterial3D
var _mat_tile_b: StandardMaterial3D
var _mat_eq: StandardMaterial3D
var _mat_palm_glow: StandardMaterial3D
var _mat_fern_deep: StandardMaterial3D
var _mat_vine_glow: StandardMaterial3D
var _mat_low: StandardMaterial3D
var _mat_low_stripe: StandardMaterial3D
var _mat_high: StandardMaterial3D
var _mat_full_body: StandardMaterial3D
var _mat_full_spk: StandardMaterial3D
var _mat_full_warn: StandardMaterial3D
var _mat_boost: StandardMaterial3D
var _mat_bullet: StandardMaterial3D
var _mat_crumb_chili: StandardMaterial3D
var _mat_crumb_must: StandardMaterial3D
var _mat_dot_a: StandardMaterial3D
var _mat_dot_b: StandardMaterial3D

var _mesh_crumb: SphereMesh
var _mesh_spark: BoxMesh

var qa_audio_only := false

func _ready() -> void:
	_rng.seed = 20261224
	qa_audio_only = OS.get_environment("JAKE_AUDIO_ONLY") == "1"
	_setup_audio()
	_setup_viewport()
	_build_materials()
	_build_world()
	_build_hero()
	_build_jake()
	_build_telegraph_and_fx()
	_start_song()

# ---------------------------------------------------------------- audio (minimal SFX, clean song on AnthemMusic)
func _setup_audio() -> void:
	song_p = AudioStreamPlayer.new()
	song_p.bus = "AnthemMusic"
	song_p.volume_db = -3.0
	add_child(song_p)
	if ResourceLoader.exists(SONG_PATH):
		song_p.stream = load(SONG_PATH)
	# Subtle procedural SFX kept tucked well under the song (-16..-18 dB; explosion -11 dB during outro silence)
	sfx_hit_p = _make_sfx_player(_gen_thud_wav(), -16.5)
	sfx_boost_p = _make_sfx_player(_gen_chime_wav(), -17.5)
	sfx_shot_p = _make_sfx_player(_gen_pew_wav(), -17.0)
	sfx_boom_p = _make_sfx_player(_gen_boom_wav(), -11.0)

func _make_sfx_player(wav: AudioStreamWAV, db: float) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = "SFX"
	p.volume_db = db
	p.stream = wav
	add_child(p)
	return p

func _wav_from_samples(samples: PackedFloat32Array, rate: int = 22050) -> AudioStreamWAV:
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = rate
	w.stereo = false
	var data := PackedByteArray()
	data.resize(samples.size() * 2)
	for i in samples.size():
		var v := clampi(int(round(samples[i] * 32767.0)), -32768, 32767)
		data[i * 2] = v & 0xFF
		data[i * 2 + 1] = (v >> 8) & 0xFF
	w.data = data
	return w

func _gen_thud_wav() -> AudioStreamWAV:
	var n := 2200
	var s := PackedFloat32Array(); s.resize(n)
	for i in n:
		var u := float(i) / float(n)
		var freq := lerpf(130.0, 42.0, u)
		s[i] = sin(TAU * freq * float(i) / 22050.0) * pow(1.0 - u, 2.2) * 0.65
	return _wav_from_samples(s)

func _gen_chime_wav() -> AudioStreamWAV:
	var n := 3000
	var s := PackedFloat32Array(); s.resize(n)
	for i in n:
		var u := float(i) / float(n)
		var env_v := sin(minf(u * 12.0, 1.0) * PI * 0.5) * pow(1.0 - u, 1.6)
		var tm := float(i) / 22050.0
		s[i] = (sin(TAU * 587.33 * tm) * 0.5 + sin(TAU * 880.0 * tm) * 0.45) * env_v * 0.48
	return _wav_from_samples(s)

func _gen_pew_wav() -> AudioStreamWAV:
	var n := 1800
	var s := PackedFloat32Array(); s.resize(n)
	for i in n:
		var u := float(i) / float(n)
		var tm := float(i) / 22050.0
		var f := lerpf(620.0, 190.0, u)
		s[i] = sin(TAU * f * tm) * pow(1.0 - u, 1.8) * 0.5
	return _wav_from_samples(s)

func _gen_boom_wav() -> AudioStreamWAV:
	var n := 9600
	var s := PackedFloat32Array(); s.resize(n)
	var r := RandomNumberGenerator.new(); r.seed = 99
	for i in n:
		var u := float(i) / float(n)
		var tm := float(i) / 22050.0
		var sub := sin(TAU * lerpf(145.0, 32.0, minf(1.0, u * 1.4)) * tm) * pow(1.0 - u, 1.7)
		var pop := sin(TAU * 280.0 * tm) * exp(-u * 18.0) * 0.7
		var splat := r.randf_range(-1.0, 1.0) * exp(-u * 6.5) * 0.45
		s[i] = clampf((sub * 0.65 + pop * 0.55 + splat) * 0.85, -0.95, 0.95)
	return _wav_from_samples(s)

func _start_song() -> void:
	if song_p and song_p.stream:
		song_p.play(0.0)
		_song_started = true

# ---------------------------------------------------------------- 3D viewport & lights
func _setup_viewport() -> void:
	vp = SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = false
	vp.msaa_3d = Viewport.MSAA_2X
	vp.size = Vector2i(960, 448)
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if qa_audio_only else SubViewport.UPDATE_ALWAYS
	add_child(vp)

	world = Node3D.new(); world.name = "JakeWorld"; vp.add_child(world)
	cam = Camera3D.new()
	cam.fov = 42.0
	cam.near = 0.2
	cam.far = 160.0
	world.add_child(cam)

	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var smat := ProceduralSkyMaterial.new()
	smat.sky_top_color = Color("070218")
	smat.sky_horizon_color = Color("2b084d")
	smat.ground_bottom_color = Color("05020e")
	smat.ground_horizon_color = Color("16082c")
	sky.sky_material = smat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("624090")
	env.ambient_light_energy = 0.82
	env.fog_enabled = true
	env.fog_light_color = Color("240844")
	env.fog_light_energy = 0.95
	env.fog_density = 0.0155
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_intensity = 0.72
	env.glow_bloom = 0.30
	var we := WorldEnvironment.new(); we.environment = env; world.add_child(we)

	sun = DirectionalLight3D.new()
	sun.light_energy = 1.45
	sun.light_color = Color("ffe2f7")
	sun.rotation_degrees = Vector3(-40.0, -28.0, 0.0)
	sun.shadow_enabled = false
	world.add_child(sun)

	fill_l = DirectionalLight3D.new()
	fill_l.light_energy = 0.72
	fill_l.light_color = Color("3ce6ff")
	fill_l.rotation_degrees = Vector3(-18.0, 148.0, 0.0)
	world.add_child(fill_l)

	disco_spot = SpotLight3D.new()
	disco_spot.light_energy = 4.4
	disco_spot.light_color = Color("ff44cc")
	disco_spot.spot_range = 28.0
	disco_spot.spot_angle = 48.0
	world.add_child(disco_spot)

	jake_spot = SpotLight3D.new()
	jake_spot.light_energy = 5.0
	jake_spot.light_color = Color("fff2c4")
	jake_spot.spot_range = 24.0
	jake_spot.spot_angle = 36.0
	world.add_child(jake_spot)

func _resize_vp() -> void:
	if vp == null or m == null: return
	var r: float = float(m._right())
	var tw := clampi(int(round(r * 1.25)), 640, 1280)
	var th := clampi(int(round(m.FH * 1.25)), 360, 720)
	if vp.size.x != tw or vp.size.y != th:
		vp.size = Vector2i(tw, th)

# ---------------------------------------------------------------- Procedural textures & materials
func _make_disco_ball_tex() -> ImageTexture:
	var img := Image.create(128, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 128:
			var gx := x % 8
			var gy := y % 8
			var tile_id := (x / 8) * 17 + (y / 8) * 31
			if gx == 0 or gy == 0:
				img.set_pixel(x, y, Color(0.08, 0.10, 0.16))
			else:
				var h := fposmod(sin(float(tile_id) * 12.9898) * 43758.5453, 1.0)
				if h > 0.84:
					img.set_pixel(x, y, Color(1.0, 0.96, 1.0))
				elif h > 0.62:
					img.set_pixel(x, y, Color(0.55, 0.95, 1.0))
				elif h > 0.42:
					img.set_pixel(x, y, Color(0.95, 0.62, 0.98))
				else:
					img.set_pixel(x, y, Color(0.58, 0.66, 0.82))
	return ImageTexture.create_from_image(img)

func _make_tile_tex(base_col: Color, rim_col: Color) -> ImageTexture:
	var img := Image.create(64, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 64:
			var d := mini(mini(x, 63 - x), mini(y, 63 - y))
			if d < 3:
				img.set_pixel(x, y, rim_col)
			elif d < 6:
				img.set_pixel(x, y, base_col.lerp(rim_col, 0.35))
			else:
				var cx := (float(x) - 31.5) / 31.5
				var cy := (float(y) - 31.5) / 31.5
				var g := clampf(1.0 - (cx * cx + cy * cy) * 0.45, 0.45, 1.0)
				img.set_pixel(x, y, Color(base_col.r * g, base_col.g * g, base_col.b * g))
	return ImageTexture.create_from_image(img)

func _std_mat(col: Color, rough := 0.55, metal := 0.0, emit := Color.BLACK, emit_e := 0.0, transp := false) -> StandardMaterial3D:
	var mt := StandardMaterial3D.new()
	mt.albedo_color = col
	mt.roughness = rough
	mt.metallic = metal
	if emit_e > 0.0:
		mt.emission_enabled = true
		mt.emission = emit
		mt.emission_energy_multiplier = emit_e
	if transp:
		mt.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mt.cull_mode = BaseMaterial3D.CULL_DISABLED
	return mt

func _build_materials() -> void:
	_mat_rail = _std_mat(Color("00f5ff"), 0.2, 0.35, Color("00f5ff"), 2.4)
	_mat_tile_a = _std_mat(Color.WHITE, 0.18, 0.45, Color("ff2fa0"), 0.52)
	_mat_tile_a.albedo_texture = _make_tile_tex(Color("220e42"), Color("ff48b0"))
	_mat_tile_b = _std_mat(Color.WHITE, 0.18, 0.45, Color("00f5ff"), 0.46)
	_mat_tile_b.albedo_texture = _make_tile_tex(Color("0e2144"), Color("38f6ff"))
	_mat_eq = _std_mat(Color("39ff14"), 0.22, 0.15, Color("39ff14"), 2.3)
	_mat_palm_glow = _std_mat(Color("16dc6a"), 0.45, 0.05, Color("10c85c"), 0.55)
	_mat_fern_deep = _std_mat(Color("0b523c"), 0.65, 0.0, Color("128c5c"), 0.30)
	_mat_vine_glow = _std_mat(Color("ff3ec8"), 0.25, 0.0, Color("ff3ec8"), 2.0)
	_mat_low = _std_mat(Color("8a3b08"), 0.65, 0.1, Color("ff7b00"), 0.45)
	_mat_low_stripe = _std_mat(Color("ffe600"), 0.22, 0.2, Color("ffdd00"), 2.4)
	_mat_high = _std_mat(Color("ff1e9e"), 0.22, 0.25, Color("ff22b8"), 2.5)
	_mat_full_body = _std_mat(Color("1d1136"), 0.38, 0.48, Color("5a1ec8"), 0.35)
	_mat_full_spk = _std_mat(Color("00f5ff"), 0.18, 0.55, Color("00f5ff"), 2.6)
	_mat_full_warn = _std_mat(Color("ff2e63"), 0.22, 0.2, Color("ff2e63"), 2.4)
	_mat_boost = _std_mat(Color("ffe600"), 0.14, 0.35, Color("ffdd00"), 3.4)
	_mat_bullet = _std_mat(Color("ff4400"), 0.18, 0.1, Color("ffaa00"), 3.8)
	_mat_crumb_chili = _std_mat(Color("7c2810"), 0.45, 0.0, Color("441004"), 0.25)
	_mat_crumb_must = _std_mat(Color("ffda1a"), 0.25, 0.0, Color("ffbb00"), 0.9)
	_mat_dot_a = _std_mat(Color(0.0, 0.95, 1.0, 0.72), 0.1, 0.0, Color("00f5ff"), 3.2, true)
	_mat_dot_a.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat_dot_b = _std_mat(Color(1.0, 0.22, 0.68, 0.72), 0.1, 0.0, Color("ff2fa0"), 3.2, true)
	_mat_dot_b.blend_mode = BaseMaterial3D.BLEND_MODE_ADD

	_mesh_crumb = SphereMesh.new(); _mesh_crumb.radius = 0.085; _mesh_crumb.height = 0.16; _mesh_crumb.radial_segments = 6; _mesh_crumb.rings = 4
	_mesh_spark = BoxMesh.new(); _mesh_spark.size = Vector3(0.14, 0.14, 0.14)

func _add_mesh(parent: Node3D, mesh: Mesh, mat: Material, pos := Vector3.ZERO, rot_deg := Vector3.ZERO, scl := Vector3.ONE) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.scale = scl
	parent.add_child(mi)
	return mi

# ---------------------------------------------------------------- Techno Rave Disco Jungle track chunks
func _mm_add(buckets: Dictionary, key: String, mesh: Mesh, mat: Material, xf: Transform3D) -> void:
	if not buckets.has(key):
		buckets[key] = {"mesh": mesh, "mat": mat, "xfs": []}
	(buckets[key]["xfs"] as Array).append(xf)

func _mm_flush(parent: Node3D, buckets: Dictionary) -> void:
	for key in buckets:
		var b: Dictionary = buckets[key]
		var xfs: Array = b["xfs"]
		if xfs.is_empty(): continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = b["mesh"]
		mm.instance_count = xfs.size()
		for i in xfs.size():
			mm.set_instance_transform(i, xfs[i] as Transform3D)
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = b["mat"]
		parent.add_child(mmi)

func _xf(pos: Vector3, rot_deg := Vector3.ZERO, scl := Vector3.ONE) -> Transform3D:
	var b := Basis.from_euler(Vector3(deg_to_rad(rot_deg.x), deg_to_rad(rot_deg.y), deg_to_rad(rot_deg.z)))
	return Transform3D(b.scaled(scl), pos)

func _batch_palm(buckets: Dictionary, pos: Vector3, yaw_deg: float, lean_deg: float, scale_k: float, m_seg: Mesh, m_ring: Mesh, m_fi: Mesh, m_fo: Mesh, mat_trunk: Material, mat_ring: Material, ring_key: String) -> void:
	var cur := _xf(pos, Vector3(4.0, yaw_deg, lean_deg), Vector3.ONE * scale_k)
	for si in 3:
		cur = cur * _xf(Vector3(0.0, 0.0 if si == 0 else 1.85, 0.0), Vector3(0.0, 0.0, -7.5 * float(si)))
		var sc_r := 1.0 - float(si) * 0.18
		_mm_add(buckets, "trunk", m_seg, mat_trunk, cur * _xf(Vector3(0.0, 0.95, 0.0), Vector3.ZERO, Vector3(sc_r, 1.0, sc_r)))
		_mm_add(buckets, ring_key, m_ring, mat_ring, cur * _xf(Vector3(0.0, 1.35, 0.0), Vector3.ZERO, Vector3(sc_r, 1.0, sc_r)))
	var crown := cur * _xf(Vector3(0.0, 1.85, 0.0))
	for fi in 7:
		var ang := float(fi) * (360.0 / 7.0) + float(fi % 2) * 12.0
		var fp := crown * _xf(Vector3.ZERO, Vector3(0.0, ang, -16.0 - float(fi % 2) * 10.0))
		_mm_add(buckets, "frond_in", m_fi, _mat_palm_glow, fp * _xf(Vector3(0.70, 0.0, 0.0)))
		var tip := fp * _xf(Vector3(1.38, 0.0, 0.0), Vector3(0.0, 0.0, -28.0))
		if fi % 2 == 1:
			_mm_add(buckets, "frond_out_d", m_fo, _mat_fern_deep, tip * _xf(Vector3(0.65, 0.0, 0.0)))
		else:
			_mm_add(buckets, "frond_out_g", m_fo, _mat_palm_glow, tip * _xf(Vector3(0.65, 0.0, 0.0)))

func _batch_fern_bush(buckets: Dictionary, pos: Vector3, scale_k: float, m_lf: Mesh, mat_leaf: Material, key: String) -> void:
	var base_xf := _xf(pos, Vector3.ZERO, Vector3.ONE * scale_k)
	for i in 5:
		var ang := float(i) * 72.0 + pos.x * 13.0
		var p := base_xf * _xf(Vector3.ZERO, Vector3(0.0, ang, 32.0 + float(i % 2) * 14.0))
		_mm_add(buckets, key, m_lf, mat_leaf, p * _xf(Vector3(0.58, 0.0, 0.0)))

func _build_world() -> void:
	track_root = Node3D.new(); track_root.name = "TrackRoot"; world.add_child(track_root)
	obs_root = Node3D.new(); obs_root.name = "ObsRoot"; world.add_child(obs_root)
	fx_root = Node3D.new(); fx_root.name = "FxRoot"; world.add_child(fx_root)

	var mat_stone := _std_mat(Color("160e2a"), 0.72, 0.20)
	var mat_grass := _std_mat(Color("081915"), 0.90, 0.0)
	var mat_trunk := _std_mat(Color("3b221a"), 0.85, 0.0)
	var disco_tex := _make_disco_ball_tex()
	var mat_disco := _std_mat(Color.WHITE, 0.12, 0.92, Color("d8f4ff"), 0.24)
	mat_disco.albedo_texture = disco_tex
	mat_disco.emission_texture = disco_tex
	var mat_mush_a := _std_mat(Color("ff2e97"), 0.30, 0.0, Color("ff2e97"), 1.55)
	var mat_mush_b := _std_mat(Color("00f5ff"), 0.30, 0.0, Color("00f5ff"), 1.55)
	var mat_stem := _std_mat(Color("d8cce8"), 0.7, 0.0)
	var mat_gold := _std_mat(Color("f5b942"), 0.32, 0.75, Color("ffaa00"), 0.45)

	var m_floor := BoxMesh.new(); m_floor.size = Vector3(CHUNK_LEN, 0.5, 7.6)
	var m_ground := BoxMesh.new(); m_ground.size = Vector3(CHUNK_LEN, 0.4, 38.0)
	var m_rail := BoxMesh.new(); m_rail.size = Vector3(CHUNK_LEN, 0.08, 0.12)
	var m_tile := BoxMesh.new(); m_tile.size = Vector3(1.88, 0.03, 1.88)
	var m_eq := BoxMesh.new(); m_eq.size = Vector3(0.55, 1.0, 0.32)
	var m_seg := CylinderMesh.new(); m_seg.top_radius = 0.19; m_seg.bottom_radius = 0.26; m_seg.height = 1.95; m_seg.radial_segments = 8
	var m_ring := CylinderMesh.new(); m_ring.top_radius = 0.25; m_ring.bottom_radius = 0.25; m_ring.height = 0.12; m_ring.radial_segments = 8
	var m_fi := BoxMesh.new(); m_fi.size = Vector3(1.45, 0.07, 0.56)
	var m_fo := BoxMesh.new(); m_fo.size = Vector3(1.35, 0.05, 0.34)
	var m_lf := BoxMesh.new(); m_lf.size = Vector3(1.25, 0.06, 0.44)
	var m_ball := SphereMesh.new(); m_ball.radius = 0.82; m_ball.height = 1.64; m_ball.radial_segments = 16; m_ball.rings = 10
	var m_cable := CylinderMesh.new(); m_cable.top_radius = 0.03; m_cable.bottom_radius = 0.03; m_cable.height = 4.2; m_cable.radial_segments = 6
	var m_pillar := BoxMesh.new(); m_pillar.size = Vector3(1.0, 5.2, 1.0)
	var m_arch := BoxMesh.new(); m_arch.size = Vector3(0.75, 0.58, 9.8)
	var m_mush_cap := SphereMesh.new(); m_mush_cap.radius = 0.65; m_mush_cap.height = 0.65; m_mush_cap.radial_segments = 10; m_mush_cap.rings = 6
	var m_mush_st := CylinderMesh.new(); m_mush_st.top_radius = 0.15; m_mush_st.bottom_radius = 0.23; m_mush_st.height = 0.92; m_mush_st.radial_segments = 7
	var m_vine := CylinderMesh.new(); m_vine.top_radius = 0.045; m_vine.bottom_radius = 0.035; m_vine.height = 2.0; m_vine.radial_segments = 6

	for ci in NUM_CHUNKS:
		var ch := Node3D.new()
		ch.position = Vector3(float(ci - 1) * CHUNK_LEN, 0.0, 0.0)
		track_root.add_child(ch)
		var buckets := {}

		_add_mesh(ch, m_ground, mat_grass, Vector3(0.0, -0.45, -5.0))
		_add_mesh(ch, m_floor, mat_stone, Vector3(0.0, -0.25, 0.0))

		for rz in [-3.15, -1.025, 1.025, 3.15]:
			_mm_add(buckets, "rail", m_rail, _mat_rail, _xf(Vector3(0.0, 0.03, float(rz))))

		for tx in 8:
			var lx := -CHUNK_LEN * 0.5 + 1.0 + float(tx) * 2.0
			for li in 3:
				var lz := (float(li) - 1.0) * LANE_W
				if (tx + li + ci) % 2 == 0:
					_mm_add(buckets, "tile_a", m_tile, _mat_tile_a, _xf(Vector3(lx, 0.015, lz)))
				else:
					_mm_add(buckets, "tile_b", m_tile, _mat_tile_b, _xf(Vector3(lx, 0.015, lz)))

		# 8 animated beat equalizer bars batched into ONE MultiMesh per chunk!
		var eq_mm := MultiMesh.new()
		eq_mm.transform_format = MultiMesh.TRANSFORM_3D
		eq_mm.mesh = m_eq
		eq_mm.instance_count = 8
		for bi in 8:
			var bx := -CHUNK_LEN * 0.5 + 1.0 + float(bi) * 2.0
			eq_mm.set_instance_transform(bi, _xf(Vector3(bx, 0.5, -3.55)))
		var eq_mmi := MultiMeshInstance3D.new()
		eq_mmi.multimesh = eq_mm
		eq_mmi.material_override = _mat_eq
		ch.add_child(eq_mmi)

		# Curved jungle palms + neon fern bushes + bioluminescent mushrooms batched into MultiMeshes!
		for pi in 4:
			var px := -6.2 + float(pi) * 4.2 + float((ci + pi) % 2) * 0.8
			var pz := -4.9 if pi % 2 == 0 else -8.4 - float((ci + pi) % 3) * 1.4
			var sc := 0.92 + 0.28 * float((ci + pi) % 3) * 0.5
			var rk := "ring_r" if pi % 2 == 0 else "ring_v"
			_batch_palm(buckets, Vector3(px, 0.0, pz), float((ci * 47 + pi * 73) % 360), -7.0 + float(pi % 2) * 4.0, sc, m_seg, m_ring, m_fi, m_fo, mat_trunk, _mat_rail if pi % 2 == 0 else _mat_vine_glow, rk)

		for fi in 6:
			var fx := -7.0 + float(fi) * 2.8
			var fz := -4.35 - float((fi + ci) % 3) * 1.25
			_batch_fern_bush(buckets, Vector3(fx, 0.0, fz), 0.95 + 0.35 * float((fi + ci) % 2), m_lf, _mat_palm_glow if fi % 2 == 0 else _mat_fern_deep, "fern_g" if fi % 2 == 0 else "fern_d")

		for mi_i in 3:
			var mx := -5.4 + float(mi_i) * 5.4
			var mz := -4.25 if (mi_i + ci) % 2 == 0 else -6.3
			var ms := 0.78 + 0.42 * float((ci + mi_i) % 2)
			_mm_add(buckets, "m_st", m_mush_st, mat_stem, _xf(Vector3(mx, 0.45 * ms, mz), Vector3.ZERO, Vector3.ONE * ms))
			var mk := "m_ca" if mi_i % 2 == 0 else "m_cb"
			_mm_add(buckets, mk, m_mush_cap, mat_mush_a if mi_i % 2 == 0 else mat_mush_b, _xf(Vector3(mx, 0.92 * ms, mz), Vector3.ZERO, Vector3(1.22, 0.65, 1.22) * ms))

		for nf in 3:
			var fx2 := -5.2 + float(nf) * 5.5
			_batch_fern_bush(buckets, Vector3(fx2, -0.1, 4.45), 0.62, m_lf, _mat_fern_deep, "fern_d")
			if nf == 1:
				var mk2 := "m_ca" if ci % 2 == 0 else "m_cb"
				_mm_add(buckets, mk2, m_mush_cap, mat_mush_a if ci % 2 == 0 else mat_mush_b, _xf(Vector3(fx2 + 1.4, 0.22, 4.15), Vector3.ZERO, Vector3(0.68, 0.36, 0.68)))

		var disco_ball: Node3D = null
		var vines: Array = []
		if ci % 2 == 0:
			_mm_add(buckets, "pil_s", m_pillar, mat_stone, _xf(Vector3(0.0, 2.6, -4.4)))
			_mm_add(buckets, "pil_g", m_pillar, mat_gold, _xf(Vector3(0.0, 5.25, -4.4), Vector3.ZERO, Vector3(1.18, 0.14, 1.18)))
			_mm_add(buckets, "pil_s", m_pillar, mat_stone, _xf(Vector3(0.0, 2.6, 4.65), Vector3.ZERO, Vector3(0.70, 1.0, 0.70)))
			_mm_add(buckets, "arch_s", m_arch, mat_stone, _xf(Vector3(0.0, 5.50, 0.10)))
			_mm_add(buckets, "arch_v", m_arch, _mat_vine_glow, _xf(Vector3(0.0, 5.18, 0.10), Vector3.ZERO, Vector3(0.32, 0.16, 0.98)))
			for vz in [-3.4, -2.5, -1.6, 1.9, 2.9]:
				var vpiv := Node3D.new(); vpiv.position = Vector3(0.0, 5.2, float(vz)); ch.add_child(vpiv)
				_add_mesh(vpiv, m_vine, _mat_palm_glow if int(absf(float(vz) * 10.0)) % 2 == 0 else _mat_vine_glow, Vector3(0.0, -0.95, 0.0), Vector3.ZERO, Vector3(1.0, 0.75 + 0.35 * fposmod(absf(float(vz)), 1.0), 1.0))
				vines.append(vpiv)
			_add_mesh(ch, m_cable, mat_gold, Vector3(0.0, 6.7, -1.6))
			disco_ball = _add_mesh(ch, m_ball, mat_disco, Vector3(0.0, 4.45, -1.6))

		_mm_flush(ch, buckets)
		chunks.append({"root": ch, "eq_mm": eq_mm, "ball": disco_ball, "vines": vines})

	# Rotating disco-ball light dots batched into 2 MultiMeshes!
	disco_dots_piv = Node3D.new(); disco_dots_piv.name = "DiscoDots"; world.add_child(disco_dots_piv)
	var m_dot := CylinderMesh.new(); m_dot.top_radius = 0.24; m_dot.bottom_radius = 0.24; m_dot.height = 0.015; m_dot.radial_segments = 8
	var dot_b := {}
	for di in 24:
		var ang := float(di) * (TAU / 24.0)
		var rad := 2.2 + float(di % 4) * 2.1
		var dx := cos(ang) * rad * 1.45
		var dz := sin(ang) * minf(rad * 0.55, 2.9)
		_mm_add(dot_b, "da" if di % 2 == 0 else "db", m_dot, _mat_dot_a if di % 2 == 0 else _mat_dot_b, _xf(Vector3(dx, 0.04, dz)))
	_mm_flush(disco_dots_piv, dot_b)

	# Sweeping rave laser cones riding ahead of the camera
	var m_laser := CylinderMesh.new()
	m_laser.top_radius = 0.05; m_laser.bottom_radius = 1.20; m_laser.height = 24.0; m_laser.radial_segments = 10
	var lcols := [Color("ff2fa0"), Color("00f5ff"), Color("39ff14"), Color("ffe600"), Color("b026ff"), Color("00f5ff")]
	for li in 6:
		var piv := Node3D.new()
		world.add_child(piv)
		var lmat := _std_mat(Color(lcols[li].r, lcols[li].g, lcols[li].b, 0.20), 0.1, 0.0, lcols[li], 3.0, true)
		lmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		_add_mesh(piv, m_laser, lmat, Vector3(0.0, -12.0, 0.0))
		lasers.append({
			"pivot": piv, "mat": lmat, "base_col": lcols[li],
			"dx": -1.5 + float(li) * 6.0, "z": -6.8 if li % 2 == 0 else -9.8,
			"spd": 1.15 + float(li) * 0.22, "ph": float(li) * 1.15
		})

# ---------------------------------------------------------------- Hero 3D mount (hero3d.gd with runner anims)
func _build_hero() -> void:
	hero_pivot = Node3D.new(); hero_pivot.name = "HeroRunner"; world.add_child(hero_pivot)
	hero_pivot.scale = Vector3.ONE * 1.10
	var hs = load("res://scripts/hero3d.gd")
	if hs != null:
		var h = hs.new()
		add_child(h)
		if h.root != null and h.vp != null:
			h.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
			h.portrait_on = false
			h.back = false
			h.yaw = 0.0
			for nd in [h.root, h.rig_scene]:
				if nd != null and nd.get_parent() != null:
					nd.get_parent().remove_child(nd)
					hero_pivot.add_child(nd)
			hero_pivot.rotation.y = PI * 0.5   # faces +X (running left -> right)
			hero_h3d = h
			hero_h3d.mood("determined")
			hero_h3d.pose_runner(0.0, "run", 0.0, 0.0, 1.0)
	var sm := CylinderMesh.new(); sm.top_radius = 0.56; sm.bottom_radius = 0.56; sm.height = 0.02; sm.radial_segments = 14
	var smat := _std_mat(Color(0.0, 0.0, 0.0, 0.48), 1.0, 0.0, Color.BLACK, 0.0, true)
	hero_shadow = _add_mesh(world, sm, smat, Vector3(0.0, 0.035, 0.0))

# ---------------------------------------------------------------- Jake 3D mount (res://art/jake.glb)
func _find_first(n: Node, cls: String) -> Node:
	if n.is_class(cls): return n
	for c in n.get_children():
		var r := _find_first(c, cls)
		if r != null: return r
	return null

func _find_mesh_with_bs(n: Node, bs_name: String) -> MeshInstance3D:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.find_blend_shape_by_name(bs_name) >= 0:
			return mi
	for c in n.get_children():
		var r := _find_mesh_with_bs(c, bs_name)
		if r != null: return r
	return null

func _build_jake() -> void:
	jake_pivot = Node3D.new(); jake_pivot.name = "JakeRunner"; world.add_child(jake_pivot)
	jake_pivot.rotation.y = PI * 0.5    # glTF +Z forward -> faces +X (running left -> right!)
	jake_pivot.scale = Vector3.ONE * 1.18
	if ResourceLoader.exists(JAKE_GLB):
		var ps := load(JAKE_GLB) as PackedScene
		if ps:
			jake_model = ps.instantiate() as Node3D
			jake_pivot.add_child(jake_model)
			jake_ap = _find_first(jake_model, "AnimationPlayer") as AnimationPlayer
			jake_skel = _find_first(jake_model, "Skeleton3D") as Skeleton3D
			jake_head_mi = _find_mesh_with_bs(jake_model, "fat_face")
			if jake_head_mi:
				jake_fat_bs = jake_head_mi.find_blend_shape_by_name("fat_face")
			if jake_skel:
				for bn in ["belly", "spine_01", "spine_02", "spine_03", "pelvis", "pec_l", "pec_r", "glute_l", "glute_r", "prop_fanny_pack", "prop_phones", "coat_l_1", "coat_r_1"]:
					var idx := jake_skel.find_bone(bn)
					if idx >= 0:
						jake_bones[bn] = idx
						jake_rest_pos[bn] = jake_skel.get_bone_rest(idx).origin
			if jake_ap:
				jake_ap.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
				for nm in jake_ap.get_animation_list():
					var an := jake_ap.get_animation(nm)
					if an: an.loop_mode = Animation.LOOP_LINEAR
				_play_jake_clip("jake_run_eat")
	var sm := CylinderMesh.new(); sm.top_radius = 0.68; sm.bottom_radius = 0.68; sm.height = 0.02; sm.radial_segments = 14
	var smat := _std_mat(Color(0.0, 0.0, 0.0, 0.50), 1.0, 0.0, Color.BLACK, 0.0, true)
	jake_shadow = _add_mesh(world, sm, smat, Vector3(GAP_DISTS[0], 0.035, 0.0))

func _play_jake_clip(clip: String) -> void:
	if jake_ap == null or clip == jake_clip: return
	var want := clip
	if not jake_ap.has_animation(want):
		want = "chili_run" if jake_ap.has_animation("chili_run") else ""
	if want == "": return
	jake_clip = clip
	jake_ap.play(want, 0.14)

func _apply_jake_fatness(fat: float) -> void:
	if jake_skel == null or jake_exploded: return
	# Round, full beer-and-chili-dog belly expansion (0 -> hilarious balloon right before explosion!)
	var f := clampf(fat, 0.0, 1.38)
	var jiggle := sin(t * 14.0) * 0.05 * minf(1.0, f)
	if jake_bones.has("belly"):
		var bi: int = int(jake_bones["belly"])
		var b_rest: Vector3 = jake_rest_pos["belly"]
		# Rounder sphere-like proportions (local X=width, Y=forward projection, Z=height)
		var sx := 1.0 + 1.32 * f + jiggle * 0.4
		var sy := 1.0 + 1.48 * f + jiggle
		var sz := 1.0 + 1.22 * f - jiggle * 0.3
		jake_skel.set_bone_pose_scale(bi, Vector3(sx, sy, sz))
		jake_skel.set_bone_pose_position(bi, b_rest + Vector3(0.0, -0.04 * f, 0.17 * f))
	for bn in ["pec_l", "pec_r", "glute_l", "glute_r"]:
		if jake_bones.has(bn):
			var idx: int = int(jake_bones[bn])
			var sc := 1.0 + 0.58 * f
			jake_skel.set_bone_pose_scale(idx, Vector3(sc, sc, sc))
	# Keep fanny pack, phones, and coat flaps riding cleanly outside the round belly
	if jake_bones.has("prop_fanny_pack"):
		var fi: int = int(jake_bones["prop_fanny_pack"])
		var fp: Vector3 = jake_rest_pos["prop_fanny_pack"]
		jake_skel.set_bone_pose_position(fi, fp + Vector3(0.12 * f, -0.03 * f, 0.14 * f))
	if jake_bones.has("prop_phones"):
		var pi: int = int(jake_bones["prop_phones"])
		var pp: Vector3 = jake_rest_pos["prop_phones"]
		jake_skel.set_bone_pose_position(pi, pp + Vector3(0.0, 0.0, 0.08 * f))
	for side_n in [["coat_l_1", 1.0], ["coat_r_1", -1.0]]:
		var cn: String = String(side_n[0])
		var sx_s: float = float(side_n[1])
		if jake_bones.has(cn):
			var ci: int = int(jake_bones[cn])
			var cp: Vector3 = jake_rest_pos[cn]
			jake_skel.set_bone_pose_position(ci, cp + Vector3(sx_s * 0.10 * f, 0.0, 0.10 * f))
	# Head cheek puff / double chin blendshape
	if jake_head_mi and jake_fat_bs >= 0:
		jake_head_mi.set_blend_shape_value(jake_fat_bs, clampf(f * 1.15, 0.0, 1.35))
	if jake_shadow:
		var ss_r := 1.0 + 0.52 * minf(1.25, f)
		jake_shadow.scale = Vector3(ss_r, 1.0, ss_r)

# ---------------------------------------------------------------- Telegraph laser, muzzle flash, explosion FX
func _build_telegraph_and_fx() -> void:
	telegraph_mat = _std_mat(Color(1.0, 0.12, 0.18, 0.62), 0.1, 0.0, Color("ff1e3c"), 4.2, true)
	telegraph_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	var bm := BoxMesh.new(); bm.size = Vector3(1.0, 0.09, 0.16)
	telegraph_beam = _add_mesh(fx_root, bm, telegraph_mat, Vector3.ZERO)
	telegraph_beam.visible = false

	var rm := TorusMesh.new(); rm.inner_radius = 0.52; rm.outer_radius = 0.76; rm.rings = 16; rm.ring_segments = 8
	telegraph_ring = _add_mesh(fx_root, rm, telegraph_mat, Vector3.ZERO, Vector3(0.0, 0.0, 90.0))
	telegraph_ring.visible = false

	var mm := SphereMesh.new(); mm.radius = 0.30; mm.height = 0.60; mm.radial_segments = 10; mm.rings = 6
	var mmat := _std_mat(Color("ffee55"), 0.1, 0.0, Color("ffaa00"), 5.2)
	muzzle_flash = _add_mesh(fx_root, mm, mmat)
	muzzle_flash.visible = false

	exp_flash_mat = _std_mat(Color(1.0, 0.45, 0.15, 0.0), 0.1, 0.0, Color("ff5500"), 6.5, true)
	exp_flash_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	var em := SphereMesh.new(); em.radius = 1.0; em.height = 2.0; em.radial_segments = 14; em.rings = 10
	exp_flash_sph = _add_mesh(fx_root, em, exp_flash_mat)
	exp_flash_sph.visible = false

	var sp_m := CylinderMesh.new(); sp_m.top_radius = 1.8; sp_m.bottom_radius = 1.8; sp_m.height = 0.025; sp_m.radial_segments = 18
	var sp_mat := _std_mat(Color(0.62, 0.08, 0.10, 0.82), 0.18, 0.05, Color("4a060a"), 0.35, true)
	splat_decal = _add_mesh(fx_root, sp_m, sp_mat)
	splat_decal.visible = false

# ---------------------------------------------------------------- Obstacle & Booster spawning
func _lane_to_z(li: int) -> float:
	return (float(li) - 1.0) * LANE_W

func _spawn_obstacle(wx: float, li: int, kind: String) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 0.0, _lane_to_z(li))
	obs_root.add_child(nd)
	var pulse_nodes: Array = []

	if kind == "low":
		# Jungle Bass-Log Barrier (JUMP OVER!) — mossy jungle timber wrapped with glowing yellow hazard coils
		var log_m := CylinderMesh.new(); log_m.top_radius = 0.36; log_m.bottom_radius = 0.36; log_m.height = 1.72; log_m.radial_segments = 10
		_add_mesh(nd, log_m, _mat_low, Vector3(0.0, 0.40, 0.0), Vector3(90.0, 0.0, 0.0))
		var coil_m := TorusMesh.new(); coil_m.inner_radius = 0.35; coil_m.outer_radius = 0.42; coil_m.rings = 12; coil_m.ring_segments = 6
		for cz in [-0.52, 0.0, 0.52]:
			var c_mi := _add_mesh(nd, coil_m, _mat_low_stripe, Vector3(0.0, 0.40, float(cz)), Vector3(90.0, 0.0, 0.0))
			pulse_nodes.append(c_mi)
		var cap_m := BoxMesh.new(); cap_m.size = Vector3(0.32, 0.82, 0.24)
		var dark := _std_mat(Color("1c1226"), 0.5, 0.3)
		_add_mesh(nd, cap_m, dark, Vector3(0.0, 0.41, -0.86))
		_add_mesh(nd, cap_m, dark, Vector3(0.0, 0.41, 0.86))
	elif kind == "high":
		# Overhead Disco Laser-Vine Gate (SLIDE UNDER!) — bamboo neon posts + twin hot-pink laser bars + glowing hanging jungle vines
		var post_m := CylinderMesh.new(); post_m.top_radius = 0.09; post_m.bottom_radius = 0.12; post_m.height = 2.85; post_m.radial_segments = 8
		var dark := _std_mat(Color("1c102e"), 0.45, 0.35)
		_add_mesh(nd, post_m, dark, Vector3(0.0, 1.42, -0.92))
		_add_mesh(nd, post_m, dark, Vector3(0.0, 1.42, 0.92))
		var top_m := BoxMesh.new(); top_m.size = Vector3(0.32, 0.48, 1.98)
		_add_mesh(nd, top_m, dark, Vector3(0.0, 2.38, 0.0))
		var beam_m := CylinderMesh.new(); beam_m.top_radius = 0.075; beam_m.bottom_radius = 0.075; beam_m.height = 1.84; beam_m.radial_segments = 8
		var b1 := _add_mesh(nd, beam_m, _mat_high, Vector3(0.0, 1.24, 0.0), Vector3(90.0, 0.0, 0.0))
		var b2 := _add_mesh(nd, beam_m, _mat_vine_glow, Vector3(0.0, 1.72, 0.0), Vector3(90.0, 0.0, 0.0))
		pulse_nodes.append(b1); pulse_nodes.append(b2)
		# Draped neon jungle leaves along top crossbar
		var leaf_m := BoxMesh.new(); leaf_m.size = Vector3(0.24, 0.55, 0.28)
		for lz in [-0.65, -0.22, 0.22, 0.65]:
			_add_mesh(nd, leaf_m, _mat_palm_glow, Vector3(0.0, 2.02, float(lz)), Vector3(0.0, 0.0, 12.0))
	else:
		# Full-Height Mayan Disco Bass-Tower Totem (SWITCH LANES!) — dark obsidian tower + pulsing cyan speakers + magenta danger trim
		var body_m := BoxMesh.new(); body_m.size = Vector3(0.92, 2.65, 1.54)
		_add_mesh(nd, body_m, _mat_full_body, Vector3(0.0, 1.32, 0.0))
		var spk_m := CylinderMesh.new(); spk_m.top_radius = 0.40; spk_m.bottom_radius = 0.40; spk_m.height = 0.14; spk_m.radial_segments = 12
		var s1 := _add_mesh(nd, spk_m, _mat_full_spk, Vector3(-0.46, 0.78, 0.0), Vector3(0.0, 0.0, 90.0))
		var s2 := _add_mesh(nd, spk_m, _mat_full_spk, Vector3(-0.46, 1.86, 0.0), Vector3(0.0, 0.0, 90.0))
		pulse_nodes.append(s1); pulse_nodes.append(s2)
		# Bright neon warning border bars on front edges so full-block pillars pop instantly
		var edge_m := BoxMesh.new(); edge_m.size = Vector3(0.12, 2.68, 0.12)
		_add_mesh(nd, edge_m, _mat_full_warn, Vector3(-0.46, 1.34, -0.74))
		_add_mesh(nd, edge_m, _mat_full_warn, Vector3(-0.46, 1.34, 0.74))
		var crown_m := BoxMesh.new(); crown_m.size = Vector3(1.06, 0.18, 1.66)
		_add_mesh(nd, crown_m, _mat_full_warn, Vector3(0.0, 2.70, 0.0))

	obstacles.append({"node": nd, "kind": kind, "x": wx, "lane": li, "hit": false, "passed": false, "pulse": pulse_nodes})

func _spawn_booster(wx: float, li: int) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 0.0, _lane_to_z(li))
	obs_root.add_child(nd)
	var pad_m := CylinderMesh.new(); pad_m.top_radius = 0.76; pad_m.bottom_radius = 0.82; pad_m.height = 0.06; pad_m.radial_segments = 14
	var pad_mat := _std_mat(Color("39ff14"), 0.15, 0.2, Color("39ff14"), 2.9)
	_add_mesh(nd, pad_m, pad_mat, Vector3(0.0, 0.04, 0.0))
	var spin := Node3D.new(); spin.position = Vector3(0.0, 0.96, 0.0); nd.add_child(spin)
	var dia_m := BoxMesh.new(); dia_m.size = Vector3(0.52, 0.52, 0.52)
	_add_mesh(spin, dia_m, _mat_boost, Vector3.ZERO, Vector3(45.0, 45.0, 0.0))
	var halo_m := TorusMesh.new(); halo_m.inner_radius = 0.56; halo_m.outer_radius = 0.68; halo_m.rings = 14; halo_m.ring_segments = 6
	_add_mesh(spin, halo_m, pad_mat, Vector3.ZERO, Vector3(90.0, 0.0, 0.0))
	boosters.append({"node": nd, "x": wx, "lane": li, "taken": false, "spin": spin})

func _schedule_spawns() -> void:
	if t >= SWELL_T - 2.6: return
	var lookahead := world_x + 56.0
	while _next_obs_x < lookahead:
		var est_t := t + (_next_obs_x - world_x) / RUN_SPD
		if est_t > SWELL_T - 2.2:
			_next_obs_x += 999.0
			break
		if est_t >= 84.3 and est_t <= 86.8:
			_next_obs_x += 12.0
			continue
		# Medium-hard beat-paced spacing scaled by song section (always fair & clearable!)
		var spacing := 14.8
		var hard := false
		if est_t < 7.5:
			spacing = 17.5
		elif est_t < 37.0:
			spacing = 14.2
		elif est_t < 52.5:
			spacing = 13.0; hard = true
		elif est_t < 67.5:
			spacing = 11.8; hard = true
		elif est_t < 84.5:
			spacing = 14.8
		elif est_t < 93.75:
			spacing = 12.6; hard = true
		else:
			spacing = 11.2; hard = true

		var pat := _pattern_idx % 8
		_pattern_idx += 1
		var open_l := _rng.randi_range(0, 2)
		if pat == 0:
			for li in 3:
				if li != open_l: _spawn_obstacle(_next_obs_x, li, "low")
		elif pat == 1:
			for li in 3:
				if li != open_l: _spawn_obstacle(_next_obs_x, li, "high")
		elif pat == 2:
			for li in 3:
				if li != open_l: _spawn_obstacle(_next_obs_x, li, "full")
		elif pat == 3:
			for li in 3: _spawn_obstacle(_next_obs_x, li, "low")
		elif pat == 4:
			for li in 3: _spawn_obstacle(_next_obs_x, li, "high")
		elif pat == 5:
			var kinds := ["full", "low", "high"]
			var shift := _rng.randi_range(0, 2)
			for li in 3:
				_spawn_obstacle(_next_obs_x, li, kinds[(li + shift) % 3])
		elif pat == 6 and hard:
			# Fair medium-hard stagger: 10.6 m (~0.68 s) between totem wall and follow-up jump/slide
			for li in 3:
				if li != open_l: _spawn_obstacle(_next_obs_x, li, "full")
			_spawn_obstacle(_next_obs_x + 10.6, open_l, "low" if _rng.randi_range(0, 1) == 0 else "high")
			spacing += 9.8
		else:
			var l1 := _rng.randi_range(0, 2)
			var l2 := (l1 + 1 + _rng.randi_range(0, 1)) % 3
			_spawn_obstacle(_next_obs_x, l1, "full")
			_spawn_obstacle(_next_obs_x, l2, "low" if _rng.randi_range(0, 1) == 0 else "high")

		# Sparse boosters (~every 14-18 s, 6-7 across the 2-minute song)
		if _next_obs_x >= _next_boost_x:
			_spawn_booster(_next_obs_x + spacing * 0.48, open_l)
			_next_boost_x = _next_obs_x + _rng.randf_range(220.0, 275.0)

		_next_obs_x += spacing

# ---------------------------------------------------------------- Jake obstacle dodging, shooting & explosion
func _jake_avoid_obstacles() -> void:
	if t >= SWELL_T - 1.5 or jake_shoot_state == "aim": return
	var jx := world_x + gap_dist
	for ob in obstacles:
		var dx := float(ob["x"]) - jx
		if dx > 0.2 and dx < 5.5 and int(ob["lane"]) == jake_lane:
			var k := String(ob["kind"])
			if k == "low" and jake_hop_t <= 0.0:
				jake_hop_t = 0.52
				return
			# Otherwise weave cleanly into an unobstructed lane!
			for cand in [1, 0, 2]:
				if cand == jake_lane: continue
				var blocked := false
				for ob2 in obstacles:
					if int(ob2["lane"]) == cand and absf(float(ob2["x"]) - float(ob["x"])) < 3.5:
						blocked = true; break
				if not blocked:
					jake_lane = cand
					jake_lane_cd = 1.2
					return

func _spawn_bullet(wx: float, li: int) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 1.08, _lane_to_z(li))
	fx_root.add_child(nd)
	var core := SphereMesh.new(); core.radius = 0.25; core.height = 0.50; core.radial_segments = 10; core.rings = 6
	_add_mesh(nd, core, _mat_bullet)
	var tail := CylinderMesh.new(); tail.top_radius = 0.19; tail.bottom_radius = 0.02; tail.height = 1.25; tail.radial_segments = 8
	_add_mesh(nd, tail, _mat_boost, Vector3(0.66, 0.0, 0.0), Vector3(0.0, 0.0, 90.0))
	bullets.append({"node": nd, "x": wx, "lane": li, "vx": -19.5, "hit": false})
	if sfx_shot_p: sfx_shot_p.play()

func _spawn_eating_crumbs() -> void:
	var jx := world_x + gap_dist
	var mouth := Vector3(jx + 0.32, 1.62 + jake_y, jake_z - 0.08)
	for i in 2:
		var mt: Material = _mat_crumb_chili if i == 0 else _mat_crumb_must
		var nd := _add_mesh(fx_root, _mesh_crumb, mt, mouth + Vector3(_rng.randf_range(-0.08, 0.08), _rng.randf_range(-0.06, 0.06), _rng.randf_range(-0.08, 0.08)), Vector3.ZERO, Vector3.ONE * _rng.randf_range(0.65, 1.15))
		var v := Vector3(RUN_SPD * 0.25 - _rng.randf_range(1.5, 4.2), _rng.randf_range(1.2, 3.2), _rng.randf_range(-1.6, 1.6))
		sparks.append({"node": nd, "vel": v, "life": 0.52, "max_life": 0.52})

func _trigger_jake_explosion() -> void:
	if jake_exploded: return
	jake_exploded = true
	explode_t = 0.0
	if jake_model: jake_model.visible = false
	if jake_shadow: jake_shadow.visible = false
	if telegraph_beam: telegraph_beam.visible = false
	if telegraph_ring: telegraph_ring.visible = false
	if muzzle_flash: muzzle_flash.visible = false
	if sfx_boom_p: sfx_boom_p.play()
	if m: m.shake = maxf(m.shake, 0.55)

	var origin := Vector3(world_x + gap_dist, 1.32, jake_z)
	if exp_flash_sph:
		exp_flash_sph.visible = true
		exp_flash_sph.position = origin
		exp_flash_sph.scale = Vector3.ONE * 0.45
	if splat_decal:
		splat_decal.visible = true
		splat_decal.position = Vector3(origin.x, 0.04, origin.z)
		splat_decal.scale = Vector3(0.2, 1.0, 0.2)

	# 3D guts, sausage intestines, chili chunks, mustard blobs, bun halves, flying phones/console & disco confetti!
	var mat_gut := _std_mat(Color("b80f28"), 0.16, 0.05, Color("660010"), 0.38)
	var mat_intest := _std_mat(Color("eb6078"), 0.20, 0.0, Color("551020"), 0.22)
	var mat_chili := _std_mat(Color("7a2410"), 0.30, 0.0, Color("380d02"), 0.22)
	var mat_mustard := _std_mat(Color("ffd000"), 0.22, 0.0, Color("ffaa00"), 0.72)
	var mat_bun := _std_mat(Color("d69850"), 0.70, 0.0)
	var mat_conf_a := _std_mat(Color("00f5ff"), 0.2, 0.3, Color("00f5ff"), 2.5)
	var mat_conf_b := _std_mat(Color("ff2fa0"), 0.2, 0.3, Color("ff2fa0"), 2.5)

	var m_chunk := SphereMesh.new(); m_chunk.radius = 0.20; m_chunk.height = 0.38; m_chunk.radial_segments = 8; m_chunk.rings = 5
	var m_link := CapsuleMesh.new(); m_link.radius = 0.095; m_link.height = 0.58; m_link.radial_segments = 8; m_link.rings = 4
	var m_splat := BoxMesh.new(); m_splat.size = Vector3(0.26, 0.14, 0.22)

	var g_mats := [mat_gut, mat_intest, mat_chili, mat_mustard, mat_bun, mat_conf_a, mat_conf_b]
	for i in 84:
		var kind_i := i % 7
		var mesh_i: Mesh = m_link if (kind_i == 1 or kind_i == 4) else (m_splat if kind_i >= 5 else m_chunk)
		var sc := _rng.randf_range(0.65, 1.55)
		var node := _add_mesh(fx_root, mesh_i, g_mats[kind_i], origin + Vector3(_rng.randf_range(-0.4, 0.4), _rng.randf_range(-0.3, 0.5), _rng.randf_range(-0.4, 0.4)), Vector3(_rng.randf_range(0, 360), _rng.randf_range(0, 360), 0.0), Vector3.ONE * sc)
		var ang := _rng.randf_range(0.0, TAU)
		var spd := _rng.randf_range(3.5, 13.5)
		var vx := cos(ang) * spd + RUN_SPD * 0.40 + _rng.randf_range(-4.8, 3.2)
		var vy := _rng.randf_range(3.6, 12.5)
		var vz := sin(ang) * spd * 0.85
		guts.append({
			"node": node, "vel": Vector3(vx, vy, vz),
			"rot_vel": Vector3(_rng.randf_range(-10, 10), _rng.randf_range(-10, 10), _rng.randf_range(-10, 10)),
			"radius": 0.12 * sc, "landed": false
		})

func _spawn_spark_burst(pos: Vector3, col: Color, count: int = 12) -> void:
	var mt := _std_mat(col, 0.2, 0.0, col, 3.2)
	for i in count:
		var nd := _add_mesh(fx_root, _mesh_spark, mt, pos)
		var v := Vector3(_rng.randf_range(-4.0, 5.0), _rng.randf_range(2.0, 7.0), _rng.randf_range(-4.0, 4.0))
		sparks.append({"node": nd, "vel": v, "life": 0.45, "max_life": 0.45})

# ---------------------------------------------------------------- Controls (Touch swipes + Keyboard)
func _try_lane(delta: int) -> void:
	if finished or jake_exploded: return
	var nl := clampi(lane + delta, 0, 2)
	if nl != lane:
		lane = nl

func _try_jump() -> void:
	if finished or jake_exploded: return
	if jump_t <= 0.0:
		jump_t = JUMP_DUR
		slide_t = 0.0

func _try_slide() -> void:
	if finished or jake_exploded: return
	if slide_t <= 0.0:
		slide_t = SLIDE_DUR
		if jump_t > 0.0:
			jump_t = 0.0
			hero_y = 0.0

func _input(e: InputEvent) -> void:
	if finished or _frozen or m == null or m.paused or m.state != m.S.PLAY: return
	if e is InputEventKey and e.pressed and not e.echo:
		var kc: int = (e as InputEventKey).keycode
		if kc in [KEY_LEFT, KEY_A]: _try_lane(-1)
		elif kc in [KEY_RIGHT, KEY_D]: _try_lane(1)
		elif kc in [KEY_UP, KEY_W, KEY_SPACE]: _try_jump()
		elif kc in [KEY_DOWN, KEY_S, KEY_CTRL]: _try_slide()
	elif e is InputEventScreenDrag and _swipe_id >= 0 and (e as InputEventScreenDrag).index == _swipe_id and not _swipe_fired:
		var pos: Vector2 = m._to_field((e as InputEventScreenDrag).position)
		var d: Vector2 = pos - _swipe_start
		if d.length() >= 22.0:
			_swipe_fired = true
			if absf(d.x) > absf(d.y):
				_try_lane(-1 if d.x < 0.0 else 1)
			else:
				if d.y < 0.0: _try_jump()
				else: _try_slide()

func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	if finished or m == null or m.paused: return false
	if e is InputEventScreenTouch:
		var te := e as InputEventScreenTouch
		if te.pressed and pos.x > m._right() - 54.0 and pos.y < 46.0:
			return false
		if te.pressed:
			if _swipe_id == -1:
				_swipe_id = te.index
				_swipe_start = pos
				_swipe_fired = false
			return true
		else:
			if te.index == _swipe_id:
				_swipe_id = -1
				_swipe_fired = false
			return true
	return false

func tap(_pos: Vector2) -> bool:
	return false

func look_by(_rel: Vector2) -> void:
	pass

# ---------------------------------------------------------------- Main tick
func tick(dt: float) -> void:
	if finished or _frozen: return
	var dtc := clampf(dt, 0.001, 0.05)

	var noclock: bool = has_meta("noclock") and bool(get_meta("noclock"))
	if not noclock and _song_started and song_p and song_p.playing:
		var sp := song_p.get_playback_position() + AudioServer.get_time_since_last_mix()
		if sp > t - 0.15 and sp < SONG_LEN + 0.5:
			t = maxf(t, sp)
		else:
			t += dtc
	else:
		t += dtc

	beat_f = maxf(0.0, (t - BEAT_PHASE) / BEAT)
	var beat_pulse := pow(1.0 - fposmod(beat_f, 1.0), 3.0)

	var spd := RUN_SPD * (1.16 if boost_t > 0.0 else (0.76 if stumble_t > 0.0 else 1.0))
	if jake_exploded:
		spd = lerpf(RUN_SPD * 0.45, 0.0, clampf(explode_t / 1.4, 0.0, 1.0))
	world_x += spd * dtc

	var target_z := _lane_to_z(lane)
	var prev_z := lane_z
	lane_z = lerpf(lane_z, target_z, 1.0 - exp(-18.0 * dtc))
	lane_vel = clampf((lane_z - prev_z) / maxf(dtc, 0.001) / 14.0, -1.0, 1.0)

	if jump_t > 0.0:
		jump_t = maxf(0.0, jump_t - dtc)
		var u := 1.0 - jump_t / JUMP_DUR
		hero_y = sin(u * PI) * JUMP_H
	else:
		hero_y = 0.0
	if slide_t > 0.0: slide_t = maxf(0.0, slide_t - dtc)
	if stumble_t > 0.0: stumble_t = maxf(0.0, stumble_t - dtc)
	if invuln_t > 0.0: invuln_t = maxf(0.0, invuln_t - dtc)
	if boost_t > 0.0: boost_t = maxf(0.0, boost_t - dtc)
	if hit_flash > 0.0: hit_flash = maxf(0.0, hit_flash - dtc * 2.2)
	if boost_flash > 0.0: boost_flash = maxf(0.0, boost_flash - dtc * 2.4)

	var tgt_gap: float = float(GAP_DISTS[clampi(gap_step, 0, 3)])
	gap_dist = lerpf(gap_dist, tgt_gap, 1.0 - exp(-5.4 * dtc))

	run_phase += dtc * (14.2 if boost_t > 0.0 else (11.8 if not jake_exploded else 5.5))
	# Neon footstep & boost trail sparks behind the Hero's boots!
	_step_cd -= dtc
	if _step_cd <= 0.0 and hero_y <= 0.05 and not jake_exploded:
		_step_cd = 0.09 if boost_t > 0.0 else 0.24
		var sc := Color("ffe600") if boost_t > 0.0 else Color("00f5ff")
		var nd := _add_mesh(fx_root, _mesh_spark, _std_mat(sc, 0.15, 0.0, sc, 3.0), Vector3(world_x - 0.35, 0.14, lane_z + _rng.randf_range(-0.22, 0.22)), Vector3.ZERO, Vector3.ONE * (0.9 if boost_t > 0.0 else 0.55))
		sparks.append({"node": nd, "vel": Vector3(RUN_SPD * 0.25, _rng.randf_range(0.8, 2.0), _rng.randf_range(-0.6, 0.6)), "life": 0.26, "max_life": 0.26})

	var h_act := "run"
	var h_at := 0.0
	if jake_exploded:
		h_act = "celebrate"; h_at = clampf(explode_t * 0.5, 0.0, 1.0)
	elif stumble_t > 0.0:
		h_act = "stumble"; h_at = 1.0 - stumble_t / STUMBLE_DUR
	elif jump_t > 0.0:
		h_act = "jump"; h_at = 1.0 - jump_t / JUMP_DUR
	elif slide_t > 0.0:
		h_act = "slide"; h_at = 1.0 - slide_t / SLIDE_DUR
	elif boost_t > 0.0:
		h_act = "boost"; h_at = 1.0 - boost_t / BOOST_DUR
	if hero_pivot:
		hero_pivot.position = Vector3(world_x, hero_y, lane_z)
	if hero_shadow:
		hero_shadow.position = Vector3(world_x, 0.035, lane_z)
		var hs_k := clampf(1.0 - hero_y * 0.25, 0.45, 1.0)
		hero_shadow.scale = Vector3(hs_k, 1.0, hs_k)
	if hero_h3d:
		if stumble_t > 0.0: hero_h3d.mood("pain")
		elif jake_exploded or boost_t > 0.0: hero_h3d.mood("grin")
		elif gap_step >= 2: hero_h3d.mood("worried")
		else: hero_h3d.mood("determined")
		hero_h3d.pose_runner(run_phase, h_act, h_at, lane_vel, 1.15 if boost_t > 0.0 else 1.0)

	_schedule_spawns()
	_tick_jake(dtc, beat_pulse)
	_tick_environment(dtc, beat_pulse)
	_tick_entities(dtc, beat_pulse)
	_tick_camera(dtc, beat_pulse)

	if t >= SONG_LEN and not finished:
		finished = true
		score += 500 + (2 - clampi(gap_step, 0, 2)) * 250
		if m:
			m.hp = 100.0 if gap_step == 0 else (60.0 if gap_step == 1 else 30.0)
			m.score = score
			m._finish(true)

func _tick_jake(dt: float, beat_pulse: float) -> void:
	if jake_exploded:
		explode_t += dt
		if exp_flash_sph and exp_flash_sph.visible:
			var sc := 0.5 + explode_t * 14.5
			exp_flash_sph.scale = Vector3.ONE * sc
			exp_flash_mat.albedo_color.a = maxf(0.0, 0.88 * (1.0 - explode_t * 2.6))
			if exp_flash_mat.albedo_color.a <= 0.01:
				exp_flash_sph.visible = false
		if splat_decal and splat_decal.visible:
			var sp_s := lerpf(0.2, 1.65, clampf(explode_t * 2.4, 0.0, 1.0))
			splat_decal.scale = Vector3(sp_s, 1.0, sp_s)
		return

	if t >= EXPLODE_T:
		_trigger_jake_explosion()
		return

	var base_fat := pow(clampf(t / SWELL_T, 0.0, 1.0), 1.05)
	var pre_pop := smoothstep(SWELL_T, EXPLODE_T, t) * 0.36
	jake_fat = base_fat + pre_pop + 0.025 * beat_pulse * base_fat

	# Jake smartly avoids obstacles & hops low barriers so he never clips through totems!
	_jake_avoid_obstacles()
	if t >= SWELL_T - 1.5:
		jake_lane = 1
	else:
		jake_lane_cd -= dt
		if jake_lane_cd <= 0.0 and jake_shoot_state == "idle":
			jake_lane = _rng.randi_range(0, 2)
			jake_lane_cd = _rng.randf_range(2.2, 3.8)
	jake_z = lerpf(jake_z, _lane_to_z(jake_lane), 1.0 - exp(-9.5 * dt))
	if jake_hop_t > 0.0:
		jake_hop_t = maxf(0.0, jake_hop_t - dt)
		jake_y = sin((1.0 - jake_hop_t / 0.52) * PI) * 1.35
	else:
		jake_y = 0.0

	# Flying chili & mustard crumbs as Jake munches non-stop!
	if jake_shoot_state == "idle":
		_crumb_cd -= dt
		if _crumb_cd <= 0.0:
			_crumb_cd = 0.14 if t >= SWELL_T else 0.24
			_spawn_eating_crumbs()

	var can_shoot := (t >= 11.0 and t < 83.5) or (t >= 90.0 and t < 112.5)
	if jake_shoot_state == "idle":
		if telegraph_beam: telegraph_beam.visible = false
		if telegraph_ring: telegraph_ring.visible = false
		if muzzle_flash: muzzle_flash.visible = false
		if t >= SWELL_T:
			_play_jake_clip("jake_swell")
		else:
			_play_jake_clip("jake_run_eat")
		if can_shoot:
			jake_shoot_cd -= dt
			if jake_shoot_cd <= 0.0:
				jake_shoot_state = "aim"
				jake_shoot_t = 0.0
				jake_shoot_lane = lane
				jake_lane = lane
				_play_jake_clip("jake_shoot")
	elif jake_shoot_state == "aim":
		jake_shoot_t += dt
		var jx := world_x + gap_dist
		var beam_len := maxf(2.0, gap_dist + 4.0)
		var lz := _lane_to_z(jake_shoot_lane)
		if telegraph_beam:
			telegraph_beam.visible = true
			telegraph_beam.position = Vector3(jx - beam_len * 0.5, 1.08, lz)
			telegraph_beam.scale = Vector3(beam_len, 1.0, 1.0)
			var blink_on := sin(jake_shoot_t * 36.0) > -0.25
			telegraph_mat.albedo_color.a = 0.75 if blink_on else 0.28
		if telegraph_ring:
			telegraph_ring.visible = true
			telegraph_ring.position = Vector3(world_x + 0.35, 1.08, lz)
			var rs := lerpf(1.35, 0.72, clampf(jake_shoot_t / 0.88, 0.0, 1.0))
			telegraph_ring.scale = Vector3(rs, rs, rs)
		if jake_shoot_t >= 0.88:
			jake_shoot_state = "fire"
			jake_shoot_t = 0.0
			_spawn_bullet(jx - 0.55, jake_shoot_lane)
			if telegraph_beam: telegraph_beam.visible = false
			if telegraph_ring: telegraph_ring.visible = false
			if muzzle_flash:
				muzzle_flash.visible = true
				muzzle_flash.position = Vector3(jx - 0.55, 1.38, jake_z + 0.38)
	elif jake_shoot_state == "fire":
		jake_shoot_t += dt
		if muzzle_flash:
			muzzle_flash.position = Vector3(world_x + gap_dist - 0.55, 1.38, jake_z + 0.38)
			muzzle_flash.visible = jake_shoot_t < 0.14
		if jake_shoot_t >= 0.62:
			jake_shoot_state = "idle"
			if t >= 93.75: jake_shoot_cd = _rng.randf_range(4.5, 6.4)
			elif t >= 67.5 and t < 85.0: jake_shoot_cd = _rng.randf_range(8.5, 11.0)
			else: jake_shoot_cd = _rng.randf_range(6.2, 8.4)

	var jx_pos := world_x + gap_dist
	if jake_pivot:
		var waddle_roll := sin(t * 7.8) * (0.04 + 0.11 * minf(1.0, jake_fat))
		var swell_vib := Vector3(_rng.randf_range(-0.07, 0.07), _rng.randf_range(-0.05, 0.05), _rng.randf_range(-0.07, 0.07)) if t >= SWELL_T else Vector3.ZERO
		jake_pivot.position = Vector3(jx_pos, jake_y, jake_z) + swell_vib
		jake_pivot.rotation = Vector3(0.0, PI * 0.5, waddle_roll)
	if jake_shadow:
		jake_shadow.position = Vector3(jx_pos, 0.035, jake_z)

	if jake_ap:
		var spd_anim := 1.15 - 0.18 * minf(1.0, jake_fat)
		if t >= SWELL_T: spd_anim = 1.45
		jake_ap.speed_scale = 1.0
		jake_ap.advance(dt * spd_anim)
	_apply_jake_fatness(jake_fat)

func _tick_environment(dt: float, beat_pulse: float) -> void:
	var min_x := world_x - CHUNK_LEN * 1.6
	var max_cx := -1e9
	for ch in chunks:
		var r: Node3D = ch["root"]
		if r.position.x > max_cx: max_cx = r.position.x
	var is_blackout := t >= 84.8 and t < 86.25
	for ch in chunks:
		var r: Node3D = ch["root"]
		if r.position.x < min_x:
			max_cx += CHUNK_LEN
			r.position.x = max_cx
		var eq_mm: MultiMesh = ch["eq_mm"]
		for bi in 8:
			var bx := -CHUNK_LEN * 0.5 + 1.0 + float(bi) * 2.0
			var h := 0.14 if is_blackout else (0.35 + (1.85 * beat_pulse + 0.55) * (0.5 + 0.5 * sin(t * 6.5 + float(bi) * 0.9)))
			eq_mm.set_instance_transform(bi, Transform3D(Basis.IDENTITY.scaled(Vector3(1.0, h, 1.0)), Vector3(bx, h * 0.5, -3.55)))
		if ch["ball"] != null:
			(ch["ball"] as Node3D).rotation.y += dt * 1.65
		for vn in ch["vines"]:
			(vn as Node3D).rotation.z = sin(t * 3.4 + (vn as Node3D).position.z) * 0.10

	# Sweeping disco-ball light dots on the runway!
	if disco_dots_piv:
		disco_dots_piv.position = Vector3(world_x + 3.0, 0.0, 0.0)
		disco_dots_piv.rotation.y = t * 0.85
		disco_dots_piv.visible = not is_blackout

	var col_a := Color("ff2fa0")
	var col_b := Color("00f5ff")
	var col_eq := Color("39ff14")
	var amb_e := 0.82
	var sun_e := 1.45
	var laser_a := 0.22
	var fog_col := Color("240844")

	if t < 7.5:
		var k := clampf(t / 7.5, 0.25, 1.0)
		amb_e = lerpf(0.38, 0.82, k); sun_e = lerpf(0.75, 1.45, k); laser_a = 0.14 * k
	elif t >= 37.0 and t < 52.3:
		col_a = Color("ffd000"); col_b = Color("00c8ff"); col_eq = Color("ff44cc")
		fog_col = Color("0d1642"); laser_a = 0.26
	elif t >= 52.3 and t < 67.3:
		var hue := fposmod(t * 0.35, 1.0)
		col_a = Color.from_hsv(hue, 0.92, 1.0)
		col_b = Color.from_hsv(fposmod(hue + 0.38, 1.0), 0.92, 1.0)
		col_eq = Color.from_hsv(fposmod(hue + 0.68, 1.0), 0.92, 1.0)
		amb_e = 0.92 + 0.22 * beat_pulse; laser_a = 0.30
	elif t >= 67.3 and t < 84.8:
		col_a = Color("9b59ff"); col_b = Color("ffb833"); col_eq = Color("c084fc")
		fog_col = Color("160628"); amb_e = 0.50; sun_e = 0.92; laser_a = 0.13
	elif is_blackout:
		amb_e = 0.06; sun_e = 0.14; laser_a = 0.0; fog_col = Color("020106")
	elif t >= 86.25 and t < 93.75:
		var rk := clampf((t - 86.25) / 7.5, 0.0, 1.0)
		amb_e = lerpf(0.24, 1.02, rk); sun_e = lerpf(0.45, 1.55, rk)
		laser_a = lerpf(0.08, 0.32, rk) * (0.5 + 0.5 * sin(t * 24.0))
		col_a = Color("ff1e66"); col_b = Color("00ffff")
	elif t >= 93.75:
		var hue2 := fposmod(t * 0.55, 1.0)
		col_a = Color.from_hsv(hue2, 0.95, 1.0)
		col_b = Color.from_hsv(fposmod(hue2 + 0.45, 1.0), 0.95, 1.0)
		col_eq = Color("39ff14")
		amb_e = 0.96 + 0.28 * beat_pulse; sun_e = 1.55; laser_a = 0.34
		fog_col = Color("2a063d")

	var em_k := 0.08 if is_blackout else 1.0
	_mat_tile_a.emission = col_a; _mat_tile_a.emission_energy_multiplier = (0.42 + 0.68 * beat_pulse) * em_k
	_mat_tile_b.emission = col_b; _mat_tile_b.emission_energy_multiplier = (0.38 + 0.58 * beat_pulse) * em_k
	_mat_rail.emission = col_b; _mat_rail.emission_energy_multiplier = (1.9 + 1.4 * beat_pulse) * em_k
	_mat_eq.emission = col_eq; _mat_eq.emission_energy_multiplier = (1.6 + 1.5 * beat_pulse) * em_k
	_mat_dot_a.emission = col_b; _mat_dot_b.emission = col_a
	env.ambient_light_energy = amb_e
	env.fog_light_color = fog_col
	sun.light_energy = sun_e

	disco_spot.position = Vector3(world_x + 1.8, 7.6, 1.6)
	disco_spot.look_at(Vector3(world_x + 2.2, 0.7, lane_z))
	disco_spot.light_color = col_a
	disco_spot.light_energy = 0.4 if (t >= 84.8 and t < 86.25) else (3.8 + 2.2 * beat_pulse)

	jake_spot.position = Vector3(world_x + gap_dist - 1.0, 7.2, jake_z + 2.4)
	jake_spot.look_at(Vector3(world_x + gap_dist, 1.25, jake_z))
	jake_spot.light_energy = 5.8 if (t >= 84.8 and t < 86.25) else (4.6 + 1.5 * beat_pulse)
	jake_spot.light_color = Color("ff4422") if (t >= SWELL_T and not jake_exploded and sin(t * 26.0) > 0.0) else Color("fff4cc")

	for ls in lasers:
		var piv: Node3D = ls["pivot"]
		var lm: StandardMaterial3D = ls["mat"]
		var bc: Color = ls["base_col"]
		piv.position = Vector3(world_x + float(ls["dx"]), 11.2, float(ls["z"]))
		piv.rotation_degrees = Vector3(24.0 + 18.0 * sin(t * float(ls["spd"]) + float(ls["ph"])), 0.0, 26.0 * cos(t * float(ls["spd"]) * 0.8 + float(ls["ph"])))
		lm.albedo_color = Color(bc.r, bc.g, bc.b, laser_a * (0.7 + 0.5 * beat_pulse))

func _tick_entities(dt: float, beat_pulse: float) -> void:
	var keep_obs: Array = []
	for ob in obstacles:
		var nd: Node3D = ob["node"]
		var ox: float = float(ob["x"])
		var ol: int = int(ob["lane"])
		var kind: String = String(ob["kind"])
		# Subtle beat-pulse on speaker cones / neon coils
		var pns: Array = ob["pulse"]
		for pn in pns:
			var sc_p := 1.0 + 0.10 * beat_pulse
			(pn as Node3D).scale = Vector3(sc_p, sc_p, sc_p) if kind == "full" else Vector3(1.0, sc_p, 1.0)
		if not bool(ob["hit"]) and absf(ox - world_x) < 0.72 and absf(_lane_to_z(ol) - lane_z) < 0.78:
			var dodged_it := false
			if kind == "low" and hero_y > 0.58: dodged_it = true
			elif kind == "high" and slide_t > 0.0: dodged_it = true
			if not dodged_it:
				ob["hit"] = true
				_take_fail("obstacle")
		if not bool(ob["passed"]) and ox < world_x - 1.0:
			ob["passed"] = true
			if not bool(ob["hit"]):
				dodged += 1
				score += 25
		if ox < world_x - 16.0:
			nd.queue_free()
		else:
			keep_obs.append(ob)
	obstacles = keep_obs

	var keep_b: Array = []
	for b in boosters:
		var nd: Node3D = b["node"]
		var sp: Node3D = b["spin"]
		sp.rotation.y += dt * 3.8
		sp.position.y = 0.96 + 0.14 * sin(t * 5.0 + float(b["x"]))
		var bx: float = float(b["x"])
		var bl: int = int(b["lane"])
		if not bool(b["taken"]) and absf(bx - world_x) < 1.08 and absf(_lane_to_z(bl) - lane_z) < 0.96:
			b["taken"] = true
			nd.visible = false
			_take_booster()
		if bx < world_x - 14.0 or bool(b["taken"]):
			nd.queue_free()
		else:
			keep_b.append(b)
	boosters = keep_b

	var keep_bul: Array = []
	for bul in bullets:
		var nd: Node3D = bul["node"]
		bul["x"] = float(bul["x"]) + float(bul["vx"]) * dt
		var bx: float = float(bul["x"])
		var bl: int = int(bul["lane"])
		nd.position.x = bx
		nd.rotation.x += dt * 14.0
		if not bool(bul["hit"]) and absf(bx - world_x) < 0.85 and absf(_lane_to_z(bl) - lane_z) < 0.78:
			if hero_y < 0.85 and slide_t <= 0.0:
				bul["hit"] = true
				shots_taken += 1
				_take_fail("shot")
				nd.visible = false
		if bx < world_x - 12.0 or bool(bul["hit"]):
			nd.queue_free()
		else:
			keep_bul.append(bul)
	bullets = keep_bul

	for g in guts:
		if bool(g["landed"]): continue
		var nd: Node3D = g["node"]
		var vel: Vector3 = g["vel"]
		var rv: Vector3 = g["rot_vel"]
		var r: float = float(g["radius"])
		vel.y -= 24.0 * dt
		nd.position += vel * dt
		nd.rotation += rv * dt
		if nd.position.y <= r:
			nd.position.y = r
			if absf(vel.y) > 2.2:
				vel.y = -vel.y * 0.32
				vel.x *= 0.62
				vel.z *= 0.62
			else:
				g["landed"] = true
				nd.scale = Vector3(nd.scale.x * 1.48, nd.scale.y * 0.34, nd.scale.z * 1.48)
		g["vel"] = vel

	var keep_sp: Array = []
	for sp in sparks:
		sp["life"] = float(sp["life"]) - dt
		var nd: Node3D = sp["node"]
		var v: Vector3 = sp["vel"]
		var ml: float = float(sp.get("max_life", 0.45))
		v.y -= 18.0 * dt
		nd.position += v * dt
		nd.scale = Vector3.ONE * clampf(float(sp["life"]) / maxf(ml, 0.05), 0.05, 1.0)
		sp["vel"] = v
		if float(sp["life"]) <= 0.0:
			nd.queue_free()
		else:
			keep_sp.append(sp)
	sparks = keep_sp

func _take_fail(_src: String) -> void:
	if invuln_t > 0.0 or finished or jake_exploded: return
	var god: bool = (m and m.cheat) or (has_meta("god") and bool(get_meta("god")))
	hits_taken += 1
	stumble_t = STUMBLE_DUR
	invuln_t = INVULN_DUR
	hit_flash = 0.85
	if m: m.shake = maxf(m.shake, 0.28)
	if sfx_hit_p: sfx_hit_p.play()
	_spawn_spark_burst(Vector3(world_x, hero_y + 1.0, lane_z), Color("ff3b30"), 14)
	if not god:
		gap_step += 1
		if gap_step >= 3:
			finished = true
			if m:
				m.hp = 0.0
				m.score = score
				m._finish(false)

func _take_booster() -> void:
	boosts_got += 1
	boost_t = BOOST_DUR
	boost_flash = 0.75
	score += 100
	if gap_step > 0:
		gap_step -= 1
	if sfx_boost_p: sfx_boost_p.play()
	_spawn_spark_burst(Vector3(world_x + 0.5, hero_y + 0.9, lane_z), Color("ffe600"), 16)

func _tick_camera(_dt: float, beat_pulse: float) -> void:
	if cam == null: return
	# Tighter, heroic 3/4 side-view camera! Hero left-mid, Jake prominent right-mid, all 3 lanes & obstacles super clear!
	var extra_pull := float(gap_step) * 0.72
	var cam_x := world_x - 1.55 - extra_pull * 0.30
	var cam_y := 3.15 + extra_pull * 0.22 + 0.04 * beat_pulse
	var cam_z := 6.75 + extra_pull * 0.62
	var look_x := world_x + 3.45 + extra_pull * 0.48
	var look_y := 1.25
	var look_z := -0.30 + lane_z * 0.22
	if t >= SWELL_T:
		var fk := smoothstep(SWELL_T, EXPLODE_T, t)
		cam_x = lerpf(cam_x, world_x + gap_dist * 0.35 - 2.0, fk * 0.55)
		cam_z = lerpf(cam_z, 5.85, fk * 0.45)
		look_x = lerpf(look_x, world_x + gap_dist * 0.85, fk * 0.65)
	cam.position = Vector3(cam_x, cam_y, cam_z)
	cam.look_at(Vector3(look_x, look_y, look_z), Vector3.UP)

# ---------------------------------------------------------------- Drawing (2D overlay + diegetic HUD, NO HEARTS!)
func draw_bg(R: float) -> void:
	m.draw_rect(Rect2(0, 0, R, m._vis_h()), Color("070312"))

func draw_field(R: float) -> void:
	_resize_vp()
	if vp:
		var tex: Texture2D = vp.get_texture()
		if tex:
			m.draw_texture_rect(tex, Rect2(0, 0, R, m.FH), false)

func draw_hud(R: float) -> void:
	var f := ThemeDB.fallback_font
	# Subtle danger edge glow when 1 step away from losing Jake (gap_step == 2) — NO heart icons!
	if gap_step >= 2 and not finished:
		var pulse := 0.14 + 0.10 * sin(t * 9.0)
		m.draw_rect(Rect2(0, 0, R, 10), Color(1.0, 0.12, 0.2, pulse))
		m.draw_rect(Rect2(0, m.FH - 10, R, 10), Color(1.0, 0.12, 0.2, pulse))
		m.draw_rect(Rect2(0, 0, 12, m.FH), Color(1.0, 0.12, 0.2, pulse))
		m.draw_rect(Rect2(R - 12, 0, 12, m.FH), Color(1.0, 0.12, 0.2, pulse))
	if hit_flash > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(1.0, 0.15, 0.12, hit_flash * 0.26))
	if boost_flash > 0.01:
		m.draw_rect(Rect2(0, 0, R, m.FH), Color(0.25, 1.0, 0.45, boost_flash * 0.16))

	# Compact top-left diegetic Chase Distance Strip (Hero marker chasing Fat Jake marker, ZERO hearts!)
	var bx := 12.0; var by := 8.0; var bw := 184.0; var bh := 32.0
	m.draw_rect(Rect2(bx, by, bw, bh), Color(0.05, 0.03, 0.12, 0.76))
	m.draw_rect(Rect2(bx, by, bw, bh), Color("00f5ff") if gap_step == 0 else (Color("ffd000") if gap_step == 1 else Color("ff2e55")), false, 1.4)
	var prog := clampf(t / SONG_LEN, 0.0, 1.0)
	m.draw_rect(Rect2(bx + 2, by + bh - 4, (bw - 4) * prog, 2.5), Color("ff2fa0"))
	var jake_px := bx + bw - 18.0
	var hero_px := jake_px - 26.0 - float(gap_step) * 44.0
	m.draw_line(Vector2(bx + 12, by + 11), Vector2(jake_px, by + 11), Color(1, 1, 1, 0.24), 2.0)
	var j_rad := 5.0 + 3.8 * minf(1.15, jake_fat)
	if not jake_exploded:
		m.draw_circle(Vector2(jake_px, by + 11), j_rad, Color("ff9922"))
	m.draw_circle(Vector2(hero_px, by + 11), 4.5, Color("00f5ff"))
	var dist_lbl := "CLOSE ON JAKE" if gap_step == 0 else ("SLIPPING BACK" if gap_step == 1 else "LOSING JAKE!")
	var dist_col := Color("39ff14") if gap_step == 0 else (Color("ffd000") if gap_step == 1 else Color("ff3b5c"))
	m.draw_string(f, Vector2(bx + 8, by + 26), dist_lbl, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, dist_col)

	# Sleek backed Score + Song Timer pill (legible over bright disco balls & lasers!)
	var rem := maxf(0.0, SONG_LEN - t)
	var tm_s := "%d:%02d" % [int(rem) / 60, int(rem) % 60]
	var sr := Rect2(R - 178, 8, 124, 32)
	m.draw_rect(sr, Color(0.05, 0.03, 0.12, 0.76))
	m.draw_rect(sr, Color("ff2fa0"), false, 1.2)
	m.draw_string(f, Vector2(sr.position.x + 8, sr.position.y + 15), "SCORE %d" % score, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("ffd32a"))
	m.draw_string(f, Vector2(sr.position.x + 8, sr.position.y + 28), "LEFT %s" % tm_s, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color("c4b5fd"))

	if jake_shoot_state == "aim":
		var warn := "JAKE'S AIMING! DODGE!"
		var ww := f.get_string_size(warn, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
		m.draw_rect(Rect2(R * 0.5 - ww * 0.5 - 10, 44, ww + 20, 24), Color(0.55, 0.04, 0.12, 0.84))
		m.draw_string(f, Vector2(R * 0.5 - ww * 0.5, 61), warn, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("ffe600"))

	if t >= 85.0 and t <= 86.2 and not finished:
		var sil := "(awkward silence... munch munch)"
		var sw2 := f.get_string_size(sil, HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
		m.draw_rect(Rect2(R * 0.5 - sw2 * 0.5 - 10, 48, sw2 + 20, 22), Color(0.0, 0.0, 0.0, 0.72))
		m.draw_string(f, Vector2(R * 0.5 - sw2 * 0.5, 63), sil, HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("e2e8f0"))

	if jake_exploded and explode_t < 2.6:
		var boom_txt := "JAKE POPPED!! CHILI GUTS EVERYWHERE!"
		var bw2 := f.get_string_size(boom_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x
		m.draw_rect(Rect2(R * 0.5 - bw2 * 0.5 - 12, 46, bw2 + 24, 28), Color(0.08, 0.02, 0.14, 0.86))
		m.draw_string(f, Vector2(R * 0.5 - bw2 * 0.5, 66), boom_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color("ffdd00"))

	if t < 5.5 and not finished:
		var a := clampf(1.0 - maxf(0.0, t - 4.0) / 1.5, 0.0, 1.0)
		var hint := "SWIPE LEFT/RIGHT: LANES   UP: JUMP   DOWN: SLIDE"
		var hw := f.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x
		m.draw_rect(Rect2(R * 0.5 - hw * 0.5 - 10, m.FH - 30, hw + 20, 20), Color(0.04, 0.02, 0.10, 0.72 * a))
		m.draw_string(f, Vector2(R * 0.5 - hw * 0.5, m.FH - 16), hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(1, 1, 1, a))

	if m.state == m.S.PLAY and not m.paused:
		m._pause_btn(R)

func hud_hidden() -> bool:
	return true

func set_viewports_frozen(on: bool) -> void:
	_frozen = on
	if vp:
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if (on or qa_audio_only) else SubViewport.UPDATE_ALWAYS
	if song_p: song_p.stream_paused = on

func on_finish() -> void:
	if song_p: song_p.stop()
	if jake_ap: jake_ap.active = false
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED

# ---------------------------------------------------------------- QA / Bot hooks (shotter.gd jake mode)
func qa_jump(sec: float, step_override: int = -1) -> void:
	t = sec
	world_x = sec * RUN_SPD
	# Reset transient states cleanly so each QA still is completely isolated
	jump_t = 0.0; hero_y = 0.0; slide_t = 0.0; stumble_t = 0.0; boost_t = 0.0; invuln_t = 0.0
	jake_shoot_state = "idle"; jake_shoot_t = 0.0; jake_shoot_cd = 6.5
	if telegraph_beam: telegraph_beam.visible = false
	if telegraph_ring: telegraph_ring.visible = false
	if muzzle_flash: muzzle_flash.visible = false
	if step_override >= 0:
		gap_step = clampi(step_override, 0, 2)
		gap_dist = float(GAP_DISTS[gap_step])
	for ob in obstacles: (ob["node"] as Node3D).queue_free()
	obstacles.clear()
	for b in boosters: (b["node"] as Node3D).queue_free()
	boosters.clear()
	for bul in bullets: (bul["node"] as Node3D).queue_free()
	bullets.clear()
	_next_obs_x = world_x + 15.0
	_next_boost_x = world_x + 28.0
	for ci in chunks.size():
		(chunks[ci]["root"] as Node3D).position.x = world_x + float(ci - 1) * CHUNK_LEN
	if song_p and song_p.playing:
		song_p.seek(clampf(sec, 0.0, SONG_LEN - 0.1))

func qa_force_shoot() -> void:
	jake_shoot_state = "aim"
	jake_shoot_t = 0.45
	jake_shoot_lane = lane
	jake_lane = lane
	_play_jake_clip("jake_shoot")

func _lane_danger(li: int, x_min: float, x_max: float) -> Dictionary:
	var best_dx := 999.0
	var kind := ""
	for ob in obstacles:
		if int(ob["lane"]) != li: continue
		var dx := float(ob["x"]) - world_x
		if dx > x_min and dx < x_max and dx < best_dx:
			best_dx = dx; kind = String(ob["kind"])
	for bul in bullets:
		if int(bul["lane"]) != li: continue
		var dx := float(bul["x"]) - world_x
		if dx > -0.5 and dx < 10.5:
			best_dx = minf(best_dx, maxf(0.5, dx)); kind = "bullet"
	if jake_shoot_state == "aim" and jake_shoot_t > 0.35 and jake_shoot_lane == li:
		best_dx = minf(best_dx, 4.5); kind = "bullet"
	return {"dx": best_dx, "kind": kind}

func bot_step() -> void:
	if finished or jake_exploded: return
	var cur := _lane_danger(lane, -0.4, 9.5)
	var ck: String = String(cur["kind"])
	var cdx: float = float(cur["dx"])
	if ck == "bullet":
		# Slide under chest-high shot or hop into a completely clear lane!
		for cand in [1, 0, 2]:
			if cand == lane: continue
			if String(_lane_danger(cand, -0.5, 9.5)["kind"]) == "":
				_try_lane(1 if cand > lane else -1); return
		_try_slide(); return
	if ck != "":
		# If an adjacent lane is completely clear for the next 9.5 m, take it immediately!
		if cdx > 2.2:
			for cand in [1, 0, 2]:
				if cand == lane: continue
				if abs(cand - lane) == 1 and String(_lane_danger(cand, -0.5, 9.5)["kind"]) == "":
					_try_lane(1 if cand > lane else -1); return
		if ck == "low" and cdx < 4.6:
			_try_jump(); return
		elif ck == "high" and cdx < 4.8:
			_try_slide(); return
		elif ck == "full":
			# Pick least-bad adjacent lane (clear > jump/slide > blocked)
			for cand in [1, 0, 2]:
				if cand == lane or abs(cand - lane) != 1: continue
				var ck2: String = String(_lane_danger(cand, -0.5, 7.5)["kind"])
				if ck2 != "full" and ck2 != "bullet":
					_try_lane(1 if cand > lane else -1); return
		return
	# Opportunistically grab boosters when lane is clear
	if gap_step > 0:
		for b in boosters:
			var dx := float(b["x"]) - world_x
			var bl := int(b["lane"])
			if dx > 2.5 and dx < 9.5 and bl != lane and abs(bl - lane) == 1:
				if String(_lane_danger(bl, -0.5, 9.5)["kind"]) == "":
					_try_lane(1 if bl > lane else -1); return

func qa_info() -> String:
	var clips := jake_ap.get_animation_list() if jake_ap else PackedStringArray()
	return "t=%.2f x=%.1f lane=%d gap=%d fat=%.2f jake_clip=%s bones=%d fat_bs=%d obs=%d boosts=%d hits=%d shots=%d clips=%d" % [
		t, world_x, lane, gap_step, jake_fat, jake_clip, jake_bones.size(), jake_fat_bs,
		obstacles.size(), boosts_got, hits_taken, shots_taken, clips.size()
	]
