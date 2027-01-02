extends Node
# Jake, round two: a platform brawl on the temple roof. Percent damage, three lives each, knock him off the screen. One to four players, each on his own
# controller (lobby.gd): all of them against Jake, everybody for himself, or two teams. Who can fight is in roster.gd. Same interface to main.gd as the
# other boss levels. fighter.tscn is a fighter (states/ is what he does in each state), camera_rig.gd the camera, moves_*.gd is what they can do, brain.gd plays Jake, pad.gd reads the player.
const A = preload("res://scripts/fight/anim.gd")
const Toon = preload("res://scripts/fight/toon.gd")
const FighterScene = preload("res://scripts/fight/fighter.tscn")
# the strikes that are not a move's own hitbox
const GUN_SHOT = preload("res://scripts/fight/attacks/jake/gun_shot.tres")
const BALL_ITEM = preload("res://scripts/fight/attacks/jake/ball_item.tres")
const QUAKE = preload("res://scripts/fight/attacks/hero/bellyflop_quake.tres")
const POWER_BURST = preload("res://scripts/fight/attacks/shared/power_up_burst.tres")
const MAMA_YELL = preload("res://scripts/fight/attacks/mama/yell_blast.tres")      # her side-B yell blowback
# projectile strikes: data in attacks/<who>/<name>.tres (see _proj_atk / fire_proj notes below)
const PROJ_DEFAULT = preload("res://scripts/fight/attacks/shared/proj_default.tres")
const PROJ_KISS = preload("res://scripts/fight/attacks/jeff/kiss.tres")                  # Jeff side B
const PROJ_JEFF_TURD = preload("res://scripts/fight/attacks/jeff/jeff_turd.tres")        # Jeff down B
const PROJ_JEFF_CONFETTI = preload("res://scripts/fight/attacks/jeff/jeff_confetti.tres")  # Jeff up B
const PROJ_RAINBOW_BEAM = preload("res://scripts/fight/attacks/jeff/rainbow_beam.tres")  # Jeff neutral B
const PROJ_RAINBOW_BEAM_FULL = preload("res://scripts/fight/attacks/jeff/rainbow_beam_full.tres")  # ... fully charged
const PROJ_DIVA_FLASH = preload("res://scripts/fight/attacks/jeff/diva_flash.tres")
const PROJ_TSHIRT = preload("res://scripts/fight/attacks/patrick/tshirt.tres")           # Patrick side B
const PROJ_PAT_TURD = preload("res://scripts/fight/attacks/patrick/pat_turd.tres")       # Patrick neutral B, no charge
const PROJ_PAT_TURD_FULL = preload("res://scripts/fight/attacks/patrick/pat_turd_full.tres")  # Patrick neutral B, full charge
const PROJ_PAT_GEYSER = preload("res://scripts/fight/attacks/patrick/pat_geyser.tres")   # Patrick up B
const PROJ_SWADDLE = preload("res://scripts/fight/attacks/mama/swaddle.tres")
const PROJ_WARP_POP = preload("res://scripts/fight/attacks/mama/warp_pop.tres")          # Mama up B arrival
const PROJ_TOAST_CRUMB = preload("res://scripts/fight/attacks/freshtoast2/toast_crumb.tres")  # freshtoast2 neutral B
const PROJ_HAIRBALL = preload("res://scripts/fight/attacks/cam/hairball.tres")                  # Cam neutral B (cat hairball)
const PROJ_CAT = preload("res://scripts/fight/attacks/cam/cat_pounce.tres")                      # Cam: the cat's pounce (3 furballs or a grab)
const PROJ_SLIP = preload("res://scripts/fight/attacks/hero/puke_slip.tres")                      # butter slick slip (reuses the puddle's)
const MamaMoves = preload("res://scripts/fight/moves_mama.gd")
const Gift = preload("res://scripts/fight/states/gift.gd")      # gift state constants (OFFER_X / OFFER_HOLD)
const CribScript = preload("res://scripts/fight/crib.gd")
const BLOB_COL := Color(0.11, 0.08, 0.20)   # toon contact blob: crisp dark-violet ellipse under each grounded fighter
const BLOB_ALPHA := 0.62

# ---- the contracts the fight hangs on (player_index: his place in `fighters`)
signal hit_landed(attacker, defender, attack_data)     # a hit got through; attack_data is the AttackData as it hit, charge and all
signal fighter_ko(player_index)                        # he crossed a knock-out line
const Pad = preload("res://scripts/fight/pad.gd")
const Roster = preload("res://scripts/fight/roster.gd")
const Lobby = preload("res://scripts/fight/lobby.gd")
const Brain = preload("res://scripts/fight/brain.gd")
const Arena = preload("res://scripts/fight/arena.gd")
const ArenaShip = preload("res://scripts/fight/arena_ship.gd")
const Save = preload("res://scripts/save.gd")
const TouchArt = preload("res://scripts/fight/touch_art.gd")
const TEMPLE_BLAST := Rect2(-19.56, -13.68, 39.12, 38.83)      # Melee Battlefield blast lines (side 155.6, top 200, bottom 108.8 units) scaled to our stage width 17.2 / 136.8
var HALF := 8.6
var DEPTH := 1.7
var PLATS: Array = Arena.PLATS
var ROUND := 1.5
var BLAST: Rect2 = TEMPLE_BLAST
var cam_lo := Vector2(-11.0, -3.5)
var cam_hi := Vector2(11.0, 9.0)
var stage_id := ""
func edge_x(y: float) -> float: return arena.edge_x(y) if arena != null else Arena.edge_x(y)
const DT := 1.0 / 60.0
# switch the fight stage (built before the fighters): "temple" = the old disco roof, "ship" = the bigger space rocket ship
func _use_stage(id: String) -> void:
	if id == "" or (id == stage_id and arena != null): return
	stage_id = id
	if arena != null: world.remove_child(arena); arena.queue_free(); arena = null
	if id == "ship":
		arena = ArenaShip.new(); HALF = ArenaShip.HALF; DEPTH = ArenaShip.DEPTH; ROUND = ArenaShip.ROUND; PLATS = ArenaShip.PLATS.duplicate(true); BLAST = ArenaShip.BLAST; cam_lo = ArenaShip.CAM_LO; cam_hi = ArenaShip.CAM_HI
	else:
		arena = Arena.new(); HALF = 8.6; DEPTH = 1.7; ROUND = Arena.ROUND; PLATS = Arena.PLATS.duplicate(true); BLAST = TEMPLE_BLAST; cam_lo = Vector2(-11.0, -3.5); cam_hi = Vector2(11.0, 9.0)
	world.add_child(arena); arena.build(mobile); Toon.apply(arena, "env")
	if fx != null: fx.cam = arena.cam
	if camera != null: camera.setup(self, arena.cam)
var rng := RandomNumberGenerator.new()      # the fight's own dice: the faces roll the engine's on the clock
var camera                              # camera_rig.gd
var owed := 0.0                           # fight time not yet posed
const FONT := "res://fonts/game_font.tres"
var m
var first_person := true
var vp: SubViewport
var world: Node3D
var arena
var fx
var mode := "coop"               # coop: the players against Jake | ffa | teams
var solo := true                # one player against one computer: his slow motion, his names for them
var lobby = null                # while they choose (lobby.gd)
var fighters: Array = []
var pads: Array = []            # what each fighter is steered with; null = the computer
var brains: Array = []          # ...and the computer's players
var pad                         # the first player's: the touch screen draws this one
var brain                       # the first computer player: Jake, in the story
var hero                        # the first fighter
var jake                        # the last one: in the story, Jake
var winners: Array = []
var lost := {}                  # slot -> true: his controller has gone
var bullets: Array = []
var beams: Array = []           # Jeff's rainbow wrist beams (visual + lifetime; the hit itself lands when it fires)
var phase := "intro"            # lobby | intro | ready | fight | end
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
var bump := {}                  # slot -> how hard his panel still shakes
var font: Font
var finished := false
var frozen := false
var mobile := false
var cut                         # intro and outro (cut.gd)
var snd := {}
var took := {}
var chans: Array = []
var snd_log := false            # QA: record every sfx played as [clock, name, vol] in snd_events
var snd_events: Array = []
var qa_bot = null               # test: the computer plays the hero too
var trails := {}
var puffs := 0      # marks left along an air dodge (the tests count them)
var guard_m := {}
var aura := {}
var ground_m := {}      # soft contact shadows under the fighters (grounding on the busy disco floor)
var puke                        # everything the heroes bring up (puke.gd)
var zones: Array = []           # lasting stage zones the specials leave: stink (Jeff), mud (Patrick), butter (FreshToast2), spot (Jeff's runway)
var cats: Array = []            # Cam's cat waiting to pounce: [{by, tg, t}]
var baby = null                 # Trashy Mama's special (baby.gd)
var crib = null                 # the crib that pops up when she cuts the cord (crib.gd)
var gifts: Array = []            # ice cream cones carried by a foe Mama's side-B cry drew in (side_b) 
var final_ko := false
var result := ""
var danger_t := 0.0
var end_t := 0.0
const ENDLESS := 1000000           # the stock count an infinite-lives match starts with: nobody can lose that many
var lives_set := 3               # lives per fighter this match, from the lobby (-1 = infinite)
var test := false               # the test level (2-1): the lobby, and back to it after every fight; the real one is one player against Jake
var practice := false           # 2-1 test level: dummy Jake who only recovers, no intro

func _ready() -> void:
	mobile = OS.has_feature("mobile") or OS.has_feature("android"); font = load(FONT); rng.randomize()
	vp = SubViewport.new(); vp.own_world_3d = true; vp.msaa_3d = Viewport.MSAA_DISABLED if mobile else Viewport.MSAA_2X; vp.size = Vector2i(1280, 600) if mobile else Vector2i(1544, 720); vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; add_child(vp)
	world = Node3D.new(); vp.add_child(world)
	_use_stage("temple")
	fx = preload("res://scripts/fight/fx.gd").new(); world.add_child(fx); fx.cam = arena.cam
	camera = preload("res://scripts/fight/camera_rig.gd").new(); world.add_child(camera); camera.setup(self, arena.cam)
	hit_landed.connect(_on_hit_landed); fighter_ko.connect(_on_fighter_ko); Input.joy_connection_changed.connect(_on_joy)
	puke = preload("res://scripts/fight/puke.gd").new(); world.add_child(puke); puke.build(self); _audio()
	cut = preload("res://scripts/fight/cut.gd").new()
	test = practice; practice = false
	if test and not Lobby.quick: lobby = Lobby.new(); lobby.open(self)
	else: begin("practice" if test else "coop", [Lobby.seat("hero", Pad.ANY)])

# one fighter, standing on the roof: also how the lobby shows them
func enlist(q: Dictionary, i: int) -> Object:
	var rg = Roster.rig(q.who); world.add_child(rg); rg.build(self); rg.scale = Vector3.ONE * float(Roster.of(q.who).scale)
	var b = FighterScene.instantiate(); world.add_child(b); b.setup(self, q.who, rg, Roster.moves(q.who))
	b.slot = i; b.seat = int(q.get("seat", i)); b.human = q.dev != Pad.CPU; b.team = int(q.get("team", i)); b.skin = int(q.get("skin", 0)); b.cheater = bool(q.get("cheater", false)); rg.outfit(b.skin); Toon.apply(rg, "default"); return b

# seats: what the lobby hands over, in order [{who, dev, team, seat, skin}]. ready: their fighters if they are standing there already
func begin(how: String, seats: Array, ready := [], stage := "temple", lives := 3) -> void:
	clear_zones()
	practice = how == "practice"; mode = "coop" if practice else how; lobby = null; _use_stage(stage); lives_set = lives if lives > 0 else -1; var them := seats.duplicate(); ready = ready.duplicate()
	if mode == "coop":
		for q in them: q["team"] = 0
		them.append({"who": Roster.BOSS, "dev": Pad.CPU, "team": 1, "seat": Roster.MAX_PLAYERS, "skin": 0})
	elif mode == "ffa": for i in them.size(): them[i]["team"] = i
	fighters = []; pads = []; brains = []; pad = null; solo = them.size() == 2 and mode == "coop"
	for i in them.size():
		var q: Dictionary = them[i]; var b = ready[i] if i < ready.size() and ready[i] != null else enlist(q, i)
		b.slot = i; b.seat = int(q.get("seat", i)); b.team = int(q.team); b.cheater = bool(q.get("cheater", false)); fighters.append(b); bump[i] = 0.0
		var pd = null
		if b.human: pd = Pad.new(int(q.dev)); if pad == null or pd.only == Pad.LOCAL: pad = pd
		pads.append(pd)
	if pad == null: pad = Pad.new()
	hero = fighters[0]; jake = fighters[-1]
	for b in fighters: b.foe = foes(b)[0]
	var sd: int = int(get_meta("seed")) if has_meta("seed") else randi()
	for b in fighters:
		if b.human: continue
		var c = Brain.new(); c.setup(self, b, b.foe, sd + brains.size() * 31); c.dummy = practice; c.lv = .7; brains.append(c)
	brain = brains[0] if brains else null
	if mode == "coop":      # the more of them, the harder he is to be rid of
		var more: int = them.size() - 2; jake.tough = 1.0 + .10 * more
		if lives_set > 0: jake.lives = lives_set + more
	for b in fighters:
		if lives_set < 0: b.lives = ENDLESS
		elif b != jake or mode != "coop": b.lives = lives_set
		b.stocks = b.lives
	vp.mesh_lod_threshold = 1.0      # (a crowd may have been here before)
	if fighters.size() > 2: _crowd()
	_props(); place(); cut.setup(self)
	if mode != "coop" or has_meta("nointro") or practice or (Lobby.rematch and not solo) or hero.who != "hero": cut.done_now()      # the intro is the hero's
	else: cut.start()
	camera.track(1.0, true)
# three or more: everybody is small on the screen, so the light versions of their meshes do, and only the big parts of them throw a shadow
func _crowd() -> void:
	vp.mesh_lod_threshold = 3.0
	for b in fighters: for mi in b.rig.meshes(): if not String(mi.name) in b.rig.SHADOW: mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
func place() -> void:      # where they start: the players' side and Jake's, or spread over the roof
	var n := fighters.size()
	for b in fighters:
		var x: float = lerpf(-6.0, 6.0, float(b.slot) / (n - 1)) if n > 2 else (-4.2 if b.slot == 0 else 4.2)
		if mode == "coop" and n > 2: x = 4.2 if b == jake else [-4.2, -5.8, -2.6, -7.2][b.slot]
		b.pos = Vector2(x, 0); b.face = 1 if x < 0.0 or (x == 0.0) else -1; b.hidden = false; b.front = 0.0
func foes(b) -> Array: return fighters.filter(func(o): return o.team != b.team)
func gone(b) -> bool: return b.st in ["dead", "scene", "float"]
func standing() -> Array:      # the teams that still have somebody
	var t := {}
	for b in fighters: if b.stocks > 0: t[b.team] = true
	return t.keys()
