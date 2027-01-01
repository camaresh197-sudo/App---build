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

const Pad = preload("res://scripts/fight/pad.gd")
const SONG_PATH := "res://audio/jake/jake_song.ogg"
const JAKE_GLB := "res://art/jake_model.glb"      # tools/jake_model: the 2-5 look on the first Jake's bones and clips
const SONG_LEN := 119.25
const EXPLODE_T := 116.75
const SWELL_T := 114.20
const BPM := 128.0
const BEAT := 60.0 / BPM             # 0.46875 s
const BEAT_PHASE := 0.0              # the song's kicks sit on the beat grid from 0 (tools/chili_song builds it so)

const JakeGut := preload("res://scripts/jake_gut.gd")
const EQ_W := 1.5                    # wide flat segments, read as a light strip
const LANE_W := 2.05                 # lane Z positions: -2.05 (far/left), 0.0 (mid), +2.05 (near/right)
const RUN_SPD := 15.6                # base world forward speed (m/s)
const GAP_DISTS := [4.9, 7.8, 11.2, 15.6]   # crisp 3D chase spacing behind Jake for gap_step 0, 1, 2, 3 (fail)
const CHUNK_LEN := 16.0
const NUM_CHUNKS := 8

const JUMP_V := 10.0                 # take-off speed (m/s); peak 1.85 m, 0.74 s in the air
const GRAVITY := 27.0
const JUMP_BUFFER := 0.16            # a jump pressed this long before landing still happens
const HERO_H := 1.80                 # hit box: standing / sliding
const SLIDE_H := 0.80
# what each obstacle fills, as [bottom, top] spans; the hero is hit if their box touches one
const SOLID := {"low": [[0.0, 0.75]], "stump": [[0.0, 0.95]], "high": [[1.30, 3.0]], "full": [[0.0, 9.0]], "window": [[0.0, 1.0], [2.75, 9.0]]}
# The course: [section end (s), row spacing (m), jump-then-slide gates, stagger rows]. Every run draws the same
# number of each row type per section and only shuffles their order and lanes, so difficulty never changes.
const SECTIONS := [[7.5, 17.5, 0, 0], [37.0, 14.2, 2, 0], [52.5, 13.0, 2, 2], [67.5, 11.8, 2, 2], [84.3, 14.8, 1, 0], [93.75, 12.6, 1, 1], [112.6, 11.2, 3, 3]]
const ROW_CYCLE := ["low2", "high2", "full2", "stump2", "tri", "stump3", "pair", "high3", "low3"]
const SHOT_GAPS := [5.6, 6.4, 5.8, 7.0]   # seconds between Jake's shots (stretched in the slow section)
const SLIDE_DUR := 0.64
const STUMBLE_DUR := 0.50
const INVULN_DUR := 1.20
const BOOST_DUR := 0.95

var m: Node2D
var jake_glb := JAKE_GLB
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
var jump_t := 0.0                    # time in the air, 0 on the ground
var vel_y := 0.0
var _jump_buf := 0.0
var _slide_age := 0.0
var _stick_x := 0
var _stick_down := false
var course: Array = []               # rows: {x, kind, cells: {lane: kind}, extra: [x, lane, kind], boost: lane}
var course_seed := 0
var _course_i := 0
var _shots_fired := 0
var jake_dive_t := 0.0
var _props = null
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
const JAKE_CADENCE := 0.75            # strides a second at RUN_SPD (user, 2026-12-31: 1.9 "way too fast", 1.2 "still too fast"; 0.3 was too slow)
var jake_stride := 0.0               # strides run so far: legs, footfalls and belly all keep this time
var run_spd_now := RUN_SPD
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
var _rng := RandomNumberGenerator.new()

# Audio
var song_p: AudioStreamPlayer
var sfx_hit_p: AudioStreamPlayer
var sfx_boost_p: AudioStreamPlayer
var sfx_shot_p: AudioStreamPlayer
var sfx_boom_p: AudioStreamPlayer
var _song_started := false

# Shared materials & sculpted HD asset kit
const KIT_PATH := "res://art/jake_jungle_kit.glb"
var _kit: Dictionary = {}
var _mat_rail: StandardMaterial3D
var _mat_tile_a: StandardMaterial3D
var _mat_tile_b: StandardMaterial3D
var _mat_eq: StandardMaterial3D
var jake_gut: Array = []              # from JakeGut.build, for JakeGut.apply
var _mat_palm_glow: StandardMaterial3D
var _mat_fern_deep: StandardMaterial3D
var _mat_vine_glow: StandardMaterial3D
var _mat_low: StandardMaterial3D
var _mat_low_stripe: StandardMaterial3D
var _mat_high: StandardMaterial3D
var _mat_holo: ShaderMaterial
var _mat_full_body: StandardMaterial3D
var _mat_full_spk: StandardMaterial3D
var _mat_full_warn: StandardMaterial3D
var _mat_boost: StandardMaterial3D
var _mat_bullet: StandardMaterial3D
var _mat_crumb_chili: StandardMaterial3D
var _mat_crumb_must: StandardMaterial3D
var _mat_dot_a: StandardMaterial3D
var _mat_dot_b: StandardMaterial3D
var hero_rim: OmniLight3D
var _shadow_tex: ImageTexture
var _hud_font: Font

var _mesh_crumb: SphereMesh
var _mesh_spark: BoxMesh

var qa_audio_only := false

func _ready() -> void:
	_rng.seed = 20261224
	qa_audio_only = OS.get_environment("JAKE_AUDIO_ONLY") == "1"
	_setup_audio()
	_setup_viewport()
	_load_kit()
	_build_materials()
	var spk := _kit_mesh("ObsFull")
	var palm := _kit_mesh("PalmTree")
	_props = preload("res://scripts/jake_props.gd").new(palm.surface_get_material(0) if palm else null, spk.surface_get_material(0) if spk else null)
	course_seed = int(get_meta("seed")) if has_meta("seed") else randi()
	course = build_course(course_seed)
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
	_load_jake_sounds()

# Jake's own noises (audio/jake, built by tools/jake_model/sounds.py): he is quieter the further ahead he runs
const JAKE_SFX := ["munch", "chew", "gulp", "burp", "slosh", "rumble", "step", "stomp", "rustle", "land", "aim", "squirt", "splash", "swell", "burst"]
var jake_snd := {}                  # name -> takes
var _snd_took := {}
var _snd_pool: Array = []
var _foot := 0                      # footfalls so far
var _bites := 0
var _burp_t := 7.0
func _load_jake_sounds() -> void:
	for n in JAKE_SFX:
		for i in range(1, 5):
			var p := "res://audio/jake/%s%s.ogg" % [n, "" if i == 1 else "_%d" % i]
			if ResourceLoader.exists(p): (jake_snd.get_or_add(n, []) as Array).append(load(p))
	for i in 8: _snd_pool.append(_make_sfx_player(null, -12.0))

func _jsfx(n: String, db := -12.0, pitch := 1.0) -> AudioStreamPlayer:
	if not jake_snd.has(n): return null
	var p: AudioStreamPlayer = _snd_pool[0]
	for q in _snd_pool:
		if not q.playing: p = q; break
	var take: Array = jake_snd[n]
	_snd_took[n] = (int(_snd_took.get(n, 0)) + randi_range(1, maxi(take.size() - 1, 1))) % take.size()      # never the same take twice running
	p.stream = take[_snd_took[n]]; p.volume_db = db - clampf((gap_dist - 8.0) * 0.35, 0.0, 6.0); p.pitch_scale = pitch * randf_range(0.95, 1.05); p.play()
	if _snd_say: print("SND %.3f %s %d %.1f %.3f" % [t, n, _snd_took[n], p.volume_db, p.pitch_scale])      # SND=1: what is heard when
	return p

# feet, belly, mouth: each keeps the time of what is seen
func _jake_noises(was: float) -> void:
	var heft := clampf(jake_fat, 0.0, 1.0)
	if jake_y <= 0.02 and int((jake_stride - 0.2) * 2.0) != int((was - 0.2) * 2.0):      # a foot lands
		_foot += 1
		if heft > 0.35: _jsfx("stomp", lerpf(-26.0, -13.0, heft), lerpf(1.12, 0.86, heft))
		else: _jsfx("step", -20.0)
		if heft > 0.30 and _foot % 4 == 0: _jsfx("slosh", lerpf(-24.0, -13.0, heft), lerpf(1.15, 0.85, heft))
	if jake_ap and (jake_ap.current_animation == "jake_run_eat" or jake_ap.current_animation == "jake_swell"):
		var at := jake_ap.current_animation_position
		var bites: Array = JAKE_BITES[jake_ap.current_animation]
		for b in bites:
			if _clip_at < b + 0.12 and at >= b + 0.12:      # his teeth meet just after the mouth is widest open
				_bites += 1
				_jsfx("munch", -11.0)
			if _clip_at < b + 0.62 and at >= b + 0.62: _jsfx("chew", -15.0)
			if _bites % 3 == 0 and _clip_at < b + 1.05 and at >= b + 1.05 and t < SWELL_T: _jsfx("gulp", -14.0)
		_clip_at = at
	else: _clip_at = 0.0
	if heft > 0.12 and jake_shoot_state == "idle" and t < SWELL_T - 2.0:
		_burp_t -= jake_dt
		if _burp_t <= 0.0:
			_burp_t = randf_range(9.0, 14.0) - 3.0 * heft
			if randf() < 0.3 and heft > 0.4: _jsfx("rumble", -13.0)
			else: _jsfx("burp", lerpf(-15.0, -10.0, heft), lerpf(1.12, 0.84, heft))
const JAKE_BITES := {"jake_run_eat": [0.40, 2.20], "jake_swell": [0.43, 1.33, 2.23, 3.13]}      # when his mouth is widest open in the clips
var _clip_at := 0.0
var _swelling := false
var _snd_say := OS.get_environment("SND") != ""
var jake_dt := 0.0

func _make_sfx_player(wav: AudioStream, db: float) -> AudioStreamPlayer:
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