func name_of(b) -> String:
	if solo: return "YOU" if b == hero else "JAKE"
	if mode == "coop" and b == jake: return "JAKE"
	return "P%d" % (b.seat + 1) if b.human else "CPU %d" % (b.seat + 1)
func rum(b, w: float, s: float, t: float) -> void: if pads[b.slot]: pads[b.slot].rumble(w, s, t)
# with more than two of them everybody minds whoever is nearest, and does not change his mind for a few centimetres
func _aim() -> void:
	if fighters.size() == 2: return
	for b in fighters:
		if b.st in ["hold", "pummel", "throw", "held"]: continue
		var best = null; var bd := INF
		for o in foes(b):
			var d: float = o.pos.distance_to(b.pos) * (.72 if o == b.foe else 1.0) + (100.0 if o.st == "dead" or o.hidden else (30.0 if o.st == "float" else 0.0)) + (400.0 if o.stocks <= 0 else 0.0)
			if d < bd: bd = d; best = o
		b.foe = best

static var _blob_cache: ImageTexture

# cel contact-shadow disc: solid inside, a thin anti-aliased rim (no soft gradient), tinted by the material's albedo_color
static func _blob_tex() -> ImageTexture:
	if _blob_cache != null:
		return _blob_cache
	var n := 128
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	for y in n:
		for x in n:
			var d := Vector2((x + .5) / n - .5, (y + .5) / n - .5).length() * 2.0      # 0 centre .. 1 rim of the unit disc
			var a := clampf((0.93 - d) / 0.05, 0.0, 1.0)
			a = a * a * (3.0 - 2.0 * a)
			img.set_pixel(x, y, Color(1, 1, 1, a))
	img.generate_mipmaps()
	_blob_cache = ImageTexture.create_from_image(img)
	return _blob_cache

func _props() -> void:
	var btex := _blob_tex()
	for b in fighters:
		var col := pcol(b); trails[b.slot] = {}
		for j in ["LH", "RH", "LF", "RF", "RK"]: trails[b.slot][j] = fx.ribbon(col)
		var gb := MeshInstance3D.new(); var bpm := PlaneMesh.new(); bpm.size = Vector2(1.1, .8); gb.mesh = bpm; gb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; gb.visible = false
		var bm := StandardMaterial3D.new(); bm.albedo_color = Color(BLOB_COL.r, BLOB_COL.g, BLOB_COL.b, BLOB_ALPHA); bm.albedo_texture = btex; bm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA; bm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; bm.cull_mode = BaseMaterial3D.CULL_DISABLED; bm.disable_receive_shadows = true; bm.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
		gb.material_override = bm; world.add_child(gb); ground_m[b.slot] = gb
		var g := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = 1.0; sm.height = 2.0; sm.radial_segments = 32; sm.rings = 16; g.mesh = sm; g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; g.visible = false
		var s := Shader.new(); s.code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, shadows_disabled;\nuniform vec3 col = vec3(0.3, 0.8, 1.0);\nuniform float hp = 1.0;\nuniform float hit = 0.0;\nvoid fragment(){ float f = pow(1.0 - abs(dot(NORMAL, VIEW)), 1.6); vec2 h = UV * vec2(26.0, 15.0); h.x += step(1.0, mod(h.y, 2.0)) * 0.5; vec2 c = abs(fract(h) - 0.5); float hex = smoothstep(0.40, 0.48, max(c.x, c.y)); vec3 k = mix(vec3(1.0, 0.2, 0.15), col, hp); ALBEDO = k * (0.6 + f * 1.5 + hit); ALPHA = clamp(0.10 + f * 0.75 + hex * 0.16 + hit * 0.4, 0.0, 0.9); }"
		var mt := ShaderMaterial.new(); mt.shader = s; mt.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); g.material_override = mt; world.add_child(g); guard_m[b.slot] = g
		var a := MeshInstance3D.new(); var cm := CapsuleMesh.new(); cm.radius = .72; cm.height = 2.7; a.mesh = cm; a.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; a.visible = false
		var s2 := Shader.new(); s2.code = "shader_type spatial;\nrender_mode unshaded, blend_add, depth_draw_never, cull_front, shadows_disabled;\nuniform vec3 col = vec3(1.0, 0.7, 0.1);\nvoid vertex(){ float w = sin(VERTEX.y * 7.0 - TIME * 14.0 + VERTEX.x * 5.0) * 0.07; VERTEX += NORMAL * w * (0.5 + VERTEX.y * 0.5); }\nvoid fragment(){ float f = abs(dot(NORMAL, VIEW)); float fl = 0.65 + 0.35 * sin(UV.x * 38.0 + TIME * 9.0) * sin(UV.y * 16.0 + TIME * 17.0); ALBEDO = col * 1.5; ALPHA = pow(1.0 - f, 1.3) * 0.0 + pow(f, 2.0) * 0.30 * fl; }"
		var m2 := ShaderMaterial.new(); m2.shader = s2; m2.set_shader_parameter("col", Vector3(col.r, col.g, col.b)); a.material_override = m2; world.add_child(a); aura[b.slot] = a

func pcol(b) -> Color: return Roster.TEAM[b.team] if mode == "teams" else Roster.COL[b.seat]
func _floor_under(x: float, y: float) -> float:      # top surface below a point over the roof (stage or a hover tile), -99 if none
	var fy := 0.0 if absf(x) <= HALF + .2 else -99.0
	for i in range(1, PLATS.size()):
		var p: Array = PLATS[i]
		if x >= float(p[0]) - .1 and x <= float(p[1]) + .1 and float(p[2]) <= y + .12 and float(p[2]) > fy: fy = float(p[2])
	return fy

# ---------------------------------------------------------------- sound
func _audio() -> void:
	var list := ["whoosh_s", "whoosh_m", "whoosh_h", "hit_l", "hit_m", "hit_h", "ko", "jump", "djump", "land", "land_h", "thud", "dash", "step", "dodge", "roll", "tech", "perfect", "guard", "shield_break", "smash_charge", "smash_go", "charge", "power_up", "power_end", "hoop", "slide", "quake", "draw", "gun", "bullet_hit", "reflect", "ledge", "respawn", "count", "go", "game", "boot", "click", "strap", "bite", "pocket", "reform", "fall_out", "heave", "puke", "splat", "slip", "neck", "grip", "baby_cry", "birth_push", "birth_pop", "mama_cry", "mama_yell"]
	# AUTORI SMASH: charro/diva move sfx + vaquero voice (tools/jake_fight/build_autori_audio.py)
	list.append_array(["autori_flash", "autori_kiss", "autori_cannon", "autori_turd", "autori_hip", "autori_stomp", "autori_kick", "autori_slap", "autori_win", "autori_lose", "autori_v_taunt", "autori_v_ole", "autori_v_besito", "autori_v_arriba", "autori_v_ijole", "autori_v_upa", "autori_v_aguas", "autori_v_ay", "autori_v_ko"])
	for f in list:
		for t in ["", "_2", "_3"]:      # up to three takes of one sound
			var p := "res://audio/fight/%s%s.ogg" % [f, t]
			if ResourceLoader.exists(p): (snd.get_or_add(f, []) as Array).append(load(p))
	for f in ["step", "land", "belly", "slosh", "munch", "chew", "gulp", "burp"]:      # Jake's own (tools/jake_model/sounds.py)
		for i in range(1, 5):
			var p := "res://audio/jake/%s%s.ogg" % [f, "" if i == 1 else "_%d" % i]
			if ResourceLoader.exists(p): (snd.get_or_add("jk_" + f, []) as Array).append(load(p))
	var extra := {
		"slap": ["res://audio/sfx_slap.ogg"],
		"fart": ["res://audio/sfx_fart.ogg"],
		"plop": ["res://audio/sfx_plop.ogg"],
		"cannon": ["res://audio/sfx_cannon.ogg"],
		"baby_die": ["res://audio/sfx_baby_die.ogg"],
		"bonk": ["res://audio/sfx_bonk.ogg"],
		"moan": ["res://audio/sfx_moan.ogg"],
		"jeff_slap": ["res://audio/pillar/vox_jeff_rude.ogg", "res://audio/pillar/vox_jeff_taunt_3.ogg"],
		"jeff_shit": ["res://audio/pillar/vox_jeff_shit_call.ogg"],
		"jeff_taunt": ["res://audio/pillar/vox_jeff_taunt_4.ogg", "res://audio/pillar/vox_jeff_taunt_6.ogg", "res://audio/pillar/vox_jeff_taunt_8.ogg"],
		"jeff_smash": ["res://audio/vox/D6.ogg", "res://audio/vox/E3.ogg"],
		"rainbow_beam": ["res://audio/fight/rainbow_beam.ogg", "res://audio/fight/rainbow_beam_2.ogg"],
		"jeff_v_oops": ["res://audio/fight/jeff_v_oops.ogg", "res://audio/fight/jeff_v_oops_2.ogg"],
		"jeff_v_max": ["res://audio/fight/jeff_v_max.ogg"],
		"jeff_v_iamjeff": ["res://audio/fight/jeff_v_iamjeff.ogg", "res://audio/fight/jeff_v_iamjeff_2.ogg"],
	}
	for k in extra:
		for p in extra[k]:
			if ResourceLoader.exists(p): (snd.get_or_add(k, []) as Array).append(load(p))
	for i in 14: var a := AudioStreamPlayer.new(); a.bus = "SFX" if AudioServer.get_bus_index("SFX") >= 0 else "Master"; add_child(a); chans.append(a)
const OWN := {"jake": {"step": "jk_step", "land_h": "jk_land"}}      # fighters who sound different doing the same thing
func sfx(n: String, b = null, vol := 1.0) -> void:
	if b and OWN.has(b.who) and snd.has(OWN[b.who].get(n, "")): n = OWN[b.who][n]
	if not snd.has(n): return
	var is_vox: bool = n.begins_with("jeff_") or n.begins_with("pat_") or n.begins_with("autori_v_") or n.begins_with("mama_")
	if is_vox:
		var pref := "mama_" if n.begins_with("mama_") else ("jeff_" if n.begins_with("jeff_") else ("pat_" if n.begins_with("pat_") else "autori_v_"))
		for c in chans:
			if c.playing and str(c.get_meta("n", "")).begins_with(pref): c.stop()
	var pick: AudioStreamPlayer = chans[0]
	for c in chans:
		if not c.playing: pick = c; break
	var take: Array = snd[n]; var i: int = (int(took.get(n, 0)) + randi_range(1, maxi(take.size() - 1, 1))) % take.size(); took[n] = i      # never the same take twice running
	pick.stream = take[i]; pick.set_meta("n", n); pick.volume_db = linear_to_db(clampf(vol, .01, 2.0) * _vol()); pick.pitch_scale = 1.0 if (is_vox or n in ["count", "go", "game", "boot", "power_up"]) else randf_range(.94, 1.06) * (float(b.ST.voice) if b and n.begins_with("whoosh") else 1.0); pick.play()
	if snd_log: snd_events.append([clock, n, vol, i, pick.pitch_scale])
func _vol() -> float: return 1.0 if AudioServer.get_bus_index("SFX") >= 0 else clampf(float(Save.data.opt.sfx) / 10.0, 0.0, 1.0)
func stop_sfx(n: String) -> void:
	for c in chans: if c.playing and c.get_meta("n", "") == n: c.stop()

# ---------------------------------------------------------------- main loop
# ---- the readout under the FPS counter (Options > FPS counter): milliseconds a frame, smoothed, so a phone can say what holds it back
var pose_us := 0            # posing the fighters, this frame
var perf_logic := 0.0; var perf_pose := 0.0; var perf_draw := 0.0; var perf_gpu := 0.0; var _perf_on := false
func _pose(dt: float, frac: float) -> void:
	var t0 := Time.get_ticks_usec()
	for b in _held_first(): b.draw_pose(dt, frac)
	pose_us += Time.get_ticks_usec() - t0
func _perf(us: int) -> void:
	var rids := [vp.get_viewport_rid(), m.get_viewport().get_viewport_rid()]
	if not _perf_on: _perf_on = true; for r in rids: RenderingServer.viewport_set_measure_render_time(r, true)
	var draw := RenderingServer.get_frame_setup_time_cpu(); var gpu := 0.0
	for r in rids: draw += RenderingServer.viewport_get_measured_render_time_cpu(r); gpu += RenderingServer.viewport_get_measured_render_time_gpu(r)
	perf_logic = lerpf(perf_logic, maxf(0.0, (us - pose_us) / 1000.0), .05); perf_pose = lerpf(perf_pose, pose_us / 1000.0, .05)
	perf_draw = lerpf(perf_draw, draw, .05); perf_gpu = lerpf(perf_gpu, gpu, .05)
func perf_lines(fps: float) -> Array:
	var cpu := perf_logic + perf_pose + perf_draw; var verdict := "smooth"
	if fps < 55.0: verdict = "held back by: " + ("PROCESSOR" if cpu > 750.0 / maxf(fps, 1.0) else "GRAPHICS")
	return ["processor %.1f ms  (game %.1f, poses %.1f, drawing %.1f)" % [cpu, perf_logic, perf_pose, perf_draw],
		("graphics %.1f ms" % perf_gpu if perf_gpu > 0.05 else "graphics: not reported by this device") + "   " + verdict]
func tick(dt: float) -> void:
	var t0 := Time.get_ticks_usec(); pose_us = 0
	_tick(dt)
	if Save.data.opt.fps and not (frozen or finished): _perf(Time.get_ticks_usec() - t0)
func _tick(dt: float) -> void:
	if frozen or finished: return
	if lobby: clock += dt; beat = clock / BEAT; for b in fighters: b.cf += dt * 60.0; if b.cf >= float(b._cl().n): b.cf = 0.0
	if lobby: lobby.tick(dt); for b in fighters: b.draw_pose(dt)
	if lobby: fx.tick(dt); arena.tick(dt, beat); camera.track(dt); return
	pt += dt; clock += dt; flash = maxf(0.0, flash - dt * 3.0)
	if slow_t > 0.0: slow_t -= dt; if slow_t <= 0.0: slow = 1.0
	beat = clock / BEAT      # the lights pulse; there is no song here yet
	acc = minf(acc + dt * slow, DT * 4.0)
	owed += dt * slow
	while acc >= DT: acc -= DT; _step()
	if cut.on: cut.tick(dt)
	_pose(owed, acc / DT)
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
			phase = "fight"; pt = 0.0; say("FIGHT!", Color("ffe066"), 1.0, 74); sfx("go"); for p in pads: if p: p.clear()
			for b in fighters: b.act("idle")
	elif phase == "end":
		end_t += dt; _ending(dt)
		if test and end_t > 9.0: rematch()
		elif not test and end_t > 6.6: finished = true; m.hp = [0.0, 30.0, 60.0, 100.0][clampi(hero.stocks, 0, 3)] if result == "win" else 0.0; m.score = int(hero.stats.dealt * 10.0) + hero.stocks * 1000; m._finish(result == "win")