# ---------------------------------------------------------------- 3D viewport & lights (HD + GLES3 mobile-safe)
func _setup_viewport() -> void:
	var is_mob := OS.has_feature("mobile") or OS.has_feature("android")
	vp = SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = false
	vp.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	# Matches pillar.gd / anthem.gd / boss.gd: MSAA_4X on Android GL Compatibility can corrupt FBOs on replay.
	vp.msaa_3d = Viewport.MSAA_DISABLED if is_mob else Viewport.MSAA_2X
	vp.size = Vector2i(1280, 600) if is_mob else Vector2i(1544, 720)
	vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if qa_audio_only else SubViewport.UPDATE_ALWAYS
	add_child(vp)

	world = Node3D.new(); world.name = "JakeWorld"; vp.add_child(world)
	cam = Camera3D.new()
	cam.fov = 42.0
	cam.near = 0.25
	cam.far = 180.0
	world.add_child(cam)

	env = Environment.new()
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var sky_sh := Shader.new()
	sky_sh.code = """
shader_type sky;
void sky() {
	vec3 d = normalize(EYEDIR);
	float y = clamp(d.y, -1.0, 1.0);
	vec3 zenith = vec3(0.015, 0.008, 0.055);
	vec3 mid_col = vec3(0.085, 0.022, 0.175);
	vec3 horiz = vec3(0.24, 0.05, 0.28);
	vec3 cyan_glow = vec3(0.04, 0.22, 0.30);
	vec3 col = mix(horiz, mid_col, smoothstep(-0.02, 0.26, y));
	col = mix(col, zenith, smoothstep(0.22, 0.72, y));
	float az = atan(d.z, d.x);
	float aur = sin(az * 3.0 + y * 9.0) * 0.5 + 0.5;
	float aur_band = smoothstep(0.05, 0.30, y) * (1.0 - smoothstep(0.32, 0.68, y));
	col += mix(vec3(0.18, 0.03, 0.22), cyan_glow, aur) * aur_band * 0.45;
	float hor_haze = exp(-abs(y) * 10.0);
	col += vec3(0.22, 0.04, 0.26) * hor_haze * 0.55;
	// Pinpoint starry night jungle sky
	vec2 star_uv = floor(vec2(az * 46.0, y * 58.0));
	float h = fract(sin(dot(star_uv, vec2(127.1, 311.7))) * 43758.5453);
	float star_mask = step(0.991, h) * smoothstep(0.16, 0.42, y);
	col += vec3(0.85, 0.92, 1.0) * star_mask * (0.55 + 0.45 * fract(h * 19.3));
	if (y < -0.02) {
		col = mix(vec3(0.03, 0.05, 0.06), col, smoothstep(-0.18, -0.02, y));
	}
	COLOR = col;
}
"""
	var smat := ShaderMaterial.new()
	smat.shader = sky_sh
	sky.sky_material = smat
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("5a4482")
	env.ambient_light_energy = 0.72
	env.fog_enabled = true
	env.fog_light_color = Color("1e083a")
	env.fog_light_energy = 0.85
	env.fog_density = 0.0115
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.glow_enabled = true
	env.glow_hdr_threshold = 1.18
	env.glow_intensity = 0.42
	env.glow_bloom = 0.16
	var we := WorldEnvironment.new(); we.environment = env; world.add_child(we)

	sun = DirectionalLight3D.new()
	sun.light_energy = 1.55
	sun.light_color = Color("ffebd8")
	sun.rotation_degrees = Vector3(-42.0, -32.0, 0.0)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 44.0
	sun.shadow_bias = 0.035
	sun.shadow_normal_bias = 1.35
	sun.shadow_blur = 1.3
	sun.shadow_opacity = 0.74
	world.add_child(sun)

	fill_l = DirectionalLight3D.new()
	fill_l.light_energy = 0.62
	fill_l.light_color = Color("28d8ff")
	fill_l.rotation_degrees = Vector3(-16.0, 152.0, 0.0)
	world.add_child(fill_l)

	disco_spot = SpotLight3D.new()
	disco_spot.light_energy = 5.2
	disco_spot.light_color = Color("ff44cc")
	disco_spot.spot_range = 30.0
	disco_spot.spot_angle = 44.0
	world.add_child(disco_spot)

	jake_spot = SpotLight3D.new()
	jake_spot.light_energy = 6.2
	jake_spot.light_color = Color("fff2cc")
	jake_spot.spot_range = 24.0
	jake_spot.spot_angle = 34.0
	world.add_child(jake_spot)

	hero_rim = OmniLight3D.new()
	hero_rim.light_color = Color("ffdca8")
	hero_rim.light_energy = 2.4
	hero_rim.omni_range = 9.5
	hero_rim.omni_attenuation = 1.4
	world.add_child(hero_rim)

func _resize_vp() -> void:
	if vp == null or m == null or finished: return
	var is_mob := OS.has_feature("mobile") or OS.has_feature("android")
	var r: float = float(m._right())
	var sc: float = 1.65 if is_mob else 2.0
	var tw := clampi(int(round(r * sc)), 960, 1544)
	var th := clampi(int(round(m.FH * sc)), 540, 720)
	if vp.size.x != tw or vp.size.y != th:
		vp.size = Vector2i(tw, th)

# ---------------------------------------------------------------- Sculpted HD GLB asset kit loader
func _collect_kit_meshes(n: Node) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		if mi.mesh != null:
			_kit[mi.name] = mi.mesh
	for c in n.get_children():
		_collect_kit_meshes(c)

func _load_kit() -> void:
	if not ResourceLoader.exists(KIT_PATH):
		return
	var ps := load(KIT_PATH) as PackedScene
	if ps == null:
		return
	var inst := ps.instantiate()
	_collect_kit_meshes(inst)
	inst.free()

func _kit_mesh(key: String) -> Mesh:
	if _kit.has(key):
		return _kit[key] as Mesh
	return null

# ---------------------------------------------------------------- Fast Helper Textures & Custom Shaders (All heavy PBR baked into jake_jungle_kit.glb!)
func _tex_from_img(img: Image) -> ImageTexture:
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

func _make_soft_glow_tex() -> ImageTexture:
	var sz := 32
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var half := float(sz) * 0.5
	for y in sz:
		for x in sz:
			var dx := (float(x) + 0.5 - half) / half
			var dy := (float(y) + 0.5 - half) / half
			var r2 := dx * dx + dy * dy
			var a := exp(-r2 * 4.8) * clampf(1.0 - r2, 0.0, 1.0)
			img.set_pixel(x, y, Color(1.0, 1.0, 1.0, a))
	return _tex_from_img(img)

func _make_splat_tex() -> ImageTexture:
	var sz := 64
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	var half := float(sz) * 0.5
	for y in sz:
		for x in sz:
			var dx := (float(x) + 0.5 - half) / half
			var dy := (float(y) + 0.5 - half) / half
			var r := sqrt(dx * dx + dy * dy)
			var ang := atan2(dy, dx)
			var lobe := 0.62 + 0.22 * sin(ang * 5.0 + 0.7) + 0.14 * cos(ang * 9.0 - 1.2) + 0.08 * sin(ang * 13.0)
			var a := clampf((lobe - r) * 8.0, 0.0, 1.0)
			var col := Color(0.54, 0.05, 0.07, a * 0.92).lerp(Color(0.88, 0.56, 0.05, a * 0.92), clampf(sin(ang * 7.0 + r * 6.0) * 0.5, 0.0, 0.35))
			img.set_pixel(x, y, col)
	return _tex_from_img(img)