func rematch() -> void:      # back to the lobby, everybody where he sat
	if finished: return
	finished = true; Lobby.rematch = true; m.start_run.call_deferred(m.run_level, m.run_target)
# the winner takes a bow in the middle of the roof, with whoever fought beside him
func bow_x(i: int, n: int) -> float: return (i - (n - 1) * .5) * 1.7
func _ending_vs(_dt: float) -> void:
	if end_t < 1.9 or drop_v.x == 1.0: return
	drop_v.x = 1.0; flash = 1.0; flash_c = pcol(winners[0]); sfx("respawn")
	for b in fighters:
		if b.who == "autori": sfx("autori_win" if winners.has(b) else "autori_lose", b, .95)      # AUTORI's own mariachi win / sad-trumpet lose stings
	for q in bullets: (q.n as Node).queue_free()
	bullets = []; _clear_beams(); puke.clear(); clear_item(); clear_gift(); clear_baby(); fx.clear()
	for b in fighters:
		var i := winners.find(b); b.hidden = i < 0
		if i < 0: b.st = "dead"; continue
		_bow(b, Vector2(bow_x(i, winners.size()), 0))
	camera.track(1.0, true); words = []
func _bow(w, at: Vector2) -> void: w.ground = true; w.plat = 0; w.pos = at; w.vel = Vector2.ZERO; w.push = Vector2.ZERO; w.powered = 0.0; on_power(w, false); w.hidden = false; w.face = 1; w.front = 1.0; w.yaw = .28; w.stocks = maxi(w.stocks, 1); w.act("scene", "win")
var drop: Node3D
var drop_v := Vector3.ZERO
func _ending(dt: float) -> void:
	if mode != "coop": _ending_vs(dt); return
	var w = hero if result == "win" else jake
	if end_t >= 1.9 and end_t - dt < 1.9:
		_bow(w, Vector2(-.5 if w == hero else -1.5, 0)); flash = 1.0; flash_c = Color.WHITE
		for b in fighters:
			if b.who == "autori": sfx("autori_win" if b == w else "autori_lose", b, .95)
		if w == hero: for i in range(1, fighters.size() - 1): _bow(fighters[i], Vector2([-2.2, 2.9, -3.9][i - 1], 0))      # the others beside him
		else: for b in fighters: if b != jake: b.hidden = true; b.st = "dead"
		for q in bullets: (q.n as Node).queue_free()
		bullets = []; _clear_beams(); puke.clear(); clear_item(); clear_gift(); clear_baby(); fx.clear(); camera.track(1.0, true)
		if w == hero:      # what is left of the console comes back down
			drop = Node3D.new(); world.add_child(drop); drop.position = Vector3(1.25, 9.0, .5); drop_v = Vector3(0, -4.0, 0); jake.rig.screen("low")
			for q in [["Visor", Vector3.ZERO], ["Console", Vector3(0, 0, .066)], ["PadL", Vector3(.15, -.02, .05)], ["PadR", Vector3(-.128, 0, .066)]]:
				var src := jake.rig.props[q[0]] as MeshInstance3D; var mi := MeshInstance3D.new(); mi.mesh = src.mesh; mi.position = q[1]; drop.add_child(mi)
				for s in src.mesh.get_surface_count(): mi.set_surface_override_material(s, src.get_surface_override_material(s))
			drop.scale = Vector3.ONE * 1.5
		else: say("GG EZ", Color("ff4a5e"), 4.4, 64)
	if w == jake and end_t > 3.9 and w.clip == "win": w.act("scene", "taunt"); w.front = .55; sfx("jk_burp", w)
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
		_aim()
		if qa_bot: qa_bot.step()
		for b in fighters: if pads[b.slot] and not (qa_bot and b == hero): pads[b.slot].feed(b.cmd)
		if phase == "fight":
			if mode == "coop": brain.lv = clampf(.65 + .15 * (jake.lives - jake.stocks) + .05 * (fighters.size() - 2) + (.10 if jake.powered > 0 else 0.0), 0.0, 1.0)
			for c in brains: c.step()
		else: for b in fighters: b.cmd.stick = Vector2.ZERO; b.cmd.held = {}; b.cmd.buf = {}
	for b in fighters: b.step()
	if phase == "intro": return
	# anything that can hit is tested against them as they are this step, not as they were last drawn
	if not (fighters.all(func(b): return b.active().is_empty()) and bullets.is_empty() and puke.drops.is_empty() and puke.globs.is_empty()):
		_pose(minf(owed, DT), 0.0)
		owed = maxf(0.0, owed - DT)
	_hits(); _bullets(); _beams(); puke.step(); _zone_step(); _cat_step()
	if baby: baby.step()
	if crib: crib.tick(DT, clock)
	_item_step()
	_gift_step()
	for b in fighters:
		if phase == "end" or b.st in ["dead", "scene", "float"]: continue      # it is over: the winner cannot lose a life any more
		if not BLAST.has_point(b.pos + Vector2(0, 1)): fighter_ko.emit(b.slot)
	# they do not stand inside each other
	for i in fighters.size():
		for k in range(i + 1, fighters.size()):
			var a = fighters[i]; var b = fighters[k]; var d: float = a.pos.x - b.pos.x
			if absf(d) < BODY_W and absf(a.pos.y - b.pos.y) < BODY_H and not (a.st in THROUGH) and not (b.st in THROUGH):
				var p: float = (BODY_W - absf(d)) * .25 * (signf(d) if d != 0.0 else -float(a.face)); _nudge(a, p); _nudge(b, -p)
# how wide a body is, how much of its height counts, and what passes through another one
const BODY_W := .72
const BODY_H := 1.3
const THROUGH := ["roll", "pdash", "dodge", "airdodge", "ledge", "ledgeup", "ledgeroll", "hold", "pummel", "throw", "held", "gift", "dead", "scene", "float"]
func _nudge(b, x: float) -> void:
	b.pos.x += x
	if b.ground: b.pos.x = clampf(b.pos.x, PLATS[b.plat][0], PLATS[b.plat][1])

func _held_first() -> Array: return fighters.filter(func(b): return not b.st in ["hold", "pummel", "throw"]) + fighters.filter(func(b): return b.st in ["hold", "pummel", "throw"])      # the hands are laid on where the body is now
func _2(v: Vector3) -> Vector2: return Vector2(v.x, v.y)
func _hits() -> void:
	var landed := []      # found first and dealt after, so two hits on the same frame both count
	for b in fighters:
		var live: Array = b.active()
		if live.is_empty(): continue
		var them := foes(b).filter(func(o): return not gone(o)); var hits := []
		for q in live:
			var h = q[1]; var at: String = b.nm(h.bone)
			if not b.rig.pts.has(at): continue
			var p := _2(b.rig.pts[at]); var r: float = h.radius * (1.12 if b.powered > 0.0 else 1.0) * (1.0 + .08 * b.gut_stage())
			if b.mv.get("smash", false) and b.sdir.x == 0.0: r *= lerpf(.85, 1.25, b.reach)
			# the whole end of the limb strikes, and the path it took since the last step: nothing slips through him
			var core: String = "PE" if at.ends_with("F") or at.ends_with("K") or at == "PE" else "CH"
			var inner: Vector2 = p.lerp(_2(b.rig.pts.get(core, b.rig.pts[at])), .45); var was: Vector2 = b.sweep.get(at, p)
			if not them.is_empty(): b.sweep[at] = p
			b.hitbox.place(q[0], inner, p, r); hits.append([h, p, inner, was, r])
		for o in them:
			o.hurtbox.refresh(o.rig.pts)
			for x in hits:
				var h = x[0]; var p: Vector2 = x[1]; var r: float = x[4]
				var where = o.hurtbox.touch(x[2], p, r)
				if where == null: where = o.hurtbox.touch(x[3], p, r)
				if where == null and o.st == "guard" and Geometry2D.get_closest_point_to_segment(o._mid(), x[2], p).distance_to(o._mid()) < r + _bubble(o): where = p
				if where != null and not b.struck(o, h.id):      # both feet of one kick are one hit
					landed.append([b, o, h, where, o.weigh(b, h)])      # the very edge of it counts as much as the middle
	for q in landed:
		q[1].take_hit(q[0], q[4], q[3])
	# his shots can be knocked back
	for q in bullets:
		for b in fighters:
			if q.by.team == b.team: continue
			for x in b.active():
				var at: String = b.nm(x[1].bone)
				if b.rig.pts.has(at) and _2(b.rig.pts[at]).distance_to(q.p) < x[1].radius + .4: b.move_connected = true; _return_shot(q, b); break
func _bubble(b) -> float: return 1.18 * lerpf(.55, 1.0, b.shield / 50.0)

func strike(b, o, atk, dir: int, p: Vector2, how := "", freeze := true) -> void:
	atk = atk.duplicate(); atk.at = p; atk.how = how
	if b: b.move_connected = true      # on-hit and on-shield stay tight
	var d: float = atk.damage; var kind: String = atk.effect; var a: float = atk.launch_angle
	var ang := deg_to_rad(a); var v := Vector2(cos(ang) * dir, sin(ang))
	var l := maxi(4, int(floor(d / 3.0)) + 3) if freeze else (3 if how != "goo" else 0)      # Melee hitlag: floor(dmg / 3) + 3
	if o.st in ["guard", "gdrop"] and o.ps > 0: powershield(b, o, p, freeze); return
	# a worn shield no longer covers all of him: a hit outside it goes in
	if o.st in ["guard", "guardhit"] and not (how == "" and p.distance_to(o._mid()) > _bubble(o) + .12):
		o.guard_hit(d, dir, atk.shield_stun); (guard_m[o.slot].material_override as ShaderMaterial).set_shader_parameter("hit", 1.0); sfx("guard", o); fx.star(p, .6, Color("9fe8ff")); fx.burst(p, Color("9fe8ff"), 8, 6.0)
		if freeze: b.lag = maxi(b.lag, l); o.lag = maxi(o.lag, l)
		o.meter = minf(100.0, o.meter + d * .3); return
	var ducked: bool = o.st == "crouch"
	if b and freeze and not b.ground and b.st == "attack" and atk.sweet and b.mv.get("air", false) and b.move in b.AERIALS:
		b.hit_carry = (b.vel + b.push) * b.HIT_CARRY      # a sweetspotted aerial drifts him on through the hitlag
	o.hurt(atk, dir, b, how); hit_landed.emit(b, o, atk)
	if how == "goo": puke.burst(Vector3(p.x, p.y, .25), 4 if kind == "l" else 10, 3.5)
	else: fx.hit(p, kind, v, pcol(b).lerp(Color("ffb030"), .4))
	if b and freeze and b.who == "jake" and b.st == "attack" and b.mv.has("belly"): sfx("jk_belly", b)
	if how != "goo" or kind != "l": sfx("hit_" + kind, b, clampf(.6 + d * .035, .6, 1.3)); o.rig.react("pain", .5)
	var flies: bool = o.st == "tumble" and o.push.length() > 27.0
	if flies: flash = maxf(flash, .35); flash_c = Color.WHITE; cam_kick(.5)
	b.lag = maxi(b.lag, l); o.lag = int(l * .67) if ducked else l; cam_kick(.05 + d * .012)      # Melee parity: same freeze for both
	# is this the one? the last life, and he is not coming back from it
	if not practice and o.stocks == 1 and flies and not final_ko and fighters.all(func(x): return x == o or x.team != o.team or x.stocks <= 0) and standing().size() == 2 and _dies(o): final_ko = true; slow = .16; slow_t = .85; flash = 1.0; flash_c = Color("ff2030"); sfx("ko", b); say("FINISH!", Color("ff4040"), .8, 60)
# the parry: shield raised or released this close to the hit. Nothing lost, no push, meter gained, big frame advantage
func powershield(b, o, p: Vector2, freeze := true) -> void:
	if b: b.move_connected = true
	o.ps = 1; o.psc = 24; o.tap_guard = false; o.parry_open = 0; o.meter = minf(100.0, o.meter + 10.0)
	if o.st in ["gdrop", "guardhit"] or (o.st == "guard" and not o.cmd.down("dodge")):
		o.st = "guard"; o.f = 0.0; o.play("guard")      # a release parry snaps back into the ready pose
	if freeze:
		if b: b.lag = maxi(b.lag, 12)
		o.lag = 2
	sfx("reflect", o); fx.ring(p, 1.2, Color.WHITE); fx.star(p, .9, Color.WHITE); say_at(o._mid() + Vector2(0, 1.4), "PARRY!", Color("ffe066"))
# the meters, the numbers that pop off him, the controller shaking
func _on_hit_landed(b, o, atk) -> void:
	var d: float = atk.damage
	b.meter = minf(100.0, b.meter + d * (1.35 if b.human else 1.0) * (0.0 if b.powered > 0.0 else 1.0)); o.meter = minf(100.0, o.meter + d * .55 * (0.0 if o.powered > 0.0 else 1.0))
	bump[o.slot] = 1.0; pops.append([atk.at + Vector2(0, .5), "%d" % int(round(d)), Color.WHITE if d < 9 else (Color("ffd23a") if d < 15 else Color("ff5a3a")), .7])
	rum(o, .3 + d * .04, .2 + d * .05, .08 + d * .012); rum(b, .1 + d * .02, .1 + d * .03, .05 + d * .008)
	if b.human and b.combo >= 3 and atk.how != "goo": say_at(o._mid() + Vector2(0, 1.7), "%d HITS" % b.combo, Color("ffe066"))
func _on_fighter_ko(player_index: int) -> void: _ko(fighters[player_index])
func _dies(o) -> bool:      # fly him ahead and see
	var p: Vector2 = o.pos; var v := Vector2.ZERO; var k: Vector2 = o.push; var hv: float = o.heavy()
	for i in int(minf(o.stun + 8.0, 100.0)):
		v.y = maxf(v.y - float(o.ST.grav) * hv * DT, -float(o.ST.fall) * hv); k = k.normalized() * maxf(k.length() - 27.0 * DT, 0.0); p += (v + k) * DT
		if not BLAST.has_point(p + Vector2(0, 1)): return true
		if p.y < 0.0 and absf(p.x) < HALF: return false
	return false

func _ko(b) -> void:
	var p: Vector2 = b.pos + Vector2(0, 1); var c := p.clamp(camera.view.position + Vector2(.6, .6), camera.view.end - Vector2(.6, .6)); var to := Vector2(0, 2.5) - c
	var by = b.foe if fighters.size() == 2 else (b.hit_by if b.hit_by and clock - b.hit_t < 8.0 else null)      # nobody's, if he jumped
	fx.blast(c, to.normalized(), pcol(by if by else b)); sfx("ko", b); sfx("fall_out", b, .8); if b.ST.has("vox_ko"): sfx(b.ST.vox_ko, b, .9); cam_kick(1.0); flash = .7; flash_c = pcol(by if by else b); flash = .7 if fighters.size() == 2 else .35; for x in fighters: rum(x, 1.0, 1.0, .45 if x == b else .25)
	b.stocks -= 1
	if baby and baby.mom == b: clear_baby()
	if by: by.stats.kos += 1
	b.hit_by = null; b.powered = 0.0; b.laced = 0.0; b.lace_cd = 0.0; on_power(b, false); b.act("dead", "tumble"); b.hidden = true; b.dead_t = 70.0; b.pct = 0.0; b.push = Vector2.ZERO; b.vel = Vector2.ZERO; b.ground = false; b.meter = minf(b.meter, 60.0); b.combo = 0; bump[b.slot] = 1.0
	if lives_set < 0: say_at(Vector2(0, 7.5), ("%s: RESPAWN" if practice else "%s: ∞ LEFT") % name_of(b), pcol(b))
	elif b.stocks <= 0 and phase == "fight" and standing().size() > 1: say_at(Vector2(0, 7.5), "%s IS OUT!" % name_of(b), pcol(b))
	elif b.stocks <= 0 and phase == "fight":
		var t: Array = standing(); winners = fighters.filter(func(x): return x.team == (t[0] if t else b.team)); for x in winners: x.inv = 9999
		phase = "end"; pt = 0.0; end_t = 0.0; result = "win" if hero in winners else "lose"; slow = .3; slow_t = .9; say("GAME!", Color("ffe066"), 1.8, 88); sfx("game")
	elif b.stocks > 0: say_at(Vector2(0, 7.5), "%s: %d LEFT" % [name_of(b), b.stocks], pcol(b))
func tile_off(b) -> void: arena.hover[b.slot].visible = false
# QA helpers: a match where nobody can run out of stocks (infinite lives)
func make_endless() -> void:
	lives_set = -1
	for b in fighters: b.lives = ENDLESS; b.stocks = ENDLESS
func ledge_taken(s: int, b) -> bool: return fighters.any(func(o): return o != b and o.ledge == s and o.st in ["ledge", "ledgeup", "ledgeroll"])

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
func _blend_atk(a: Resource, b: Resource, c: float) -> Resource:      # charged projectile: its numbers slide from a (no charge) to b (full)
	var x: Resource = a.duplicate()
	x.damage = lerpf(a.damage, b.damage, c); x.base_knockback = lerpf(a.base_knockback, b.base_knockback, c); x.knockback_growth = lerpf(a.knockback_growth, b.knockback_growth, c)
	x.launch_angle = lerpf(a.launch_angle, b.launch_angle, c); x.radius = lerpf(a.radius, b.radius, c); x.effect = b.effect if c > 0.4 else a.effect
	return x
func fire_proj(b, kind: String) -> void:
	var col := Color("ff5fae"); var v := Vector2(b.face * 14.0, 0.0); var g := 0.0; var life := 1.6; var hit_sfx := "hit_m"; var burst_r := 0.0; var upright := false; var vscale := 1.0; var bounces := 0
	var zn := ""; var is_fur := false      # zn: the stage zone it leaves where it lands; is_fur: a Cam hairball (puts a fur stack on whoever it hits)
	var p: Vector3 = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x + b.face * .5, b.pos.y + 1.3, 0))
	var atk: Resource = PROJ_DEFAULT.duplicate()
	var mi := Node3D.new(); world.add_child(mi)
	var mk := func(mesh: Mesh, c: Color, pos3 := Vector3.ZERO, rot3 := Vector3.ZERO, glow := 0.25, sc := Vector3.ONE) -> void:
		var m := StandardMaterial3D.new(); m.albedo_color = c; m.roughness = .35
		if glow > 0.0: m.emission_enabled = true; m.emission = c; m.emission_energy_multiplier = glow
		var h := MeshInstance3D.new(); h.mesh = mesh; h.material_override = m; h.position = pos3; h.rotation = rot3; h.scale = sc; h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.add_child(h)
	match kind:
		"kiss":
			p = b.rig.pts.get("HD", Vector3(b.pos.x, b.pos.y + 1.6, 0)) + Vector3(b.face * .35, -.04, 0)
			col = Color("ff4fa8"); v = Vector2(b.face * 13.8, 0.4); g = 0.0; life = 1.7; hit_sfx = "slap"
			atk = PROJ_KISS.duplicate()
			for sd in [-1.0, 1.0]:
				var s := SphereMesh.new(); s.radius = .15; s.height = .30; mk.call(s, col, Vector3(sd * .09, .05, 0), Vector3.ZERO, .55)
			var tip := CylinderMesh.new(); tip.top_radius = .17; tip.bottom_radius = .01; tip.height = .24; mk.call(tip, col, Vector3(0, -.09, 0), Vector3.ZERO, .55)
			fx.ring(_2(p), 0.7, col); sfx("moan", b, .85)
		"jeff_turd":
			p = b.rig.pts.get("PE", Vector3(b.pos.x, b.pos.y + .95, 0)) + Vector3(-b.face * .28, -.10, 0)
			col = Color("6b4226"); v = Vector2(-b.face * 3.4, 3.8); g = 24.0; life = 1.6; hit_sfx = "splat"; burst_r = 1.45; zn = "stink"
			atk = PROJ_JEFF_TURD.duplicate()
			var cap := CapsuleMesh.new(); cap.radius = .11; cap.height = .34; mk.call(cap, col, Vector3.ZERO, Vector3(0, 0, .5), 0.0)
			var nub := SphereMesh.new(); nub.radius = .10; nub.height = .20; mk.call(nub, Color("4a2c18"), Vector3(.08, -.05, 0), Vector3.ZERO, 0.0)
			fx.burst(_2(p), Color("6ea842"), 8, 4.5); sfx("fart", b, .95); sfx("plop", b, .85)
		"tshirt":
			p = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x + b.face * .55, b.pos.y + 1.25, 0)) + Vector3(b.face * .25, 0, 0)
			var cols := [Color("ffe234"), Color("39d0ff"), Color("ff5fae"), Color("7dff6a"), Color("ff8c3a")]
			col = cols[rng.randi() % cols.size()]; v = Vector2(b.face * 18.5, 1.2); g = 3.5; life = 1.5; hit_sfx = "bonk"
			if b.who == "patrick": b.shirts = maxi(0, b.shirts - 1); b.shirt_t = 0.0      # one shirt gone from the cannon
			atk = PROJ_TSHIRT.duplicate()
			var roll := CylinderMesh.new(); roll.top_radius = .11; roll.bottom_radius = .11; roll.height = .42; mk.call(roll, col, Vector3.ZERO, Vector3(0, 0, PI * .5), .3)
			var band := CylinderMesh.new(); band.top_radius = .118; band.bottom_radius = .118; band.height = .05; mk.call(band, Color.WHITE, Vector3.ZERO, Vector3(0, 0, PI * .5), .2)
			fx.shot(p, v.normalized()); fx.burst(_2(p), col, 10, 7.0); sfx("cannon", b, 1.0); cam_kick(.18); b.vel.x -= b.face * 2.2
		"pat_turd_charged":
			var c: float = clampf(float(b.pat_charge), 0.0, 1.0); b.pat_charge = 0.0
			p = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x + b.face * .5, b.pos.y + 1.55, 0))
			col = Color("5a3418").lerp(Color("76a83a"), c * .45)
			v = Vector2(b.face * lerpf(11.5, 25.0, c), lerpf(4.8, 1.8, c)); g = lerpf(20.0, 4.0, c); life = 1.6; hit_sfx = "splat"
			burst_r = lerpf(0.0, 1.5, c) if c > 0.5 else 0.0
			if c > 0.5: zn = "mud"      # a fully charged throw leaves a mud pile where it lands
			atk = _blend_atk(PROJ_PAT_TURD, PROJ_PAT_TURD_FULL, c)
			var sc := lerpf(0.85, 1.9, c)
			var capc := CapsuleMesh.new(); capc.radius = .10 * sc; capc.height = .32 * sc; mk.call(capc, col, Vector3.ZERO, Vector3(0, 0, .4), c * .5)
			if c > 0.5:
				var gl := SphereMesh.new(); gl.radius = .11 * sc; gl.height = .22 * sc; mk.call(gl, Color("ffd224"), Vector3(0, .06 * sc, 0), Vector3.ZERO, .7)
				fx.ring(_2(p), 1.0 + c * 0.9, Color("ffd224")); cam_kick(.15 + c * .25)
			sfx("whoosh_h" if c > 0.4 else "whoosh_m", b, 1.0); fx.burst(_2(p), col, 5 + int(c * 10), 4.0 + c * 5.0)
		"swaddle":
			# Trashy Mama side B: a swaddled baby DOLL coughed up from her mouth (non-anatomical, cartoon): blue blanket bundle,
			# white swaddle bands and collar, big skin head with hair tuft, pink bow, eyes, rosy cheeks and a pacifier. Stays upright facing the camera.
			var m3: Vector3 = b.rig.pts.get("MO", Vector3(b.pos.x, b.pos.y + 1.5, 0))
			p = m3 + Vector3(b.face * .22, 0, 0)
			col = Color("8ecbff"); v = Vector2(b.face * 14.0, 2.0); g = 13.0; life = 1.7; hit_sfx = "bonk"; upright = true; vscale = 1.55
			atk = PROJ_SWADDLE.duplicate()
			var skin := Color("f7cfae")
			var body := SphereMesh.new(); body.radius = .16; body.height = .32
			mk.call(body, Color("6fb8ff"), Vector3(-.08, 0, 0), Vector3.ZERO, .03, Vector3(1.25, 1.08, .95))
			for bx in [-.19, -.08]:
				var wrapb := CylinderMesh.new(); wrapb.top_radius = .18; wrapb.bottom_radius = .18; wrapb.height = .045
				mk.call(wrapb, Color("fff1df"), Vector3(bx, 0, 0), Vector3(0, 0, PI * .5), .03)
			var neck := TorusMesh.new(); neck.inner_radius = .105; neck.outer_radius = .16
			mk.call(neck, Color("fff1df"), Vector3(.075, .02, 0), Vector3(0, 0, PI * .5), .03)
			var hdball := SphereMesh.new(); hdball.radius = .125; hdball.height = .25
			mk.call(hdball, skin, Vector3(.18, .055, 0), Vector3.ZERO, .02)
			var hair := SphereMesh.new(); hair.radius = .06; hair.height = .10
			mk.call(hair, Color("6b4226"), Vector3(.18, .165, 0), Vector3(0, 0, -.25), 0.0, Vector3(1.25, 1.0, 1.05))
			for sd in [-1.0, 1.0]:
				var bow := SphereMesh.new(); bow.radius = .04; bow.height = .08
				mk.call(bow, Color("ff4f9c"), Vector3(.18 + sd * .045, .19, 0), Vector3(0, 0, sd * .5), .06, Vector3(1.0, .65, .75))
				var eye := SphereMesh.new(); eye.radius = .025; eye.height = .05
				mk.call(eye, Color("2a1c22"), Vector3(.18 + sd * .047, .075, .11), Vector3.ZERO, 0.0)
				var glint := SphereMesh.new(); glint.radius = .007; glint.height = .014
				mk.call(glint, Color.WHITE, Vector3(.18 + sd * .047 + .007, .085, .132), Vector3.ZERO, .4)
				var cheek := SphereMesh.new(); cheek.radius = .03; cheek.height = .06
				mk.call(cheek, Color("ff7f9e"), Vector3(.18 + sd * .08, .026, .085), Vector3.ZERO, .06, Vector3(1.0, .75, .55))
			var knot := SphereMesh.new(); knot.radius = .02; knot.height = .04
			mk.call(knot, Color("ff2f86"), Vector3(.18, .19, 0), Vector3.ZERO, .08)
			var pac := SphereMesh.new(); pac.radius = .036; pac.height = .072
			mk.call(pac, Color("ffc21a"), Vector3(.18, .003, .116), Vector3.ZERO, .06, Vector3(1.0, 1.0, .55))
			var ring := TorusMesh.new(); ring.inner_radius = .017; ring.outer_radius = .034
			mk.call(ring, Color("fff1df"), Vector3(.18, .0, .15), Vector3(PI * .5, 0, 0), .1)
			fx.burst(_2(p), Color("ffd0e4"), 8, 5.0)
		"jeff_confetti":
			p = b.rig.pts.get("PE", Vector3(b.pos.x, b.pos.y + .7, 0)) + Vector3(0, -.22, 0)
			col = Color("ff5fae"); v = Vector2(-b.face * 1.8, -14.0); g = 10.0; life = 1.0; hit_sfx = "bonk"; burst_r = 1.55
			atk = PROJ_JEFF_CONFETTI.duplicate()
			var star_c := [Color("ff5fae"), Color("39d0ff"), Color("ffe234")]
			for si in 3:
				var sp := SphereMesh.new(); sp.radius = .13; sp.height = .26; mk.call(sp, star_c[si], Vector3((si - 1) * .12, (si % 2) * .08, 0), Vector3.ZERO, .75)
			fx.burst(_2(p), Color("ff5fae"), 12, 7.5)
		"toast_crumb":
			p = b.rig.pts.get("MO", Vector3(b.pos.x + b.face * .35, b.pos.y + .72, 0))
			col = Color("e89238"); v = Vector2(b.face * 13.5, 4.2); g = 22.0; life = 2.0; hit_sfx = "bonk"; bounces = 2
			atk = PROJ_TOAST_CRUMB.duplicate()
			var core := BoxMesh.new(); core.size = Vector3(.26, .24, .22); mk.call(core, Color("e8b25a"), Vector3.ZERO, Vector3(.2, .3, 0), .2)
			var crust := BoxMesh.new(); crust.size = Vector3(.28, .08, .24); mk.call(crust, Color("6c3917"), Vector3(0, .11, 0), Vector3(.2, .3, 0), 0.0)
			var pat := BoxMesh.new(); pat.size = Vector3(.12, .05, .12); mk.call(pat, Color("ffe234"), Vector3(0, -.09, .06), Vector3.ZERO, .45)
			fx.burst(_2(p), Color("e8b25a"), 7, 4.8)
		"cam_hairball":
			# Cam neutral B: the cat on his left coughs up a furball; it falls out of her mouth and bounces along the floor
			if b.rig.pts.has("CT"): p = b.rig.pts["CT"] + Vector3(b.face * .32, .02, 0)
			col = Color("d9a441"); v = Vector2(b.face * 13.5, 3.8); g = 21.0; life = 1.8; hit_sfx = "bonk"; bounces = 1; is_fur = true
			atk = PROJ_HAIRBALL.duplicate()
			var fur := SphereMesh.new(); fur.radius = .13; fur.height = .26; mk.call(fur, Color("c79a5c"), Vector3.ZERO, Vector3(.2, .3, 0), .10, Vector3(1.05, .92, 1.08))
			var fur2 := SphereMesh.new(); fur2.radius = .08; fur2.height = .16; mk.call(fur2, Color("7a726a"), Vector3(.05, .02, 0), Vector3.ZERO, .05)
			var fur3 := SphereMesh.new(); fur3.radius = .055; fur3.height = .11; mk.call(fur3, Color("f4ead8"), Vector3(-.04, -.04, .07), Vector3.ZERO, .12)
			fx.burst(_2(p), Color("d9a441"), 6, 4.4)
	mi.position = Vector3(p.x, p.y, 0.0)
	var bcol := Color("76a83a") if kind == "jeff_turd" else col
	bullets.append({"p": _2(p), "v": v, "g": g, "by": b, "n": mi, "life": life, "atk": atk, "col": col, "bcol": bcol, "sfx": hit_sfx, "burst": burst_r, "upright": upright, "bounces": bounces, "vscale": vscale, "zone": zn, "hair": is_fur})