func _make_laser_shader() -> Shader:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;
uniform vec4 beam_color : source_color = vec4(0.0, 0.95, 1.0, 0.28);
uniform float time_s = 0.0;
void fragment() {
	float fres = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 2.1);
	float vfade = smoothstep(0.0, 0.18, UV.y) * smoothstep(1.0, 0.12, UV.y);
	float shimmer = 0.82 + 0.18 * sin(UV.x * 24.0 + UV.y * 8.0 - time_s * 6.0);
	float a = beam_color.a * fres * vfade * shimmer;
	ALBEDO = beam_color.rgb * 1.45;
	ALPHA = a;
}
"""
	return sh

func _make_holo_curtain_mat() -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode blend_add, unshaded, cull_disabled, depth_draw_never;
uniform vec4 col_a : source_color = vec4(1.0, 0.12, 0.62, 0.52);
void fragment() {
	float scan = 0.55 + 0.45 * sin(UV.y * 44.0 - TIME * 12.0);
	float edge = smoothstep(0.0, 0.14, UV.y) * smoothstep(1.0, 0.86, UV.y);
	float border = pow(1.0 - edge, 2.0) * 1.6;
	ALBEDO = col_a.rgb * (1.2 + border * 1.4);
	ALPHA = clamp(col_a.a * (0.45 * scan + border), 0.0, 0.92);
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	return sm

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
	_mat_rail = _std_mat(Color("00f5ff"), 0.18, 0.45, Color("00f5ff"), 2.1)

	# Use pre-baked 512x512 beveled glass PBR materials straight from DiscoTileA / DiscoTileB!
	var km_ta := _kit_mesh("DiscoTileA")
	var km_tb := _kit_mesh("DiscoTileB")
	var is_mob := OS.has_feature("mobile") or OS.has_feature("android")
	if km_ta != null and km_ta.get_surface_count() > 0 and km_ta.surface_get_material(0) is StandardMaterial3D:
		_mat_tile_a = (km_ta.surface_get_material(0) as StandardMaterial3D).duplicate()
		if not is_mob:
			_mat_tile_a.clearcoat_enabled = true
			_mat_tile_a.clearcoat = 0.72
			_mat_tile_a.clearcoat_roughness = 0.10
	else:
		_mat_tile_a = _std_mat(Color("240b46"), 0.14, 0.52, Color("ff3ea8"), 0.78)
	if km_tb != null and km_tb.get_surface_count() > 0 and km_tb.surface_get_material(0) is StandardMaterial3D:
		_mat_tile_b = (km_tb.surface_get_material(0) as StandardMaterial3D).duplicate()
		if not is_mob:
			_mat_tile_b.clearcoat_enabled = true
			_mat_tile_b.clearcoat = 0.72
			_mat_tile_b.clearcoat_roughness = 0.10
	else:
		_mat_tile_b = _std_mat(Color("0c2046"), 0.14, 0.52, Color("22f2ff"), 0.72)

	_mat_eq = _std_mat(Color("39ff14"), 0.22, 0.35, Color("39ff14"), 1.9)
	_mat_palm_glow = _std_mat(Color("16dc6a"), 0.42, 0.05, Color("10c85c"), 0.42)
	_mat_fern_deep = _std_mat(Color("0b523c"), 0.60, 0.0, Color("128c5c"), 0.22)
	_mat_vine_glow = _std_mat(Color("ff3ec8"), 0.25, 0.0, Color("ff3ec8"), 1.8)
	_mat_low = _std_mat(Color("8a3b08"), 0.65, 0.1, Color("ff7b00"), 0.45)
	_mat_low_stripe = _std_mat(Color("ffe600"), 0.22, 0.2, Color("ffdd00"), 2.2)
	_mat_high = _std_mat(Color("ff1e9e"), 0.22, 0.25, Color("ff22b8"), 2.2)
	_mat_holo = _make_holo_curtain_mat()
	_mat_full_body = _std_mat(Color("1d1136"), 0.38, 0.48, Color("5a1ec8"), 0.35)
	_mat_full_spk = _std_mat(Color("00f5ff"), 0.18, 0.55, Color("00f5ff"), 2.4)
	_mat_full_warn = _std_mat(Color("ff2e63"), 0.22, 0.2, Color("ff2e63"), 2.2)
	_mat_boost = _std_mat(Color("ffe600"), 0.14, 0.35, Color("ffdd00"), 3.0)
	_mat_bullet = _std_mat(Color("ff4400"), 0.18, 0.1, Color("ffaa00"), 3.4)
	_mat_crumb_chili = _std_mat(Color("7c2810"), 0.40, 0.0, Color("441004"), 0.22)
	_mat_crumb_must = _std_mat(Color("ffda1a"), 0.22, 0.0, Color("ffbb00"), 0.85)

	var glow_tex := _make_soft_glow_tex()
	_shadow_tex = glow_tex
	if ResourceLoader.exists("res://fonts/anton.ttf"):
		_hud_font = load("res://fonts/anton.ttf")
	_mat_dot_a = _std_mat(Color(0.0, 0.95, 1.0, 0.42), 0.1, 0.0, Color("00f5ff"), 1.65, true)
	_mat_dot_a.albedo_texture = glow_tex
	_mat_dot_a.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat_dot_b = _std_mat(Color(1.0, 0.22, 0.68, 0.42), 0.1, 0.0, Color("ff2fa0"), 1.65, true)
	_mat_dot_b.albedo_texture = glow_tex
	_mat_dot_b.blend_mode = BaseMaterial3D.BLEND_MODE_ADD

	_mesh_crumb = SphereMesh.new(); _mesh_crumb.radius = 0.085; _mesh_crumb.height = 0.16; _mesh_crumb.radial_segments = 8; _mesh_crumb.rings = 5
	_mesh_spark = BoxMesh.new(); _mesh_spark.size = Vector3(0.12, 0.12, 0.12)

func _add_mesh(parent: Node3D, mesh: Mesh, mat: Material, pos := Vector3.ZERO, rot_deg := Vector3.ZERO, scl := Vector3.ONE, shadows := true) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	if mat != null:
		mi.material_override = mat
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.scale = scl
	if not shadows:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi

# ---------------------------------------------------------------- Sculpted MultiMesh Techno Rave Disco Jungle
func _mm_add(buckets: Dictionary, key: String, mesh: Mesh, mat: Material, xf: Transform3D, shadows := true) -> void:
	if mesh == null: return
	if not buckets.has(key):
		buckets[key] = {"mesh": mesh, "mat": mat, "xfs": [], "shadows": shadows}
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
		if b["mat"] != null:
			mmi.material_override = b["mat"]
		if not bool(b["shadows"]):
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(mmi)

func _xf(pos: Vector3, rot_deg := Vector3.ZERO, scl := Vector3.ONE) -> Transform3D:
	var b := Basis.from_euler(Vector3(deg_to_rad(rot_deg.x), deg_to_rad(rot_deg.y), deg_to_rad(rot_deg.z)))
	return Transform3D(b.scaled(scl), pos)

func _build_world() -> void:
	track_root = Node3D.new(); track_root.name = "TrackRoot"; world.add_child(track_root)
	obs_root = Node3D.new(); obs_root.name = "ObsRoot"; world.add_child(obs_root)
	fx_root = Node3D.new(); fx_root.name = "FxRoot"; world.add_child(fx_root)

	var mat_stone := _std_mat(Color("160e28"), 0.68, 0.25)
	var m_floor := BoxMesh.new(); m_floor.size = Vector3(CHUNK_LEN, 0.48, 7.2)
	var m_ground_fb := PlaneMesh.new(); m_ground_fb.size = Vector2(CHUNK_LEN, 64.0)
	var m_lane_line := BoxMesh.new(); m_lane_line.size = Vector3(CHUNK_LEN, 0.025, 0.065)
	var m_tile_fb := BoxMesh.new(); m_tile_fb.size = Vector3(1.94, 0.03, 1.94)
	var m_eq := BoxMesh.new(); m_eq.size = Vector3(1.0, 1.0, 0.10)

	var km_palm := _kit_mesh("PalmTree")
	var km_bush := _kit_mesh("TropicalBush")
	var km_mush_a := _kit_mesh("GlowMushroomA")
	var km_mush_b := _kit_mesh("GlowMushroomB")
	var km_arch := _kit_mesh("MayanArch")
	var km_ball := _kit_mesh("DiscoBall")
	var km_curb := _kit_mesh("TrackCurb")
	var km_ridge := _kit_mesh("BgTempleRidge")
	var km_tile_a := _kit_mesh("DiscoTileA")
	var km_tile_b := _kit_mesh("DiscoTileB")
	var km_ground := _kit_mesh("JungleGround")
	var km_eq := _kit_mesh("EqBar")

	for ci in NUM_CHUNKS:
		var ch := Node3D.new()
		ch.position = Vector3(float(ci - 1) * CHUNK_LEN, 0.0, 0.0)
		track_root.add_child(ch)
		var buckets := {}

		if km_ground:
			_add_mesh(ch, km_ground, null, Vector3(0.0, -0.22, 0.0), Vector3.ZERO, Vector3.ONE, false)
		else:
			_add_mesh(ch, m_ground_fb, _std_mat(Color("0a1e16"), 0.88, 0.0), Vector3(0.0, -0.22, -8.0), Vector3.ZERO, Vector3.ONE, false)
		_add_mesh(ch, m_floor, mat_stone, Vector3(0.0, -0.24, 0.0), Vector3.ZERO, Vector3.ONE, false)

		# Sculpted beveled Mayan stone curbs + crisp thin glowing inner lane dividers
		if km_curb:
			_mm_add(buckets, "curb", km_curb, null, _xf(Vector3(0.0, -0.02, -3.32)))
			_mm_add(buckets, "curb", km_curb, null, _xf(Vector3(0.0, -0.02, 3.32)))
		for rz in [-1.025, 1.025]:
			_mm_add(buckets, "rail", m_lane_line, _mat_rail, _xf(Vector3(0.0, 0.024, float(rz))), false)

		# High-res 512px beveled PBR disco runway tiles
		for tx in 8:
			var lx := -CHUNK_LEN * 0.5 + 1.0 + float(tx) * 2.0
			for li in 3:
				var lz := (float(li) - 1.0) * LANE_W
				if (tx + li + ci) % 2 == 0:
					_mm_add(buckets, "tile_a", km_tile_a if km_tile_a else m_tile_fb, _mat_tile_a, _xf(Vector3(lx, 0.015, lz)), false)
				else:
					_mm_add(buckets, "tile_b", km_tile_b if km_tile_b else m_tile_fb, _mat_tile_b, _xf(Vector3(lx, 0.015, lz)), false)

		# 8 animated beat equalizer bars batched into ONE MultiMesh per chunk
		var eq_mm := MultiMesh.new()
		eq_mm.transform_format = MultiMesh.TRANSFORM_3D
		eq_mm.mesh = m_eq
		eq_mm.instance_count = 8
		for bi in 8:
			var bx := -CHUNK_LEN * 0.5 + 1.0 + float(bi) * 2.0
			eq_mm.set_instance_transform(bi, _xf(Vector3(bx, 0.5, -3.72)))
		var eq_mmi := MultiMeshInstance3D.new()
		eq_mmi.multimesh = eq_mm
		eq_mmi.material_override = _mat_eq
		eq_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		ch.add_child(eq_mmi)

		# Dense multi-layered sculpted jungle palms (mid-height fronds visible in frame + tall canopy layer)
		if km_palm:
			for pi in 5:
				var px := -6.6 + float(pi) * 3.3 + float((ci + pi) % 2) * 0.65
				var pz := -4.9 if pi % 2 == 0 else (-8.4 - float((ci + pi) % 3) * 2.3)
				var sc := (0.72 + 0.16 * float((ci + pi) % 3) * 0.5) if pi % 2 == 0 else (0.94 + 0.24 * float((ci * 3 + pi) % 4) / 3.0)
				var yaw := float((ci * 53 + pi * 83) % 360)
				_mm_add(buckets, "palm", km_palm, null, _xf(Vector3(px, -0.22, pz), Vector3(0.0, yaw, 0.0), Vector3.ONE * sc))

		# Lush sculpted tropical monstera/fern bushes along both jungle banks
		if km_bush:
			for fi in 7:
				var fx := -7.2 + float(fi) * 2.4
				var fz := -4.35 - float((fi + ci) % 3) * 1.45
				var fsc := 0.88 + 0.42 * float((fi * 3 + ci) % 3) * 0.5
				_mm_add(buckets, "bush", km_bush, null, _xf(Vector3(fx, -0.22, fz), Vector3(0.0, float((fi * 67 + ci * 41) % 360), 0.0), Vector3.ONE * fsc))
			for nf in 4:
				var fx2 := -6.0 + float(nf) * 4.0
				_mm_add(buckets, "bush", km_bush, null, _xf(Vector3(fx2, -0.22, 4.45), Vector3(0.0, float((nf * 91 + ci * 29) % 360), 0.0), Vector3.ONE * 0.72))

		# Sculpted bioluminescent spotted mushroom clusters with gills
		for mi_i in 4:
			var mx := -6.2 + float(mi_i) * 4.1
			var mz := -4.20 if (mi_i + ci) % 2 == 0 else -6.4
			var ms := 0.72 + 0.44 * float((ci + mi_i) % 2)
			var use_a := (mi_i + ci) % 2 == 0
			var km_m := km_mush_a if use_a else km_mush_b
			if km_m:
				_mm_add(buckets, "m_a" if use_a else "m_b", km_m, null, _xf(Vector3(mx, -0.22, mz), Vector3(0.0, float(mi_i * 75 + ci * 40), 0.0), Vector3.ONE * ms))
		if km_mush_a and km_mush_b:
			var near_a := ci % 2 == 0
			_mm_add(buckets, "m_a" if near_a else "m_b", km_mush_a if near_a else km_mush_b, null, _xf(Vector3(-1.5, -0.22, 4.25), Vector3(0.0, float(ci * 55), 0.0), Vector3.ONE * 0.58))

		# Distant misty Mayan temple pyramid & jungle mountain ridge silhouette (kills empty horizon!)
		if km_ridge and ci % 2 == 0:
			_mm_add(buckets, "ridge", km_ridge, null, _xf(Vector3(0.0, -0.5, -24.5 - float((ci / 2) % 2) * 5.0), Vector3(0.0, float((ci % 3) * 14 - 14), 0.0), Vector3(1.15, 1.12, 1.0)), false)

		# Carved Mayan temple arch + gleaming high-def mirror disco ball every 2nd chunk
		var disco_ball: Node3D = null
		var vines: Array = []
		if ci % 2 == 0:
			if km_arch:
				_mm_add(buckets, "arch", km_arch, null, _xf(Vector3(0.0, -0.22, 0.0)))
			if km_ball:
				disco_ball = _add_mesh(ch, km_ball, null, Vector3(0.0, 4.32, -1.65), Vector3.ZERO, Vector3.ONE, false)

		_mm_flush(ch, buckets)
		chunks.append({"root": ch, "eq_mm": eq_mm, "ball": disco_ball, "vines": vines})

	# Soft radial disco-ball floor reflections batched into 2 MultiMeshes
	disco_dots_piv = Node3D.new(); disco_dots_piv.name = "DiscoDots"; world.add_child(disco_dots_piv)
	var m_dot := PlaneMesh.new(); m_dot.size = Vector2(0.82, 0.82)
	var dot_b := {}
	for di in 24:
		var ang := float(di) * (TAU / 24.0)
		var rad := 2.2 + float(di % 4) * 2.1
		var dx := cos(ang) * rad * 1.45
		var dz := sin(ang) * minf(rad * 0.55, 2.8)
		_mm_add(dot_b, "da" if di % 2 == 0 else "db", m_dot, _mat_dot_a if di % 2 == 0 else _mat_dot_b, _xf(Vector3(dx, 0.042, dz)), false)
	_mm_flush(disco_dots_piv, dot_b)

	# Volumetric custom-shader sweeping concert light shafts (soft Fresnel + vertical fade!)
	var laser_sh := _make_laser_shader()
	var m_laser := CylinderMesh.new()
	m_laser.top_radius = 0.08; m_laser.bottom_radius = 1.65; m_laser.height = 24.0; m_laser.radial_segments = 18; m_laser.cap_top = false; m_laser.cap_bottom = false
	var lcols := [Color("ff2fa0"), Color("00f5ff"), Color("39ff14"), Color("ffd000"), Color("b026ff"), Color("00f5ff")]
	for li in 6:
		var piv := Node3D.new()
		world.add_child(piv)
		var lmat := ShaderMaterial.new()
		lmat.shader = laser_sh
		lmat.set_shader_parameter("beam_color", Color(lcols[li].r, lcols[li].g, lcols[li].b, 0.24))
		_add_mesh(piv, m_laser, lmat, Vector3(0.0, -12.0, 0.0), Vector3.ZERO, Vector3.ONE, false)
		lasers.append({
			"pivot": piv, "mat": lmat, "base_col": lcols[li],
			"dx": -1.5 + float(li) * 6.0, "z": -7.8 if li % 2 == 0 else -11.5,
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
			h.vp.msaa_3d = Viewport.MSAA_DISABLED
			h.vp.size = Vector2i(2, 2)
			if h.pvp != null:
				h.pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED
				h.pvp.msaa_3d = Viewport.MSAA_DISABLED
				h.pvp.size = Vector2i(2, 2)
			h.portrait_on = false
			h.process_mode = Node.PROCESS_MODE_DISABLED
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
	var sm := PlaneMesh.new(); sm.size = Vector2(1.45, 1.45)
	var smat := _std_mat(Color(0.0, 0.0, 0.0, 0.62), 1.0, 0.0, Color.BLACK, 0.0, true)
	smat.albedo_texture = _shadow_tex
	hero_shadow = _add_mesh(world, sm, smat, Vector3(0.0, 0.036, 0.0), Vector3.ZERO, Vector3.ONE, false)

# ---------------------------------------------------------------- Jake 3D mount (art/jake_model.glb)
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
	if ResourceLoader.exists(jake_glb):
		var ps := load(jake_glb) as PackedScene
		if ps:
			jake_model = ps.instantiate() as Node3D
			jake_pivot.add_child(jake_model)
			_lift_jake(jake_model)
			jake_ap = _find_first(jake_model, "AnimationPlayer") as AnimationPlayer
			jake_skel = _find_first(jake_model, "Skeleton3D") as Skeleton3D
			if jake_skel: jake_gut = JakeGut.build(jake_model, jake_skel)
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
	var sm := PlaneMesh.new(); sm.size = Vector2(1.65, 1.65)
	var smat := _std_mat(Color(0.0, 0.0, 0.0, 0.65), 1.0, 0.0, Color.BLACK, 0.0, true)
	smat.albedo_texture = _shadow_tex
	jake_shadow = _add_mesh(world, sm, smat, Vector3(GAP_DISTS[0], 0.036, 0.0), Vector3.ZERO, Vector3.ONE, false)

func _lift_jake(n: Node) -> void:      # his tan coat sank into the jungle: a little of his own colour as glow
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		var mi := n as MeshInstance3D
		for si in mi.mesh.get_surface_count():
			var mt = mi.get_active_material(si)
			if mt is StandardMaterial3D and (mt as StandardMaterial3D).albedo_texture != null:
				var m2: StandardMaterial3D = mt.duplicate(); m2.emission_enabled = true; m2.emission = Color.BLACK
				m2.emission_texture = m2.albedo_texture; m2.emission_operator = BaseMaterial3D.EMISSION_OP_ADD; m2.emission_energy_multiplier = 0.30
				mi.set_surface_override_material(si, m2)
	for c in n.get_children():
		_lift_jake(c)

func _play_jake_clip(clip: String) -> void:
	if jake_ap == null or clip == jake_clip: return
	var want := clip
	if not jake_ap.has_animation(want):
		want = "chili_run" if jake_ap.has_animation("chili_run") else ""
	if want == "": return
	jake_clip = clip
	jake_ap.play(want, 0.14)

## The legs run at the speed he is going, over whatever the rest of him is playing.
func _run_jake_legs(dt: float) -> void:
	if jake_skel == null or not jake_ap.has_animation("jake_run_eat"): return
	jake_stride += dt * JAKE_CADENCE * (run_spd_now / RUN_SPD) * (1.0 - 0.16 * minf(1.0, jake_fat))
	var an := jake_ap.get_animation("jake_run_eat")
	var at := fposmod(jake_stride, 1.0) * an.length
	for i in an.get_track_count():
		if an.track_get_type(i) != Animation.TYPE_ROTATION_3D: continue
		var bn := String(an.track_get_path(i).get_concatenated_subnames())
		if not (bn.begins_with("thigh") or bn.begins_with("calf") or bn.begins_with("foot") or bn.begins_with("ball")): continue
		jake_skel.set_bone_pose_rotation(jake_skel.find_bone(bn), an.rotation_track_interpolate(i, at))
	if jake_pivot: jake_pivot.position.y += 0.07 * absf(sin(TAU * (jake_stride - 0.12)))

func _apply_jake_fatness(fat: float) -> void:
	if jake_skel == null or jake_exploded: return
	# Round, full beer-and-chili-dog belly expansion (0 -> hilarious balloon right before explosion!)
	var f := clampf(fat, 0.0, 1.38)
	var heft := clampf(f / 1.05, 0.0, 1.0)
	var ph := fposmod(jake_stride, 1.0)
	var step := cos(TAU * 2.0 * (ph - 0.2))       # lowest just after each foot lands
	var swing := heft * (0.25 + 0.75 * heft)      # the bigger, the further it swings
	var bounce := (step + 0.3 * sin(TAU * 4.0 * ph)) * 0.62 * swing
	var jiggle := -step * 0.09 * swing
	var sway := sin(TAU * (ph - 0.3)) * 0.85 * swing
	# the gut is one shape through body, clothes and belt (jake_gut.gd); it leads the song so it shows by the middle
	var gut := clampf(f * 1.25, 0.0, 1.3) + jiggle
	JakeGut.apply(jake_gut, gut, heft * heft + bounce, sway)
	for bn in ["pec_l", "pec_r", "glute_l", "glute_r"]:
		if jake_bones.has(bn):
			jake_skel.set_bone_pose_scale(int(jake_bones[bn]), Vector3.ONE * (1.0 + 0.25 * f))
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

	var sp_m := PlaneMesh.new(); sp_m.size = Vector2(4.2, 4.2)
	var sp_mat := _std_mat(Color.WHITE, 0.14, 0.06, Color("4a060a"), 0.25, true)
	sp_mat.albedo_texture = _make_splat_tex()
	splat_decal = _add_mesh(fx_root, sp_m, sp_mat, Vector3.ZERO, Vector3.ZERO, Vector3.ONE, false)
	splat_decal.visible = false

# ---------------------------------------------------------------- Obstacle & Booster spawning
func _lane_to_z(li: int) -> float:
	return (float(li) - 1.0) * LANE_W

func _spawn_obstacle(wx: float, li: int, kind: String, visual := true) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 0.0, _lane_to_z(li))
	obs_root.add_child(nd)
	var pulse_nodes: Array = []
	var arc: MeshInstance3D = null
	var variant := (li * 5 + int(wx)) % 3

	if kind == "stump":
		arc = _props.add_stumps(nd, variant)
	elif kind == "window":
		if visual:
			nd.position.z = 0.0
			arc = _props.add_gate(nd)
	elif kind == "low":
		var km := _kit_mesh("ObsLow")
		if km:
			var mi := _add_mesh(nd, km, null)
			pulse_nodes.append(mi)
		else:
			var log_m := CylinderMesh.new(); log_m.top_radius = 0.36; log_m.bottom_radius = 0.36; log_m.height = 1.72
			_add_mesh(nd, log_m, _mat_low, Vector3(0.0, 0.40, 0.0), Vector3(90.0, 0.0, 0.0))
	elif kind == "high":
		var km := _kit_mesh("ObsHigh")
		if km:
			_add_mesh(nd, km, null)
		# Animated holographic laser-curtain warning plane between the sculpted stone gate pillars!
		var cur_m := BoxMesh.new(); cur_m.size = Vector3(0.08, 0.86, 1.72)
		var cur_mi := _add_mesh(nd, cur_m, _mat_holo, Vector3(0.0, 1.80, 0.0), Vector3.ZERO, Vector3.ONE, false)
		pulse_nodes.append(cur_mi)
	else:
		var km := _kit_mesh("ObsFull")
		var mi: MeshInstance3D
		if km:
			mi = _add_mesh(nd, km, null)
		else:
			var body_m := BoxMesh.new(); body_m.size = Vector3(1.36, 3.0, 1.66)
			mi = _add_mesh(nd, body_m, _mat_full_body, Vector3(0.0, 1.5, 0.0))
		_props.add_vines(mi, variant)
		pulse_nodes.append(mi)

	obstacles.append({"node": nd, "arc": arc, "kind": kind, "x": wx, "lane": li, "hit": false, "passed": false, "pulse": pulse_nodes})

func _spawn_booster(wx: float, li: int) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 0.0, _lane_to_z(li))
	obs_root.add_child(nd)
	var pad_m := CylinderMesh.new(); pad_m.top_radius = 0.78; pad_m.bottom_radius = 0.84; pad_m.height = 0.05; pad_m.radial_segments = 20
	var pad_mat := _std_mat(Color("28ff66"), 0.15, 0.35, Color("28ff66"), 2.2)
	_add_mesh(nd, pad_m, pad_mat, Vector3(0.0, 0.035, 0.0), Vector3.ZERO, Vector3.ONE, false)
	var spin := Node3D.new(); spin.position = Vector3(0.0, 0.96, 0.0); nd.add_child(spin)
	var km := _kit_mesh("ObsBoost")
	if km:
		_add_mesh(spin, km, null, Vector3.ZERO, Vector3.ZERO, Vector3.ONE * 1.15)
	else:
		var dia_m := BoxMesh.new(); dia_m.size = Vector3(0.52, 0.52, 0.52)
		_add_mesh(spin, dia_m, _mat_boost, Vector3.ZERO, Vector3(45.0, 45.0, 0.0))
	boosters.append({"node": nd, "x": wx, "lane": li, "taken": false, "spin": spin})

static func build_course(seed_: int) -> Array:
	var r := RandomNumberGenerator.new()
	r.seed = seed_
	var rows: Array = []
	var x := 30.0
	var next_boost := 68.0
	for si in SECTIONS.size():
		var sec: Array = SECTIONS[si]
		var spacing: float = sec[1]
		var gates: int = sec[2]
		var stags: int = sec[3]
		if si == 5: x = maxf(x, 86.8 * RUN_SPD)      # nothing during the awkward silence
		var n := int((float(sec[0]) * RUN_SPD - x - gates * 7.0 - stags * 9.8) / spacing)
		var bag: Array = []
		for i in gates: bag.append("window")
		for i in stags: bag.append("stagger")
		var k := 0
		while bag.size() < n:
			bag.append(ROW_CYCLE[(k + si * 2) % ROW_CYCLE.size()] if si > 0 else ["low2", "high2", "stump2", "full2", "low3"][k % 5])
			k += 1
		for i in range(bag.size() - 1, 0, -1):
			var j := r.randi_range(0, i)
			var tmp = bag[i]; bag[i] = bag[j]; bag[j] = tmp
		for kind in bag:
			if kind == "window": x += 3.0             # room to set up the jump
			var row := _make_row(String(kind), r)
			row["x"] = x
			if x >= next_boost and not (kind == "window" or kind == "stagger"):
				var free: Array = []
				for li in 3:
					if not row["cells"].has(li): free.append(li)
				row["boost"] = free[r.randi_range(0, free.size() - 1)] if not free.is_empty() else r.randi_range(0, 2)
				row["boost_x"] = x + spacing * 0.48
				next_boost = x + 248.0
			rows.append(row)
			x += spacing
			if kind == "window": x += 4.0
			elif kind == "stagger": x += 9.8
	return rows

static func _make_row(kind: String, r: RandomNumberGenerator) -> Dictionary:
	var cells := {}
	var row := {"kind": kind, "cells": cells}
	var open := r.randi_range(0, 2)
	match kind:
		"low2", "high2", "full2", "stump2":
			for li in 3:
				if li != open: cells[li] = kind.left(-1)
		"low3", "high3", "stump3":
			for li in 3: cells[li] = kind.left(-1)
		"window":
			for li in 3: cells[li] = "window"
		"tri":
			var ks := ["full", "stump" if r.randf() < 0.5 else "low", "high"]
			var shift := r.randi_range(0, 2)
			for li in 3: cells[li] = ks[(li + shift) % 3]
		"stagger":
			for li in 3:
				if li != open: cells[li] = "full"
			row["extra"] = [10.6, open, ["low", "high", "stump"][r.randi_range(0, 2)]]
		"pair":
			cells[open] = "full"
			cells[(open + 1 + r.randi_range(0, 1)) % 3] = ["low", "high", "stump"][r.randi_range(0, 2)]
	return row

func _schedule_spawns() -> void:
	while _course_i < course.size() and float(course[_course_i]["x"]) < world_x + 56.0:
		var row: Dictionary = course[_course_i]
		_course_i += 1
		var x: float = row["x"]
		if t + (x - world_x) / RUN_SPD > SWELL_T - 2.2: continue
		var cells: Dictionary = row["cells"]
		var gate_built := false
		for li in cells:
			var k: String = cells[li]
			_spawn_obstacle(x, li, k, not gate_built)
			if k == "window": gate_built = true
		if row.has("extra"):
			var ex: Array = row["extra"]
			_spawn_obstacle(x + float(ex[0]), int(ex[1]), String(ex[2]))
		if row.has("boost"):
			_spawn_booster(float(row["boost_x"]), int(row["boost"]))

# ---------------------------------------------------------------- Jake obstacle dodging, shooting & explosion
func _jake_avoid_obstacles() -> void:
	if t >= SWELL_T - 1.5 or jake_shoot_state == "aim": return
	var jx := world_x + gap_dist
	for ob in obstacles:
		var dx := float(ob["x"]) - jx
		if dx > 0.2 and dx < 5.5 and int(ob["lane"]) == jake_lane:
			var k := String(ob["kind"])
			if (k == "low" or k == "stump") and jake_hop_t <= 0.0:
				jake_hop_t = 0.52; _jsfx("rustle", -13.0)
				return
			if k == "window":
				if jake_dive_t <= 0.0: jake_dive_t = 0.62; _jsfx("rustle", -12.0)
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

func _gate_dx() -> float:
	var best := 999.0
	for ob in obstacles:
		if ob["kind"] == "window":
			var dx := float(ob["x"]) - world_x
			if dx > -1.0 and dx < best: best = dx
	return best

func _spawn_bullet(wx: float, li: int) -> void:
	var nd := Node3D.new()
	nd.position = Vector3(wx, 1.08, _lane_to_z(li))
	fx_root.add_child(nd)
	var core := SphereMesh.new(); core.radius = 0.25; core.height = 0.50; core.radial_segments = 10; core.rings = 6
	_add_mesh(nd, core, _mat_bullet)
	var tail := CylinderMesh.new(); tail.top_radius = 0.19; tail.bottom_radius = 0.02; tail.height = 1.25; tail.radial_segments = 8
	_add_mesh(nd, tail, _mat_boost, Vector3(0.66, 0.0, 0.0), Vector3(0.0, 0.0, 90.0))
	bullets.append({"node": nd, "x": wx, "lane": li, "vx": -19.5, "hit": false})
	if _jsfx("squirt", -9.0) == null and sfx_shot_p: sfx_shot_p.play()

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
	for q in _snd_pool: q.stop()
	if _jsfx("burst", -4.0) == null and sfx_boom_p: sfx_boom_p.play()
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

	# 3D sculpted guts: curved sausages, twisted intestine coils, lumpy chili chunks, toasted bun halves, mustard globs & disco confetti!
	var km_saus := _kit_mesh("GutsSausage")
	var km_coil := _kit_mesh("GutsCoil")
	var km_chunk := _kit_mesh("GutsChunk")
	var km_bun := _kit_mesh("GutsBun")
	var mat_intest := _std_mat(Color("e65470"), 0.16, 0.05, Color("5a1020"), 0.25)
	var mat_mustard := _std_mat(Color("ffd000"), 0.18, 0.0, Color("ffaa00"), 0.65)
	var mat_conf_a := _std_mat(Color("00f5ff"), 0.18, 0.4, Color("00f5ff"), 2.1)
	var mat_conf_b := _std_mat(Color("ff2fa0"), 0.18, 0.4, Color("ff2fa0"), 2.1)
	var m_conf := BoxMesh.new(); m_conf.size = Vector3(0.18, 0.025, 0.14)
	var m_fb := SphereMesh.new(); m_fb.radius = 0.16; m_fb.height = 0.30

	for i in 84:
		var kind_i := i % 7
		var mesh_i: Mesh = m_fb
		var mat_i: Material = null
		if kind_i == 0 and km_saus:
			mesh_i = km_saus
		elif kind_i == 1 and km_coil:
			mesh_i = km_coil; mat_i = mat_intest
		elif kind_i == 2 and km_chunk:
			mesh_i = km_chunk
		elif kind_i == 3 and km_chunk:
			mesh_i = km_chunk; mat_i = mat_mustard
		elif kind_i == 4 and km_bun:
			mesh_i = km_bun
		elif kind_i == 5:
			mesh_i = m_conf; mat_i = mat_conf_a
		else:
			mesh_i = m_conf; mat_i = mat_conf_b
		var sc := _rng.randf_range(0.70, 1.35)
		var node := _add_mesh(fx_root, mesh_i, mat_i, origin + Vector3(_rng.randf_range(-0.4, 0.4), _rng.randf_range(-0.3, 0.5), _rng.randf_range(-0.4, 0.4)), Vector3(_rng.randf_range(0, 360), _rng.randf_range(0, 360), 0.0), Vector3.ONE * sc)
		var ang := _rng.randf_range(0.0, TAU)
		var spd := _rng.randf_range(3.5, 12.5)
		var vx := cos(ang) * spd + RUN_SPD * 0.40 + _rng.randf_range(-4.5, 3.0)
		var vy := _rng.randf_range(3.6, 11.8)
		var vz := sin(ang) * spd * 0.85
		guts.append({
			"node": node, "vel": Vector3(vx, vy, vz),
			"rot_vel": Vector3(_rng.randf_range(-10, 10), _rng.randf_range(-10, 10), _rng.randf_range(-10, 10)),
			"radius": 0.11 * sc, "landed": false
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
		jump_t = 0.001
		vel_y = JUMP_V
		slide_t = 0.0
	else:
		_jump_buf = JUMP_BUFFER

func _try_slide() -> void:
	if finished or jake_exploded: return
	# works in mid-air too: the hero lays flat and keeps flying. Swiping again mid-slide makes it last longer.
	if slide_t <= 0.0: _slide_age = 0.0
	slide_t = SLIDE_DUR
	_jump_buf = 0.0

func _process_swipe_delta(pos: Vector2, is_release: bool) -> bool:
	var d: Vector2 = pos - _swipe_start
	var thresh: float = (10.0 if is_release else 14.0) if not _swipe_fired else 34.0
	if d.length() < thresh:
		return false
	# Give horizontal lane swipes a slight edge so slightly angled thumb flicks change lanes reliably.
	if absf(d.y) > absf(d.x) * 1.15:
		if d.y < 0.0: _try_jump()      # also after a first swipe: flick up then down without lifting
		else: _try_slide()
		_swipe_fired = true
		_swipe_start = pos
		return true
	else:
		_try_lane(-1 if d.x < 0.0 else 1)
		_swipe_fired = true
		# Re-anchor start so a long swipe can cross 2 lanes without lifting, while a normal flick moves 1 lane.
		_swipe_start = pos
		return true

func _input(e: InputEvent) -> void:
	if finished or _frozen or m == null or m.paused or m.state != m.S.PLAY: return
	if e is InputEventKey and e.pressed and not e.echo:
		var kc: int = (e as InputEventKey).keycode
		if kc in [KEY_LEFT, KEY_A]: _try_lane(-1)
		elif kc in [KEY_RIGHT, KEY_D]: _try_lane(1)
		elif kc in [KEY_UP, KEY_W, KEY_SPACE]: _try_jump()
		elif kc in [KEY_DOWN, KEY_S, KEY_CTRL]: _try_slide()
	# controller: A jumps, B or X slides, d-pad or left stick changes lane
	elif e is InputEventJoypadButton and e.pressed:
		var code := Pad.code_of(e); var pc: Dictionary = Pad.conf().pad      # the player's own jump and dodge buttons work here too
		if code in pc.jump and pc.jump != Pad.PAD.jump: _try_jump(); return
		if code in pc.dodge: _try_slide(); return
		match (e as InputEventJoypadButton).button_index:
			JOY_BUTTON_A, JOY_BUTTON_Y, JOY_BUTTON_DPAD_UP: _try_jump()
			JOY_BUTTON_B, JOY_BUTTON_X, JOY_BUTTON_DPAD_DOWN: _try_slide()
			JOY_BUTTON_DPAD_LEFT: _try_lane(-1)
			JOY_BUTTON_DPAD_RIGHT: _try_lane(1)
			JOY_BUTTON_START: m.set_paused(true)
	elif e is InputEventJoypadMotion:
		var jm := e as InputEventJoypadMotion
		if jm.axis == JOY_AXIS_LEFT_X:
			var dir := 1 if jm.axis_value > 0.55 else (-1 if jm.axis_value < -0.55 else 0)
			if dir != 0 and dir != _stick_x: _try_lane(dir)
			if dir != 0 or absf(jm.axis_value) < 0.3: _stick_x = dir
		elif jm.axis == JOY_AXIS_LEFT_Y:
			if jm.axis_value > 0.65 and not _stick_down:
				_stick_down = true
				_try_slide()
			elif jm.axis_value < 0.3: _stick_down = false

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
				if not _swipe_fired:
					_process_swipe_delta(pos, true)
				_swipe_id = -1
				_swipe_fired = false
			return true
	elif e is InputEventScreenDrag:
		var de := e as InputEventScreenDrag
		if _swipe_id >= 0 and de.index == _swipe_id:
			_process_swipe_delta(pos, false)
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
	run_spd_now = spd

	var target_z := _lane_to_z(lane)
	var prev_z := lane_z
	lane_z = lerpf(lane_z, target_z, 1.0 - exp(-18.0 * dtc))
	lane_vel = clampf((lane_z - prev_z) / maxf(dtc, 0.001) / 14.0, -1.0, 1.0)

	if jump_t > 0.0:
		jump_t += dtc
		hero_y += vel_y * dtc - 0.5 * GRAVITY * dtc * dtc
		vel_y -= GRAVITY * dtc
		if hero_y <= 0.0:
			hero_y = 0.0; vel_y = 0.0; jump_t = 0.0
			_land_dust()
			if _jump_buf > 0.0:
				_jump_buf = 0.0
				_try_jump()
	_jump_buf = maxf(0.0, _jump_buf - dtc)
	if slide_t > 0.0:
		_slide_age += dtc
		slide_t = maxf(0.0, slide_t - dtc)
		if jump_t > 0.0: slide_t = maxf(slide_t, 0.32)   # stays flat until landing, then skids on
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
	elif slide_t > 0.0:
		h_act = "slide"; h_at = minf(_slide_age / SLIDE_DUR, 0.5) if slide_t > 0.11 else 1.0 - slide_t / SLIDE_DUR
	elif jump_t > 0.0:
		h_act = "jump"; h_at = clampf(0.5 - vel_y / (2.0 * JUMP_V), 0.02, 0.98)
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
			var sp_mat := splat_decal.material_override as StandardMaterial3D      # the splat dries up right after the burst
			var fade_k := 1.0 - clampf((explode_t - 1.65) / 0.55, 0.0, 1.0)
			if sp_mat: sp_mat.albedo_color.a = fade_k
			if fade_k <= 0.0: splat_decal.visible = false
		return

	if t >= EXPLODE_T:
		_trigger_jake_explosion()
		return

	var base_fat := pow(clampf(t / SWELL_T, 0.0, 1.0), 1.05)
	var pre_pop := smoothstep(SWELL_T, EXPLODE_T, t) * 0.36
	jake_fat = base_fat + pre_pop + 0.025 * beat_pulse * base_fat

	# Jake smartly avoids obstacles & hops low barriers so he never clips through totems!
	_jake_avoid_obstacles()
	if t >= SWELL_T and not _swelling: _swelling = true; _jsfx("swell", -6.0)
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
		if jake_hop_t <= 0.0: _jsfx("land", lerpf(-19.0, -10.0, minf(jake_fat, 1.0)))
		jake_y = sin((1.0 - jake_hop_t / 0.52) * PI) * 1.35
	else:
		jake_y = 0.0
	var dive := 0.0
	if jake_dive_t > 0.0:
		jake_dive_t = maxf(0.0, jake_dive_t - dt)
		if jake_dive_t <= 0.0: _jsfx("land", lerpf(-16.0, -9.0, minf(jake_fat, 1.0)))
		var du := 1.0 - jake_dive_t / 0.62
		jake_y = sin(du * PI) * 1.55
		dive = clampf(sin(du * PI) * 1.5, 0.0, 1.0)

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
			if jake_shoot_cd <= 0.0 and _gate_dx() > 30.0:      # never aims right before a gate
				jake_shoot_state = "aim"
				jake_shoot_t = 0.0
				jake_shoot_lane = lane
				jake_lane = lane
				_jsfx("aim", -9.0)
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
			_shots_fired += 1
			jake_shoot_cd = SHOT_GAPS[_shots_fired % SHOT_GAPS.size()]
			if t >= 93.75: jake_shoot_cd -= 1.0
			elif t >= 67.5 and t < 85.0: jake_shoot_cd += 3.4

	var jx_pos := world_x + gap_dist
	if jake_pivot:
		var waddle_roll := sin(t * 7.8) * (0.04 + 0.11 * minf(1.0, jake_fat))
		var swell_vib := Vector3(_rng.randf_range(-0.07, 0.07), _rng.randf_range(-0.05, 0.05), _rng.randf_range(-0.07, 0.07)) if t >= SWELL_T else Vector3.ZERO
		jake_pivot.position = Vector3(jx_pos - 0.95 * dive, jake_y, jake_z) + swell_vib
		var gut := clampf(jake_fat * 1.4, 0.0, 1.38)      # ahead of the song so it shows by the middle; the camera is behind him: he swells sideways and turns his belly to it, or the joke is hidden
		jake_pivot.scale = Vector3.ONE * 1.18      # the swelling is all in the shapes, so what he carries keeps its size
		jake_pivot.rotation = Vector3(1.38 * dive, PI * 0.5 - 0.95 * minf(1.0, gut) * (1.0 - dive), waddle_roll)
	if jake_shadow:
		jake_shadow.position = Vector3(jx_pos, 0.035, jake_z)

	if jake_ap:
		var spd_anim := 1.15 - 0.18 * minf(1.0, jake_fat)
		if t >= SWELL_T: spd_anim = 1.45
		jake_ap.speed_scale = 1.0
		jake_ap.advance(dt * spd_anim)
		var was := jake_stride
		_run_jake_legs(dt)
		jake_dt = dt
		_jake_noises(was)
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
			var h := 0.08 if is_blackout else (0.10 + (0.42 * beat_pulse + 0.14) * (0.5 + 0.5 * sin(t * 6.5 + float(bi) * 0.9)))
			eq_mm.set_instance_transform(bi, Transform3D(Basis.IDENTITY.scaled(Vector3(EQ_W, h, 1.0)), Vector3(bx, h * 0.5, -3.72)))
		if ch["ball"] != null:
			(ch["ball"] as Node3D).rotation.y += dt * 1.65
		for vn in ch["vines"]:
			(vn as Node3D).rotation.z = sin(t * 3.4 + (vn as Node3D).position.z) * 0.10

	# Sweeping disco-ball light reflections on the runway!
	if disco_dots_piv:
		disco_dots_piv.position = Vector3(world_x + 3.0, 0.0, 0.0)
		disco_dots_piv.rotation.y = t * 0.85
		disco_dots_piv.visible = not is_blackout

	var col_a := Color("ff3ea8")
	var col_b := Color("00f5ff")
	var col_eq := Color("39ff14")
	var amb_e := 0.72
	var sun_e := 1.55
	var laser_a := 0.24
	var fog_col := Color("1e083a")

	if t < 7.5:
		var k := clampf(t / 7.5, 0.25, 1.0)
		amb_e = lerpf(0.34, 0.72, k); sun_e = lerpf(0.85, 1.55, k); laser_a = 0.16 * k
	elif t >= 37.0 and t < 52.3:
		col_a = Color("ffd000"); col_b = Color("00c8ff"); col_eq = Color("ff44cc")
		fog_col = Color("0c1640"); laser_a = 0.28
	elif t >= 52.3 and t < 67.3:
		var hue := fposmod(t * 0.35, 1.0)
		col_a = Color.from_hsv(hue, 0.90, 1.0)
		col_b = Color.from_hsv(fposmod(hue + 0.38, 1.0), 0.90, 1.0)
		col_eq = Color.from_hsv(fposmod(hue + 0.68, 1.0), 0.90, 1.0)
		amb_e = 0.80 + 0.16 * beat_pulse; laser_a = 0.32
	elif t >= 67.3 and t < 84.8:
		col_a = Color("9b59ff"); col_b = Color("ffb833"); col_eq = Color("c084fc")
		fog_col = Color("140626"); amb_e = 0.46; sun_e = 1.02; laser_a = 0.15
	elif is_blackout:
		amb_e = 0.05; sun_e = 0.12; laser_a = 0.0; fog_col = Color("020106")
	elif t >= 86.25 and t < 93.75:
		var rk := clampf((t - 86.25) / 7.5, 0.0, 1.0)
		amb_e = lerpf(0.22, 0.86, rk); sun_e = lerpf(0.50, 1.62, rk)
		laser_a = lerpf(0.08, 0.34, rk) * (0.5 + 0.5 * sin(t * 24.0))
		col_a = Color("ff1e66"); col_b = Color("00ffff")
	elif t >= 93.75:
		var hue2 := fposmod(t * 0.55, 1.0)
		col_a = Color.from_hsv(hue2, 0.92, 1.0)
		col_b = Color.from_hsv(fposmod(hue2 + 0.45, 1.0), 0.92, 1.0)
		col_eq = Color("39ff14")
		amb_e = 0.82 + 0.20 * beat_pulse; sun_e = 1.62; laser_a = 0.36
		fog_col = Color("240638")

	var em_k := 0.06 if is_blackout else 1.0
	_mat_tile_a.emission = col_a; _mat_tile_a.emission_energy_multiplier = (0.58 + 0.56 * beat_pulse) * em_k
	_mat_tile_b.emission = col_b; _mat_tile_b.emission_energy_multiplier = (0.52 + 0.48 * beat_pulse) * em_k
	_mat_rail.emission = col_b; _mat_rail.emission_energy_multiplier = (1.6 + 1.1 * beat_pulse) * em_k
	_mat_eq.emission = col_eq.lerp(Color("3a1c8c"), 0.75); _mat_eq.albedo_color = Color("241050"); _mat_eq.emission_energy_multiplier = (0.6 + 0.5 * beat_pulse) * em_k
	_mat_dot_a.emission = col_b; _mat_dot_b.emission = col_a
	env.ambient_light_energy = amb_e
	env.fog_light_color = fog_col
	sun.light_energy = sun_e

	if hero_rim:
		hero_rim.position = Vector3(world_x - 0.8, 2.5 + hero_y, lane_z + 2.4)
		hero_rim.light_energy = 0.35 if is_blackout else 2.6

	disco_spot.position = Vector3(world_x + 1.8, 7.8, 1.8)
	disco_spot.look_at(Vector3(world_x + 2.2, 0.7, lane_z))
	disco_spot.light_color = col_a
	disco_spot.light_energy = 0.35 if is_blackout else (4.4 + 2.2 * beat_pulse)

	jake_spot.position = Vector3(world_x + gap_dist - 1.0, 7.2, jake_z + 2.4)
	jake_spot.look_at(Vector3(world_x + gap_dist, 1.25, jake_z))
	jake_spot.light_energy = 6.2 if is_blackout else (5.6 + 1.4 * beat_pulse)
	jake_spot.light_color = Color("ff4422") if (t >= SWELL_T and not jake_exploded and sin(t * 26.0) > 0.0) else Color("fff4cc")

	for ls in lasers:
		var piv: Node3D = ls["pivot"]
		var lm: ShaderMaterial = ls["mat"]
		var bc: Color = ls["base_col"]
		piv.position = Vector3(world_x + float(ls["dx"]), 11.4, float(ls["z"]))
		piv.rotation_degrees = Vector3(24.0 + 18.0 * sin(t * float(ls["spd"]) + float(ls["ph"])), 0.0, 26.0 * cos(t * float(ls["spd"]) * 0.8 + float(ls["ph"])))
		lm.set_shader_parameter("beam_color", Color(bc.r, bc.g, bc.b, laser_a * (0.75 + 0.45 * beat_pulse)))
		lm.set_shader_parameter("time_s", t)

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
		if ob["arc"] != null:
			var frames: Array = _props.fence_frames() if kind == "window" else _props.arc_frames()
			(ob["arc"] as MeshInstance3D).mesh = frames[(int(t * 18.0) + ol * 2) % frames.size()]
		var half_w := 1.03 if kind == "window" else 0.78      # no slipping between lanes through the gate
		if not bool(ob["hit"]) and absf(ox - world_x) < 0.72 and absf(_lane_to_z(ol) - lane_z) < half_w:
			if _touches(kind):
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

	var keep_guts: Array = []
	for g in guts:
		var nd: Node3D = g["node"]
		if bool(g["landed"]):
			# they sit for a beat after hitting the floor, then pop away so the stage is clear
			var rest: float = float(g.get("rest", 0.0)) + dt
			g["rest"] = rest
			if rest > 0.55:
				var k: float = clampf(1.0 - (rest - 0.55) / 0.40, 0.0, 1.0)
				nd.scale = (g["base"] as Vector3) * (k * k)
				if k > 0.0:
					keep_guts.append(g)
				else:
					nd.queue_free()
			else:
				keep_guts.append(g)
			continue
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
				g["rest"] = 0.0
				nd.scale = Vector3(nd.scale.x * 1.48, nd.scale.y * 0.34, nd.scale.z * 1.48)
				g["base"] = nd.scale
		g["vel"] = vel
		keep_guts.append(g)
	guts = keep_guts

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

func _touches(kind: String) -> bool:
	var top := hero_y + (SLIDE_H if slide_t > 0.0 else HERO_H)
	for span in SOLID[kind]:
		if float(span[0]) < top and float(span[1]) > hero_y: return true
	return false

func _land_dust() -> void:
	_spawn_spark_burst(Vector3(world_x, 0.1, lane_z), Color("00f5ff"), 6)

func _take_fail(_src: String) -> void:
	if invuln_t > 0.0 or finished or jake_exploded: return
	var god: bool = (m and m.cheat) or (has_meta("god") and bool(get_meta("god")))
	if has_meta("trace"): print("jake: HIT %s t=%.2f x=%.1f lane=%d y=%.2f slide=%.2f near=%s" % [_src, t, world_x, lane, hero_y, slide_t, str(obstacles.filter(func(o): return absf(float(o["x"]) - world_x) < 9.0).map(func(o): return "%s%d@%.1f" % [o["kind"], o["lane"], float(o["x"]) - world_x]))])
	hits_taken += 1
	stumble_t = STUMBLE_DUR
	invuln_t = INVULN_DUR
	hit_flash = 0.85
	if m: m.shake = maxf(m.shake, 0.28)
	if sfx_hit_p: sfx_hit_p.play()
	if _src == "shot": _jsfx("splash", -9.0)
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

func _draw_txt(f: Font, pos: Vector2, txt: String, sz: int, col: Color) -> void:
	m.draw_string(f, pos + Vector2(1.2, 1.4), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, Color(0.0, 0.0, 0.0, col.a * 0.78))
	m.draw_string(f, pos, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, sz, col)

func draw_hud(R: float) -> void:
	var f: Font = _hud_font if _hud_font != null else ThemeDB.fallback_font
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
	var bx := 12.0; var by := 8.0; var bw := 188.0; var bh := 34.0
	m.draw_rect(Rect2(bx, by, bw, bh), Color(0.04, 0.02, 0.10, 0.80))
	var strip_col := Color("00f5ff") if gap_step == 0 else (Color("ffd000") if gap_step == 1 else Color("ff2e55"))
	m.draw_rect(Rect2(bx, by, bw, bh), strip_col, false, 1.4)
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
	_draw_txt(f, Vector2(bx + 8, by + 28), dist_lbl, 11, dist_col)

	# Sleek backed Score + Song Timer pill (legible over bright disco balls & lasers!)
	var rem := maxf(0.0, SONG_LEN - t)
	var tm_s := "%d:%02d" % [int(rem) / 60, int(rem) % 60]
	var sr := Rect2(R - 182, 8, 128, 34)
	m.draw_rect(sr, Color(0.04, 0.02, 0.10, 0.80))
	m.draw_rect(sr, Color("ff2fa0"), false, 1.2)
	_draw_txt(f, Vector2(sr.position.x + 8, sr.position.y + 16), "SCORE %d" % score, 13, Color("ffd32a"))
	_draw_txt(f, Vector2(sr.position.x + 8, sr.position.y + 30), "LEFT %s" % tm_s, 11, Color("c4b5fd"))

	if jake_shoot_state == "aim":
		var warn := "JAKE'S AIMING! DODGE!"
		var ww := f.get_string_size(warn, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
		m.draw_rect(Rect2(R * 0.5 - ww * 0.5 - 12, 44, ww + 24, 26), Color(0.55, 0.04, 0.12, 0.86))
		m.draw_rect(Rect2(R * 0.5 - ww * 0.5 - 12, 44, ww + 24, 26), Color("ffe600"), false, 1.2)
		_draw_txt(f, Vector2(R * 0.5 - ww * 0.5, 62), warn, 17, Color("ffe600"))

	if t >= 85.0 and t <= 86.2 and not finished:
		var sil := "(awkward silence... munch munch)"
		var sw2 := f.get_string_size(sil, HORIZONTAL_ALIGNMENT_LEFT, -1, 14).x
		m.draw_rect(Rect2(R * 0.5 - sw2 * 0.5 - 12, 48, sw2 + 24, 24), Color(0.0, 0.0, 0.0, 0.78))
		_draw_txt(f, Vector2(R * 0.5 - sw2 * 0.5, 64), sil, 14, Color("e2e8f0"))

	if jake_exploded and explode_t < 2.6:
		var boom_txt := "JAKE POPPED!! CHILI GUTS EVERYWHERE!"
		var bw2 := f.get_string_size(boom_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 19).x
		m.draw_rect(Rect2(R * 0.5 - bw2 * 0.5 - 14, 46, bw2 + 28, 30), Color(0.06, 0.02, 0.12, 0.88))
		m.draw_rect(Rect2(R * 0.5 - bw2 * 0.5 - 14, 46, bw2 + 28, 30), Color("ffdd00"), false, 1.3)
		_draw_txt(f, Vector2(R * 0.5 - bw2 * 0.5, 68), boom_txt, 19, Color("ffdd00"))

	if t < 5.5 and not finished:
		var a := clampf(1.0 - maxf(0.0, t - 4.0) / 1.5, 0.0, 1.0)
		var hint := "SWIPE LEFT/RIGHT: LANES   UP: JUMP   DOWN: SLIDE"
		if not Input.get_connected_joypads().is_empty(): hint = "STICK: LANES   A: JUMP   B: SLIDE"
		var hw := f.get_string_size(hint, HORIZONTAL_ALIGNMENT_LEFT, -1, 12).x
		m.draw_rect(Rect2(R * 0.5 - hw * 0.5 - 12, m.FH - 30, hw + 24, 22), Color(0.04, 0.02, 0.10, 0.78 * a))
		_draw_txt(f, Vector2(R * 0.5 - hw * 0.5, m.FH - 15), hint, 12, Color(1, 1, 1, a))

	var gdx := _gate_dx()
	if gdx < 24.0 and not finished and jake_shoot_state != "aim":
		var tip := "A, THEN B IN MID-AIR!" if not Input.get_connected_joypads().is_empty() else "SWIPE UP, THEN DOWN IN MID-AIR!"
		var tw := f.get_string_size(tip, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
		m.draw_rect(Rect2(R * 0.5 - tw * 0.5 - 12, 44, tw + 24, 26), Color(0.03, 0.18, 0.26, 0.86))
		m.draw_rect(Rect2(R * 0.5 - tw * 0.5 - 12, 44, tw + 24, 26), Color("19e6ff"), false, 1.3)
		_draw_txt(f, Vector2(R * 0.5 - tw * 0.5, 62), tip, 17, Color("b8f6ff"))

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
	for g in guts: (g["node"] as Node3D).queue_free()
	guts.clear()
	if splat_decal: splat_decal.visible = false
	if sun: sun.shadow_enabled = false
	if vp:
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		vp.msaa_3d = Viewport.MSAA_DISABLED
		vp.size = Vector2i(2, 2)
	if hero_h3d != null:
		if hero_h3d.vp != null:
			hero_h3d.vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
			hero_h3d.vp.size = Vector2i(2, 2)
		if hero_h3d.pvp != null:
			hero_h3d.pvp.render_target_update_mode = SubViewport.UPDATE_DISABLED
			hero_h3d.pvp.size = Vector2i(2, 2)

func _exit_tree() -> void:
	on_finish()
	hero_h3d = null

# ---------------------------------------------------------------- QA / Bot hooks (shotter.gd jake mode)
func qa_jump(sec: float, step_override: int = -1) -> void:
	t = sec
	world_x = sec * RUN_SPD
	# Reset transient states cleanly so each QA still is completely isolated
	jump_t = 0.0; vel_y = 0.0; _jump_buf = 0.0; hero_y = 0.0; slide_t = 0.0; stumble_t = 0.0; boost_t = 0.0; invuln_t = 0.0; jake_dive_t = 0.0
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
	for g in guts: (g["node"] as Node3D).queue_free()
	guts.clear()
	if splat_decal:
		splat_decal.visible = false
		var spm := splat_decal.material_override as StandardMaterial3D
		if spm: spm.albedo_color.a = 1.0
	if jake_exploded:      # re-arm the explosion for a clean QA still
		jake_exploded = false; explode_t = 0.0
		if jake_model: jake_model.visible = true
		if jake_shadow: jake_shadow.visible = true
		if exp_flash_sph: exp_flash_sph.visible = false
	_course_i = 0
	while _course_i < course.size() and float(course[_course_i]["x"]) < world_x + 3.0:
		_course_i += 1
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

## QA player: looks at the next row, walks to its easiest lane, then jumps / slides / does the gate move.
func bot_step() -> void:
	if finished or jake_exploded: return
	var near := 999.0
	for ob in obstacles:
		var dx := float(ob["x"]) - world_x
		if dx > -0.75 and dx < near: near = dx      # not before the last row is fully behind
	var cells := {}
	for ob in obstacles:
		if absf(float(ob["x"]) - world_x - near) < 0.1: cells[int(ob["lane"])] = String(ob["kind"])
	var cost := {"low": 1.0, "stump": 1.0, "high": 1.0, "window": 2.0, "full": 9.0}
	var best := lane
	var best_c := 99.0
	for li in 3:
		var c: float = float(cost.get(cells.get(li, ""), 0.0)) + 0.1 * absi(li - lane)
		if c < best_c: best_c = c; best = li
	if best != lane and near > 1.6 and near < 12.0 and jump_t <= 0.0:
		_try_lane(signi(best - lane)); return
	for bul in bullets:     # duck an arriving shot first, on the ground or in mid-air (the jump arc carries on)
		var bdx := float(bul["x"]) - world_x
		if int(bul["lane"]) == lane and bdx > -0.6 and bdx < 6.5 and slide_t < 0.2 and (hero_y < 0.85 or vel_y < 0.0):
			# if the row right ahead needs a jump, take off first (jumping cancels a ground slide), then flatten
			var k: String = cells.get(lane, "")
			if (k == "low" or k == "stump") and near < 5.6 and jump_t <= 0.0: _try_jump()
			_try_slide()
			return
	var mine: String = cells.get(lane, "") if near < 5.4 else ""
	if mine == "window":
		if jump_t <= 0.0: _try_jump()
		else: _try_slide()
	elif (mine == "low" or mine == "stump") and near < 4.6 and jump_t <= 0.0:
		_try_jump()
	elif mine == "high" and near < 4.8 and slide_t < (near + 0.9) / RUN_SPD:
		_try_slide()
	elif mine == "":
		if gap_step > 0:
			for b in boosters:
				var dx := float(b["x"]) - world_x
				if dx > 2.5 and dx < mini(9.5, int(near)) and int(b["lane"]) != lane: _try_lane(signi(int(b["lane"]) - lane))

func qa_info() -> String:
	var clips := jake_ap.get_animation_list() if jake_ap else PackedStringArray()
	return "t=%.2f x=%.1f lane=%d gap=%d fat=%.2f jake_clip=%s bones=%d fat_bs=%d obs=%d boosts=%d hits=%d shots=%d clips=%d guts=%d splat=%s" % [
		t, world_x, lane, gap_step, jake_fat, jake_clip, jake_bones.size(), jake_fat_bs,
		obstacles.size(), boosts_got, hits_taken, shots_taken, clips.size(), guts.size(),
		str(splat_decal != null and splat_decal.visible)
	]