func diva_flash(b) -> void:      # Jeff Neutral B: Vogue spotlight shockwave that reflects projectiles & pops nearby foes
	var c: Vector2 = b._mid(); fx.ring(c, 2.3, Color("ff5fae")); fx.ring(c, 1.5, Color("ffe234")); fx.burst(c, Color("ff80c8"), 14, 8.0); cam_kick(.18)
	for q in bullets:
		if q.by != b and (q.p as Vector2).distance_to(c) < 2.2:
			_return_shot(q, b)
	var atk: Resource = PROJ_DIVA_FLASH.duplicate()
	for o in foes(b):
		if o.st in ["dead", "scene", "float"] or o.inv > 0: continue
		if o._mid().distance_to(c) < 2.1: strike(b, o, atk, 1 if o.pos.x >= b.pos.x else -1, o._mid(), "", false)
func _clear_beams() -> void:
	for q in beams: (q.n as Node).queue_free()
	beams = []
func _beam_mat(col: Color, a: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new(); m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.albedo_color = Color(col.r, col.g, col.b, a)
	m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = 2.2; m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED; m.set_meta("a0", a)
	return m
func _beam_half(x: float) -> float:      # widest at the wrist ball, pinching to a thin stream that flares into the far orb
	var K := [[0.0, .44], [.55, .42], [1.05, .29], [1.9, .165], [3.1, .095], [6.0, .066], [11.6, .072], [12.5, .10]]
	for i in range(K.size() - 1):
		if x <= float(K[i + 1][0]):
			var t: float = clampf((x - float(K[i][0])) / (float(K[i + 1][0]) - float(K[i][0])), 0.0, 1.0)
			return lerpf(float(K[i][1]), float(K[i + 1][1]), t * t * (3.0 - 2.0 * t))
	return float(K[K.size() - 1][1])
func _beam_strip(reach: float, dir: int, top: Callable, bot: Callable, mat: StandardMaterial3D, z: float, segs: int = 44) -> MeshInstance3D:
	var im := ImmediateMesh.new(); im.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	var px: float = 0.0; var pt: float = float(top.call(0.0)); var pb: float = float(bot.call(0.0))
	for j in range(1, segs + 1):
		var x: float = reach * float(j) / float(segs)
		var t: float = float(top.call(x)); var bt: float = float(bot.call(x))
		var ax: float = float(dir) * px; var bx: float = float(dir) * x
		im.surface_add_vertex(Vector3(ax, pt, z)); im.surface_add_vertex(Vector3(bx, t, z)); im.surface_add_vertex(Vector3(ax, pb, z))
		im.surface_add_vertex(Vector3(bx, t, z)); im.surface_add_vertex(Vector3(bx, bt, z)); im.surface_add_vertex(Vector3(ax, pb, z))
		px = x; pt = t; pb = bt
	im.surface_end()
	var h := MeshInstance3D.new(); h.mesh = im; h.material_override = mat; h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return h
func _beam_ring_orb(radius: float, at: Vector2, cols: Array, root: Node3D, a: float, z: float) -> void:      # flat 7-ring rainbow disc (opaque)
	var nb: int = cols.size(); var seg: int = 28
	for i in nb:
		var ro: float = radius * (1.0 - float(i) / float(nb)); var ri: float = radius * (1.0 - float(i + 1) / float(nb))
		var im := ImmediateMesh.new(); im.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
		for j in seg:
			var a0: float = TAU * float(j) / float(seg); var a1: float = TAU * float(j + 1) / float(seg)
			var d0 := Vector2(cos(a0), sin(a0)); var d1 := Vector2(cos(a1), sin(a1))
			var ao: Vector2 = at + d0 * ro; var bo: Vector2 = at + d1 * ro; var ai: Vector2 = at + d0 * ri; var bi: Vector2 = at + d1 * ri
			im.surface_add_vertex(Vector3(ao.x, ao.y, z)); im.surface_add_vertex(Vector3(bo.x, bo.y, z)); im.surface_add_vertex(Vector3(ai.x, ai.y, z))
			im.surface_add_vertex(Vector3(bo.x, bo.y, z)); im.surface_add_vertex(Vector3(bi.x, bi.y, z)); im.surface_add_vertex(Vector3(ai.x, ai.y, z))
		im.surface_end()
		var m := _beam_mat(cols[i], a); m.emission_energy_multiplier = .85
		var h := MeshInstance3D.new(); h.mesh = im; h.material_override = m; h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; root.add_child(h)
func rainbow_beam(b) -> void:      # Jeff Neutral B: one-handed wrist blast — 100% rainbow (rings + spikes + tapered stream + far orb), no white core
	var dir: int = 1 if b.face > 0 else -1
	var p0: Vector3 = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x + b.face * .9, b.pos.y + 1.25, .2))
	var start := Vector2(p0.x + dir * .05, p0.y); var reach := 12.5
	var chg: float = clampf(float(b.pat_charge), 0.0, 1.0); b.pat_charge = 0.0; var big := 1.0 + chg * 1.8      # the charge: thicker, harder
	var endp := Vector2(start.x + dir * reach, start.y)
	var cols := [Color("ff1f2e"), Color("ff7a00"), Color("ffe600"), Color("1fd83f"), Color("00c8ff"), Color("2a4dff"), Color("a020ff")]
	var root := Node3D.new(); root.position = Vector3(start.x, start.y, .28); world.add_child(root)
	var nb: int = cols.size(); var band: float = 2.0 / float(nb)
	for i in nb:
		var m := _beam_mat(cols[i], 1.0); m.emission_energy_multiplier = .72
		var lo: float = -1.0 + band * float(i) - 0.02; var hi: float = lo + band + 0.04
		root.add_child(_beam_strip(reach, dir, func(x: float) -> float: return _beam_half(x) * hi * big, func(x: float) -> float: return _beam_half(x) * lo * big, m, 0.0))
	# muzzle: rainbow rings at the wrist (no spike burst)
	var bc := Vector2(float(dir) * .20, 0.0)
	_beam_ring_orb(.46 * big, bc, cols, root, 1.0, .05)
	# far end: small rainbow ring orb (Kamehameha tip)
	_beam_ring_orb(.30 * big, Vector2(float(dir) * (reach - .08), 0.0), cols, root, 1.0, .04)
	root.scale = Vector3(.02, .25, .25)
	beams.append({"n": root, "life": .66, "max": .66, "by": b, "dir": dir, "x": start.x, "y": start.y, "reach": reach, "cols": cols})
	for c in cols: fx.burst(start, c, 2, 5.5)
	cam_kick(.22 + .35 * chg); flash = maxf(flash, .28 + .3 * chg); flash_c = Color("ffe93b")
	var atk: Resource = _blend_atk(PROJ_RAINBOW_BEAM, PROJ_RAINBOW_BEAM_FULL, chg)
	for o in foes(b):
		if o.st in ["dead", "scene", "float"]: continue
		o.hurtbox.refresh(o.rig.pts)
		var where = o.hurtbox.touch(start, endp, atk.radius)
		if where == null and o.st in ["guard", "gdrop"] and Geometry2D.get_closest_point_to_segment(o._mid(), start, endp).distance_to(o._mid()) < _bubble(o) + atk.radius: where = o._mid()
		if where == null: continue
		if o.inv > 0: o.dodged(); continue
		strike(b, o, atk, dir, where, "", true)
func _beams() -> void:
	if beams.is_empty(): return
	for q in beams:
		q.life -= DT
		var age: float = float(q.max) - float(q.life); var k: float = clampf(float(q.life) / float(q.max), 0.0, 1.0)
		var ext: float = 1.0 - pow(1.0 - clampf(age / 0.07, 0.0, 1.0), 3.0)
		var th: float = clampf(age / 0.045, 0.0, 1.0) * clampf(q.life / 0.10, 0.0, 1.0) * (0.88 + 0.12 * sin(clock * 58.0 + float(q.y) * 2.0))
		var n: Node3D = q.n; n.scale = Vector3(maxf(0.02, ext), maxf(0.05, th), maxf(0.05, th))
		var fade: float = clampf(pow(k, 0.35), 0.0, 1.0)
		for h in n.get_children():
			var mm: StandardMaterial3D = (h as MeshInstance3D).material_override as StandardMaterial3D
			if mm == null: continue
			var c := mm.albedo_color; c.a = float(mm.get_meta("a0", 1.0)) * fade; mm.albedo_color = c
		if q.life > 0.06 and int(q.life * 60.0) % 2 == 0:
			var qc: Array = q.cols
			for _i in 3:
				var dx: float = float(q.dir) * rng.randf_range(0.25, float(q.reach))
				fx.add(fx.G, Vector3(float(q.x) + dx, float(q.y) + rng.randf_range(-.36, .36), .34), Vector3(float(q.dir) * rng.randf_range(4.0, 10.0), rng.randf_range(-1.6, 1.6), 0), .20, .10, 0.0, qc[rng.randi() % qc.size()], 1, 0.0, 1.5, 0.0, 5.0)
	for q in beams: if q.life <= 0.0: (q.n as Node).queue_free()
	beams = beams.filter(func(q): return q.life > 0.0)
func pat_geyser(b) -> void:      # Patrick Up B: pressurized mud-geyser bomb underneath + dual arcing turd globs
	var c: Vector2 = b.pos + Vector2(0, .2); fx.ring(c, 2.4, Color("6b4226"), true); fx.ring(c, 1.7, Color("76a83a"), true); fx.burst(c, Color("6b4226"), 16, 8.5); cam_kick(.32)
	var atk: Resource = PROJ_PAT_GEYSER.duplicate()
	for sd in [-1.0, 1.0]:
		var mi := Node3D.new(); world.add_child(mi)
		var m := StandardMaterial3D.new(); m.albedo_color = Color("5a3418"); m.roughness = .4
		var h := MeshInstance3D.new(); var cap := CapsuleMesh.new(); cap.radius = .11; cap.height = .32; h.mesh = cap; h.material_override = m; h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; mi.add_child(h)
		mi.position = Vector3(c.x + sd * .3, c.y, 0.0)
		bullets.append({"p": Vector2(c.x + sd * .3, c.y), "v": Vector2(sd * 7.2, 5.2), "g": 24.0, "by": b, "n": mi, "life": 1.2, "atk": atk.duplicate(), "col": Color("5a3418"), "bcol": Color("76a83a"), "sfx": "splat", "burst": 1.15})
	zone("mud", c.x, c.y, b)      # the geyser leaves a mud pile where it erupts: slow for whoever stands in it
func mama_warp_pop(b) -> void:      # Mama Up B: pink heart shockwave on teleport arrival
	var c: Vector2 = b._mid(); fx.ring(c, 2.2, Color("ff4fa8")); fx.ring(c, 1.3, Color("ffe234")); fx.burst(c, Color("ff5fae"), 16, 8.5); cam_kick(.24)
	var atk: Resource = PROJ_WARP_POP.duplicate()
	for o in foes(b):
		if o.st in ["dead", "scene", "float"] or o.inv > 0: continue
		if o._mid().distance_to(c) < 2.0: strike(b, o, atk, 1 if o.pos.x >= b.pos.x else -1, o._mid(), "", false)
func butter_slam(b) -> void:      # freshtoast2 Down B: melted butter bounce-slam splash
	var c: Vector2 = b.pos + Vector2(0, .15); fx.ring(c, 2.4, Color("ffe234"), true); fx.ring(c, 1.5, Color("ffcf3a"), true)
	fx.burst(c, Color("ffe234"), 16, 7.8); fx.burst(c, Color("e89238"), 8, 5.2); cam_kick(.28)
	zone("butter", b.pos.x, b.pos.y, b, 1.35, 5.0)      # a butter slick: whoever runs or dashes across it slips

func clear_zones() -> void:
	for z in zones: if z.has("n") and is_instance_valid(z.n): (z.n as Node).queue_free()
	zones = []; cats = []
	for b in fighters: b.spot = 0.0
# ---- lasting stage zones: stink (Jeff's turd), mud (Patrick), butter (FreshToast2), spot (Jeff's runway)
const ZONE_R := {"stink": 1.5, "mud": 1.5, "butter": 1.35, "spot": 2.8}
const ZONE_T := {"stink": 4.0, "mud": 5.0, "butter": 5.0, "spot": 5.0}
func zone(kind: String, x: float, y: float, by, r := -1.0, t := -1.0) -> void:
	if r < 0.0: r = float(ZONE_R.get(kind, 1.5))
	if t < 0.0: t = float(ZONE_T.get(kind, 4.0))
	var fy: float = _floor_under(x, y)
	if fy < -50.0: return
	var col := Color("76a83a")
	if kind == "mud": col = Color("6b4226")
	elif kind == "butter": col = Color("ffe234")
	elif kind == "spot": col = Color("ff5fae")
	var n := Node3D.new(); world.add_child(n); n.position = Vector3(x, fy + 0.035, 0.0)
	var m := StandardMaterial3D.new(); m.albedo_color = Color(col.r, col.g, col.b, .55); m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED; m.emission_enabled = true; m.emission = col; m.emission_energy_multiplier = .8
	var disc := MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = 1.0; cm.bottom_radius = 1.0; cm.height = .04; cm.radial_segments = 24; disc.mesh = cm
	disc.material_override = m; disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if kind == "spot": disc.scale = Vector3(r * 1.0, 1.0, r * .42)
	elif kind == "butter": disc.scale = Vector3(r, 1.0, r * .5)
	else: disc.scale = Vector3(r, 1.0, r * .55)
	n.add_child(disc)
	zones.append({"kind": kind, "x": x, "y": fy, "r": r, "t": t, "by": by, "cd": 0, "n": n})
	if zones.size() > 16:
		var old: Dictionary = zones.pop_front()
		if is_instance_valid(old.n): (old.n as Node).queue_free()
	fx.ring(Vector2(x, fy + .05), r, col, true)
func _zone_step() -> void:
	for b in fighters: b.spot = 0.0
	var keep: Array = []
	for z in zones:
		z.t -= DT
		if z.t <= 0.0:
			if is_instance_valid(z.n): (z.n as Node).queue_free()
			continue
		keep.append(z)
		if int(clock * 60.0) % 4 == 0 and z.by != null:
			var col := Color("76a83a")
			if z.kind == "mud": col = Color("6b4226")
			elif z.kind == "butter": col = Color("ffe234")
			elif z.kind == "spot": col = Color("ff5fae")
			fx.rise_dot(Vector2(z.x + rng.randf_range(-z.r * .7, z.r * .7), z.y + .05), col)
		match str(z.kind):
			"spot":
				var b = z.by
				if b != null and not gone(b) and absf(b.pos.x - float(z.x)) < float(z.r) and absf(b.pos.y - float(z.y)) < .9: b.spot = 1.0
			"stink", "mud":
				for o in foes(z.by):
					if gone(o) or not o.ground: continue
					if absf(o.pos.y - float(z.y)) < .5 and absf(o.pos.x - float(z.x)) < float(z.r): o.tar = maxf(o.tar, 0.75 if str(z.kind) == "stink" else 0.9)
			"butter":
				z.cd = maxi(0, int(z.cd) - 1)
				if int(z.cd) <= 0:
					for o in foes(z.by):
						if gone(o) or o.inv > 0 or not o.ground: continue
						if absf(o.pos.y - float(z.y)) < .12 and absf(o.pos.x - float(z.x)) < float(z.r) and o.st in ["run", "dash", "skid"]:
							var dir: int = o.face if absf(o.vel.x) < .5 else int(signf(o.vel.x))
							z.cd = 30; z.t = minf(float(z.t), 1.0)
							fx.burst(o.pos + Vector2(0, .1), Color("ffe234"), 16, 5.5); sfx("slip", o)
							say_at(o._mid() + Vector2(0, 1.4), "BUTTERED!", Color("ffe234"))
							strike(z.by, o, PROJ_SLIP, dir, o.pos + Vector2(0, .3), "slip", false); o.slip(dir)
							break
	zones = keep

# ---- Cam's cat: after 3 furballs stuck to somebody (or a landed grab) it pounces after a random beat
func cat_pounce(by, tg, delay: int) -> void:
	if by == null: return
	cats.append({"by": by, "tg": tg, "t": maxi(1, delay), "p": tg.pos if tg != null else by.pos})
	if by.rig != null and by.rig.pts.has("CT"):
		var cp: Vector3 = by.rig.pts["CT"]; fx.ring(Vector2(cp.x, cp.y), .55, Color("ffd9a0")); fx.sparkle(cp + Vector3(0, .05, .1), Color("ffe8a0"))
func _cat_step() -> void:
	var keep: Array = []
	for c in cats:
		c.t = int(c.t) - 1
		if int(c.t) <= 0:
			var by = c.by
			if by == null or gone(by): continue
			var tg = c.tg
			if tg == null or gone(tg):
				tg = null
				for o in foes(by):
					if gone(o): continue
					if tg == null or o.pos.distance_to(c.p) < tg.pos.distance_to(c.p): tg = o
			if tg != null: _pounce(by, tg)
			continue
		if int(c.t) % 3 == 0:
			var cp: Vector3 = c.by.rig.pts.get("CT", Vector3(c.by.pos.x, c.by.pos.y + 1.2, 0)) if c.by != null and c.by.rig != null else Vector3(c.p.x, c.p.y + 1.0, 0)
			fx.sparkle(cp + Vector3(0, .05, .1), Color("ffe8a0"))
		keep.append(c)
	cats = keep
func _pounce(by, tg) -> void:
	var p: Vector2 = by._mid()
	if by.rig != null and by.rig.pts.has("CT"): p = _2(by.rig.pts["CT"])
	var dir: Vector2 = tg._mid() - p
	if dir.length() < .05: dir = Vector2(by.face, 0)
	dir = dir.normalized()
	var mi := Node3D.new(); world.add_child(mi)
	var m := StandardMaterial3D.new(); m.albedo_color = Color("d9a441"); m.roughness = .7
	var body := MeshInstance3D.new(); var sm := SphereMesh.new(); sm.radius = .15; sm.height = .30; body.mesh = sm; body.material_override = m; mi.add_child(body)
	var head := MeshInstance3D.new(); var hm := SphereMesh.new(); hm.radius = .11; hm.height = .22; head.mesh = hm; head.material_override = m; head.position = Vector3(.14, .05, 0); mi.add_child(head)
	for s in [-1.0, 1.0]:
		var ear := MeshInstance3D.new(); var em := PrismMesh.new(); em.size = Vector3(.07, .09, .04); ear.mesh = em; ear.material_override = m; ear.position = Vector3(.15, .16, 0); ear.rotation = Vector3(0, 0, float(s) * .25); mi.add_child(ear)
	mi.scale = Vector3(1.0 if dir.x >= 0 else -1.0, 1.0, 1.0)
	mi.position = Vector3(p.x, p.y, 0.0)
	sfx("whoosh_s", by, 1.1); fx.burst(p, Color("ffd9a0"), 8, 5.0); say_at(p + Vector2(0, .6), "GOTCHA!", Color("ffd9a0"))
	bullets.append({"p": p, "v": dir * 13.0, "g": 0.0, "by": by, "n": mi, "life": 1.5, "atk": PROJ_CAT.duplicate(), "col": Color("e0b06a"), "bcol": Color("ffd9a0"), "sfx": "bonk", "burst": 0.0, "home": true, "tg": tg, "hspd": 17.0, "vscale": 1.0})
func hairball_hit(by, o) -> void:
	if o == null or gone(o): return
	o.hair = mini(3, int(o.hair) + 1); o.hair_t = 300.0
	if int(o.hair) >= 3:
		o.hair = 0; o.hair_t = 0.0
		say_at(o._mid() + Vector2(0, 1.5), "FURBALL!", Color("e0b06a"))
		cat_pounce(by, o, rng.randi_range(4, 18))
	else:
		say_at(o._mid() + Vector2(0, 1.5), "FUR %d/3" % int(o.hair), Color("e0b06a"))
func _bullets() -> void:
	for q in bullets:
		var g: float = float(q.get("g", 0.0))
		if g != 0.0: q.v.y -= g * DT
		q.life -= DT; q.p += q.v * DT; (q.n as Node3D).position = Vector3(q.p.x, q.p.y, 0)
		if q.get("home", false):      # Cam's cat homes in on its target (or the nearest foe if the target is gone)
			var tg = q.get("tg")
			if tg == null or gone(tg):
				tg = null
				for o in foes(q.by):
					if gone(o): continue
					if tg == null or o.pos.distance_to(q.p) < tg.pos.distance_to(q.p): tg = o
				q.tg = tg
			if tg != null:
				var want: Vector2 = (tg._mid() - q.p).normalized() * float(q.get("hspd", 17.0))
				q.v = (q.v as Vector2).move_toward(want, 48.0 * DT)
		if q.get("upright", false):      # swaddled baby doll: face the camera, mirror to lead the way it flies
			var usc: float = float(q.get("vscale", 1.0))
			(q.n as Node3D).rotation = Vector3.ZERO; (q.n as Node3D).scale = Vector3(usc if (q.v as Vector2).x >= 0.0 else -usc, usc, usc)
		else: (q.n as Node3D).rotation = Vector3(clock * 20.0, 0, (q.v as Vector2).angle())
		var col: Color = q.get("col", Color("ffa040"))
		if int(q.life * 60.0) % 2 == 0: fx.add(fx.G, Vector3(q.p.x, q.p.y, 0), Vector3.ZERO, .16, .16, -.5, col, 0)
		for o in foes(q.by):
			if o.st in ["dead", "scene", "float"]: continue
			if o.st in ["guard", "gdrop"] and o.ps > 0 and q.p.distance_to(o._mid()) < _bubble(o) + .25: powershield(q.by, o, q.p, false); q.atk.damage *= .3125; _return_shot(q, o); break      # parry window sends it straight back, at half strength
			if o.st in ["guard", "guardhit"] and q.p.distance_to(o._mid()) < _bubble(o) + .1: strike(q.by, o, q.atk, int(signf(q.v.x)), q.p, "", false); q.life = -1.0; break
			o.hurtbox.refresh(o.rig.pts)
			if o.hurtbox.touch(q.p - q.v * DT, q.p, q.atk.radius) != null:
					if o.inv > 0:
						o.dodged()
						continue
					strike(q.by, o, q.atk, int(signf(q.v.x)), q.p, "", false); sfx(str(q.get("sfx", "bullet_hit")), o); fx.burst(q.p, col, 10, 6.5)
					if q.get("hair", false): hairball_hit(q.by, o)      # Cam's furball sticks to whoever it hits
					if str(q.get("zone", "")) != "": zone(str(q.zone), q.p.x, q.p.y, q.by)      # a full turd leaves its mud where it smacks
					q.life = -1.0; break
		if q.p.y < .05 and absf(q.p.x) < HALF:
			if int(q.get("bounces", 0)) > 0:
				q.bounces = int(q.bounces) - 1; q.p.y = 0.08; q.v.y = maxf(absf(q.v.y) * 0.72, 4.5)
				fx.burst(q.p, col, 5, 3.8); sfx("bonk", q.by, .55)
				continue
			q.life = -1.0; fx.burst(q.p, col, 8, 5.5)
			var zn: String = str(q.get("zone", ""))
			if zn != "": zone(zn, q.p.x, q.p.y, q.by)      # where it lands it leaves its zone (stink, mud)
			var br: float = float(q.get("burst", 0.0))
			if br > 0.0:
				sfx("splat", q.by, .9); fx.ring(Vector2(q.p.x, .12), br, q.get("bcol", col), true)
				for o in foes(q.by):
					if o.st in ["dead", "scene", "float"] or o.inv > 0: continue
					if o._mid().distance_to(Vector2(q.p.x, .25)) < br + .35: strike(q.by, o, q.atk, 1 if o.pos.x >= q.p.x else -1, o._mid(), "", false)
	for q in bullets: if q.life <= 0.0: (q.n as Node).queue_free()
	bullets = bullets.filter(func(q): return q.life > 0.0)
func quake(b) -> void:      # the belly flop shakes the floor
	sfx("quake", b); cam_kick(.7); fx.ring(b.pos + Vector2(0, .1), 3.0, pcol(b), true); fx.dust(b.pos, 1, 9); fx.dust(b.pos, -1, 9)
	for o in foes(b): if o.ground and o.plat == b.plat and absf(o.pos.x - b.pos.x) < QUAKE.radius and o.inv == 0 and not gone(o): strike(b, o, QUAKE, 1 if o.pos.x > b.pos.x else -1, o.pos + Vector2(0, .3))
# the dropped item: a red-and-white ball on the floor that goes off under the feet of whoever is not with the one who dropped it
var item = null                 # {x, y, t, n, held: who carries it, v: velocity in flight, by: who threw it, of: who dropped it}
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
	if holding_baby(b): baby.drop(b)
# pressing attack or grab just before it gets there, or air dodging through it, catches it (a spot dodge does not)
func _catches(o) -> bool: return int(o.cmd.last.get("attack", 99)) <= 6 or int(o.cmd.last.get("grab", 99)) <= 6 or (o.st == "airdodge" and o.f <= 14.0)
func _fly_item() -> void:
	var was := Vector2(item.x, item.y); item.v.y -= 30.0 * DT; var p: Vector2 = was + item.v * DT
	for o in (foes(item.by) if item.by else []):
		if gone(o): continue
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
	n.position = Vector3(b.pos.x + b.face * .7, f + .18, 0); item = {"x": n.position.x, "y": f, "t": 8.0, "n": n, "held": null, "v": Vector2.ZERO, "by": null, "of": b}; sfx("land", b)
func clear_item() -> void:
	if item: (item.n as Node).queue_free()
	item = null
# Trashy Mama's neutral special: the baby tumbles out between her legs (baby.gd)
func birth(b) -> void:
	if baby == null: baby = preload("res://scripts/fight/baby.gd").new(); world.add_child(baby); baby.build(self)
	baby.spawn(b)
func clear_baby() -> void:
	var m = baby.mom if baby != null else null
	if baby: baby.stop()
	if crib: crib.close()
	if m != null: _reset_mama(m)
# ---- Mama's birth line, step two: down-B snips the cord (crib.gd pops up), pick the baby up and throw it in the crib.
# In the crib she loses the bump and swaps to her faster, weaker moveset (down-B twerk, B calls the baby back).
func down_special(b) -> bool:
	if b.who == "mama" and b.ground and baby != null and baby.active and baby.mom == b and baby.stage == 1:
		b.attack("cordcut"); return true
	return false
func cut_cord(b) -> void:
	if baby == null or baby.mom != b or not baby.cut(): return
	if crib == null: crib = CribScript.new(); world.add_child(crib); crib.build(self)
	var cx: float = clampf(b.pos.x + b.face * 1.85, PLATS[0][0] + 1.0, PLATS[0][1] - 1.0)
	crib.open_at(cx, PLATS[0][2])
	var at := Vector2(baby.p.x, baby.p.y + .34)
	sfx("click", b, 1.1); sfx("birth_pop", b, .5)
	fx.burst(at, Color("ffd8e8"), 9, 5.0); fx.ring(at, .9, Color("ffb0d8"), true)
	fx.ring(Vector2(cx, PLATS[0][2] + .1), 1.5, Color("ffb0d8"), true); fx.dust(Vector2(cx, PLATS[0][2]), 0, 5)
	say_at(at + Vector2(0, 1.0), "SNIP! THROW IT IN THE CRIB!", Color("ffb0d8"))
func can_take_baby(b, _air := false) -> bool:
	return baby != null and baby.active and baby.stage == 2 and b.ground and absf(b.pos.x - baby.p.x) < 1.0 and absf(b.pos.y - baby.p.y) < 0.45
func holding_baby(b) -> bool: return baby != null and baby.active and baby.stage == 3 and baby.held == b
func take_baby(b) -> void:
	if baby != null and baby.pick_up(b):
		sfx("grip", b, 1.0); say_at(Vector2(baby.p.x, baby.p.y + 1.15), "GOT THE BABY!", Color("ffd0e8"))
func throw_baby(b) -> void:
	if not holding_baby(b): return
	var s: Vector2 = b.cmd.stick
	if s.length() < .35: s = Vector2(b.face, 0)
	elif absf(s.x) > .35: b.face = int(signf(s.x))
	baby.throw_from(b, s.normalized()); sfx("whoosh_m", b)
func baby_entered_crib(m, cr) -> void:
	if cr != null: cr.settle()
	if m != null:
		m.set_form(m.moves_script.ALT_BORN, m.moves_script.STATS_BORN)      # each mother's own born form (Mama and Cannon have their own numbers)
		if m.rig != null: m.rig.set("belly_flat", 1.0)
	var c := Vector2(cr.x, cr.y) if cr != null else Vector2.ZERO
	sfx("birth_pop", m, .9); fx.ring(c + Vector2(0, .7), 1.9, Color("ffb0d8"), true); fx.burst(c + Vector2(0, .6), Color("ffd0e8"), 18, 7.0)
	say_at(c + Vector2(0, 1.85), "BABY IN CRIB!", Color("ffb0d8"))
	if m != null: say_at(m.pos + Vector2(0, 2.25), "FASTER, WEAKER!", Color("ffe066"))
func call_baby(m) -> void:
	if m == null or not m.clip_swap.has("neutral"): return
	if baby != null and baby.active and baby.stage == 5 and baby.recall():
		var bp: Vector2 = Vector2(crib.x, crib.y + .7) if crib != null else m.pos + Vector2(0, .7)
		sfx("whoosh_s", m, .8); fx.ring(bp, 1.2, Color("ffb0d8"), true)
func baby_returned(m) -> void:
	if baby != null and baby.mom == m: baby.stop()
	if crib != null: crib.close()
	_reset_mama(m)
	if m != null:
		sfx("birth_pop", m, .7); fx.ring(m.pos + Vector2(0, 1.0), 1.3, Color("ffd0e8"), true)
		say_at(m.pos + Vector2(0, 2.25), "PREGNANT AGAIN!", Color("ffd0e8"))
func baby_lost(m) -> void: baby_returned(m)
func _reset_mama(m) -> void:
	if m == null: return
	m.set_form({}, m.moves_script.STATS)      # back to her own (pregnant) numbers: Cannon resets to Cannon's, not Mama's
	if m.rig != null: m.rig.set("belly_flat", 0.0)
# ---- Trashy Mama side-B (Cry for Ice Cream): she sobs; a foe in range is forced to rush to her and hand her a cone.
const GIFT_RANGE := 6.5         # how far the sob reaches for a foe (same floor, either side); mama_cry also needs time to run over
const GIFT_SPEED := 1.05        # how fast the drawn-in foe runs to her (x his own run speed)
func _cone() -> Node3D:      # a little ice cream: waffle cone, two scoops, a cherry
	var n := Node3D.new()
	var cone := CylinderMesh.new(); cone.top_radius = .075; cone.bottom_radius = .012; cone.height = .20; cone.radial_segments = 12
	var cm := StandardMaterial3D.new(); cm.albedo_color = Color("d9a05b"); cm.roughness = .8
	var ch := MeshInstance3D.new(); ch.mesh = cone; ch.material_override = cm; ch.rotation.x = PI; n.add_child(ch)
	for q in [[.10, Color("fff1e0"), .085], [.185, Color("ff8fb8"), .078]]:
		var sm := SphereMesh.new(); sm.radius = q[2]; sm.height = q[2] * 2.0; sm.radial_segments = 16; sm.rings = 8
		var mm := StandardMaterial3D.new(); mm.albedo_color = q[1]; mm.roughness = .45; mm.emission_enabled = true; mm.emission = q[1]; mm.emission_energy_multiplier = .18
		var sh := MeshInstance3D.new(); sh.mesh = sm; sh.material_override = mm; sh.position.y = q[0]; n.add_child(sh)
	var cherry := SphereMesh.new(); cherry.radius = .026; cherry.height = .052
	var rm := StandardMaterial3D.new(); rm.albedo_color = Color("e8203a"); rm.roughness = .3
	var rh := MeshInstance3D.new(); rh.mesh = cherry; rh.material_override = rm; rh.position.y = .272; n.add_child(rh)
	return n
func clear_gift() -> void:
	for q in gifts: (q.n as Node).queue_free()
	gifts = []
func end_gift(b) -> void:      # free his cone (called when the gift state stops)
	for q in gifts:
		if q.by == b: (q.n as Node).queue_free()
	gifts = gifts.filter(func(q): return q.by != b)
func _gift_step() -> void:
	for q in gifts:
		var b = q.by
		if b == null or b.st != "gift": (q.n as Node).queue_free(); continue
		var h: Vector3 = b.rig.pts.get(b.nm("RH"), Vector3(b.pos.x + b.face * .5, b.pos.y + 1.2, 0.3))
		(q.n as Node3D).position = Vector3(h.x + b.face * .14, h.y + .04, h.z + .34)
		(q.n as Node3D).rotation = Vector3(-.25, 0.0, 0.0)
		(q.n as Node3D).scale = Vector3.ONE * 1.45
	gifts = gifts.filter(func(q): return q.by != null and q.by.st == "gift")
# Mama's side-B sob frame: call out to any foe in range. First one in is drawn in (forced "gift" state).
func mama_cry(m, n: int) -> void:
	if m.did.has("yelling"): return
	var cr: Array = m.mv.get("cry", [])
	if cr.size() >= 2 and n <= int(cr[1]) and int(n) % 3 == 0:      # tears falling
		var eye: Vector3 = m.rig.pts.get("HD", Vector3(m.pos.x, m.pos.y + 1.45, 0.2))
		fx.rise_dot(Vector2(eye.x + m.face * .16 + rng.randf_range(-.06, .06), eye.y - .02), Color("8fd8ff"))
		fx.rise_dot(Vector2(eye.x - m.face * .10, eye.y - .05), Color("bfe9ff"))
	if m.did.get("ss_wait", false):      # still waiting on the foe she called: drop the wait if he was knocked out of it
		var g = null
		for o in foes(m):
			if o.slot == int(m.did.get("ss_gift", -1)): g = o
		if g != null and g.st == "gift" and g.gift_to == m: return
		if g != null and g.gift_to == m: g.gift_to = null; g.gift_phase = ""      # knocked out of his run: move ends early
		m.did.erase("ss_wait"); m.did.erase("ss_gift")
	if not m.did.has("ss_done") and cr.size() >= 2 and n >= int(cr[0]) and n <= int(cr[1]):      # one pull per move: a hit foe isn't grabbed again
		var left: float = float(int(m.mv.get("max", 175)) - int(m.mv.get("yell", 28)) - n) - Gift.OFFER_HOLD
		var tx: float = m.pos.x + m.face * Gift.OFFER_X
		for o in foes(m):
			if gone(o) or o.st in ["ledge", "ledgeup", "ledgeroll", "float"] or o.inv > 0 or not o.ground: continue
			if absf(o.pos.x - m.pos.x) > GIFT_RANGE or absf(o.pos.y - m.pos.y) > 2.5: continue
			# max pull range: only call someone who can actually reach the offer spot before the move's frame cap ends it
			var sp: float = maxf(float(o.ST.run) * 1.05, 9.0)
			if left <= 0.0 or absf(tx - o.pos.x) > sp * left * DT: continue
			o.gift_to = m; o.gift_f = 0.0; o.gift_phase = "run"
			o.vel = Vector2.ZERO; o.push = Vector2.ZERO; o.used = {}; o.charge = -1.0
			o.act("gift", "run")
			m.did["ss_wait"] = true; m.did["ss_gift"] = o.slot; m.did["ss_done"] = true
			var cn := _cone(); world.add_child(cn); gifts.append({"n": cn, "by": o})
			sfx("click", m, 1.15)
			say_at(m._mid() + Vector2(0, 1.55), "ICE CREAM!", Color("ffd0e8"))
			fx.star(Vector2(m.pos.x, m.pos.y + 1.7), .9, Color("ffb0d8"))
			break
# the foe reaches her and holds the cone out: she takes it, then yells at them and blows them away
func gift_handoff(giver, mama) -> void:
	if mama == null or mama.st != "attack" or mama.move != "sspec" or mama.did.has("yelling"): return
	giver.gift_to = null; giver.gift_phase = ""
	giver.act("idle")
	end_gift(giver)
	fx.burst(Vector2(mama.pos.x + mama.face * .45, mama.pos.y + 1.25), Color("ffd0e8"), 10, 5.0)
	mama_yell(mama)
func mama_yell(m) -> void:
	m.did["yelling"] = true; m.did.erase("ss_wait"); m.did.erase("ss_gift")
	m.play("sspec_yell")
	m.clip = "sspec_yell"
	sfx("mama_yell", m, 1.25); cam_kick(.32); flash = maxf(flash, .3); flash_c = Color("ffd8ee")
	fx.ring(m._mid(), 2.8, Color("ffb0d8"), true); fx.ring(m._mid(), 1.7, Color("fff1a8"), true)
	fx.burst(m._mid() + Vector2(m.face * .3, .2), Color("ffd0e6"), 22, 9.5)
	for o in foes(m):
		if gone(o) or o.inv > 0: continue
		if o._mid().distance_to(m._mid()) <= 3.6 or o.gift_phase != "":
			o.gift_to = null; o.gift_phase = ""
			strike(m, o, MAMA_YELL, 1 if o.pos.x >= m.pos.x else -1, o._mid(), "", true)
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
	for h in foes(item.of):
		if item.t >= 7.6 or not h.ground or h.inv != 0 or gone(h) or absf(h.pos.y - item.y) >= .1 or absf(h.pos.x - item.x) >= BALL_ITEM.radius: continue
		var p := Vector2(item.x, item.y + .2); var j = item.of; clear_item(); sfx("ko", h, 1.6); fx.ring(p, 1.6, Color("ff5a3a")); fx.burst(p, Color.WHITE, 18, 8.0); say_at(p + Vector2(0, 2.0), "ITEM!", Color("ffcf3a")); strike(j, h, BALL_ITEM, j.face, p); return

func on_power(b, on: bool) -> void:
	aura[b.slot].visible = on
	if on:
		fx.ring(b._mid(), 4.0, pcol(b)); fx.ring(b._mid(), 2.2, Color.WHITE); fx.burst(b._mid(), pcol(b), 34, 15.0); flash = .5; flash_c = pcol(b); cam_kick(.8); say("POWERED UP!" if solo and b == hero else "%s: TURBO MODE!" % name_of(b), pcol(b), 1.1, 40); rum(b, .8, .8, .3)
		for o in foes(b): if o.pos.distance_to(b.pos) < POWER_BURST.radius and o.inv == 0 and not gone(o): strike(b, o, POWER_BURST, 1 if o.pos.x > b.pos.x else -1, o._mid())
	elif b.powered <= 0.0 and phase == "fight" and b.st != "dead": sfx("power_end", b)
func cam_kick(v: float) -> void: if Save.data.opt.shake: shake = minf(1.2, maxf(shake, v))
func say(s: String, c: Color, secs := 1.2, size := 46) -> void: words = words.filter(func(w): return w[4] < 30); words.append([s, c, secs, secs, size])
func say_at(p: Vector2, s: String, c: Color) -> void: pops.append([p, s, c, .9])

# ---------------------------------------------------------------- what hangs off the fighters this frame
func _dress(dt: float) -> void:
	for b in fighters:
		# come back after a knock-out
		if b.st == "dead" and b.stocks > 0 and phase == "fight":
			b.dead_t -= dt * 60.0
			if b.dead_t <= 0: b.hidden = false; b.pos = Vector2([-2.6, 2.6, -5.4, 5.4, 0.0][b.slot], 7.4); b.face = 1 if b.pos.x < 0.0 else -1; b.act("float", "idle"); b.inv = 60; b.shield = 50.0; sfx("respawn", b); fx.ring(b._mid(), 2.0, pcol(b))
		var hv: Node3D = arena.hover[b.slot]
		if b.st == "float": hv.visible = true; hv.position = Vector3(b.pos.x, b.pos.y, 0)
		elif hv.visible: hv.visible = false
		var n := int(b.cf)
		for j in trails[b.slot]:
			var on := false
			if b.st == "attack" and b.lag == 0: for q in b.mv.get("tr", []): if b.nm(q[0]) == j and n >= q[1] and n <= q[2]: on = true
			if on:
				var a: Vector3 = b.rig.pts[j]; var c: Vector3 = b.rig.pts["CH" if j.ends_with("H") else "PE"]; trails[b.slot][j].push(a + (c - a) * .36, a + (a - c).normalized() * .10)
		var g: MeshInstance3D = guard_m[b.slot]; g.visible = b.st in ["guard", "guardhit"]
		if g.visible:
			g.position = Vector3(b.pos.x, b.pos.y + b.body_h() * .5, 0); g.scale = Vector3(1, 1.08, 1) * _bubble(b); var sm := g.material_override as ShaderMaterial; sm.set_shader_parameter("hp", clampf(b.shield / 40.0, 0, 1)); sm.set_shader_parameter("hit", maxf(0.0, float(sm.get_shader_parameter("hit") if sm.get_shader_parameter("hit") != null else 0.0) - dt * 6.0))
		var au: MeshInstance3D = aura[b.slot]
		if au.visible: au.position = Vector3(b.pos.x, b.pos.y + 1.15, -.1); if int(clock * 30.0) % 3 == 0: fx.rise_dot(b.pos + Vector2(randf_range(-.6, .6), randf_range(0, 1.2)), pcol(b))
		var gm: MeshInstance3D = ground_m[b.slot]
		var fy := _floor_under(b.pos.x, b.pos.y)
		var gvis: bool = fy > -50.0 and not b.hidden and not (b.st in ["dead", "scene", "float"])
		gm.visible = false
		if gvis:
			var gd := maxf(0.0, b.pos.y - fy); var gfade := clampf(1.0 - gd / 4.2, 0.0, 1.0)
			if gfade > .02:
				var gsz: float = float(Roster.of(b.who).scale)
				gm.visible = true; gm.position = Vector3(b.pos.x, fy + .045, 0.0); gm.scale = Vector3.ONE * (gsz * (1.0 + .45 * (1.0 - gfade)))
				(gm.material_override as StandardMaterial3D).albedo_color = Color(BLOB_COL.r, BLOB_COL.g, BLOB_COL.b, BLOB_ALPHA * gfade * gfade)
		if b.st == "airdodge":      # first one round flash that says only "he dodged"; the line he took is drawn after that
			if b.f <= 1.0 and not b.mask_lit: b.mask_lit = true; var go := Vector3(b.vel.x, b.vel.y, 0) * .85; var at := Vector3(b._mid().x, b._mid().y, .3); fx.add(fx.G, at, go, .13, .4, 2.6, Color(pcol(b), .7), 2); fx.add(fx.G, at, go, .13, .9, 1.4, Color(pcol(b), .8), 3)      # it goes with him: left behind, it would point the way
			elif not b.masked() and b.f < 20.0 and b.vel.length() > 2.0 and int(b.f) % 3 == 0: puffs += 1; fx.add(fx.G, Vector3(b.pos.x, b.pos.y + 1.0, -.2), Vector3.ZERO, .22, .7, .2, Color(pcol(b), .28), 0)
		else: b.mask_lit = false
		if b.st in ["dodge", "roll"] and b.inv > 0 and int(clock * 60.0) % 4 == 0: fx.add(fx.G, Vector3(b.pos.x, b.pos.y + 1.0, -.2), Vector3.ZERO, .2, .75, .2, Color(pcol(b), .28), 0)
		b.rig.tilt.visible = not (b.inv > 0 and b.st in ["air", "idle", "walk", "run", "dash"] and phase == "fight" and int(clock * 20.0) % 2 == 0)
		b.rig.dress(b, self, dt)
		# the secret lobby cheat mark: a big dunce cap only on his very first stock / first life
		if b.cheater:
			var hn := _dunce_hat(b)
			var on: bool = b.stocks == b.lives and b.stocks > 0 and not b.hidden and b.st != "dead"
			hn.visible = on
			if on:
				var hd: Vector3 = b.rig.pts.get("HD", Vector3(b.pos.x, b.pos.y + 1.5, 0.0))
				var sc: float = float(Roster.of(b.who).scale)
				hn.position = hd + Vector3(0.0, 0.40 * sc, 0.30)
				hn.rotation = Vector3(0.10 * sin(clock * 2.2 + b.slot), 0.0, 0.12 * sin(clock * 1.8 + b.slot))
	puke.show_all()

func _dunce_hat(b) -> Node3D:
	if b.dunce != null: return b.dunce
	var n := Node3D.new(); world.add_child(n)
	# a proper white paper dunce cap: tall plain cone with DUNCE stacked down the front in black serif letters
	var mat := StandardMaterial3D.new(); mat.albedo_color = Color("ece9e2"); mat.roughness = 0.95; mat.cull_mode = BaseMaterial3D.CULL_DISABLED; mat.no_depth_test = true
	var cone := MeshInstance3D.new(); var cm := CylinderMesh.new(); cm.top_radius = 0.012; cm.bottom_radius = 0.42; cm.height = 1.15; cm.radial_segments = 24; cm.rings = 4; cone.mesh = cm; cone.material_override = mat; cone.position = Vector3(0.0, 0.575, 0.0); n.add_child(cone)
	var lab := Label3D.new(); lab.text = "D\nU\nN\nC\nE"; lab.font = load("res://fonts/tinos_bold.ttf"); lab.font_size = 80; lab.line_spacing = -14.0; lab.pixel_size = 0.00245; lab.outline_size = 0; lab.modulate = Color("131313"); lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED; lab.no_depth_test = true; lab.position = Vector3(0.0, 0.58, 0.10); n.add_child(lab)
	b.dunce = n; return n

# ---------------------------------------------------------------- input
func _input(e: InputEvent) -> void:
	if finished or frozen or m == null or m.paused or m.state != m.S.PLAY: return
	if lobby:
		if e is InputEventMouseMotion: lobby.hover_mouse(m._to_field(e.position)); return
		if e is InputEventMouseButton and e.pressed and e.button_index == MOUSE_BUTTON_RIGHT: lobby.right_click(); return
		if e is InputEventKey or e is InputEventJoypadButton or e is InputEventJoypadMotion: lobby.input(e); return
		return
	if not (e is InputEventKey or e is InputEventJoypadButton or e is InputEventJoypadMotion): return
	if cut.on and cut.kind == "intro":
		if (e is InputEventJoypadButton or e is InputEventKey) and e.pressed and not (e is InputEventKey and e.echo) and pt > .5: cut.skip()
		for p in pads: if p: p.event(e)
		return
	if lost and Pad.source(e) >= 0 and (e is InputEventJoypadButton and e.pressed) and not pads.any(func(p): return p != null and p.only == e.device): _found(e.device)
	if phase == "end" and test and end_t > 3.4 and (e is InputEventJoypadButton or e is InputEventKey) and e.pressed: rematch(); return
	for p in pads:
		if p == null: continue
		p.event(e)
		if "pause" in p.edges: p.edges.erase("pause"); m.set_paused(true); get_viewport().set_input_as_handled(); return
# a controller has gone, or come: the game waits, and whichever unused one is picked up next takes that place
func _on_joy(dev: int, on: bool) -> void:
	if finished: return
	if on:
		for i in lost: if pads[i].only == dev: lost.erase(i); return
		return
	if lobby: lobby.unplugged(dev); return
	for i in pads.size():
		if pads[i] and (pads[i].only == dev or (pads[i].only == Pad.ANY and pads[i].used == "pad" and pads[i].dev == dev)):
			pads[i].clear()
			if pads[i].only >= 0: lost[i] = true
			if m.state == m.S.PLAY and not m.paused: m.set_paused(true)
func _found(dev: int) -> void:
	var i: int = lost.keys()[0]; lost.erase(i); pads[i].clear(); pads[i].only = dev; pads[i].dev = dev; say_at(fighters[i]._mid() + Vector2(0, 1.6), "%s IS BACK" % name_of(fighters[i]), pcol(fighters[i]))
	for q in Lobby.last.get("seats", []): if q and int(q.seat) == fighters[i].seat: q.dev = dev
func handle_touch(e: InputEvent, pos: Vector2) -> bool:
	if finished or m == null or m.paused: return false
	if e is InputEventScreenTouch and e.pressed and pos.x > m._right() - 54.0 and pos.y < 46.0: return false
	if lobby:
		if e is InputEventScreenTouch or e is InputEventScreenDrag: lobby.touch(e, pos)
		return true
	if phase == "end" and test and end_t > 3.4 and e is InputEventScreenTouch and e.pressed: rematch(); return true
	if cut.on and cut.kind == "intro":
		if e is InputEventScreenTouch and e.pressed and pt > .5: cut.skip()
		return true
	return pad.touch(e, pos, m._right()) if pad.only < 0 else false
func tap(_p: Vector2) -> bool: return true
func look_by(_r: Vector2) -> void: pass
func hud_hidden() -> bool: return true
func set_viewports_frozen(on: bool) -> void:
	frozen = on
	for p in pads: if p: p.clear(); p.reload()
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	for c in chans: c.stream_paused = on
func on_finish() -> void:
	if arena and arena.sun: arena.sun.shadow_enabled = false
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED      # the last picture stays behind the result

# ---------------------------------------------------------------- picture
# phones (user: "1080p for two", "Lower four player to 900p"): 1080 lines for two, 900 for three or four, as lines of picture per line of the 360 the game is laid out in, never more than the screen has
static func render_scale(phone: bool, screen: int, fh: float, n := 2) -> float:
	if not phone: return 2.0
	return clampf(minf(900.0 if n > 2 else 1080.0, float(screen)) / fh, 1.35, 3.0)
func draw_bg(R: float) -> void:
	var sc: float = get_meta("scale", render_scale(mobile, DisplayServer.window_get_size().y, m.FH, fighters.size())); var s := Vector2i(clampi(int(R * sc), 480, 2560 if mobile else 1544), clampi(int(m.FH * sc), 270, 1080 if mobile else 720)); if vp.size != s and not finished: vp.size = s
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
	if lobby: lobby.draw(R, H)
	if phase == "end" and mode != "coop" and end_t > 1.9:      # under him: his face is the picture
		var big := 1.0 + .7 * pow(1.0 - minf((end_t - 1.9) * 5.0, 1.0), 2.0); txt(Vector2(R * .5, H - 34), "%s WINS!" % (Roster.TEAM_NAME[winners[0].team] if mode == "teams" else name_of(winners[0])), int(54 * big), pcol(winners[0]), 1, 12, .12)
	if phase == "end" and test and end_t > 3.4: txt(Vector2(R * .5, H - 10), "ANY BUTTON: AGAIN", 13, Color(1, 1, 1, .8), 1, 4)
	if cut.on: cut.draw(R, H)
	if (phase in ["ready", "fight"] or (phase == "end" and end_t < 1.9)) and not cut.on:
		var py := 70.0 if pad.used == "touch" and pad.only < 0 and qa_bot == null else H; var n := fighters.size(); var gap := minf(236.0, (R - (110.0 if py < 100.0 else 24.0)) / n)
		for b in fighters: _panel(b, R * .5 + (b.slot - (n - 1) * .5) * gap, py, ("%s  " % name_of(b) if (n > 2 or hero.who == jake.who) and name_of(b) != "JAKE" else "") + String(Roster.of(b.who).name), minf(1.0, gap / 214.0))
		if n > 2 or mode != "coop":      # whose is whose, over their heads
			for b in fighters:
				if b.hidden or b.st == "dead" or (phase == "end" and end_t > 1.9): continue
				var s := to_screen(b.pos + Vector2(0, b.body_h() + .62), R); m.draw_colored_polygon(PackedVector2Array([s + Vector2(-5, -5), s + Vector2(5, -5), s + Vector2(0, 2)]), pcol(b)); txt(s + Vector2(0, -8), name_of(b), 12, pcol(b), 1, 4)
		for b in fighters:      # who has flown out of sight
			if b.hidden or b.st == "dead": continue
			var s := to_screen(b.pos + Vector2(0, 1), R)
			if s.x < 6 or s.x > R - 6 or s.y < 2 or s.y > H - 2:
				var c := Vector2(clampf(s.x, 30, R - 30), clampf(s.y, 30, H - 30)); m.draw_circle(c, 17, Color(.05, .02, .1, .8)); m.draw_arc(c, 17, 0, TAU, 26, pcol(b), 2.5, true); var d := (s - c).normalized(); m.draw_colored_polygon(PackedVector2Array([c + d * 25, c + d.rotated(.5) * 17, c + d.rotated(-.5) * 17]), pcol(b)); txt(c + Vector2(0, 6), name_of(b), 12, Color.WHITE, 1, 3)
	if (phase == "ready" or (phase == "fight" and pt < 5.0)) and not cut.on and qa_bot == null and hero.human:      # the buttons as they are set now
		var a := 1.0 if phase == "ready" else clampf(5.0 - pt, 0.0, 1.0); var s := "SMASH STICK: PUSH = SMASH, FURTHER = LONGER REACH      DRAG OFF HIT = SMASH      HOLD DODGE = SHIELD      SHIELD + DIRECTION = DODGE      HIT THE STICK FAST TO RUN"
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
	if phase in ["fight", "ready"] and pad.used == "touch" and pad.only < 0 and fighters.any(func(b): return b.human) and not cut.on and qa_bot == null: draw_touch(R)
	if m.state == m.S.PLAY and not m.paused: m._pause_btn(R)

func _panel(b, x: float, H: float, nm: String, z: float) -> void:      # z: how large
	var c := pcol(b); var k: float = bump[b.slot]; var y := H - 16.0; var j := Vector2(randf_range(-1, 1), randf_range(-1, 1)) * k * 5.0; var out: bool = b.stocks <= 0
	var w := 86.0 * z; m.draw_colored_polygon(PackedVector2Array([Vector2(x - w, y - 44), Vector2(x + w + 10 * z, y - 44), Vector2(x + w, y + 8), Vector2(x - w - 10 * z, y + 8)]), Color(.05, .02, .10, .35 if out else .62)); m.draw_line(Vector2(x - w - 10 * z, y + 8), Vector2(x + w, y + 8), Color(c, .3 if out else 1.0), 2.5)
	txt(Vector2(x - w + 2, y - 28), nm, 13 if z > .85 else 11, Color(c, .45 if out else 1.0), 0, 4)
	if out: txt(Vector2(x + 48 * z, y - 6), "OUT", int(30 * z), Color(c, .5), 2, 6, .10); return
	txt(Vector2(x + 48 * z, y - 6) + j, "%d" % int(b.pct), int((44 + 12 * k) * z), pcol_pct(b.pct), 2, 9, .10); txt(Vector2(x + 52 * z, y - 6) + j * .6, "%", int(22 * z), pcol_pct(b.pct), 0, 7, .10)
	if b.lives >= ENDLESS: txt(Vector2(x - w + 4, y - 10), "∞", 18, c, 0, 4)
	else:
		var sp: float = minf(15.0, 45.0 / float(maxi(1, b.lives))) * z; var dr: float = minf(4.4 * z, sp * .46)
		for i in b.lives:
			var q := Vector2(x - w + 9.0 * z + i * sp, y - 16.0); m.draw_circle(q, dr + 1.1 * z, Color(0, 0, 0, .6)); if i < b.stocks: m.draw_circle(q, dr, c); m.draw_circle(q + Vector2(-dr * .27, -dr * .32), maxf(1.0, dr * .32), Color(1, 1, 1, .8))
	if b.C.get("neutral", {}).has("eat"):      # Jake's chili dogs: how many bites he has, and how far the next one is
		for i in b.BITES:
			var q := Vector2(x - w + (-1.0 + i * 10.5) * z, y - 51 if H > 100.0 else y + 17); var e := Vector2(7.0 * z, 0); var u: float = 1.0 if i < b.bites else (b.bite_t / b.BITE_BACK if i == b.bites else 0.0)
			m.draw_line(q - Vector2(1, 0), q + e + Vector2(1, 0), Color(0, 0, 0, .7), 7.0 * z)
			if u > 0.0: m.draw_line(q, q + e * u, Color("e0a860") if u >= 1.0 else Color("8a7458"), 5.0 * z); m.draw_line(q, q + e * u, Color("b8321a") if u >= 1.0 else Color("6e4038"), 2.0 * z)
	if b.C.has("lace") and (b.laced > 0.0 or b.lace_cd > 0.0):      # Jake's shoes: how long they stay tied, then how long until he can again
		txt(Vector2(x + w - 4, y - 28), "LACED %d" % ceili(b.laced / 60.0) if b.laced > 0.0 else "LACES %d" % ceili(b.lace_cd / 60.0), 12 if z > .85 else 10, Color("7fe8ff") if b.laced > 0.0 else Color(.7, .7, .75), 2, 4)
	# power
	var r := Rect2(x - w - 4, y - 1, w * 2.0, 6); m.draw_rect(r, Color(0, 0, 0, .65)); var v: float = b.powered / 600.0 if b.powered > 0.0 else b.meter / 100.0; var full: bool = b.meter >= 100.0 or b.powered > 0.0
	m.draw_rect(Rect2(r.position, Vector2(r.size.x * v, r.size.y)), Color.WHITE.lerp(c, .5 + .5 * sin(clock * 12.0)) if full else c.darkened(.25))
	if b.meter >= 100.0 and b.human and phase == "fight": txt(Vector2(x, y - 50 if H > 100.0 else y + 26), "%s: POWER UP" % power_key(pads[b.slot]), int(13 * maxf(z, .8)), Color.WHITE.lerp(c, .5 + .5 * sin(clock * 10.0)), 1, 5)
func power_key(p) -> String:
	if p == null or p.used == "touch": return "POWER"
	return Pad.label(p.c["pad" if p.used == "pad" else "key"].power[0])

func draw_touch(R: float) -> void: TouchArt.paint(m, pad, R, "", hero.powered / 600.0 if hero.powered > 0.0 else hero.meter / 100.0, font)
func over_title(won: bool) -> String: return "JAKE IS TOAST. AGAIN!" if won else "JAKE WINS. GROSS."

func qa_info() -> String: return "phase=%s t=%.1f hero[%s %s %.1f,%.1f %d%% x%d m%d] jake[%s %s %.1f,%.1f %d%% x%d m%d]" % [phase, clock, hero.st, hero.move, hero.pos.x, hero.pos.y, hero.pct, hero.stocks, hero.meter, jake.st, jake.move, jake.pos.x, jake.pos.y, jake.pct, jake.stocks, jake.meter]
