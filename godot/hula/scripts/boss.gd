extends Node
# v57: runs after the models' AnimationPlayers each frame so the spring layer can add its trailing rotations on top
# of the keyed poses (tick() runs in main.gd's _process BEFORE the SubViewport's AnimationPlayers update).
class SpringHook extends Node:
	var b
	func _process(dt: float) -> void:
		if b != null: b._springs_apply(dt)
# Boss fight: Jeff and Patrick sing the victory song at the hero (Wren v37, 2026-12-10).
# A fixed 3D arena (no scrolling while the boss is on): the two bosses stand on a neon stage at the top of the screen,
# the hero is at the bottom and fires upward. Everything runs on the song clock (sound.gd beat_t), so every move,
# lip shape and attack lands on its word. The bosses cannot be killed: their bars drain with your hits, but never past a
# floor that follows the song; at the song's end Patrick punches Jeff in the groin (Jeff fades away), then punches
# himself (and fades away). Survive the song to win.
#
# Models: art/jeff_boss.glb (tools/boss_jeff/build_jeff.py), art/patrick.glb (tools/boss_starfish/build_patrick.py).
# Paired moves ("duo_*": both play the same-named animation, standing GAP apart, yaw 0) and the newer solo moves come from
# tools/boss_duet/build_duet.py, which solves every touch against the partner's posed mesh and checks each frame for
# clipping; data/data_boss_moves.json lists each move's length and its touch times, so the touches land on the words.
# Lip sync: data/data_jeff_lipsync.json, data/data_patrick_lipsync.json (frames from each clip file's start).
# QA: shotter.gd "boss" mode runs the whole song with a dodging bot and saves frames (see _boss_run there).
# Field coordinates (main.gd, 772 x 360 logical) map onto the world plane z = 0: U field units per metre, y up.

var m                                  # main.gd
const U := 62.0                        # field units per metre: Jeff (2.25 m with the hat) is 140 units tall
const CAM_D := 12.0                    # camera distance; the fov is set so the plane z = 0 spans the field exactly
# viewport pixels per field unit. QA render speed-ups, all default-off (tools/render_boss.py): BOSS_VS=<n> scales the 3D viewport
# and the close-up feed (1.0 = a quarter of the pixels), BOSS_NO_MSAA=1 drops the 2x MSAA on the boss viewport
var VS := float(OS.get_environment("BOSS_VS")) if OS.get_environment("BOSS_VS") != "" else 2.0
const FOOT_Y := 168.0                  # the stage: bosses' feet
const HERO_TOP := 200.0                # the hero stays below this
# between paired moves the two ease SPREAD m (each, before BOSS_S) further apart so the groove/holds are not shoulder to
# shoulder (user, 2026-12-20: "Fix shoulder to shoulder"); back to GAP SPREAD_LEAD s before every paired move starts
const SPREAD := 0.2
const SPREAD_LEAD := 0.3
const SPREAD_RATE := 0.8               # m per second while easing
const SPREAD_OK := ["duo_pop", "duo_line"]   # paired moves with no touch: they keep the spread
var pair_t: Array = []                 # start times of every paired (duo_*) move, filled by _pair_mark while scheduling
const GAP := 0.75                      # metres between the two up close (build_duet.py GAP: the paired moves are solved there)
const BEAT := 0.42                     # the victory song's beat (sound.gd VE * 4)
const SONG_END := 86.52                # the last row's end; the song is stopped here instead of looping
# difficulty (very hard, doable): a small hitbox, short invulnerability after a hit
const HERO_R := 6.0
# v43 first person (user: "Hero goes into first person looking at the stage"): the camera is the hero's eyes. The fight is
# still played on the 2D field and drawn in 3D: the stage plane (z = 0) carries the field at the bosses' scale, the hero's
# zone is a plane in front of his eyes (v47), and a bullet moves from one to the other as it drops from its spawn height to the hero's
# (_fp_s). On the hero's plane one field unit shows as one screen unit, so dodges read as before.
const FP := true
var first_person := FP           # read by main.gd: the hero's own viewports stop rendering while this is on
# v47 the hall (user: "the hero is sitting in a seat in the audience down and away from an elevated stage ... 10-15 rows
# back"; research: docs/research/boss_hall.md). World metres: the hall floor is y 0, the bosses' line z 0, +z toward the
# seats. The stage deck is DECK high, its lip EDGE in front of the bosses; row 1 is ROW0 past the lip, rows ROW_P apart,
# and the hero sits in row HERO_ROW on the flat floor with his eyes under the deck: he looks up at them. The bosses are
# BOSS_S times life size (user: "increasing the size of the bosses by 1.5 times", then a bigger level); FP_FOV keeps their
# faces big from 15 m. The field still maps onto two planes: the stage (z 0, BOSS_S / U m per unit) and the hero's plane
# fp_back in front of his eyes, where one field unit shows as one screen unit, so dodges read as before.
const FP_FOV := 26.0                   # vertical (research: about 20 deg for life-size faces from 12-17 m on a phone; the
                                       # bigger hall (user: "You can increase the size of the level") shows more with giants on it).
                                       # v49: 32 from 24.75 m; the hero now sits 29.9 m out, so 26 keeps them about the same size on screen
const BOSS_S := 2.8                    # giants on a 10 m stage seen from 25 m: faces about as big on screen as 1.5x from 8 m
const DECK := 10.0                     # stage deck over the hall floor (user: "2.6m high isn't very high up. At least do
                                       # 10m"): a glass deck floating over the arena floor
# v49 the stands (user, on a floating stage: "I don't think the seating arrangement works well"; research, bank W318: no
# real venue seats people flat under a raised stage; Bregenz-style steep stands face it. User markup: a horseshoe of
# stands round the front and sides, the stage centred on the singers, "Hero should be level to them in the backish row.
# Doesn't have to be very back"). The round stage (boss_hall.gd ST_R 13) is centred on the bosses' line, so its lip is
# EDGE in front of them; the stands are rows of arcs round the stage's centre, row 1 ROW0 past the lip on the arena
# floor, each ROW_P further out and ROW_RISE higher (33 deg, a steep stadium rake), so every row sees over the one in
# front. The hero is in row HERO_ROW of ROWS, his eyes a little over the deck: level with the singers.
const EDGE := 13.0                     # the stage lip, m in front of the bosses' line (its radius: they stand at its centre)
const ROW0 := 2.0                      # lip to row 1
const ROW_P := 0.95                    # row pitch (back to back)
const ROW_RISE := 0.62                 # each row this much over the one in front
const ROWS := 21
# v50 (user: "I think we didn't include enough seats... Those walls are really high"; research: real arenas seat right up to
# the wall, no bare wall above the last row): behind the lower tier a concourse UP_GAP wide, then an upper tier of UP_ROWS
# steeper rows (UP_RISE each) starting UP_STEP over the lower tier's last row
const UP_GAP := 3.0
const UP_ROWS := 14
const UP_RISE := 0.74
const UP_STEP := 1.6
const HERO_ROW := 17                   # 4 rows from the back
const EYE_Z := EDGE + ROW0 + (HERO_ROW - 1) * ROW_P - 0.3    # the hero's eyes (29.9 m from the bosses), over the front of his
                                       # seat: at +0.05 they were in his own seat back's plane, and once the rows rose the hover and
                                       # a slump dipped the camera into its top roll and armrests (giant purple pillars in the view)
const SEAT_EYE := 1.1                  # seated eye over the tread (he can slump 0.27 m or sit up as much)
const EYE := (HERO_ROW - 1) * ROW_RISE + SEAT_EYE   # 11.02: a metre over the deck, level with the singers
const KH := 0.0038                     # hero plane: m per field unit (strafing the field's width slides 1.4 m along the row)
const LOOK_UP := 3.0                   # the view tilts up this much (deg) at the stage (v49: 15, user: "Change the default hero view slightly up so you don't have to just constantly look up";
                                       # then 20 from the floor; v49 stands, user: "You can readjust the auto tilt up too": from
                                       # a metre over the deck, 3 deg aims at their middle (feet 2 deg under it, heads 7 over)
const RET_DOWN := 5.5                  # the reticle (mid-zone) sits this far (deg) under the view's centre, where the field had it
const SEAT_TOP := 0.85                 # seat backs over their tread
const FP_YC := 272.0                   # field y of mid-zone
const G_DROP := 9.8                    # gravity for things falling on the stage, m/s2
const G_TOSS := 9.8                    # Patrick's throws fly under real gravity
const TOSS_T := 1.1                    # a throw's flight to the hero's plane, s (finale 0.94). User: "make Patrick throw
                                       # harder? He can throw harder than a human": a fastball, about 14 m/s off his hand
                                       # (research: 1.2-1.5 s for a lob; at least 1.0 s; the wind-up and the ring telegraph it)
const TOSS_SPEED := 51.4               # v51 (user: "throw it as a 115 mph fastball"): 115 mph in m/s
const TOSS_R := 0.07                   # a thrown turd's reach for a hit, m (its hitbox on the hero's plane)
const TURD_R := 0.045 * BOSS_S         # a turd's drawn radius (a giant's turd: it reads from 25 m)
const STAGE_X := 10.0                   # the stage's half width, m
const STAGE_BACK := -7.0               # its back wall
const PROS_TOP := DECK + 24.0          # the proscenium header (v48: raised over the big screen; seen when he looks up)
# v48 (user: "Hero should have the ability to look up more than he currently does. It doesn't show enough above them.
# Especially with the new giant screen above them"): dragging on past the top of his zone tilts the view up, up to
# LOOK_MAX more, over LOOK_DRAG field units of overdrag; letting go brings it back. The hero's plane rises with the tilt
# (plane_up), so the reticle and the dodge zone stay where they are on screen.
const LOOK_MAX := 20.0
const LOOK_DRAG := 80.0
# v49 (user: "Allow ability to look down a slight amount"): dragging on past the bottom of his zone tilts it down, LOOK_DOWN at most
const LOOK_DOWN := 20.0                 # v50 (user: "look down at the stadium sets"): was 8
# v50 (user: "Camera is restrictive. It shouldn't pop back. You drag it, it stays there until you change it"): a look is
# set by dragging past an edge and HOLDS when the finger lifts or comes back inside; only a new overdrag moves it. Dragging
# past the left or right edge turns the view sideways (YAW_MAX each way), so the stands on either side can be seen
# v50 (user: "The camera is messed up. I just want to move it around. It makes it so I lose control of it and walk"): the
# overdrag shared the hero's finger, so looking also steered him. Now the hero's finger only steers; the look is its own
# drag (any finger in the boss fight, or the right mouse button), moves 1:1 with the drag and stays where it is left (main.gd -> look_by)
const LOOK_SENS := 0.25               # deg per screen px dragged
const YAW_MAX := 100.0                 # deg: the stands wrap about 100 deg to each side of the stage
func look_by(rel: Vector2) -> void:
	look_yaw = clampf(look_yaw - rel.x * LOOK_SENS, -YAW_MAX, YAW_MAX)
	look = clampf(look - rel.y * LOOK_SENS, -LOOK_DOWN, LOOK_MAX)
var look := 0.0                        # deg over LOOK_UP now (held after release)
var look_yaw := 0.0                    # deg turned sideways (held after release; + right)
# v48 (user: "Huge big screen behind the bosses. It should show a close up on the current singers voice"): a second
# camera in the same world, framing the singer's head, rendered into close_vp; boss_hall.gd puts it on the screen
const CLOSE_FOV := 26.0
const CLOSE_SPAN := 2.6                # m of the giant (after BOSS_S) the close-up shows top to bottom
var close_vp: SubViewport
var close_cam: Camera3D
var singer: Dictionary = {}
var _close_visible := true
var _close_prev := true
var _close_resume := false
var _close_aim := Vector3.ZERO
var _frozen := false
# v49 Patrick's t-shirt cannon (see _cannon_at): a shot every CAN_EVERY s; a shirt crosses to its fan in SHIRT_T and
# kills them (the fan is gone) unless the hero taps it first
const CAN_EVERY := 1.5                 # user: "a 1.5 second delay between shots"
const SHIRT_T := 0.8                   # a shirt's flight to the fan, s (fast, but a tap can still catch it)
const SHIRT_W := 0.9                   # a shirt's drawn width, m
const SHIRT_ARC := 0.7                 # its rise over the straight line at mid-flight, m
const SHIRT_COLS := [Color("ffe234"), Color("39d0ff"), Color("ff5fae"), Color("ffffff"), Color("7dff6a")]
const CAN_REAR := Vector3(0.0, 0.97, 0.2)      # the cannon's rear grip in Patrick's own frame (m before BOSS_S): his
const CAN_STOW := Vector3(0.05, 0.75, -0.3)    # right hand there, his left on the fore grip; stowed behind his back
const CAN_S := 1.25                    # the cannon's size over the giant's scale (it reads from the seats)
var cannon: Node3D
var can_ik: SkeletonModifier3D          # TwoBoneIK3D: both arms onto the grips, faded in by influence
var can := {"on": false, "k": 0.0, "fan": -1, "kick": 0.0}
# v56: Patrick's finish leaves a bead of cum on Jeff's lip (his left corner, head-bone space in model metres), carried by
# the head bone so it shows in the stage view and the big screen's close-up; it stays through the intro and his whole
# first verse (user: "left there longer") and slowly melts away at 8.4 s (A2 ends 8.28)
var lip_drop: BoneAttachment3D
var lip_drop_parts: Array = []
var lipdrop_s := 0.0
var lipdrop_want := 0.0
const LIPDROP := Vector3(0.022, 0.053, 0.139)
# v57 (user: the blow read as "doing something to the air" / "How is there a liquid if it's to his pants?", then "have
# it whipped out and then he tucks it into his pants after"): Patrick's cock out through an open fly in the jeans for
# duo_blow only, so Jeff's mouth is round something and the spurts have a source. Runtime lathe mesh on his hips bone
# (model rest coords match tools/boss_duet/intro_blow.py COCK_*); it springs out when the pair rises into frame and
# tucks back into the fly as they straighten up at the end.
var cock: BoneAttachment3D
var cock_pivot: Node3D
var cock_fly: Node3D
var cock_bi := -1
var cock_tip := Vector3.ZERO
var cock_clock := 0.0
var cock_whip_t := 1e9
var cock_tuck_t := 1e9
const COCK_ROOT := Vector3(0.0, 0.700, 0.120)
const COCK_AXIS := Vector3(0.0, 0.3219, 0.9468)
const COCK_LEN := 0.186
var shirts_saved := 0
var fans_lost := 0
var fp_f := 1.0                       # focal length, field units
var fp_back := 3.5                     # camera distance behind the hero's plane (set so the plane shows 1:1)
var plane_up := 0.27                   # the hero's plane centre over his eyes (he looks up: his dodge zone is up in the view)
var _cx := 0.0                         # m._right() * 0.5, refreshed once per tick
var _cpos := Vector3.ZERO              # camera eye and forward, refreshed in _fp_cam
var _cfw := Vector3(0, 0, -1)
var _heart_tex: Texture2D
var turd_geo := {}                     # sd -> [r, out, body, under, band, cracks(6 pts), sheen, specks(3 pts)]
var props: Array = []                  # 3D things on and over the stage: falling turds, logs, puddles, bits, Patrick's lobs
var smears: Array = []                 # a lob that hit: brown splats on the view, fading
var hand_bi := -1                      # Patrick's throwing hand bone
const HallScript := preload("res://scripts/boss_hall.gd")
var hall                               # the hall's 3D geometry (FP only)
const DMG := 9.0
const KISS_DMG := 14.0
const IFRAMES := 0.75
const HP_J := 260.0                    # hits for Jeff's bar to reach its floor
const HP_P := 200.0
const JEFF_LINES := ["A0", "A2", "E2", "E3", "E3fin", "D0", "D4", "D6"]
const BEAT_LOOPS := ["dance", "sing", "duo_groove", "run_man", "grapevine_l", "grapevine_r", "floss", "disco_point"]  # 50 frames, stretched onto 4 beats
# one-shots that dance: [speed, the clip's main accent (s into the clip)]. The speed puts the clip's own accents a beat (or half a
# beat) apart, and _step() starts it so that the main accent lands exactly on a beat of the song
const STEPS := {"floss": [0.992, 0.0], "disco_point": [0.992, 0.0], "duo_line": [0.952, 0.42], "duo_pop": [1.0, 0.38], "twerk": [1.0, 0.378],
	"thrust": [0.952, 0.9], "vogue": [1.0, 0.69], "whip": [1.31, 0.85], "spin_drop": [1.0, 1.25], "hat_tip": [1.0, 0.35], "blow_kiss": [1.0, 0.92]}
const LOOPS := ["idle", "dance", "sing", "walk", "wilt", "duo_groove", "frolic", "sashay", "waddle", "stomp",
	"grapevine_r", "grapevine_l", "run_man", "floss", "disco_point"]
const BROWN := Color("7a4a1c")
# v41 realistic stool palette, dark to light (Bristol type 3-4; Haiku research brief, W278)
const POO := [Color("2e1a0f"), Color("4a2c18"), Color("6b4226"), Color("8e5e36"), Color("b58456")]
const POO_SHEEN := Color(0.91, 0.79, 0.63, 0.55)
const RAINBOW := [Color("ff3b3b"), Color("ff9f1a"), Color("ffe234"), Color("3ddc55"), Color("3b8bff"), Color("a64dff")]

var vp: SubViewport
var cam: Camera3D
var spring_hook: Node
var J := {}
var P := {}
var t := 0.0                           # song time, s (0 = the song's first downbeat)
var started := false
# v54 (user: "At the start of the level, the stage is the color of the pillar. There is a countdown timer of ten seconds...
# the stage opens up... raises from the bottom of the pillar... Jeff and Patrick are aggressively making out... realize they
# are on stage... Jeff gives a short intro"): INTRO s of pre-roll with the song clock held back, t runs from -INTRO to 0
# 2026-12-20 (user: "As the stage rises he is mid act..." then pause + 30% slower count-in, and "some of the liquid left on
# Jeff's lip after the first animation"): duo_blow is 11.8 s - a 1.8 s hidden lead-in (kneel-down in the dark) plus the
# full 10 s of action. It starts at -19.27, the stage lifts at -17.47 as the action begins, and it ends at -7.47. The
# count-in is re-cut (0.45 s pause + count-in 28% slower, tools/boss_intro/make_intro_audio.py) to 5.5 s, ending 0.1 s
# before t = 0; all the pre-roll landmarks moved 1.17 s earlier with it so the notice, walk home and beat before the
# count-in keep their spacing. The pre-roll became 27.97 s then; the 5 s timer below makes it 22.97 s.
# 2026-12-21 (user: "Timer only needs to be 5 seconds long. Use the same announcer we had for the trump level"): the
# countdown card runs CD_SECS = 5 s (0:05 .. 0:00) instead of 10 s, so the pre-roll is 5 s shorter; everything from the
# lid opening on (LID_T0, rise, duo_blow, notice, count-in) keeps its old time relative to the song.
const INTRO := 22.97
const CD_SECS := 5.0                   # the countdown card's length: 0:05 at CD_T0 .. 0:00 at LID_T0
const CD_T0 := -INTRO                  # the countdown starts with the level: 5 at CD_T0, 1 at CD_T0 + 4
const LID_T0 := CD_T0 + CD_SECS        # the timer hits 0: the shaft's lid starts to part (nothing moves before this)
const LID_T1 := LID_T0 + 1.8
const RISE_T0 := LID_T0 + 0.5          # the stage's lift out of the shaft (duo_blow's visible action starts here)
const RISE_T1 := RISE_T0 + 6.5
var spot_t := -5.0                     # the spots come on when the bosses are on their marks for the song
const ANN_T := LID_T0                  # the announcer
const INTRO_PAUSE := 0.8               # a beat of quiet after the count-in, then the song starts as it always did
var intro_t0 := 0.0
var intro_on := false
var ann_p: AudioStreamPlayer
var jin_p: AudioStreamPlayer
var rows_t: Array = []                 # start time of each victory row
var tl: Array = []                     # [time, Callable] choreography, sorted
var tl_i := 0
var last_beat := -1
var bullets: Array = []
var sparks: Array = []                 # 2D bits: hit sparks, hearts floating up
# v48 slaps you can see from row 23 (user: "Change the after effects on things like the spanks so you really see him
# slapping better"). A paired spank's strike is 1-2 frames, too fast to read from 25 m, and the hearts used to cover the
# contact. Now every touch in SLAPS (move -> [hitter, touch indices]) gets: the swing drawn as a fading white smear of the
# palm's path, a hit-stop (both freeze HS_T, then catch up), speed lines and a shock ring round the palm,
# a word, a real slap sound (make_sfx.py), a jolt of the view, then the hearts ring from
# the contact point
const SLAPS := {"duo_spank_pj": ["P", [0, 1]], "duo_spank_jp": ["J", [0]]}
const SLAP_WORDS := ["SMACK!", "SLAP!", "WHAP!", "SMACK!"]
const HS_T := 0.07                     # hit-stop
const SLAP_CLEAR := 0.45               # m (before BOSS_S): no effect inside this radius of the palm
var slaps: Array = []                  # live slap effects: {w, t0, word, rot}
var trails: Array = []                 # swings being recorded and drawn: {c, t0, t1, th, pts: [[t, palm L, palm R]]}
var hs_end := -100.0
var emit: Array = []                   # running emitters: {t1, every, next, fn}
var inv := 0.0
var stuck := 0.0
var fire_cd := 0.0
var call_txt := ""
var call_t := 0.0
var call_w := 0.0
var lyric := ""
var lyric_words: Array = []
var lyric_t0 := 0.0
var lyric_dur := 3.6                   # the intro's re-cut count-in runs 5.5 s, so the line stays up for the last word
var _lyr_w: Array = []
var _lyr_tot := 0.0
var dmg_j := 0.0
var dmg_p := 0.0
var bar_j := 1.0
var bar_p := 1.0
var dead_j := false
var dead_p := false
var won_t := -1.0
var song_ended := false
var lips := {}                         # clip id -> {"who", "data"}
var finale := false
var peace := false                     # from the finale's punch on: no attacks
var hits_taken := 0                    # test stats (shotter boss mode)
var dmg_taken := 0.0
var hit_log: Array = []                # [song time, bullet kind]
var moves := {}                        # data_boss_moves.json: move -> {who, len, hit: [touch times, s]}

# ---------------------------------------------------------------- setup
# v46 hybrid face rig (user: "65-80 bones + 52 ARKit blend shapes ... bones for jaw/tongue/eye arcs"): when a boss's face mesh
# has the ARKit shapes (jawOpen present), the old viseme/face weights (lipsync JSON + _face reactions, unchanged) are mapped
# to ARKit weights here (research/face_rig.md section 3, tuned by the rebuild), "_LR" expands to Left and Right. jawOpen also
# turns the jaw bone; blink/look/peek/tongue go to bones. Names not in the map pass straight through (blush, stain, drool...).
const AK_J := {
	"AI": {"jawOpen": .55, "mouthLowerDown_LR": .20, "mouthUpperUp_LR": .10, "mouthStretch_LR": .10},
	"open": {"jawOpen": .55, "mouthLowerDown_LR": .20, "mouthUpperUp_LR": .10, "mouthStretch_LR": .10},
	"suck": {"jawOpen": 1.0, "mouthLowerDown_LR": .55, "mouthUpperUp_LR": .25, "mouthPucker": .10},  # wide open for the blow: jaw 20 deg + lips part ~4.8 cm round the 4.3 cm glans
	"E": {"jawOpen": .15, "mouthStretch_LR": .55, "mouthSmile_LR": .25, "mouthUpperUp_LR": .10, "mouthLowerDown_LR": .10},
	"O": {"jawOpen": .30, "mouthFunnel": .80, "mouthPucker": .15},
	"U": {"jawOpen": .10, "mouthPucker": .85, "mouthFunnel": .35},
	"MBP": {"mouthPress_LR": .50, "mouthRollLower": .10, "mouthRollUpper": .10, "mouthShrugUpper": .10},
	"FV": {"jawOpen": .12, "mouthRollLower": .55, "mouthUpperUp_LR": .45, "mouthShrugLower": .15},
	"LN": {"jawOpen": .30, "mouthLowerDown_LR": .15, "@tongue_up": 1.0},
	"smile": {"mouthSmile_LR": 1.0, "cheekSquint_LR": .45, "eyeSquint_LR": .15, "mouthDimple_LR": .25},
	"frown": {"mouthFrown_LR": 1.0, "mouthShrugLower": .35, "mouthPress_LR": .15},
	"brow_up_L": {"browOuterUpLeft": 1.0}, "brow_up_R": {"browOuterUpRight": 1.0},
	"brow_angry": {"browDown_LR": 1.0, "noseSneer_LR": .30, "eyeSquint_LR": .35, "mouthPress_LR": .15},
	"brow_sad": {"browInnerUp": 1.0, "browDown_LR": .25, "mouthFrown_LR": .25},
	"peek": {"@peek": 1.0, "eyeWide_LR": .25},
	"blink": {"eyeBlink_LR": 1.0},
	"bite": {"mouthRollLower": .45, "mouthPress_LR": .30, "mouthUpperUp_LR": .35, "jawOpen": .05},
	"look_left": {"eyeLookOutLeft": 1.0, "eyeLookInRight": 1.0}, "look_right": {"eyeLookInLeft": 1.0, "eyeLookOutRight": 1.0},
}
const AK_P := {
	"open": {"jawOpen": 1.0, "mouthLowerDown_LR": .30, "mouthUpperUp_LR": .15},
	"wide": {"jawOpen": .35, "mouthStretch_LR": .70, "mouthSmile_LR": .20},
	"round": {"jawOpen": .60, "mouthFunnel": .85, "mouthPucker": .35},
	"closed": {"mouthPress_LR": .60, "mouthRollLower": .05},
	"fv": {"jawOpen": .10, "mouthRollLower": .50, "mouthPress_LR": .20, "teethDown": .5},
	"blink": {"eyeBlink_LR": 1.0},
	"look_left": {"eyeLookOutLeft": 1.0, "eyeLookInRight": 1.0}, "look_right": {"eyeLookInLeft": 1.0, "eyeLookOutRight": 1.0},
	"look_up": {"eyeLookUp_LR": 1.0}, "look_down": {"eyeLookDown_LR": 1.0},
	"smile": {"mouthSmile_LR": 1.0, "cheekSquint_LR": .40},
	"frown": {"mouthFrown_LR": 1.0, "browDown_LR": .75},
	"surprised": {"eyeWide_LR": 1.0, "browInnerUp": 1.0, "browOuterUp_LR": 1.0, "jawOpen": .40, "eyePop_L": 1.0, "eyePop_R": 1.0},
	"tongue_out": {"tongueOut": 1.0, "jawOpen": .75},
	"derp": {"eyeLookIn_LR": .95, "eyeBlinkLeft": .48, "tongueOut": 1.0, "jawOpen": .68},
}
# per-character bone limits (deg) for the face bones; axes are the bones' local axes as exported (checked by render)
const FB_J := {"jaw": 20.0, "eye_yaw": 28.0, "eye_pitch": 22.0, "lid": 38.0}
const FB_P := {"jaw": 22.0, "eye_yaw": 28.0, "eye_pitch": 22.0, "lid": 86.0}

func _ready() -> void:
	_cx = m._right() * 0.5
	vp = SubViewport.new()
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_DISABLED if OS.get_environment("BOSS_NO_MSAA") == "1" else Viewport.MSAA_2X
	vp.world_3d = World3D.new()
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp)
	cam = Camera3D.new()
	cam.keep_aspect = Camera3D.KEEP_HEIGHT
	cam.near = 0.3                     # 6x depth precision over the 0.05 default: mobile z-fighting on layered meshes
	cam.fov = rad_to_deg(2.0 * atan((m.FH * 0.5 / U) / CAM_D))
	cam.position = Vector3(0, 0, CAM_D)
	vp.add_child(cam)
	if FP:
		cam.fov = FP_FOV
		fp_f = m.FH * 0.5 / tan(deg_to_rad(FP_FOV * 0.5))
		fp_back = KH * fp_f
		plane_up = fp_back * tan(deg_to_rad(LOOK_UP - RET_DOWN))
		_fp_cam()
		_close_setup()
	var sun := DirectionalLight3D.new(); sun.light_energy = 1.2; sun.rotation_degrees = Vector3(-35, 25, 0); vp.add_child(sun)
	var rim := DirectionalLight3D.new(); rim.light_energy = 0.6; rim.light_color = Color("ff7ad9"); rim.rotation_degrees = Vector3(-20, -150, 0); vp.add_child(rim)
	if FP:                                     # v47: the bosses keep these two; the hall (layer 2) has its own lights
		sun.light_cull_mask = 1; rim.light_cull_mask = 1
	var env := Environment.new(); env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("c9b3ff"); env.ambient_light_energy = 0.6
	var we := WorldEnvironment.new(); we.environment = env; vp.add_child(we)
	if FP:                                     # v47: the hall is real geometry in this world (boss_hall.gd)
		vp.transparent_bg = false
		env.background_mode = Environment.BG_COLOR; env.background_color = Color("07030b")
		env.ambient_light_energy = 0.35
		env.fog_enabled = true; env.fog_light_color = Color("2a1438"); env.fog_density = 0.006
		hall = HallScript.new(); hall.build(vp, self)
	J = _char("res://art/jeff_boss.glb", "jeff", 2.1)
	P = _char("res://art/patrick.glb", "patrick", 1.75)
	spring_hook = SpringHook.new(); (spring_hook as SpringHook).b = self; spring_hook.name = "SpringHook"; spring_hook.process_priority = 100; vp.add_child(spring_hook)
	if FP:
		for c in [J, P]: (c.node as Node3D).scale = Vector3.ONE * BOSS_S
	var psk: Array = (P.node as Node).find_children("*", "Skeleton3D", true, false)
	if psk.size() > 0:
		P.skel = psk[0]; hand_bi = (psk[0] as Skeleton3D).find_bone("hand.R")
		if FP: _cannon_build()
	_load_lips("res://data/data_jeff_lipsync.json", J)
	_load_lips("res://data/data_patrick_lipsync.json", P)
	if FP: _lipdrop_build(); _cock_build(); _spit_build()
	if OS.get_environment("BOSS_COCK_DBG") == "1":
		_cock_whip(); (J.node as Node3D).visible = false
	var mf := FileAccess.open("res://data/data_boss_moves.json", FileAccess.READ)
	if mf:
		var md = JSON.parse_string(mf.get_as_text())
		if typeof(md) == TYPE_DICTIONARY: moves = md
	_resize()
	intro_on = FP and INTRO > 0.0 and OS.get_environment("BOSS_NO_INTRO") != "1"
	if intro_on:
		for pd in [["announcer", -1.0], ["jeff_intro", 0.0]]:
			var ap := AudioStreamPlayer.new(); ap.stream = load("res://audio/boss_intro/%s.ogg" % pd[0]); ap.volume_db = float(pd[1])
			ap.bus = "Vox" if AudioServer.get_bus_index("Vox") >= 0 else "Master"; add_child(ap)
			if pd[0] == "announcer": ann_p = ap
			else: jin_p = ap
	_cx = m._right() * 0.5
	var R: float = m._right()
	J.pos = Vector2(R * 0.5 - 115.0, -60.0)
	P.pos = Vector2(R * 0.5 + 115.0, FOOT_Y)
	P.alpha = 0.0; _clear_alpha(P); P.node.visible = false
	_base(J, "idle"); _base(P, "idle")
	_rows()
	_timeline()

func _char(path: String, who: String, h: float) -> Dictionary:
	var c := {"who": who, "h": h, "pos": Vector2.ZERO, "mv": [], "z": 0.0, "mz": [], "alpha": 1.0, "mats": [], "base": "", "shot": "", "shot_t0": 0.0, "shot_end": 0.0,
			  "hold": false, "yaw": 0.0, "face": {}, "clip": "", "clip_t0": 0.0, "fade": [], "flash": 0.0, "aspd": 1.0,
			  "mv_anim": "", "mv_ctrl": null, "mv_cad": 1.0, "mv_base": "idle"}
	var ps: PackedScene = ResourceLoader.load(path)
	var n: Node3D = ps.instantiate()
	vp.add_child(n)
	c.node = n
	var aps := n.find_children("*", "AnimationPlayer", true, false)
	c.ap = aps[0] if aps.size() > 0 else null
	var meshes := n.find_children("*", "MeshInstance3D", true, false)
	# every mesh with blend shapes is driven by name (Jeff's stain is a second mesh, W253); c.mesh is the first of them
	c.meshes = []
	for mi in meshes:
		if (mi as MeshInstance3D).mesh and (mi as MeshInstance3D).mesh.get_blend_shape_count() > 0: c.meshes.append(mi)
	c.mesh = c.meshes[0] if c.meshes.size() > 0 else (meshes[0] if meshes.size() > 0 else null)
	if c.ap:
		for nm in LOOPS:
			if c.ap.has_animation(nm): c.ap.get_animation(nm).loop_mode = Animation.LOOP_LINEAR
		# v49: tick() poses the face bones before the AnimationPlayer runs, so a key on one (Patrick's dances keyed his jaw)
		# overwrote the lip sync every frame: drop any face-bone track
		var cut := 0
		for an in c.ap.get_animation_list():
			var a: Animation = c.ap.get_animation(an)
			for ti in range(a.get_track_count() - 1, -1, -1):
				var b := String(a.track_get_path(ti).get_concatenated_subnames())
				if b == "jaw" or b.begins_with("tongue") or b.begins_with("eye.") or b.begins_with("lidU.") or b.begins_with("lidL.") or b.begins_with("shades"):
					a.remove_track(ti); cut += 1
		if cut: print("BOSS %s: %d face-bone tracks dropped" % [who, cut])
		if who == "jeff" and c.ap.has_animation("walk") and ResourceLoader.exists("res://art/jeff_strut.res"):      # his runway strut, the same walk as in the platform fight (qa.gd: fight strutbake)
			for ln in c.ap.get_animation_library_list():
				var lib: AnimationLibrary = c.ap.get_animation_library(ln)
				if lib.has_animation("walk"): lib = lib.duplicate(); lib.remove_animation("walk"); lib.add_animation("walk", (load("res://art/jeff_strut.res") as Animation).duplicate(true)); c.ap.remove_animation_library(ln); c.ap.add_animation_library(ln, lib)
		smooth_tracks(c.ap)
	_ak_bind(c)
	_spring_setup(c); _blend_setup(c); _arms_setup(c); _jiggle_setup(c); _floor_setup(c)
	return c

# Clips are keyed at 30 per second; straight lines between keys kink every second frame at 60 fps, a curve through them does not.
static func smooth_tracks(ap: AnimationPlayer) -> void:
	for an in ap.get_animation_list():
		var a: Animation = ap.get_animation(an)
		for ti in a.get_track_count():
			if a.track_get_type(ti) in [Animation.TYPE_ROTATION_3D, Animation.TYPE_POSITION_3D] and a.track_get_interpolation_type(ti) == Animation.INTERPOLATION_LINEAR and a.track_get_key_count(ti) > 2:
				# Cubic only across dense keys. The glTF importer collapses a held span to its two end keys, so a 1.7 s hold
				# between two 33 ms ramps gives its end keys a 30 Hz Catmull-Rom tangent that shoots metres out of the hold
				# (duo_pat_pj Root rose 1.7 m and floated Patrick off the deck). Sparse/hold tracks stay linear.
				var kc := a.track_get_key_count(ti)
				var dense := true
				for k in range(1, kc):
					if a.track_get_key_time(ti, k) - a.track_get_key_time(ti, k - 1) > 0.1:
						dense = false; break
				if dense: a.track_set_interpolation_type(ti, Animation.INTERPOLATION_CUBIC)

# v46: find the ARKit face (shape index per mesh, once) and the face bones
func _ak_bind(c: Dictionary) -> void:
	c.ak = false
	for mi in c.meshes:
		if (mi as MeshInstance3D).find_blend_shape_by_name("jawOpen") >= 0: c.ak = true
	if not c.ak: return
	var src: Dictionary = AK_J if c.who == "jeff" else AK_P
	var mp := {}
	for k in src:
		var o := {}
		for a in src[k]:
			var nm := String(a)
			if nm.ends_with("_LR"):
				o[nm.trim_suffix("_LR") + "Left"] = src[k][a]; o[nm.trim_suffix("_LR") + "Right"] = src[k][a]
			else: o[nm] = src[k][a]
		mp[k] = o
	c.ak_map = mp
	c.ak_idx = []                      # per mesh: {shape name: index}
	for mi in c.meshes:
		var d := {}
		var msh: Mesh = (mi as MeshInstance3D).mesh
		for i in msh.get_blend_shape_count(): d[String(msh.get_blend_shape_name(i))] = i
		c.ak_idx.append(d)
	var sks: Array = (c.node as Node).find_children("*", "Skeleton3D", true, false)
	c.sk = sks[0] if sks.size() > 0 else null
	c.fb = {}
	# v49: Jeff's cheeks spread as a shape key ("spread", build_jeff.py) driven by how far the duet slides butt.L
	c.butt_bi = c.sk.find_bone("butt.L") if c.sk else -1
	if int(c.butt_bi) >= 0: c.butt_rest = (c.sk as Skeleton3D).get_bone_rest(c.butt_bi).origin
	if c.sk:
		for b in ["jaw", "eye.L", "eye.R", "lidU.L", "lidU.R", "lidL.L", "lidL.R", "tongue.1", "tongue.2", "tongue.3", "tongue_1", "tongue_2", "tongue_3", "shades"]:
			var bi: int = c.sk.find_bone(b)
			if bi >= 0:
				var rest: Transform3D = c.sk.get_bone_rest(bi)
				c.fb[b] = [bi, rest, rest.basis.get_rotation_quaternion()]

# v46: old weights -> ARKit weights and face-bone poses
func _ak_apply(c: Dictionary, w: Dictionary) -> void:
	var o := {}
	var mp: Dictionary = c.ak_map
	for k in w:
		var v: float = w[k]
		if v < 0.01: continue
		if mp.has(k):
			for a in mp[k]: o[a] = float(o.get(a, 0.0)) + v * float(mp[k][a])
		else: o[k] = maxf(float(o.get(k, 0.0)), v)
	var jaw := clampf(float(o.get("jawOpen", 0.0)), 0.0, 1.0)
	var seal := maxf(float(w.get("MBP", 0.0)), float(w.get("closed", 0.0)))
	if seal > 0.0: o["mouthClose"] = clampf(jaw * 0.9, 0.0, 1.0) * seal
	o["browInnerUp"] = float(o.get("browInnerUp", 0.0)) + 0.4 * minf(float(w.get("brow_up_L", 0.0)), float(w.get("brow_up_R", 0.0)))
	if c.sk and int(c.get("butt_bi", -1)) >= 0:
		o["spread"] = ((c.sk as Skeleton3D).get_bone_pose_position(c.butt_bi) - (c.butt_rest as Vector3)).length() / SPREAD_SLIDE
	if not c.has("bs_last"): c.bs_last = []
	for i in c.meshes.size():
		var msh: MeshInstance3D = c.meshes[i]
		var d: Dictionary = c.ak_idx[i]
		while c.bs_last.size() <= i: c.bs_last.append({})
		var last: Dictionary = c.bs_last[i]
		for nm in d:
			var bv := clampf(float(o.get(nm, 0.0)), 0.0, 1.0)
			if not last.has(nm) or absf(float(last[nm]) - bv) > 0.0002:
				msh.set_blend_shape_value(d[nm], bv); last[nm] = bv
				if d.size() == 1 and (nm == "stain" or nm == "drool"): msh.visible = bv > 0.01       # nothing to see yet: at 0 the drips poked out from between his legs in a squat
	if c.sk == null: return
	var L: Dictionary = FB_J if c.who == "jeff" else FB_P
	var fb: Dictionary = c.fb
	var sk: Skeleton3D = c.sk
	if fb.has("jaw"): _fb_rot(sk, fb.jaw, Vector3.RIGHT, deg_to_rad(L.jaw * jaw))
	for sd in ["Left", "Right"]:
		var b := ".L" if sd == "Left" else ".R"
		var out_ := float(o.get("eyeLookOut" + sd, 0.0)); var in_ := float(o.get("eyeLookIn" + sd, 0.0))
		var yaw := (out_ - in_) * (1.0 if sd == "Left" else -1.0) * deg_to_rad(L.eye_yaw)
		var pitch := (float(o.get("eyeLookDown" + sd, 0.0)) - float(o.get("eyeLookUp" + sd, 0.0))) * deg_to_rad(L.eye_pitch)
		if fb.has("eye" + b): _fb_rot2(sk, fb["eye" + b], yaw, pitch)
		var blink := clampf(float(o.get("eyeBlink" + sd, 0.0)), 0.0, 1.0)
		var wide := clampf(float(o.get("eyeWide" + sd, 0.0)), 0.0, 1.0)
		if fb.has("lidU" + b): _fb_rot(sk, fb["lidU" + b], Vector3.RIGHT, deg_to_rad(L.lid * blink - 8.0 * wide) + pitch * 0.5)
		if fb.has("lidL" + b): _fb_rot(sk, fb["lidL" + b], Vector3.RIGHT, -deg_to_rad(6.0) * float(o.get("eyeSquint" + sd, 0.0)) + pitch * 0.2)
	var tu := maxf(float(o.get("@tongue_up", 0.0)), float(o.get("tongueOut", 0.0)))
	if fb.has("tongue.2"): _fb_rot(sk, fb["tongue.2"], Vector3.RIGHT, -deg_to_rad(20.0) * tu)
	elif fb.has("tongue_2"): _fb_rot(sk, fb["tongue_2"], Vector3.RIGHT, -deg_to_rad(14.0) * tu)
	if fb.has("tongue.3"): _fb_rot(sk, fb["tongue.3"], Vector3.RIGHT, -deg_to_rad(35.0) * tu)
	elif fb.has("tongue_3"): _fb_rot(sk, fb["tongue_3"], Vector3.RIGHT, -deg_to_rad(24.0) * tu)
	if fb.has("shades"):
		var pk := float(o.get("@peek", 0.0))
		var r: Transform3D = fb.shades[1]
		# v56 (user: Jeff's glasses clip into his face): the peek offset was (0, -1.2 cm, -4 cm): this skeleton's local z is FORWARD, so
		# the shades went 4 cm INTO his face as they slid down. Down 4 cm and 3 cm forward clears the nose (measured: 0 overlapping
		# triangles on the face skin from 2 cm forward on); at rest the bridge sat 173 triangles into the nose, 5 mm forward clears it
		sk.set_bone_pose_position(fb.shades[0], r.origin + Vector3(0, 0, 0.005) + Vector3(0, -0.04, 0.03) * pk)
func _fb_rot(sk: Skeleton3D, b: Array, ax: Vector3, ang: float) -> void:
	sk.set_bone_pose_rotation(b[0], (b[2] as Quaternion) * Quaternion(ax, ang))
func _fb_rot2(sk: Skeleton3D, b: Array, yaw: float, pitch: float) -> void:
	sk.set_bone_pose_rotation(b[0], (b[2] as Quaternion) * Quaternion(Vector3.FORWARD, yaw) * Quaternion(Vector3.RIGHT, pitch))

func _load_lips(path: String, c: Dictionary) -> void:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null: return
	var d = JSON.parse_string(f.get_as_text())
	if typeof(d) != TYPE_DICTIONARY: return
	for k in d.clips:
		lips[k] = {"c": c, "fps": float(d.fps), "shapes": d.shapes, "frames": d.clips[k].frames, "words": d.clips[k].get("words", []), "text": d.clips[k].get("text", "")}

func _resize() -> void:
	var sz := Vector2i(int(m._right() * VS), int(m.FH * VS))
	if vp.size != sz: vp.size = sz

func _rows() -> void:
	rows_t.clear()
	var acc := 0.0
	for r in m.snd.vic.size():
		rows_t.append(acc)
		acc += (8.0 if int(m.snd.vic[r][17]) == 1 else 16.0) * 0.105

func rt(r: int) -> float:
	return rows_t[r] if r < rows_t.size() else 999.0

# the clip on a row (sound.gd _vox_key), its file start on the song clock, and its words' start times
func clip_of(r: int) -> String:
	if r >= m.snd.vic.size(): return ""
	var B: Array = m.snd.vic[r]
	if int(B[11]) == 1: return ""
	var k: String = m.snd._vox_key(String(B[6]), int(B[7]))
	if int(B[13]) == 1 and k == "E3" and lips.has("E3fin"): k = "E3fin"
	return k if lips.has(k) else ""
func clip_t0(r: int) -> float:
	var k := clip_of(r)
	if k == "" or m.snd == null or not m.snd.vox.has(k): return rt(r) - 0.14
	return rt(r) - float(m.snd.vox[k][1]) + 0.01   # same per-clip lead as sound.gd (data_vox): the clip's file starts at rt - lead + 10 ms
func word_t(r: int, i: int) -> float:
	var k := clip_of(r)
	if k == "": return rt(r)
	var ws: Array = lips[k].words
	return clip_t0(r) + float(ws[clampi(i, 0, ws.size() - 1)][1])

func at(time: float, fn: Callable) -> void:
	tl.append([time, fn])

# ---------------------------------------------------------------- the choreography (one block per section of the song)
func _timeline() -> void:
	tl.clear(); pair_t.clear()
	var R: float = m._right()
	var cx := R * 0.5
	var home_j := Vector2(cx - 115.0, FOOT_Y)
	var home_p := Vector2(cx + 115.0, FOOT_Y)
	var duo_j := Vector2(cx - GAP * U * 0.5, FOOT_Y)
	var duo_p := Vector2(cx + GAP * U * 0.5, FOOT_Y)
	# v51 (user: "Jeff doesn't need to be holding him while he is throwing... They don't just need to stay in the middle";
	# "They just need to meet up somewhere so that Patrick can hold Jeff's butt cheeks while he is shitting. It doesn't really
	# matter where"): the paired gags happen wherever they meet. Chorus 2 is left of centre, verse D and the last chorus right of it
	var duo_j2 := Vector2(cx - 46.0 - GAP * U * 0.5, FOOT_Y)
	var duo_p2 := Vector2(cx - 46.0 + GAP * U * 0.5, FOOT_Y)
	var duo_j3 := Vector2(cx + 46.0 - GAP * U * 0.5, FOOT_Y)
	var duo_p3 := Vector2(cx + 46.0 + GAP * U * 0.5, FOOT_Y)
	var p_wing := cx + 95.0                                 # Patrick's reload mark, stage right
	var j_show := cx - 106.0                                # Jeff's showcase mark, stage left
	# every sung line: the singer's lips and "sing" body, and the caption. v42 (user: "All the stars and such are just
	# vomit... remove all of them but the main ones like the kisses, spanks, shits, and drooling"): the filler attacks are
	# gone (HEART SHADES and STAR SPIN on every word, STILETTO/STARFISH STOMP, RAINBOW CAPE, TAPE TRAP, limp hearts, TEAR
	# RAIN and the beat's background barrage); what is left to dodge comes out of the gags: kisses, the spanks' and hip
	# bumps' heart rings, the turds and stink clouds, and the drool
	for r in rows_t.size():
		var k := clip_of(r)
		if k == "": continue
		var c: Dictionary = lips[k].c
		var rr := r
		at(clip_t0(r), func(): _sing(c, rr))
	# intro: Jeff drops onto the stage, lands with a STILETTO STOMP and tips his hat
	if intro_on:
		_intro_timeline(duo_j, duo_p, home_j, home_p)
		at(0.0, func(): _call("JEFF"))
	else:
		at(0.0, func(): _move(J, Vector2(home_j.x, -60.0), home_j, 0.0, 1.45, true); _call("JEFF"))
	# v58 choreography audit: every dance step below is placed by beat number (beat n = n * 0.42 s) and lands on it (_step, STEPS)
	at(0.0 if intro_on else 1.45, func(): _base(J, "dance"))                                       # both dance from the first downbeat; Patrick used to stand still for 8 s
	if intro_on: at(0.0, func(): _base(P, "dance"))
	_step(5, J, "hat_tip")
	# A0 "I am Jeff and I'm so gay": he vogues (hands framing his face, then the strike) and strikes on "gay", with Patrick's whip
	_step(10, J, "vogue")
	if intro_on: _step(10, P, "whip")
	at(word_t(1, 6), func(): _blush(J, 1.5))
	# A2 "I like Jake's mom, cuz of Jake": he blows her a kiss on "mom" (it was a second hat tip); Patrick flosses behind him
	_step(15, J, "blow_kiss")
	at(15 * BEAT, func(): _hearts_at(J, 6); _blush(J, 1.2))
	if intro_on: _step(12, P, "floss")
	# v52 (Greg): Jeff finishes his hat tip on "mom" before he moves, then struts over to Patrick, who materializes
	# on his mark right after it; they fall into step (the groove: side by side, hips swaying, arms dancing) as Jeff arrives, 0.3 s
	# before the squeeze. (Before this the hat tip overlapped the walk and read as a slide.)
	var t_in := 18 * BEAT; var t_meet := 22 * BEAT
	if intro_on:                                                # already on stage since the intro: he runs over to Jeff
		at(t_in, func(): _hearts_at(P, 6); _call("PATRICK"))
		_go(P, duo_p, t_in, t_meet, "run_man", 0.0, "duo_groove", 0.0, 0.6)
	else:
		at(t_in, func():
			P.pos = duo_p; P.node.visible = true; _fade(P, 0.0, 1.0, 1.45); _hearts_at(P, 6); _call("PATRICK")
		)
	_go(J, duo_j, t_in, t_meet, "run_man", 0.0, "duo_groove", 0.0, 0.6)   # dances over to Patrick instead of walking
	at(t_meet, func(): _duo_base())
	# A4 "Jake's mom plays with Jeff all day": Patrick cups Jeff's crotch on "Jeff" and gives it three squeezes
	_duo_at(word_t(5, 4), "duo_grope_pj")
	for i in 3:
		at(word_t(5, 4) + hit_of("duo_grope_pj", i) - hit_of("duo_grope_pj", 0), func(): _hearts_at(J, 3); _blush(J, 1.2); _face(J, "peek", 0.8, 0.4))
	at(word_t(5, 4), func(): _call("SQUEEZE"))
	# A6 "To make Jeff feel proud and gay": three hip bumps, the last on "gay", each one throwing a ring of hearts
	_duo_bumps(7, 6)
	_step(36, null, "duo_pop")                                      # and a pop on the downbeat after it
	# hold: they come together for the chorus
	_chorus(9, duo_j, duo_p, false, 1)
	# v53 (Greg, user: "They just walk to new spots. That's not dancing"): verse C is a dance-off. Every stage move is a
	# front-facing dance loop, every stop is a 4-beat phrase, and nobody walks in profile between gags. By beat (v58):
	#   P: run out to his wing 71-73; throw (release 77); grapevine in 79-81; FLOSS 81-85; run back 85-87; throw (release 91);
	#      grapevine left 93-96; DISCO POINT 96-100; running man into the left-centre mark 100-104.8
	#   J: grapevine downstage left 71-75; thrusts, the last on "bate" 78; jump-turn into a TWERK 80-84 (slaps his own cheek on 84); BACKFLIP landing on 88;
	#      blow kiss on "sandwich" 93; double take on "straight"; running man into the mark. He dances between them (he used to idle).
	var t_break := clip_t0(16) + float(moves.get("duo_hipbump", {}).get("len", 2.133)) + float(moves.get("duo_grope_jp", {}).get("len", 1.6)) + 0.03
	_go(P, Vector2(p_wing, FOOT_Y), t_break, 73 * BEAT, "run_man", 0.0, "idle", -0.20, 0.6, 1.0)
	_go(J, Vector2(j_show, FOOT_Y), 71 * BEAT, 75 * BEAT, "grapevine_l", 1.6, "dance", 0.35, 0.0)
	# v47 TURD TOSS: two overhand throws at the hero, shifted so each wind-up starts after Patrick is back on his mark
	if FP:
		_toss_at(77 * BEAT)
		_toss_at(91 * BEAT)
	_go(P, Vector2(cx + 60.0, FOOT_Y), 79 * BEAT, 81 * BEAT, "grapevine_l", 1.2, "dance", -0.30, 0.0, 0.9)     # grapevine in
	_step(81, P, "floss")                                                                             # floss beside Jeff's twerk
	_go(P, Vector2(p_wing, FOOT_Y), 85 * BEAT, 87 * BEAT, "run_man", 0.0, "idle", 0.25, 0.6, 1.25)               # running man back to reload
	_go(P, Vector2(cx + 22.0, FOOT_Y), 93 * BEAT, 96 * BEAT, "grapevine_l", 1.1, "dance", -0.30, 0.0)            # grapevine out again
	_step(96, P, "disco_point")
	_go(P, duo_p2, 100 * BEAT, 104.8 * BEAT, "run_man", 0.0, "duo_groove", 0.35, 0.6, 1.0)                      # running man onto his mark
	_step(80, J, "twerk"); at(80 * BEAT, func(): _call("TWERK"))                                     # tools/boss_jeff/v2/twerk.py: lands on 80
	at(84 * BEAT, _self_slap)                                                                         # and slaps his own right cheek on 84
	_step(88, J, "spin_drop"); at(88 * BEAT, func(): _call("DEATH DROP"))
	_go(J, duo_j2, 43.56, 104.8 * BEAT, "run_man", 0.0, "duo_groove", 0.25, 0.0)
	# verse C, Patrick's: Jeff reacts
	# "Jake is baked, Jeff wants to bate": Jeff blushes on "Jeff", hands behind his head, and thrusts; the last on "bate"
	at(word_t(19, 3), func(): _blush(J, 2.6))
	_step(78, J, "thrust")
	at(word_t(23, 6) - 0.65, func(): _shot(J, "blow_kiss"))
	at(word_t(23, 6), func(): _kiss(J))
	# "What a shame hes so straight": Jeff's double take lands on "straight" (started a little earlier so the whole
	# 2.2 s clip finishes before his sashay into chorus 2)
	at(word_t(25, 5) - 1.15, func(): _shot(J, "double_take"))
	at(word_t(25, 5) + 0.15, func(): _surprise(J, 1.5))
	_chorus(27, duo_j2, duo_p2, false, 2)
	# chorus 2 -> verse D: a side-by-side grapevine in unison (same direction, facing front, beats 138-142), not a
	# profile walk. Jeff takes the downstage lane and Patrick the upstage lane so their silhouettes stay separate.
	_go(J, duo_j3, 138 * BEAT, 142 * BEAT, "grapevine_r", 0.0, "duo_groove", 0.45, 0.0)
	_go(P, duo_p3, 138 * BEAT, 142 * BEAT, "grapevine_r", 0.0, "duo_groove", -0.45, 0.0)
	# D0 "I lost my limp dick and balls": Jeff wilts; Patrick pats his crotch in sympathy on "dick" and on "balls"
	_duo_at(word_t(37, 4), "duo_pat_pj")
	at(rt(37), func(): _sad(J, 3.2))
	# a quick two-beat partner pop in every gap between the verse-D gags (the beats used to sit in the hold sway)
	_step(149, null, "duo_pop")
	# D2 "Stuck deep in Jakes ass": Patrick spanks Jeff's bent-over butt on "ass"
	_duo_at(word_t(39, 4), "duo_spank_pj")
	# D4 "Oh woah is me": Jeff swoons, hand to his forehead; Patrick takes his other hand and swings it to comfort him; tears rain
	# the console starts once the spank's tail has finished (it used to cut in 0.163 s early); pop/spank shift to match
	var t_console := maxf(clip_t0(41), word_t(39, 4) - hit_of("duo_spank_pj", 0) + float(moves.get("duo_spank_pj", {}).get("len", 2.2)))
	_pair_mark(t_console); at(t_console, func(): _duo("duo_console"); _sad(J, 3.3))
	at(word_t(41, 2), func(): _kiss(P); _hearts_at(J, 6); _blush(P, 2.0))
	_step(165, null, "duo_pop")
	# D6 "Fucking retard im gay Jeff": angry, Jeff spanks Patrick on "gay", stomps on "Jeff"
	at(rt(43), func(): _face(J, "brow_angry", 0.9, 1.2))
	_duo_at(word_t(43, 3) + 0.03, "duo_spank_jp")
	at(word_t(43, 3) + 0.03, func(): _blush(J, 2.0); _hearts_at(J, 6))
	_step(170, null, "duo_pop")
	# final chorus: everything faster
	at(rt(44) + 0.8, func(): finale = true)
	_chorus(44, duo_j3, duo_p3, true, 3)
	# "I'm dead from dick on this day": Jeff poses for what he thinks is another grope; Patrick winds up and punches him in
	# the groin on "dick" (duo_punch, a paired move from their duet spots: the old side-on punch at 0.55 m sank Patrick's
	# head into Jeff's chest); Jeff folds, kneels and falls on his face, Patrick hops back and stands there smug
	var hit_t := word_t(51, 3)
	var t_punch := hit_t - hit_of("duo_punch", 0)
	_pair_mark(t_punch)
	at(minf(word_t(51, 1), t_punch - 0.05), func():
		_clear_bullets(); J.hold = false; P.hold = false; _base(J, "idle"); _base(P, "idle")
		_move(J, J.pos, duo_j3, t, t_punch); _move(P, P.pos, duo_p3, t, t_punch)
	)
	at(t_punch, func():
		J.yaw = 0.0; P.yaw = 0.0
		_shot(J, "duo_punch", 0.12, 1.0, 0.0, 0.0, true); _shot(P, "duo_punch", 0.12, 1.0, 0.0, 0.0, true)
	)
	at(hit_t, _groin_hit)
	at(hit_t + 0.9, func(): dead_j = true)
	at(hit_t + 1.5, func(): _fade(J, 1.0, 0.0, 1.6))                 # after the face-plant (duo_punch JH_DOWN f60), not while he kneels
	# then he turns to the front and does the same to himself on the song's last hit
	at(rt(53) - 1.0, func(): P.yaw = 0.0; P.hold = false; _base(P, "idle"))
	at(rt(53) - 0.4, func(): _shot(P, "self_punch", 0.1, 1.0, 0.0, 0.0, true))
	at(rt(53), func(): _face(P, "surprised", 1.0, 9.0); _face(P, "tongue_out", 0.8, 9.0); _stars_burst(P.pos + Vector2(0, -40)))
	at(rt(53) + 0.8, func(): _fade(P, 1.0, 0.0, 1.6); dead_p = true)
	at(rt(53) + 3.45, func(): won_t = t)                             # last ring-out sample ends ~rt+3.36; finish just after it
	tl.sort_custom(func(a, b): return a[0] < b[0])

# where Patrick stands to reach the pile with his right hand (his right is the hall's left)
func _pile_spot(fallback: float) -> float:
	var pl := _pile()
	if pl.is_empty(): return fallback
	var sx := 0.0
	for o in pl: sx += float(o.w.x)
	return m._right() * 0.5 + sx / pl.size() / BOSS_S * U + 0.4 * U     # build_duet "throw": the pinch is 0.4 m to his right
func _groin_hit() -> void:
	_call("GROIN PUNCH!"); _face(P, "smile", 1.0, 2.5)   # Jeff is already folding in duo_punch
	_face(J, "peek", 1.0, 9.0); _face(J, "AI", 0.7, 9.0); _face(J, "brow_sad", 1.0, 9.0); _stars_burst(J.pos + Vector2(0, -60))
# v52 movement (Greg): a trip across the stage is a real floor-travel clip (walk, sashay, waddle, stomp, frolic),
# not a standing pose dragged sideways. _update_char turns the dancer down the direction of travel, eases the travel
# in and out, curves it through mv_ctrl (a quadratic Bezier in the stage's x/z plane), runs the loop's cadence with
# the current speed (slow at each end, full pace mid-trip) and on arrival resets the facing and hands back to `base`.
# The old _stroll/_come_together set standing poses or overwrote an approach mid-flight, which is why they slid.
const STRIDE_M := {"walk": 2.4, "frolic": 3.8, "sashay": 2.4, "waddle": 2.6, "stomp": 2.1,
	"run_man": 3.0, "grapevine_r": 4.0, "grapevine_l": 4.0, "floss": 1.5, "disco_point": 1.5}   # world m per loop cycle at BOSS_S
func _go(c: Dictionary, to: Vector2, t0: float, t1: float, anim := "walk", z1 := 0.0, base := "idle", bend := 0.0, face := 0.86, mul := 1.0) -> void:
	at(t0, func():
		if (is_same(c, J) and dead_j) or (is_same(c, P) and dead_p): return
		var from: Vector2 = c.pos
		if t1 - t0 < 0.12 or (from.distance_to(to) < 0.5 and absf(float(c.z) - z1) < 0.05):
			c.shot = ""; c.hold = false; c.mv = []; c.mz = []; c.drop = false; c.mv_anim = ""; c.mv_ctrl = null; c.aspd = 1.0
			c.yaw = 0.0; _base(c, base); return
		c.shot = ""; c.hold = false; c.face.erase("look")
		var z0 := float(c.z)
		_move(c, from, to, t0, t1, false, z1)
		# bend is a sideways bulge in world metres: work the arc in the real stage plane (x_world = field/U *
		# BOSS_S, z already in world metres) and store the control back in the field-x/z plane _update_char
		# interpolates in. (Mixing field x and metre z made a "small" 26-unit bend throw them 13 m offstage.)
		var sc := BOSS_S if FP else 1.0
		var a := Vector2(from.x / U * sc, z0); var b := Vector2(to.x / U * sc, z1); var d := b - a
		var ctrl_m := (a + b) * 0.5 + Vector2(-d.y, d.x).normalized() * bend
		c.mv_ctrl = Vector2(ctrl_m.x / sc * U, ctrl_m.y) if absf(bend) > 0.01 else null
		c.mv_anim = anim; c.mv_base = base; c.mv_face = face
		var loop_len := 1.067
		if c.ap and (c.ap as AnimationPlayer).has_animation(anim): loop_len = (c.ap as AnimationPlayer).get_animation(anim).length
		var stride: float = float(STRIDE_M.get(anim, 2.4))
		var path_w := Vector2((to.x - from.x) * sc / U, z1 - z0).length()   # include depth travel, not just field-plane distance
		c.mv_cad = clampf(path_w * loop_len / (maxf(0.05, t1 - t0) * stride) * mul, 0.55, 2.2)
		c.mv_lock = 0.0 if not anim in BEAT_LOOPS else (2.0 if float(c.mv_cad) > 1.7 else 1.0)       # dance steps stay on the beat while they travel
		_base(c, anim)
		if anim in BEAT_LOOPS and c.ap and (c.ap as AnimationPlayer).has_animation(anim): (c.ap as AnimationPlayer).seek(0.0, true)   # leave from the step's first beat, not from wherever the loop's clock happens to be
	)

# ---------------------------------------------------------------- paired moves
# a move's touch time i (s from its start), from data_boss_moves.json
func hit_of(name: String, i: int) -> float:
	var h: Array = moves.get(name, {}).get("hit", [])
	return float(h[clampi(i, 0, h.size() - 1)]) if h.size() > 0 else 0.0
# both start the same-named paired move together, side by side and facing front (as it was solved)
func _duo(name: String) -> void:
	if dead_j or dead_p: return
	if can.get("on", false) or float(can.get("k", 0.0)) > 0.0:       # a paired move owns both pairs of arms: drop the cannon + IK at once
		can.on = false; can.k = 0.0; can.fan = -1
		if can_ik: can_ik.influence = 0.0
		if cannon: cannon.visible = false
	J.yaw = 0.0; P.yaw = 0.0
	var spd: float = STEPS[name][0] if STEPS.has(name) else 1.0
	_shot(J, name, 0.12, spd); _shot(P, name, 0.12, spd)
	if name == "duo_blow":
		cock_whip_t = 1e9; cock_tuck_t = 1e9; spit_acc = 0.0; spit_wet = 0.0
		if spit_bead != null: spit_bead.visible = false
		if cock != null: cock.visible = false
	if SLAPS.has(name):
		var hitter: Dictionary = J if SLAPS[name][0] == "J" else P
		var on: Dictionary = P if is_same(hitter, J) else J
		var hits: Array = moves.get(name, {}).get("hit", [])
		for i in SLAPS[name][1]:
			if int(i) >= hits.size(): continue
			var th := hit_of(name, int(i))
			trails.append({"c": hitter, "t0": t + th - 0.4, "t1": t + th + 0.12, "th": t + th, "pts": []})
			at_now(th, _slap_fx.bind(hitter, on))
# schedule a paired move so its touch i lands at time tc
func _duo_at(tc: float, name: String, i := 0) -> void:
	_pair_mark(tc - hit_of(name, i))
	at(tc - hit_of(name, i), func(): _duo(name))
func _pair_mark(t0: float) -> void:
	pair_t.append(t0)
	pair_t.sort()
# how far (each, m before BOSS_S) c stands out from the GAP spot right now: SPREAD in the groove between paired moves,
# 0 during them and for SPREAD_LEAD s before each one
func _spread_tick(c: Dictionary, dt: float) -> void:
	var nxt := 1e9
	for pt in pair_t:
		if float(pt) > t - 0.05: nxt = float(pt); break
	if t < 0.0: nxt = t                                              # the intro's making out stays close
	var in_pair: bool = String(c.shot).begins_with("duo_") and not (c.shot in SPREAD_OK)
	var free: bool = (c.shot == "" or c.shot in SPREAD_OK) and c.base == "duo_groove" and c.mv.size() != 4
	var want := 0.0
	if not in_pair and nxt - t > SPREAD_LEAD and (free or float(c.get("spx", 0.0)) > 0.0):
		want = SPREAD if free else float(c.get("spx", 0.0))      # a solo shot or a walk keeps the current offset
	var cur := float(c.get("spx", 0.0))
	var rate := SPREAD_RATE * (4.0 if in_pair else 1.0)
	c.spx = move_toward(cur, want, rate * dt)
# up close, both sway in the groove between moves (never the solo dance/sing loops: their arms reach through each other)
# ---- v54 the pre-roll (t -22.97 .. 0): dark closed stage, five second countdown, the announcer, the stage lifts out of
# the shaft lighting up with Jeff already sucking Patrick off on it (mid act as it rises), notice the crowd, take their
# marks, Jeff counts in
func _intro_timeline(duo_j: Vector2, duo_p: Vector2, home_j: Vector2, home_p: Vector2) -> void:
	at(CD_T0 - 0.05, func():
		J.pos = duo_j; P.pos = duo_p; P.alpha = 1.0; _clear_alpha(P); P.node.visible = true
		J.yaw = 0.0; P.yaw = 0.0; _duo_base())
	for i in int(CD_SECS):
		at(CD_T0 + float(i), func(): m.snd.sfx("hit", 0.3))
	at(ANN_T, func(): ann_p.play(); _call("LADIES AND GENTLEMEN"))
	at(LID_T0, func(): m.shake = maxf(m.shake, 0.2); m.snd.sfx("hit", 0.8))
	at(RISE_T0, func(): m.shake = maxf(m.shake, 0.25); _call("STAGE UP"))
	at(RISE_T1, func(): m.shake = maxf(m.shake, 0.3); m.snd.sfx("hit", 1.0))
	# 1.8 s hidden lead-in before the lift, so the stage's rise catches the action already going and the visible length
	# is unchanged (bt = RISE_T0 - 1.8, clip ends bt + 11.8).
	var bt := RISE_T0 - 1.8
	at(bt, func():
		J.ap.stop(); P.ap.stop(); _duo("duo_blow")
		_face(J, "smile", 0.8, 5.6); _face(J, "tongue_out", 0.7, 5.5)
		_face(P, "smile", 0.8, 2.0); _face(P, "brow_up_L", 0.6, 2.0); _face(P, "brow_up_R", 0.6, 2.0))
	at(RISE_T0 + 3.55, func():                                   # just before the cock pops out: Jeff's mouth opens wide round it
		_face(J, "suck", 1.0, 5.2))
	at(RISE_T0 + 3.70, func(): _cock_whip())                 # out through the fly with a spring pop as Jeff pulls back
	at(RISE_T0 + 9.12, func(): _cock_tuck())                 # slid back into his pants as they straighten up after the finish
	at(bt + 10.42, func():
		m.snd.sfx("moan", 1.0)
		for i in 4: at_now(0.11 * i, _spurt3)
		_lipdrop(true)                                            # some of it stays on Jeff's lip after the blow
		_face(P, "surprised", 0.8, 1.2); _face(J, "smile", 0.9, 1.2))
	var mt := bt + 11.8
	# they notice
	var tn := mt + 0.1
	at(tn, func():
		_shot(J, "double_take", 0.1); _surprise(J, 1.8); _surprise(P, 1.8); _call("OH!"); m.snd.sfx("pop", 0.9))
	_go(J, home_j, tn + 0.6, tn + 1.1, "walk", 0.0, "idle", 0.0)
	_go(P, home_p, tn + 0.6, tn + 1.1, "walk", 0.0, "idle", 0.0)
	spot_t = tn + 1.1
	var jin_t: float = -float(lips["INTRO"].frames.size()) / 30.0 - 0.1                     # his count-in ends 0.1 s before t = 0
	at(jin_t, func():
		jin_p.play(); J.clip = "INTRO"; J.clip_t0 = t; J.sang = true; _base(J, "sing")
		_set_lyric("INTRO", t)
		_face(J, "smile", 1.0, 5.0); _face(J, "brow_up_L", 0.7, 5.0); _face(J, "brow_up_R", 0.7, 5.0))
	at(-0.05, func(): _base(J, "idle"); J.sang = false; _call("1 2 3!"))
	at(8.4, func(): _lipdrop(false))                     # stays through the notice, walk, count-in and his first verse (A0 1.60-4.97, A2 4.92-8.28), then melts away
func _intro_tick() -> void:
	var k := smoothstep(RISE_T0, RISE_T1, t)
	hall.rise_def = DECK * (1.0 - k)
	hall.dark = 1.0 - smoothstep(RISE_T0, RISE_T1 + 1.0, t)
	hall.lid_open = smoothstep(LID_T0, LID_T1, t)
	hall.spot_k = smoothstep(spot_t, spot_t + 0.8, t)

func _duo_base() -> void:
	J.yaw = 0.0; P.yaw = 0.0
	_base(J, "duo_groove"); _base(P, "duo_groove")
# three hip bumps on row r, the last on word w; a ring of hearts from between their hips on each
func _duo_bumps(r: int, w: int) -> void:
	_duo_bumps_from(word_t(r, w) - hit_of("duo_hipbump", 2))
func _duo_bumps_from(t0: float) -> void:
	_pair_mark(t0); at(t0, func(): _duo("duo_hipbump"); _call("HIP BUMP"))
	for i in 3:
		at(t0 + hit_of("duo_hipbump", i), func(): _bump_ring(); m.snd.sfx("hit", 0.8); m.shake = maxf(m.shake, 0.12))   # v40: a thump and a jolt on contact

# one chorus: 8 bars, a line every two. Patrick sings E0, E1; Jeff E2, E3. `mode` (1/2/3) picks that chorus's E0/E3
# dance content; the E1 shitting block is byte-for-byte the same in every chorus and in the finale (user: "You just have
# to keep the shitting the same"). The t-shirt cannon stays, and Patrick now dances around the stage while firing it.
func _chorus(hold_row: int, duo_j: Vector2, duo_p: Vector2, fin: bool, mode := 1) -> void:
	var r0 := hold_row + 1
	at(rt(r0) - 0.1, func(): _duo_base())
	var c0 := clip_t0(r0)
	var c2 := clip_t0(r0 + 4)
	# E0 "Jeff is gay so gay": chorus 1 keeps the spank on the first "gay" and answers it with a two-beat partner pop;
	# choruses 2 and 3 open with the full eight-beat duo_line (floss x4, outward disco points, arms-up, button).
	if mode == 1:
		_duo_at(word_t(r0, 2), "duo_spank_pj")
		at(word_t(r0, 2), func(): _call("BOOTY SLAP"))
		_step(_beat_of(c0 + 2.85), null, "duo_pop")
	else:
		_step(_beat_of(rt(r0)), null, "duo_line"); at(rt(r0), func(): _call("DANCE BREAK"))
	# E1 "Jeff shit his pants today" (v39): Jeff holds it in, turns his back to Patrick and bends over; Patrick spreads his
	# cheeks and Jeff pushes on "shit", "his" and "pants" (a fart, the stain spreading, TURD DROP out of his seat each time);
	# done by "today" (STINK CLOUD), Patrick slaps his seat once (BOOTY SLAP) and kisses it (BUTT KISS)
	var c1 := clip_t0(r0 + 2)
	var t_shit := word_t(r0 + 2, 1)
	_pair_mark(c1); at(c1, func(): _duo("duo_shit"); _face(J, "brow_up_L", 1.0, 0.7); _face(J, "brow_up_R", 1.0, 0.7); _face(J, "bite", 0.7, 0.7))
	at(t_shit, func():
		_poop(true); _face(J, "peek", 1.0, 0.9); _face(J, "AI", 0.8, 0.6)
		_face_grow(J, "stain", 1.0, t_shit, t_shit + 1.0, rt(r0 + 8))
		_face(P, "surprised", 0.8, 0.5); _face(P, "tongue_out", 0.7, 0.8); _call("TURD DROP"))
	at(word_t(r0 + 2, 2), func(): _turds(3 if not fin else 4))
	at(word_t(r0 + 2, 3), func():
		_turds(3 if not fin else 4); m.snd.sfx("plop", 0.8); _face(J, "brow_sad", 1.0, 1.0)
		_face(P, "smile", 1.0, 2.0); _face(P, "derp", 0.6, 2.0)
	)
	at(c1 + 46.0 / 30.0, func(): m.snd.sfx("fart", 0.6); _call("STINK CLOUD"); _stink(2 if not fin else 3))
	at(c1 + hit_of("duo_shit", 1), func(): _call("BOOTY SLAP"); _face(J, "peek", 1.0, 0.6))
	at(c1 + hit_of("duo_shit", 2), func():
		if dead_j or dead_p: return
		m.snd.sfx("pop", 0.8); _hearts(anus(J), 6); _blush(J, 2.0); _call("BUTT KISS")
		_face(J, "brow_up_L", 1.0, 1.0); _face(J, "brow_up_R", 1.0, 1.0); _face(J, "smile", 0.6, 1.2)
	)
	for i in 2:                                                   # the smell lingers round the kiss
		at(c1 + (72.0 + 8.0 * i) / 30.0, func(): _stink(2 if not fin else 3))
	# E2 "I suck on dick all day": Jeff daydreams, hands under his chin; he starts drooling on "suck" (DROOL RAIN off his
	# lip) and bites his lip on "dick"; Patrick fires the t-shirt cannon and - v53 - DANCES around the stage while firing.
	var t_stow := rt(r0 + 8) - 0.35
	if fin:                                                     # the final chorus's E3 is the groin punch: stow before it
		var hp_t := word_t(r0 + 6, 3) - hit_of("duo_punch", 0)
		t_stow = minf(word_t(r0 + 6, 1), hp_t - 0.05) - 0.4
	if FP: _cannon_at(c2, t_stow)
	at(c2, func():
		if FP: _shot(J, "daydream", 0.12)            # v53a: both feet planted (old duo_dream heel-pop read as a floating leg)
		else: _duo("duo_dream")
		_face(J, "brow_up_L", 0.8, 3.3); _face(J, "brow_up_R", 0.8, 3.3)
	)
	at(word_t(r0 + 4, 1), func():
		_face_grow(J, "drool", 1.0, t, word_t(r0 + 4, 3), rt(r0 + 6) + 0.3)
		_jdrool(rt(r0 + 6) - 0.2, 0.21 if fin else 0.3); _call("DROOL RAIN")
	)
	at(word_t(r0 + 4, 3), func(): _face(J, "bite", 0.9, 0.6); _blush(J, 2.0); _hearts_at(J, 5))
	if not FP:
		for i in 3:
			at(c2 + hit_of("duo_dream", i), func(): _hearts_at(P, 8))
	# v53 (Greg): Patrick's dance routes while he fires the cannon. He stays facing the audience; _cannon_tick aims his
	# upper body at the fans, so he runs/grapevines sideways and back while shooting over his shoulder. Each route ends
	# on his duet mark before the next gag (honk in chorus 1, chorus-2 crossing, finale punch).
	# P never travels left of his own mark while Jeff is on his: the two stay at least the duet GAP apart (the first
	# pass swung P in front of Jeff and the cannon + star head covered him). He goes out to the right, dances there
	# with the cannon, then runs/grapevines home.
	# v58: by beat from the E2 row; on E3 he flosses (and in chorus 2 disco-points) in unison with Jeff, the cannon on his arms
	var b2 := _beat_of(rt(r0 + 4))
	if mode == 1:                                                                      # chorus 1, honk 28.10
		_go(P, Vector2(duo_p.x + 48.0, FOOT_Y), b2 * BEAT, (b2 + 4) * BEAT, "run_man", 0.7, "run_man", -0.25, 0.0, 1.0)     # out, and on the spot at far right
		_step(b2 + 8, J, "floss"); at((b2 + 8) * BEAT, func(): _base(P, "floss"))
		_go(P, duo_p, (b2 + 11) * BEAT, (b2 + 12.8) * BEAT, "run_man", 0.0, "duo_groove", 0.25, 0.0, 1.3)            # sprints home for the honk
	elif mode == 2:                                                                    # chorus 2: he stays out there and meets Jeff in the crossing
		_go(P, Vector2(duo_p.x + 52.0, FOOT_Y), b2 * BEAT, (b2 + 4) * BEAT, "run_man", 0.7, "run_man", -0.30, 0.0, 1.0)
		_step(b2 + 8, J, "floss"); at((b2 + 8) * BEAT, func(): _base(P, "floss"))
		_step(b2 + 12, J, "disco_point"); at((b2 + 12) * BEAT, func(): _base(P, "disco_point"))
	else:                                                                              # finale E2, punch 82.99
		_go(P, Vector2(duo_p.x + 34.0, FOOT_Y), b2 * BEAT, (b2 + 3) * BEAT, "grapevine_r", 0.8, "run_man", 0.25, 0.0)
		_go(P, duo_p, (b2 + 6) * BEAT, (b2 + 9) * BEAT, "run_man", 0.0, "duo_groove", -0.20, 0.0, 1.0)
	# E3 "Gay gay gay fuck im so gay" (fin: E3fin, handled by the finale): chorus 1 keeps the crotch honk on the last "gay";
	# chorus 2 gives E3 to the two solo phrases scheduled above (Jeff floss -> disco point, Patrick dancing with the cannon).
	if not fin and mode == 1:
		var c3 := clip_t0(r0 + 6)
		if not FP: _duo_bumps_from(c3)
		var tq := c3 + float(moves.get("duo_hipbump", {}).get("len", 2.13))
		_pair_mark(tq); at(tq, func(): _duo("duo_grope_jp"); _call("HONK"))
		at(word_t(r0 + 6, 3), func(): _face(P, "surprised", 1.0, 0.6))
		for i in 3:
			at(tq + hit_of("duo_grope_jp", i), func(): _hearts_at(P, 4); _face(P, "smile", 1.0, 0.5); _face(P, "tongue_out", 0.6, 0.4))

# ---------------------------------------------------------------- per-frame
var qa_audio_only := OS.get_environment("BOSS_AUDIO_ONLY") == "1"   # tools/render_boss.py audio pass: no drawing
func tick(dt: float) -> void:
	_resize()
	_cx = m._right() * 0.5
	if qa_audio_only:
		if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		if close_vp: close_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if not started:
		started = true
		intro_t0 = m.snd.now
	if intro_on:
		if card != null and card_a == 0.0 and t == 0.0: card_a = 1.0           # the card is up from the very first frame
		# the pre-roll has its own clock; the song (main.gd leaves it unstarted) starts after the count-in and a short pause,
		# exactly as it always did, so t = now - beat_t from then on
		var ic: float = m.snd.now - intro_t0
		if ic < INTRO + INTRO_PAUSE:
			t = minf(ic - INTRO, -0.001)
		else:
			intro_on = false
			hall.rise_def = 0.0; hall.dark = 0.0; hall.lid_open = 1.0; hall.spot_k = 1.0
			m.snd.start_music("victory")
			t = m.snd.now - m.snd.beat_t
	else:
		t = m.snd.now - m.snd.beat_t
	if not song_ended and t >= SONG_END - 0.25:
		song_ended = true
		m.snd.end_song()
	# give back the clips' own poses BEFORE the timeline starts any new clip: restoring after it hid the new pose from the blend (a snap)
	for c in [J, P]:
		if c is Dictionary and not (c as Dictionary).is_empty(): _floor_restore(c); _spring_restore(c); _arms_restore(c); _blend_restore(c); _jiggle_restore(c)
	while tl_i < tl.size() and tl[tl_i][0] <= t:
		(tl[tl_i][1] as Callable).call(); tl_i += 1
	var b := int(floor(t / BEAT))
	if b != last_beat and t >= 0.0:
		last_beat = b; _on_beat(b)
	for e in emit:
		while t >= e.next and e.next < e.t1:
			(e.fn as Callable).call(); e.next += e.every
	if not emit.is_empty(): emit = emit.filter(func(e): return e.next < e.t1)
	_hero(dt)
	if FP:
		plane_up = fp_back * tan(deg_to_rad(LOOK_UP + look - RET_DOWN))
		_fp_cam()
	_bullets(dt)
	if FP:
		if intro_on: _intro_tick()
		_card_tick()
		_props(dt); hall.tick(t)
	_update_char(J, dt); _update_char(P, dt)
	if FP:
		_lipdrop_tick(dt)
		_cock_tick(dt)
		_spit_tick(dt)
		_cannon_tick(dt)
		if close_vp and not qa_audio_only and not get_tree().root.has_meta("qa_skip_render"):
			# the screen feed cannot be seen while he looks down/sideways: skip rendering it
			_close_visible = hall.screen_in_view(cam)
			if not _frozen:
				var mode := SubViewport.UPDATE_ALWAYS if _close_visible else SubViewport.UPDATE_DISABLED
				if close_vp.render_target_update_mode != mode:
					if _close_visible and not _close_prev: _close_resume = true
					close_vp.render_target_update_mode = mode
			_close_prev = _close_visible
			if _close_visible: _close_cam(dt)
	var hs := 0.0 if t < hs_end else (1.7 if t < hs_end + HS_T / 0.7 else 1.0)   # freeze, then catch up to the song
	if J.ap: (J.ap as AnimationPlayer).speed_scale = hs * float(J.get("aspd", 1.0))
	if P.ap: (P.ap as AnimationPlayer).speed_scale = hs * float(P.get("aspd", 1.0))
	if not trails.is_empty():
		for tr in trails:
			if t >= float(tr.t0) and t <= float(tr.t1): tr.pts.append([t, _palm(tr.c, "L"), _palm(tr.c, "R")])
		trails = trails.filter(func(tr): return t < float(tr.t1) + 0.3)
	if not slaps.is_empty(): slaps = slaps.filter(func(sl): return t - float(sl.t0) < 1.6)
	if not sparks.is_empty():
		for s in sparks:
			s.p += s.v * dt; s.life -= dt; s.v.y += s.get("g", 0.0) * dt
			if s.has("age"): s.age += dt
			if s.has("floor") and s.p.y > s.floor:                   # v41: wet bits stick where they land
				s.p.y = s.floor; s.v = Vector2.ZERO; s.g = 0.0
		sparks = sparks.filter(func(s): return s.life > 0.0)
	call_t -= dt
	if won_t >= 0.0 and t >= won_t and m.state == m.S.PLAY:
		m._finish(true)

# the beat: v42, no background attacks any more (see _timeline); kept as the hook for beat-synced things
func _on_beat(_b: int) -> void:
	pass

func _row_at(tm: float) -> int:
	var r := 0
	while r + 1 < rows_t.size() and rows_t[r + 1] <= tm + 0.001: r += 1
	return r

# ---------------------------------------------------------------- characters
func _update_char(c: Dictionary, dt: float) -> void:
	if c.mv.size() == 4:
		var u := clampf((t - float(c.mv[2])) / maxf(0.001, float(c.mv[3]) - float(c.mv[2])), 0.0, 1.0)
		var e := 1.0 - pow(1.0 - u, 3.0) if c.get("drop", false) else u * u * (3.0 - 2.0 * u)
		if float(c.get("mv_lock", 0.0)) > 0.0 and String(c.get("mv_anim", "")) != "":      # a dance step travels at an even pace, so the feet hold the floor (moves.py TRAVEL)
			e = u * u / 0.2112 if u < 0.12 else (1.0 - (1.0 - u) * (1.0 - u) / 0.2112 if u > 0.88 else (u - 0.06) / 0.88)
		var from: Vector2 = c.mv[0]; var to: Vector2 = c.mv[1]
		var z0 := float(c.mz[0]) if c.mz.size() == 2 else float(c.z)
		var z1 := float(c.mz[1]) if c.mz.size() == 2 else float(c.z)
		var pa := Vector2(from.x, z0); var pb := Vector2(to.x, z1)
		var ctrl = c.get("mv_ctrl")
		var p2 := pa.lerp(pb, e)
		if ctrl != null:
			var q: Vector2 = ctrl; var ie := 1.0 - e
			p2 = pa * (ie * ie) + q * (2.0 * ie * e) + pb * (e * e)
		c.pos = Vector2(p2.x, lerpf(from.y, to.y, e)); c.z = p2.y      # v51: depth, metres (+ toward the hero)
		if String(c.get("mv_anim", "")) != "":
			# v52 floor travel: face the tangent, cadence follows the eased speed (slow ends, full pace mid-trip)
			var dv := pb - pa
			if ctrl != null: dv = 2.0 * (1.0 - u) * ((ctrl as Vector2) - pa) + 2.0 * u * (pb - (ctrl as Vector2))
			if dv.length_squared() > 0.0001: c.yaw = atan2(dv.x * (BOSS_S if FP else 1.0) / U, dv.y) * float(c.get("mv_face", 0.86))   # metres in both axes
			c.aspd = float(c.mv_lock) if float(c.get("mv_lock", 0.0)) > 0.0 else float(c.get("mv_cad", 1.0)) * clampf(6.0 * u * (1.0 - u), 0.22, 1.55)
		if u >= 1.0:
			var ma := String(c.get("mv_anim", "")); var mb := String(c.get("mv_base", "idle"))
			c.mv = []; c.mz = []; c.drop = false; c.aspd = 1.0; c.mv_anim = ""; c.mv_ctrl = null
			c.yaw = float(c.get("mv_end_yaw", 0.0))
			if ma != "" and c.base == ma: _base(c, mb)
	var R: float = m._right()
	var nd: Node3D = c.node
	nd.position = _fp_stage(c.pos, float(c.z)) if FP else Vector3((c.pos.x - R * 0.5) / U, (m.FH * 0.5 - c.pos.y) / U, 0.0)
	_spread_tick(c, dt)
	if float(c.get("spx", 0.0)) != 0.0:
		nd.position.x += (-1.0 if is_same(c, J) else 1.0) * float(c.spx) * (BOSS_S if FP else 1.0)
	nd.rotation.y = lerp_angle(nd.rotation.y, float(c.yaw), 1.0 - pow(0.001, dt))
	if c.shot != "" and not c.hold and t >= c.shot_end:
		c.shot = ""
		if c.ap and c.base != "": _play(c, c.base, 0.25)
	if c.fade.size() == 4:
		var u3 := clampf((t - float(c.fade[2])) / maxf(0.001, float(c.fade[3])), 0.0, 1.0)
		var a := lerpf(float(c.fade[0]), float(c.fade[1]), u3)
		_set_alpha(c, a)
		if u3 >= 1.0:
			c.fade = []
			_clear_alpha(c)
			if a <= 0.001: nd.visible = false
	_face_update(c)

# Runs in tick() BEFORE the AnimationPlayers: undo last frame's spring offset so a stopped (held) AnimationPlayer
# cannot make _springs() read back its own output and compound it. The AnimationPlayer then writes this frame's keys,
# or leaves the restored base rotation; SpringHook applies the new offset after it.
func _spring_restore(c: Dictionary) -> void:
	var sk: Skeleton3D = c.get("sk")
	if sk == null or not c.has("spr"): return
	for sp in c.spr:
		if bool(sp.bset): sk.set_bone_pose_rotation(int(sp.bi), sp.bq as Quaternion)

# Personal space (user, 2026-12-22: "several points where they are too close and their arms bump into each other awkwardly"): unless the
# move is a real touch, no arm crosses the plane halfway between the two. Upper arm first, then the forearm, each swung about its joint
# just far enough and eased in (ARM_SOFT), so a wide arm passes in front of its owner instead of through the other one.
const ARM_GAP := 0.08                  # m each side of the plane (an arm is about .05 thick)
const ARM_SOFT := 0.18
const ARM_TURN := 11.0                 # rad/s, the fastest it may swing an arm aside
var _sep_w := 0.0
func _arms_setup(c: Dictionary) -> void:
	c.arms = []; c.arm_un = []; c.arm_q = {}
	var sk: Skeleton3D = c.get("sk")
	if sk == null: return
	for q in ["L", "R"]:
		var b := []
		for n in ["upperarm.", "forearm.", "hand."]:
			var i := sk.find_bone(n + q)
			b.append(i if i >= 0 else sk.find_bone((n + q).replace(".", "_")))
		if b.min() >= 0: c.arms.append(b)
func _arms_restore(c: Dictionary) -> void:
	if not c.has("arm_un"): return
	for i in range(c.arm_un.size() - 1, -1, -1): (c.sk as Skeleton3D).set_bone_pose_rotation(c.arm_un[i][0], c.arm_un[i][1])
	c.arm_un.clear()
func _touching(c: Dictionary) -> bool:
	if not String(c.shot).begins_with("duo_") or c.shot in SPREAD_OK or c.shot == "duo_groove": return false
	var ap: AnimationPlayer = c.ap                                             # the last moments of a touch are already letting go
	return ap.current_animation != c.shot or ap.current_animation_length - ap.current_animation_position > 0.35
func _personal_space(dt: float) -> void:
	if dead_j or dead_p or not J.has("arms") or not P.has("arms") or J.sk == null or P.sk == null: return
	_sep_w = move_toward(_sep_w, 0.0 if _touching(J) or _touching(P) else 1.0, dt / (0.12 if _touching(J) or _touching(P) else 0.32))
	if _sep_w <= 0.0 or not (J.node as Node3D).visible or not (P.node as Node3D).visible: return
	var sc := BOSS_S if FP else 1.0
	var hj := _bone_w(J, "hips"); var hp := _bone_w(P, "hips")
	var n := hp - hj; n.y = 0.0
	if n.length() > 2.4 * sc or n.length() < 0.05 * sc: return            # out of each other's reach
	n = n.normalized(); var mid := (hj + hp) * 0.5
	_arms_keep(J, n, mid, sc, dt); _arms_keep(P, -n, mid, sc, dt)
func _arms_keep(c: Dictionary, n: Vector3, mid: Vector3, sc: float, dt: float) -> void:
	var sk: Skeleton3D = c.sk
	for b in c.arms:
		for k in 2:
			var g: Transform3D = sk.global_transform * sk.get_bone_global_pose(b[k])
			var e: Vector3 = (sk.global_transform * sk.get_bone_global_pose(b[k + 1])).origin
			var d := e - g.origin
			if k == 1: d *= 1.6                                                  # to the fingertips
			var l := d.length()
			if l < 0.01: continue
			var u := d / l; var x := u.dot(n)
			var lim := clampf((-ARM_GAP * sc - (g.origin - mid).dot(n)) / l, -0.9, 1.5)
			var h := clampf(0.5 + 0.5 * (lim - x) / ARM_SOFT, 0.0, 1.0)
			var y := lerpf(lim, x, h) - ARM_SOFT * h * (1.0 - h)                # smooth min(x, lim)
			y = clampf(minf(y, x), -0.97, 0.995)
			var side := (u - n * x) + Vector3(0, -0.04, 0.16)                    # toward the crowd when it points straight at him
			side = (side - n * side.dot(n)).normalized()
			var q := Quaternion(u, (n * y + side * sqrt(1.0 - y * y)).normalized()) if y < x - 0.001 else Quaternion.IDENTITY
			var was: Quaternion = c.arm_q.get(b[k], Quaternion.IDENTITY)       # the swing itself is eased, so an arm never snaps aside
			var to := Quaternion.IDENTITY.slerp(q, _sep_w)
			q = was.slerp(to, minf(1.0 - exp(-dt * 30.0), ARM_TURN * dt / maxf(was.angle_to(to), 0.001))).normalized(); c.arm_q[b[k]] = q
			if q.get_angle() < 0.001: continue
			var pb := sk.get_bone_parent(b[k])
			var pq := (sk.global_transform.basis * sk.get_bone_global_pose(pb).basis).get_rotation_quaternion()
			var old := sk.get_bone_pose_rotation(b[k])
			c.arm_un.append([b[k], old])
			sk.set_bone_pose_rotation(b[k], (pq.inverse() * q * pq * old).normalized())

# Live jiggle: a heavy soft mass on each cheek (and Jeff's chest), hung from the hips by an underdamped spring. It is thrown by the real
# acceleration of the body whatever clip plays, squashes and stretches as it swings, and every slap kicks it (_jiggle_hit).
# [bone, rad/s, damping ratio, furthest travel m, gain]
const JIGGLE_J := [["glute.L", 20.5, 0.10, 0.050, 1.0], ["glute.R", 19.6, 0.10, 0.050, 1.0], ["pec.L", 27.0, 0.16, 0.012, 0.5], ["pec.R", 26.0, 0.16, 0.012, 0.5]]
const JIGGLE_P := [["butt.L", 20.0, 0.11, 0.036, 0.9], ["butt.R", 19.0, 0.11, 0.036, 0.9]]
func _jiggle_setup(c: Dictionary) -> void:
	c.jig = []
	var sk: Skeleton3D = c.get("sk")
	if sk == null: return
	for q in (JIGGLE_J if c.who == "jeff" else JIGGLE_P):
		var bi := sk.find_bone(String(q[0]))
		if bi >= 0: c.jig.append({"n": q[0], "bi": bi, "pb": sk.get_bone_parent(bi), "w": float(q[1]), "z": float(q[2]), "mx": float(q[3]), "g": float(q[4]),
			"x": Vector3.ZERO, "v": Vector3.ZERO, "p": Vector3.ZERO, "pv": Vector3.ZERO, "a": Vector3.ZERO, "n0": 0, "bp": Vector3.ZERO, "set": false})
func _jiggle_restore(c: Dictionary) -> void:
	for j in c.get("jig", []):
		if j.set: (c.sk as Skeleton3D).set_bone_pose_position(j.bi, j.bp)
func _jiggle(c: Dictionary, dt: float) -> void:
	if dt <= 0.0 or not c.has("jig") or not (c.node as Node3D).visible: return
	var sk: Skeleton3D = c.sk; var sc := BOSS_S if FP else 1.0
	for j in c.jig:
		var pose := sk.get_bone_pose_position(j.bi); j.bp = pose; j.set = true
		var g: Transform3D = sk.global_transform * sk.get_bone_global_pose(j.pb)
		var pt: Vector3 = (g * sk.get_bone_rest(j.bi).origin) / sc                      # where the cheek hangs, in his own metres
		var vel: Vector3 = (pt - (j.p as Vector3)) / dt
		j.p = pt; j.n0 += 1
		if j.n0 < 3 or dt > 0.12 or vel.length() > 12.0:                               # first frames, a hitch or a teleport: nothing swings
			j.pv = Vector3.ZERO if vel.length() > 12.0 else vel; j.a = Vector3.ZERO; continue
		j.a = (j.a as Vector3).lerp(((vel - (j.pv as Vector3)) / dt).limit_length(70.0), 1.0 - exp(-dt * 55.0)); j.pv = vel
		var h := dt / 4.0
		for k in 4:
			j.v += (-(j.a as Vector3) * float(j.g) - (j.x as Vector3) * float(j.w) * float(j.w) - (j.v as Vector3) * 2.0 * float(j.z) * float(j.w)) * h
			j.x += (j.v as Vector3) * h
		var l: float = (j.x as Vector3).length(); var mx: float = j.mx
		if l > 2.0 * mx: j.x = (j.x as Vector3) * (2.0 * mx / l); j.v = (j.v as Vector3) * 0.8
		var d: Vector3 = (j.x as Vector3) * (mx * tanh(l / mx) / maxf(l, 1e-6))
		var ld: Vector3 = g.basis.orthonormalized().inverse() * d
		sk.set_bone_pose_position(j.bi, pose + ld)
		var sy := clampf(1.0 + ld.y * 0.22 / mx, 0.76, 1.24)
		sk.set_bone_pose_scale(j.bi, Vector3(1.0 / sqrt(sy), sy, 1.0 / sqrt(sy)))
# a slap: kick the cheek nearest world point w, the other one less
func _jiggle_hit(c: Dictionary, w: Vector3, power := 1.0) -> void:
	var sk: Skeleton3D = c.get("sk")
	if sk == null: return
	var best := 1e9; var near = null
	for j in c.get("jig", []):
		if j.w > 24.0: continue
		var d := (sk.global_transform * sk.get_bone_global_pose(j.bi)).origin.distance_to(w)
		if d < best: best = d; near = j
	for j in c.get("jig", []):
		if j.w > 24.0: continue
		var b: Basis = (sk.global_transform.basis * sk.get_bone_global_pose(j.pb).basis).orthonormalized()
		j.v += b * Vector3(0.0, 1.3, 1.5) * power * (1.0 if is_same(j, near) else 0.45)
func _self_slap() -> void:
	if dead_j or peace: return
	var w := _palm(J, "R")
	m.snd.sfx("slap", 1.0); m.shake = maxf(m.shake, 0.12); _jiggle_hit(J, w, 1.3)
	slaps.append({"w": w, "t0": t, "word": SLAP_WORDS[randi() % SLAP_WORDS.size()], "rot": randf() * TAU}); _blush(J, 2.0); _hearts_at(J, 6)      # no dodge ring: it is only a dance move

# Momentum blending: when a singer changes clip, the gap between the pose he was in and the new clip's pose (and the speed he was
# moving at) dies away smoothly on top of the new clip. The AnimationPlayer's own 0.12 s cross-fade whipped the hands across at
# 10-26 m/s. k = how fast the gap closes (1/s): 10 = gone in about 0.45 s, 14 for moves that touch the other singer 0.47 s in.
func _blend_setup(c: Dictionary) -> void:
	c.ib = {"on": false, "go": false, "k": 10.0, "t": 0.0, "bones": PackedInt32Array(), "pos": PackedInt32Array(), "ap": [], "app": [], "x": [], "v": [], "xp": [], "vp": [], "l1": [], "l2": [], "p1": [], "p2": []}
	var sk: Skeleton3D = c.get("sk")
	if sk == null or c.ap == null: return
	var seen := {}
	for an in c.ap.get_animation_list():
		var a: Animation = c.ap.get_animation(an)
		for ti in a.get_track_count():
			if a.track_get_type(ti) == Animation.TYPE_ROTATION_3D: seen[String(a.track_get_path(ti).get_concatenated_subnames())] = true
	for b in seen:
		var bi := sk.find_bone(b)
		if bi >= 0 and not c.fb.has(b): c.ib.bones.append(bi)
	for b in ["Root", "hips"]:
		var bi := sk.find_bone(b)
		if bi >= 0: c.ib.pos.append(bi)
const BLEND_VMAX := 2.5               # rad/s: fastest the pose gap may close across the joints (a 3 rad gap blends at k ~ 2.3 instead of 10; the arm chain sums 3 joints, so 5 still whipped hands at 12 m/s)
func _blend_go(c: Dictionary, k: float) -> void:
	if c.has("ib"): c.ib.go = true; c.ib.k = k
# before the AnimationPlayer: give back the clip's own pose, so a player that has stopped is not blended twice
func _blend_restore(c: Dictionary) -> void:
	if not c.has("ib") or not bool(c.ib.on): return
	var sk: Skeleton3D = c.sk; var ib: Dictionary = c.ib
	for i in ib.bones.size(): sk.set_bone_pose_rotation(ib.bones[i], ib.ap[i])
	for i in ib.pos.size(): sk.set_bone_pose_position(ib.pos[i], ib.app[i])
static func _rv(q: Quaternion) -> Vector3:
	if q.w < 0.0: q = -q
	var v := Vector3(q.x, q.y, q.z); var l := v.length()
	return v * 2.0 if l < 1e-5 else v / l * (2.0 * atan2(l, q.w))
static func _rq(v: Vector3) -> Quaternion:
	var l := v.length()
	return Quaternion.IDENTITY if l < 1e-6 else Quaternion(v / l, l)
func _blend_apply(c: Dictionary, dt: float) -> void:
	if dt <= 0.0 or not c.has("ib") or c.ib.bones.is_empty(): return
	var sk: Skeleton3D = c.sk; var ib: Dictionary = c.ib; var n: int = ib.bones.size(); var np: int = ib.pos.size()
	var q := []; var p := []
	for bi in ib.bones: q.append(sk.get_bone_pose_rotation(bi))
	for bi in ib.pos: p.append(sk.get_bone_pose_position(bi))
	if ib.go:
		ib.go = false
		if dt < 0.12 and ib.l2.size() == n:
			ib.on = true; ib.t = 0.0; ib.x = []; ib.v = []; ib.xp = []; ib.vp = []
			var gmax := 0.0
			for i in n:
				var xi := _rv((q[i] as Quaternion).inverse() * (ib.l1[i] as Quaternion))
				ib.x.append(xi); if xi.length() > gmax: gmax = xi.length()
				ib.v.append((_rv((ib.l2[i] as Quaternion).inverse() * (ib.l1[i] as Quaternion)) / dt).limit_length(9.0))
			for i in np:
				ib.xp.append((ib.p1[i] as Vector3) - (p[i] as Vector3)); ib.vp.append((((ib.p1[i] as Vector3) - (ib.p2[i] as Vector3)) / dt).limit_length(2.0))
			# a big pose gap released at k = 10 whips the hands at 10+ m/s for the first frames; cap the peak gap speed
			if gmax > 0.05: ib.k = minf(float(ib.k), BLEND_VMAX / (0.368 * gmax))
	if ib.on:
		ib.t += dt; ib.ap = q.duplicate(); ib.app = p.duplicate()
		var k: float = ib.k; var e := exp(-k * float(ib.t)); var fv := float(ib.t) * e; var fx := e + k * fv     # critically damped
		for i in n:
			q[i] = ((q[i] as Quaternion) * _rq((ib.x[i] as Vector3) * fx + (ib.v[i] as Vector3) * fv)).normalized()
			sk.set_bone_pose_rotation(ib.bones[i], q[i])
		for i in np:
			p[i] = (p[i] as Vector3) + (ib.xp[i] as Vector3) * fx + (ib.vp[i] as Vector3) * fv
			sk.set_bone_pose_position(ib.pos[i], p[i])
		if k * float(ib.t) > 8.0: ib.on = false
	ib.l2 = ib.l1; ib.l1 = q; ib.p2 = ib.p1; ib.p1 = p

# Floor clamp: a few clips (throw, duo_console, duo_punch, spin_drop, run_man, blow_kiss) dip a toe 4-6 cm through the deck,
# and the blend into a low pose can too. Lift the Root bone just enough that neither toe joint goes below its rest height.
func _floor_setup(c: Dictionary) -> void:
	c.toe_bi = []; c.toe_floor_off = 0.0; c.floor_lift = Vector3.ZERO; c.root_bi = -1
	var sk: Skeleton3D = c.get("sk")
	if sk == null: return
	c.root_bi = sk.find_bone("Root")
	var low := 1e9
	for b in ["toe.L", "toe.R"]:
		var bi := sk.find_bone(b)
		if bi >= 0: c.toe_bi.append(bi); low = minf(low, sk.get_bone_global_rest(bi).origin.y)
	if not (c.toe_bi as Array).is_empty() and low < 1e8: c.toe_floor_off = low
func _floor_restore(c: Dictionary) -> void:
	if not c.has("floor_lift") or (c.floor_lift as Vector3) == Vector3.ZERO: return
	var sk: Skeleton3D = c.get("sk"); var bi: int = int(c.get("root_bi", -1))
	if sk != null and bi >= 0: sk.set_bone_pose_position(bi, sk.get_bone_pose_position(bi) - (c.floor_lift as Vector3))
	c.floor_lift = Vector3.ZERO
func _floor_keep(c: Dictionary) -> void:
	var sk: Skeleton3D = c.get("sk")
	if sk == null or not c.has("toe_bi") or (c.toe_bi as Array).is_empty(): return
	var bi: int = int(c.get("root_bi", -1)); if bi < 0: return
	if sk.has_method("force_update_all_bone_transforms"): sk.force_update_all_bone_transforms()
	var fy: float = sk.global_transform.origin.y + float(c.toe_floor_off); var low := 1e9
	for tbi in (c.toe_bi as Array): low = minf(low, (sk.global_transform * sk.get_bone_global_pose(int(tbi))).origin.y)
	var d := fy - low
	if d > 0.0005 and d < 0.30:
		var v: Vector3 = (sk.global_transform * sk.get_bone_global_pose(bi)).basis.orthonormalized().inverse() * Vector3(0.0, d, 0.0)
		sk.set_bone_pose_position(bi, sk.get_bone_pose_position(bi) + v); c.floor_lift = v
		if sk.has_method("force_update_all_bone_transforms"): sk.force_update_all_bone_transforms()
func _springs_apply(dt: float) -> void:
	if not _frozen and J is Dictionary and P is Dictionary and not (J as Dictionary).is_empty() and not (P as Dictionary).is_empty():
		_blend_apply(J, dt); _blend_apply(P, dt); _floor_keep(J); _floor_keep(P); _personal_space(dt); _jiggle(J, dt); _jiggle(P, dt)
	if _frozen or qa_audio_only: return
	if not (J is Dictionary) or not (P is Dictionary): return
	if (J as Dictionary).is_empty() or (P as Dictionary).is_empty(): return
	_springs(J, dt); _springs(P, dt)

# v57 secondary motion: a damped torsional spring on each loose part, driven by how fast its parent bone turns this
# frame (the child trails the parent and overshoots when the move stops). The geometry already carries these bones
# (Jeff: hat + 3-bone cape; Patrick: 3-bone mohawk, 4-bone tail, belly), so it costs a handful of local rotations and
# no extra skinning. Trail amplitude is clamped small; big jumps (clip cuts, fades, teleports) reset the spring.
func _spring_setup(c: Dictionary) -> void:
	c.spr = []
	var sk: Skeleton3D = c.get("sk")
	if sk == null: return
	var cfg: Array = []
	# gain g = k * trail_time (s): steady lag = parent_angular_velocity * trail_time, clamped to mx. Tuned from the
	# fixed-fps probe: g 0.04-0.08 gave only 0.03-0.5 deg (invisible); these give ~3 deg cape/hat, ~6-9 deg mohawk,
	# ~9 deg tail base (up to its 14-17 deg clamp on the fast floss/punch swings) and ~3 deg belly.
	if c.who == "jeff":
		cfg = [["hat", 180.0, 17.0, 6.30, 0.09], ["cape.0", 95.0, 10.0, 7.60, 0.18],
			   ["cape.1", 68.0, 8.5, 6.80, 0.23], ["cape.2", 46.0, 7.0, 5.50, 0.28]]
	else:
		cfg = [["mohawk_1", 175.0, 11.0, 8.75, 0.15], ["mohawk_2", 125.0, 9.5, 7.50, 0.19], ["mohawk_3", 85.0, 8.0, 6.40, 0.23],
			   ["tail", 110.0, 10.0, 6.60, 0.20], ["tail_2", 80.0, 8.5, 4.80, 0.24], ["tail_tip", 55.0, 7.0, 3.85, 0.28],
			   ["tail_end", 38.0, 6.0, 3.00, 0.30], ["belly", 150.0, 13.0, 3.75, 0.055]]
	for q in cfg:
		var bi: int = sk.find_bone(String(q[0]))
		if bi < 0: continue
		var pbi: int = sk.get_bone_parent(bi)
		if pbi < 0: continue
		c.spr.append({"bi": bi, "pbi": pbi, "k": float(q[1]), "c": float(q[2]), "g": float(q[3]), "mx": float(q[4]),
					  "x": Vector3.ZERO, "v": Vector3.ZERO, "pq": Quaternion.IDENTITY, "ok": false,
					  "bq": Quaternion.IDENTITY, "bset": false})

func _springs(c: Dictionary, dt: float) -> void:
	if dt <= 0.0 or float(c.get("alpha", 1.0)) < 0.999: return
	var sk: Skeleton3D = c.get("sk")
	if sk == null or not c.has("spr") or (c.spr as Array).is_empty(): return
	if (c.node as Node3D).visible == false: return
	var sdt := minf(dt, 0.034)
	if dt > 0.12:
		for sp in c.spr: sp.ok = false
		return
	# the AnimationPlayers just wrote local poses: refresh skeleton globals before reading the driver's parent pose
	if sk.has_method("force_update_all_bone_transforms"): sk.force_update_all_bone_transforms()
	for sp in c.spr:
		var bi: int = int(sp.bi)
		var tq: Quaternion = sk.get_bone_pose_rotation(bi)   # AP pose this frame, or restored base if AP stopped
		sp.bq = tq; sp.bset = true
		var pg: Basis = sk.get_bone_global_pose(int(sp.pbi)).basis.orthonormalized()
		var pq: Quaternion = pg.get_rotation_quaternion()
		if not bool(sp.ok):
			sp.pq = pq; sp.ok = true; continue
		var dq: Quaternion = pq * (sp.pq as Quaternion).inverse()
		if dq.w < 0.0: dq = -dq
		var ww := clampf(dq.w, -1.0, 1.0)
		var ang := 2.0 * acos(ww)
		if ang > 0.85:                                   # cut / teleport: drop the stored velocity
			sp.pq = pq; sp.x = Vector3.ZERO; sp.v = Vector3.ZERO
			sk.set_bone_pose_rotation(bi, tq)
			if sk.has_method("force_update_all_bone_transforms"): sk.force_update_all_bone_transforms()
			continue
		var av := Vector3(dq.x, dq.y, dq.z)
		var al := av.length()
		var rv := Vector3.ZERO
		if al > 1e-5 and ang > 1e-6: rv = av / al * (ang / sdt)   # parent angular velocity, skeleton space
		sp.pq = pq
		var gb: Basis = pg * Basis(tq)
		var wl: Vector3 = gb.inverse() * rv               # into this bone's local frame
		var acc: Vector3 = -wl * float(sp.g) - (sp.x as Vector3) * float(sp.k) - (sp.v as Vector3) * float(sp.c)
		sp.v = (sp.v as Vector3) + acc * sdt
		sp.x = (sp.x as Vector3) + (sp.v as Vector3) * sdt
		var xv: Vector3 = sp.x
		var xl := xv.length()
		if xl > float(sp.mx):
			sp.x = xv / xl * float(sp.mx); sp.v = (sp.v as Vector3) * 0.5; xv = sp.x; xl = float(sp.mx)
		var oq := Quaternion.IDENTITY
		if xl > 1e-5: oq = Quaternion(xv / xl, xl)
		sk.set_bone_pose_rotation(bi, (tq * oq).normalized())   # always write base * offset (identity included)
		if sk.has_method("force_update_all_bone_transforms"): sk.force_update_all_bone_transforms()

func _play(c: Dictionary, name: String, _blend := 0.2, speed := 1.0) -> void:
	if c.ap == null or not c.ap.has_animation(name): return
	if name in BEAT_LOOPS: speed = (c.ap.get_animation(name).length / (4.0 * BEAT))
	c.ap.play(name, 0.0, speed); _blend_go(c, 10.0)
	if name in BEAT_LOOPS:   # land the loop's beats on the song's
		c.ap.seek(fposmod(t, 4.0 * BEAT) * speed, true)

func _base(c: Dictionary, name: String) -> void:
	var keep: bool = c.base == name and c.shot == "" and c.ap != null and (c.ap as AnimationPlayer).is_playing() and String((c.ap as AnimationPlayer).current_animation) == name
	c.base = name; c.aspd = 1.0
	if c.shot == "" and not keep: _play(c, name)   # keep an already-running loop's phase (in-place run_man -> travelling run_man)

# a one-shot: plays, then returns to the base loop (hold = stay on its last frame)
func _shot(c: Dictionary, name: String, _blend := 0.12, speed := 1.0, from := 0.0, dur := 0.0, hold := false) -> void:
	if c.ap == null or not c.ap.has_animation(name) or c.get("dead_anim", false): return
	if name in BEAT_LOOPS: speed = c.ap.get_animation(name).length / (4.0 * BEAT)     # same beat grid as _play: a step started by _step stays in phase with the base loop
	c.ap.play(name, 0.0, speed); _blend_go(c, 14.0 if name.begins_with("duo_") and not name in STEPS else 10.0)
	if from > 0.0: c.ap.seek(from, true)
	elif name in BEAT_LOOPS: c.ap.seek(fposmod(t, 4.0 * BEAT) * speed, true)
	var ln: float = c.ap.get_animation(name).length
	c.shot = name; c.aspd = 1.0
	c.shot_t0 = t - from / speed
	c.shot_end = t + (dur if dur > 0.0 else (ln - from) / speed)
	c.hold = hold
	if name in ["groin_hit", "self_punch"] or (name == "duo_punch" and is_same(c, J)): c.dead_anim = true

# schedule a dance step: the clip's main accent (STEPS) lands on `beat`; c = J, P or null for both side by side
func _step(beat: float, c, name: String) -> void:
	var sp: float = STEPS[name][0]
	at(beat * BEAT - float(STEPS[name][1]) / sp, func():
		if c == null: _duo(name)
		else: _shot(c, name, 0.12, sp))
# the beat nearest to time tm
func _beat_of(tm: float) -> float: return roundf(tm / BEAT)

func _sing(c: Dictionary, r: int) -> void:
	var k := clip_of(r)
	c.clip = k; c.clip_t0 = clip_t0(r)
	if c.base == "idle": c.sang = true; _base(c, "sing")
	_set_lyric(k, c.clip_t0)
func _set_lyric(k: String, t0: float) -> void:
	lyric = lips[k].text; lyric_words = lips[k].words; lyric_t0 = t0
	lyric_dur = 3.6
	if not lyric_words.is_empty(): lyric_dur = maxf(3.6, float(lyric_words[lyric_words.size() - 1][2]) + 0.15)
	var cf := ThemeDB.fallback_font
	_lyr_w.clear(); _lyr_tot = 0.0
	for wd in lyric_words:
		var ww := cf.get_string_size(String(wd[0]) + " ", HORIZONTAL_ALIGNMENT_LEFT, -1, 13).x
		_lyr_w.append(ww); _lyr_tot += ww

func _move(c: Dictionary, from: Vector2, to: Vector2, t0: float, t1: float, drop := false, z1 := 0.0) -> void:
	c.mv = [from, to, t0, t1]; c.drop = drop; c.mz = [float(c.z), z1]      # v51: every move also ends at depth z1 (0 = the stage's middle line)
	c.mv_anim = ""; c.mv_ctrl = null; c.mv_base = "idle"; c.aspd = 1.0

func _look(c: Dictionary, side: int) -> void:
	c.yaw = 0.3 * side
	var r := t + 1.6
	c.face["look"] = [side, r]

func _face(c: Dictionary, shape: String, w: float, secs: float) -> void:
	c.face[shape] = [w, t + secs]
# a shape key that grows from 0 at g0 to w at g1 and stays until t_end (Jeff's drool and the stain running down his legs)
func _face_grow(c: Dictionary, shape: String, w: float, g0: float, g1: float, t_end: float) -> void:
	c.face[shape] = [w, t_end, g0, g1]
func _blush(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "blush", 1.0, secs); _face(J, "smile", 0.8, secs)
	else: _face(P, "smile", 1.0, secs); _face(P, "derp", 0.4, secs)
func _sad(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "brow_sad", 1.0, secs); _face(J, "frown", 0.8, secs)
	else: _face(P, "frown", 1.0, secs)
func _surprise(c: Dictionary, secs: float) -> void:
	if is_same(c, J): _face(J, "peek", 1.0, secs); _face(J, "brow_up_L", 1.0, secs); _face(J, "brow_up_R", 1.0, secs)
	else: _face(P, "surprised", 1.0, secs)

func _face_update(c: Dictionary) -> void:
	if c.meshes.is_empty(): return
	if c.clip == "" and c.face.is_empty() and not c.get("fa_on", false): return
	var w := {}                       # shape name -> weight, shared by every mesh of the character
	# lips: the clip's frame, interpolated
	if c.clip != "" and lips.has(c.clip):
		var L: Dictionary = lips[c.clip]
		var ft := (t - float(c.clip_t0)) * float(L.fps)
		var fr: Array = L.frames
		if ft >= 0.0 and ft < fr.size() - 1:
			var i := int(ft); var f := ft - i
			var a: Array = fr[i]; var bb: Array = fr[i + 1]
			for s in L.shapes.size():
				w[L.shapes[s]] = lerpf(float(a[s]), float(bb[s]), f)
		elif ft >= fr.size() - 1:
			c.clip = ""
			if c.get("sang", false):
				c.sang = false
				if c.base == "sing": _base(c, "idle")
	# reactions on top
	for k in c.face.keys():
		var v: Array = c.face[k]
		if t > float(v[1]): c.face.erase(k); continue
		if k == "look":
			var nm := "look_right" if int(v[0]) < 0 else "look_left"
			w[nm] = maxf(float(w.get(nm, 0.0)), 0.7)
			continue
		var ww := float(v[0]) * clampf((float(v[1]) - t) / 0.3, 0.0, 1.0)
		if v.size() >= 4: ww *= clampf((t - float(v[2])) / maxf(0.01, float(v[3]) - float(v[2])), 0.0, 1.0)
		w[k] = maxf(float(w.get(k, 0.0)), ww)
	if c.get("ak", false):
		c.fa_on = c.clip != "" or not c.face.is_empty()   # set after the clip-end check above: one last zeroing pass, then idle frames return early
		_ak_apply(c, w); return
	for mi in c.meshes:
		var msh: MeshInstance3D = mi
		for i2 in msh.mesh.get_blend_shape_count():
			msh.set_blend_shape_value(i2, float(w.get(String(msh.mesh.get_blend_shape_name(i2)), 0.0)))

# fading: every surface gets a transparent copy of its material while the fade runs
func _fade(c: Dictionary, a0: float, a1: float, secs: float) -> void:
	c.fade = [a0, a1, t, secs]
func _set_alpha(c: Dictionary, a: float) -> void:
	c.alpha = a
	if not c.has("fnodes"):                       # mesh/surface/material/orig-alpha list, built once
		c.fnodes = []
		for mi in (c.node as Node).find_children("*", "MeshInstance3D", true, false):
			var msh: MeshInstance3D = mi
			if msh.mesh == null: continue
			for s in msh.mesh.get_surface_count():
				var base = msh.get_surface_override_material(s)
				if base == null: base = msh.mesh.surface_get_material(s)
				if base == null or not (base is BaseMaterial3D): continue
				c.fnodes.append([msh, s, base, float((base as BaseMaterial3D).albedo_color.a)])
	for e in c.fnodes:
		var msh: MeshInstance3D = e[0]; var s: int = e[1]; var src: BaseMaterial3D = e[2]; var oa: float = e[3]
		var mt = msh.get_surface_override_material(s)
		if mt == null:
			mt = src.duplicate()
			(mt as BaseMaterial3D).transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
			msh.set_surface_override_material(s, mt)
			c.mats.append([msh, s, oa])
		var col: Color = (mt as BaseMaterial3D).albedo_color
		col.a = a * oa; (mt as BaseMaterial3D).albedo_color = col
func _orig_a(c: Dictionary, msh: MeshInstance3D, s: int) -> float:
	for e in c.mats:
		if e[0] == msh and e[1] == s: return float(e[2])
	return 1.0
func _clear_alpha(c: Dictionary) -> void:
	for e in c.mats: (e[0] as MeshInstance3D).set_surface_override_material(int(e[1]), null)
	c.mats = []

# ---------------------------------------------------------------- abilities
func _call(s: String) -> void:
	call_txt = s; call_t = 1.3
	call_w = ThemeDB.fallback_font.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x

func eye(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(1.84 if is_same(c, J) else 1.523) * U)
func mouth(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(1.7 if is_same(c, J) else 1.413) * U)
func butt(c: Dictionary) -> Vector2:
	return c.pos + Vector2(0, -(0.92 if is_same(c, J) else 0.86) * U)
# where Jeff's seat is now, if the move playing has a track of it (data_boss_moves.json "anus": [x, z] m per frame
# from his origin, build_duet.py duo_shit); else his butt
func anus(c: Dictionary) -> Vector2:
	var tr: Array = moves.get(c.shot, {}).get("anus", []) if c.shot != "" else []
	if tr.is_empty(): return butt(c)
	var f := clampi(int(round((t - float(c.get("shot_t0", t))) * 30.0)), 0, tr.size() - 1)
	return c.pos + Vector2(float(tr[f][0]), -float(tr[f][1])) * U
func core() -> Vector2:
	return m.player + Vector2(0, 4)

func _b(p: Vector2, v: Vector2, kind: String, r := 5.0, col := Color.WHITE, extra := {}) -> void:
	if peace: return
	var d := {"p": p, "v": v, "k": kind, "r": r, "c": col, "life": 12.0, "spin": randf() * TAU, "y0": p.y}
	d.merge(extra)
	bullets.append(d)

# a filled ellipse
func _ell(c: Vector2, rx: float, ry: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for i in 16: pts.append(c + Vector2(cos(TAU * i / 16.0) * rx, sin(TAU * i / 16.0) * ry))
	m.draw_colored_polygon(pts, col)
# TURD (v41, user: "increase the realistic quality of Jeff shitting"): a Bristol type 3-4 log instead of the v40
# soft-serve swirl. One bent spine with a lumpy width profile, tapered ends (the tail end thinner), a dark outline, a
# shaded underside, a lighter top band with a thin moist sheen, a few surface cracks and specks. sd seeds the shape so
# no two match; sq squashes it (impact and settling on the floor); a fades it.
func _turd(p: Vector2, r: float, ang: float, sd := 0.0, sq := 0.0, a := 1.0, ln := 0.0) -> void:
	var g = turd_geo.get(sd)
	if g == null or absf(float(g[0]) - r) > r * 0.02:
		if turd_geo.size() > 128: turd_geo.clear()
		g = _turd_build(sd, r, ln); turd_geo[sd] = g
	m.draw_set_transform(p + m.draw_off, ang, Vector2(1.0 + sq * 1.6, maxf(0.15, 1.0 - sq)))
	m.draw_colored_polygon(g[1], Color(POO[0], a))
	m.draw_colored_polygon(g[2], Color(POO[2], a))
	m.draw_colored_polygon(g[3], Color(POO[1], a))                        # underside in shadow
	m.draw_colored_polygon(g[4], Color(POO[3], a * 0.85))                 # lit top
	var cr: PackedVector2Array = g[5]
	for i in 3: m.draw_line(cr[i * 2], cr[i * 2 + 1], Color(POO[0], a * 0.6), 0.7)   # short surface cracks on the lit top (type 3)
	if (g[6] as PackedVector2Array).size() > 1: m.draw_polyline(g[6], Color(POO_SHEEN, POO_SHEEN.a * a), 1.0)
	var sk: PackedVector2Array = g[7]
	for i in 3: m.draw_circle(sk[i], 0.55, Color(POO[4], a * 0.8))        # undigested specks
	m.draw_set_transform(m.draw_off)

func _turd_build(sd: float, r: float, ln: float) -> Array:
	var L := ln if ln > 0.0 else r * (3.3 + 0.6 * sin(sd * 2.3))
	var W := r * (1.35 + 0.12 * sin(sd * 4.1))
	var n := 14
	var bend := sin(sd * 3.7) * 0.12 * L
	var mid := PackedVector2Array(); var nrm := PackedVector2Array(); var ws := PackedFloat32Array()
	for i in n + 1:
		var s := float(i) / n
		var x := (s - 0.5) * L
		var y := bend * (4.0 * (s - 0.5) * (s - 0.5) - 0.5)
		var dy := bend * 8.0 * (s - 0.5) / L
		var ss := 0.02 + 0.96 * s
		var taper := pow(1.0 - pow(absf(2.0 * ss - 1.0), 2.6), 0.5)   # blunt rounded ends (a capsule, not a bean)
		if s > 0.75: taper *= lerpf(1.0, 0.8, (s - 0.75) / 0.25)        # the tail end a little thinner
		var lump := 1.0 + 0.12 * sin(sd * 11.0 + s * 19.0) + 0.06 * sin(sd * 5.0 + s * 43.0)
		mid.append(Vector2(x, y)); nrm.append(Vector2(-dy, 1.0).normalized()); ws.append(W * 0.5 * taper * lump)
	var out := PackedVector2Array(); var body := PackedVector2Array(); var under := PackedVector2Array(); var band := PackedVector2Array()
	for i in n + 1:
		out.append(mid[i] - nrm[i] * (ws[i] + 1.0)); body.append(mid[i] - nrm[i] * ws[i])
		under.append(mid[i] + nrm[i] * ws[i] * 0.15); band.append(mid[i] - nrm[i] * ws[i] * 0.9)
	for i in range(n, -1, -1):
		out.append(mid[i] + nrm[i] * (ws[i] + 1.0)); body.append(mid[i] + nrm[i] * ws[i])
		under.append(mid[i] + nrm[i] * ws[i]); band.append(mid[i] - nrm[i] * ws[i] * 0.35)
	var cr := PackedVector2Array()
	for i in 3:
		var k := clampi(int(n * (0.28 + 0.2 * i + 0.05 * sin(sd * 7.0 + i))), 1, n - 1)
		var c0 := mid[k] - nrm[k] * ws[k] * 0.98
		cr.append(c0); cr.append(c0 + nrm[k] * ws[k] * (0.3 + 0.12 * sin(sd + i)) + Vector2(0.7 * sin(sd * 3.0 + i), 0))
	var sheen := PackedVector2Array()                                      # the moist sheen along the lit top
	for i in range(int(n * 0.18), int(n * 0.62)): sheen.append(mid[i] - nrm[i] * ws[i] * 0.62)
	var sk := PackedVector2Array()
	for i in 3:
		var k2 := clampi(int(n * (0.3 + 0.2 * i)), 1, n - 1)
		sk.append(mid[k2] + nrm[k2] * ws[k2] * 0.3 * sin(sd * 9.0 + i))
	return [r, out, body, under, band, cr, sheen, sk]
# a noise-edged wet puddle (where a turd landed): irregular rim, darker wet core, a smear streak the way it slid
func _puddle(p: Vector2, rx: float, ry: float, sd: float, dir: float, a: float) -> void:
	var pts := PackedVector2Array()
	for i in 16:
		var th := TAU * i / 16.0
		var k := 1.0 + 0.22 * sin(sd * 5.0 + th * 3.0) + 0.12 * sin(sd * 2.0 + th * 5.0)
		pts.append(p + Vector2(cos(th) * rx * k, sin(th) * ry * k))
	m.draw_colored_polygon(pts, Color(POO[1], a * 0.85))
	m.draw_colored_polygon(PackedVector2Array([p + Vector2(0, -ry * 0.5), p + Vector2(dir * rx * 2.2, -ry * 0.15), p + Vector2(dir * rx * 2.4, ry * 0.1), p + Vector2(0, ry * 0.6)]), Color(POO[1], a * 0.55))
	_ell(p + Vector2(-rx * 0.2, -ry * 0.2), rx * 0.45, ry * 0.3, Color(POO_SHEEN, a * 0.35))

# HEART SHADES (Jeff): two hearts from his heart shades, aimed at the hero, on every word he sings
func _heart_shades(spd := 1.0) -> void:
	if dead_j: return
	var o := eye(J)
	var a := (core() - o).angle()
	for s in [-1, 1]:
		_b(o + Vector2(7 * s, 0), Vector2.from_angle(a + s * 0.12) * 165.0 * spd, "heart", 6.0, Color("ff4fa3"))
# RAINBOW CAPE (Jeff): a fan of six colours swept off his cape toward the hero
func _cape_fan(n: int, spd: float) -> void:
	if dead_j: return
	var o: Vector2 = J.pos + Vector2(0, -0.9 * U)
	var a: float = (core() - o).angle()
	var spread := deg_to_rad(80.0)
	for i in n:
		var u := (float(i) / maxf(1.0, n - 1.0)) - 0.5
		_b(o, Vector2.from_angle(a + u * spread) * spd, "orb", 5.0, RAINBOW[i % RAINBOW.size()])
# STILETTO STOMP (either): a ring from the feet, with one random gap
func _stomp(c: Dictionary, n: int, spd: float) -> void:
	if (is_same(c, J) and dead_j) or (is_same(c, P) and (dead_p or P.alpha < 0.5)): return
	var gap := randi() % n
	var off := randf() * TAU
	for i in n:
		if i == gap or i == (gap + 1) % n: continue
		var a := off + TAU * i / n
		_b(c.pos + Vector2(0, -6), Vector2.from_angle(a) * spd, "orb", 4.5, Color("ffd1f0") if is_same(c, J) else Color("d980ff"))
	_call("STILETTO STOMP" if is_same(c, J) else "STARFISH STOMP")
# STAR SPIN (Patrick): spiral arms of stars from his head while he sings
func _star_spin(until: float, arms: int) -> void:
	var st := {"a": randf() * TAU, "arms": arms}
	_call("STAR SPIN")
	emit.append({"t1": until, "every": 0.105 * 2.0, "next": t, "fn": _star_tick.bind(st)})
func _star_tick(st: Dictionary) -> void:
	if dead_p or P.alpha < 0.9: return
	st.a += 0.42
	for k in int(st.arms):
		var a: float = float(st.a) + TAU * k / float(st.arms)
		_b(eye(P), Vector2.from_angle(a) * (95.0 if not finale else 110.0), "star", 5.5, Color("ffe066"))
# TAPE TRAP (Patrick): clear strips drift down; touching one glues the hero (slow, no damage)
func _tape(n: int) -> void:
	if dead_p or P.alpha < 0.5: return
	var R: float = m._right()
	for i in n:
		var x := randf_range(60.0, R - 60.0)
		_b(Vector2(x, FOOT_Y - 10 - randf() * 30.0), Vector2(randf_range(-12, 12), randf_range(48, 64)), "tape", 18.0, Color(0.85, 0.95, 1.0, 0.55), {"ang": randf_range(-0.4, 0.4)})
	_call("TAPE TRAP")
# DROOL RAIN (Jeff, daydreaming on "I suck on dick all day"): drops off his lip, falling under gravity
func _jdrool(until: float, every: float) -> void:
	emit.append({"t1": until, "every": every, "next": t, "fn": _jdrool_tick})
func _jdrool_tick() -> void:
	if dead_j: return
	for k in 2:
		_b(mouth(J) + Vector2(3, 4), Vector2(randf_range(-110, 110), randf_range(-60, 10)), "drop", 4.5, Color("d8f4ff"), {"g": 160.0})
# Jeff lets go (E1 "shit"): the fart and the plop, and the first TURD DROP
func _poop(big: bool) -> void:
	if dead_j: return
	m.snd.sfx("fart", 1.0); m.snd.sfx("plop", 0.9); m.snd.sfx("moan", 1.0)   # one strained moan per push (was retriggered by every _turds call)
	_turds(4 if big else 2)
# TURD DROP (Jeff): turds tumble out of his shorts and fall under gravity; they splat at the bottom
func _turds(n: int) -> void:
	if dead_j or peace: return
	if J.shot == "duo_shit":                                     # v39: bent over, they come out of his seat one after another
		for i in n: at_now(0.09 * i, _turd_out)
		_seat_drip(4)
		return
	if FP:                                                       # v47: they fall on the stage
		for i in n: _drop3(_fp_stage(butt(J), float(J.z)) + Vector3(randf_range(-0.1, 0.1), 0, 0.1), Vector3(randf_range(-1.2, 1.2), randf_range(0.3, 1.0), randf_range(-0.2, 0.5)))
		return
	var o := butt(J)
	for i in n:
		_b(o + Vector2(randf_range(-6, 6), 0), Vector2(randf_range(-95, 95), randf_range(-70, -20)), "turd", 6.0, BROWN, {"g": 170.0 * (1.1 if finale else 1.0), "sd": randf() * 100.0})
func _turd_out() -> void:
	if dead_j or peace: return
	if FP:                                                       # v47: onto the stage, a little toward the front
		_drop3(_anus3(), Vector3(randf_range(0.2, 0.8), randf_range(-0.3, 0.1), randf_range(-0.15, 0.35))); return
	# v41: a log slides out tail-last, pointing back along its exit, and tumbles slowly (spin) as it drops
	_b(anus(J), Vector2(randf_range(8, 40), randf_range(0, 25)), "turd", 6.0, BROWN, {"g": 170.0 * (1.1 if finale else 1.0), "sd": randf() * 100.0, "spin": randf_range(-0.3, 0.3)})
# v41: wet drips run off the seat of his shorts (harmless sparks; they land and bead on the floor)
func _seat_drip(n: int) -> void:
	if FP:
		for i in n: props.append({"k": "drip", "w": _anus3() + Vector3(randf_range(-0.05, 0.05), 0, 0), "v": Vector3(randf_range(-0.1, 0.25), randf_range(-0.5, 0.0), randf_range(-0.1, 0.1)), "life": randf_range(1.2, 1.8), "age": 0.0, "r": randf_range(0.012, 0.02), "c": POO[1]})
		return
	for i in n:
		sparks.append({"p": anus(J) + Vector2(randf_range(-5, 5), randf_range(0, 4)), "v": Vector2(randf_range(-8, 14), randf_range(5, 30)),
			"life": randf_range(1.2, 1.8), "k": "drip", "c": POO[1], "g": 240.0, "floor": m.FH - 9.0, "r": randf_range(1.0, 1.8)})
# STINK CLOUD (Jeff): slow green clouds puffing out either side of his stained seat (not over it, so the stain shows),
# drifting after the hero
func _stink(n: int) -> void:
	if dead_j or peace: return
	for i in n:
		var side := -1.0 if i % 2 == 0 else 1.0
		var o := anus(J) + Vector2(side * randf_range(16.0, 20.0), randf_range(-6.0, 2.0))
		var a := (core() - o).angle() + randf_range(-0.5, 0.5)
		_b(o, Vector2.from_angle(a) * randf_range(38.0, 52.0) * (1.15 if finale else 1.0), "stink", 11.0, Color(0.55, 0.75, 0.2, 0.55), {"home": 1.2})
# BLOWN KISS (either): a big slow heart that homes on the hero; shoot it 6 times to pop it
func _kiss(c: Dictionary) -> void:
	var o := mouth(c)
	_b(o, (core() - o).normalized() * 70.0, "kiss", 12.0, Color("ff2e88"), {"hp": 6.0, "home": 2.6, "dmg": KISS_DMG})
	_hearts_at(c, 3)
# BOOTY SLAP (duet, on the paired spank's touch): a ring of hearts bursts from the spanked butt
func _booty(on: Dictionary, at_p := Vector2(-1e9, -1e9)) -> void:
	if peace or dead_j or dead_p: return
	var slap := at_p.x > -1e8                # v48: from _slap_fx, at the palm (it plays the slap sound itself)
	_blush(on, 2.0); _hearts_at(on, 4)
	if not slap: m.snd.sfx("hit", 0.9)
	# v41 (W279): the ring waits 0.12 s, so the hand landing on the cheek shows before the hearts cover the contact
	# (v48: 0.5 s after a slap, once the jolt has shown)
	at_now(0.5 if slap else 0.12, func():
		if peace or dead_j or dead_p: return
		var o := at_p if slap else butt(on)
		var n := 22 if finale else 18
		var off := randf() * TAU
		for i in n:
			_b(o, Vector2.from_angle(off + TAU * i / n) * (115.0 if finale else 100.0), "heart", 5.5, RAINBOW[i % RAINBOW.size()]))
func _slap_fx(hitter: Dictionary, on: Dictionary) -> void:
	if peace or dead_j or dead_p: return
	var hips := _bone_w(on, "hips")
	var w := _palm(hitter, "L")
	var wr := _palm(hitter, "R")
	if wr.distance_to(hips) < w.distance_to(hips): w = wr                   # the hand that is on him
	m.snd.sfx("slap", 1.0); m.shake = maxf(m.shake, 0.18)
	hs_end = t + HS_T
	slaps.append({"w": w, "t0": t, "word": SLAP_WORDS[randi() % SLAP_WORDS.size()], "rot": randf() * TAU})
	_booty(on, _field_of(w)); _jiggle_hit(on, w)
func _skel(c: Dictionary):
	if not c.has("sk3"):
		var a: Array = (c.node as Node).find_children("*", "Skeleton3D", true, false)
		c.sk3 = a[0] if a.size() > 0 else null
	return c.sk3
# a point carried by a bone (bone space, metres before BOSS_S), in the world
func _bone_w(c: Dictionary, b: String, off := Vector3.ZERO) -> Vector3:
	var sk = _skel(c)
	if sk == null: return (c.node as Node3D).global_position
	if not c.has("bi"): c.bi = {}
	var bi: int = int(c.bi.get(b, -2))
	if bi == -2:
		bi = (sk as Skeleton3D).find_bone(b); c.bi[b] = bi
	if bi < 0: return (c.node as Node3D).global_position
	return (sk as Skeleton3D).global_transform * ((sk as Skeleton3D).get_bone_global_pose(bi) * off)
func _palm(c: Dictionary, side: String) -> Vector3:
	return _bone_w(c, "hand." + side, Vector3(0, 0.06, 0))
# world -> the field point on the stage plane (_fp_stage inverted)
func _field_of(w: Vector3) -> Vector2:
	return Vector2(_cx + w.x / BOSS_S * U, FOOT_Y - (w.y - DECK) / BOSS_S * U)
func _slap_draw() -> void:
	var f := ThemeDB.fallback_font
	for tr in trails:                                    # the swing: the palm's last 0.22 s as a tapering white smear
		var pts: Array = tr.pts
		if pts.size() < 2: continue
		var dl := 0.0; var dr := 0.0
		for i in range(1, pts.size()):
			dl += (pts[i][1] - pts[i - 1][1]).length(); dr += (pts[i][2] - pts[i - 1][2]).length()
		var hi := 1 if dl > dr else 2                    # the hand that swung
		var fade := clampf(1.0 - (t - float(tr.th)) / 0.3, 0.0, 1.0)
		for i in range(1, pts.size()):
			var age := t - float(pts[i][0])
			if age > 0.22 or age < 0.05: continue           # stops short of the hand, so the hand itself shows
			var a := _pj(pts[i - 1][hi]); var b := _pj(pts[i][hi])
			if a.z <= 0.0 or b.z <= 0.0: continue
			var u := 1.0 - age / 0.22
			var wpx := (0.02 + 0.05 * u) * BOSS_S * U * b.z
			m.draw_line(Vector2(a.x, a.y), Vector2(b.x, b.y), Color(1, 1, 1, 0.55 * u * fade), wpx)
	# v48 (user: "Hides the animations. Bad"): nothing is drawn over the hand and the cheek. Only lines and a ring OUTSIDE
	# a clear radius round the contact (CLEAR m), and the word above it
	for sl in slaps:
		var age := t - float(sl.t0)
		var q := _pj(sl.w)
		if q.z <= 0.0: continue
		var p := Vector2(q.x, q.y); var pm := U * q.z * BOSS_S             # px per (unscaled) metre at the cheek
		var c0 := SLAP_CLEAR * pm
		if age < 0.3:                                                      # speed lines, bursting out from the clear zone
			var u := age / 0.3
			for i in 12:
				var d := Vector2.from_angle(float(sl.rot) + TAU * (i + 0.5) / 12.0)
				var r0 := c0 + lerpf(0.0, 0.25, u) * pm
				m.draw_line(p + d * r0, p + d * (r0 + lerpf(0.22, 0.05, u) * pm), Color(1, 1, 1, 1.0 - u), 2.0)
		if age < 0.4:                                                      # shock ring, from the clear zone outward
			var u := age / 0.4
			m.draw_arc(p, c0 + lerpf(0.0, 0.5, u) * pm, 0.0, TAU, 40, Color(1, 0.8, 0.95, 0.9 * (1.0 - u)), 2.5 * (1.0 - u) + 0.5)
		if age < 0.9:                                                      # the word, under the ring (above it ran off the top)
			var fs := int(22.0 * (1.0 + 0.5 * exp(-age * 18.0)))
			var txt: String = sl.word
			var tw := f.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
			var tp := p + Vector2(-tw * 0.5, c0 + 0.55 * pm + fs * 0.8 + 10.0 * age)
			var a := clampf((1.0 - age / 0.9) * 3.0, 0.0, 1.0)
			m.draw_string_outline(f, tp, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 6, Color(0.35, 0.0, 0.15, a))
			m.draw_string(f, tp, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1, 0.95, 0.4, a))
# HIP BUMP (duet): a smaller ring of hearts from between their hips on each bump
func _bump_ring() -> void:
	if peace or dead_j or dead_p: return
	var o: Vector2 = (J.pos + P.pos) * 0.5 + Vector2(0, -0.9 * U)
	at_now(0.12, func():                                     # v41 (W279): the hips meet before the hearts cover them
		if peace or dead_j or dead_p: return
		var n := 12 if finale else 10
		var off := randf() * TAU
		for i in n:
			_b(o, Vector2.from_angle(off + TAU * i / n) * (105.0 if finale else 92.0), "heart", 5.0, RAINBOW[(i + 2) % RAINBOW.size()])
		_hearts(o, 3))
# limp hearts (D0): hearts that fall out of his shades and drop
func _limp_hearts(n: int) -> void:
	for i in n:
		_b(eye(J), Vector2(randf_range(-120, 120), randf_range(-70, -20)), "heart", 5.5, Color("ff8fc8"), {"g": 140.0})
# tears (D4): a curtain of tear drops across the screen with gaps
func _tears(secs: float) -> void:
	emit.append({"t1": t + secs, "every": 0.21, "next": t, "fn": _tear_tick})
	_call("TEAR RAIN")
func _tear_tick() -> void:
	var R: float = m._right()
	var gap := randf_range(80.0, R - 80.0)
	for i in 9:
		var x := R * (float(i) + randf()) / 9.0
		if absf(x - gap) < 50.0: continue
		_b(Vector2(x, -10), Vector2(0, 120 + randf() * 30.0), "drop", 4.0, Color("7fd0ff"))
func _clear_bullets() -> void:
	peace = true
	for bl in bullets: _hearts(bl.p, 1)
	bullets.clear(); emit.clear()
	props = props.filter(func(o): return o.k != "toss" and o.k != "held" and o.k != "shirt")
	can.on = false
	if hall and not hall.hop.is_empty():                        # fans hopping for a cleared shirt sit back down
		for i in hall.hop.keys(): hall.set_hop(i, false)

func at_now(delay: float, fn: Callable) -> void:
	tl.insert(tl_i, [t + delay, fn])
	# keep order: the new event sits before later ones (>= so a zero-delay insert goes after the event firing now)
	var i := tl_i
	while i + 1 < tl.size() and tl[i][0] >= tl[i + 1][0]:
		var tmp = tl[i]; tl[i] = tl[i + 1]; tl[i + 1] = tmp; i += 1

func _hearts_at(c: Dictionary, n: int) -> void:
	_hearts(c.pos + Vector2(0, -(c.h + 0.1) * U), n)
func _hearts(p: Vector2, n: int) -> void:
	for i in n:
		sparks.append({"p": p + Vector2(randf_range(-14, 14), 0), "v": Vector2(randf_range(-20, 20), randf_range(-60, -30)), "life": 1.2, "k": "heart", "c": Color("ff5fae")})
func _stars_burst(p: Vector2) -> void:
	for i in 16:
		sparks.append({"p": p, "v": Vector2.from_angle(TAU * i / 16.0) * randf_range(60, 120), "life": 0.8, "k": "star", "c": Color("fff36b")})

# ---------------------------------------------------------------- the hero, bullets, damage
func _hero(dt: float) -> void:
	var R: float = m._right()
	var k := 1.0 - pow(0.00001 if stuck <= 0.0 else 0.2, dt)
	m.player = m.player.lerp(m.target, k)
	m.player = m.player.clamp(Vector2(24, HERO_TOP), Vector2(R - 24, m.FH - 16))
	stuck = maxf(0.0, stuck - dt)
	inv = maxf(0.0, inv - dt)
	m.hp = minf(m.hp + float(m.deck.st.regen) * dt, float(m.deck.st.max_hp))
	m.deck.tick_shield(dt)
	# the hero does not shoot in the boss fight (user: "stop shooting"); the dodge is the game

func _bullets(dt: float) -> void:
	var R: float = m._right()
	var c := core()
	for s in m.shots:
		s.p += s.v * dt
		for bl in bullets:
			if bl.k == "kiss" and s.p.distance_to(bl.p) < bl.r + 4.0:
				bl.hp -= float(s.get("d", 1.0)); s.p.y = -9999
				if bl.hp <= 0.0: bl.life = 0.0; _hearts(bl.p, 5); m.score += 5
		for cc in [J, P]:
			if is_same(cc, P) and (P.alpha < 0.6 or dead_p): continue
			if is_same(cc, J) and dead_j: continue
			var hb := Rect2(cc.pos.x - 22.0, cc.pos.y - cc.h * U * 0.95, 44.0, cc.h * U * 0.95)
			if hb.has_point(s.p):
				var d: float = float(s.get("d", 1.0))
				if randf() < float(m.deck.st.crit): d *= 2.0
				if is_same(cc, J): dmg_j += d
				else: dmg_p += d
				m.score += 1
				sparks.append({"p": s.p, "v": Vector2(randf_range(-40, 40), randf_range(20, 60)), "life": 0.25, "k": "spark", "c": Color("fff7c2")})
				s.p.y = -9999
				m.snd.sfx("hit", 0.5)
				break
	m.shots = m.shots.filter(func(s): return s.p.y > -40.0)
	for bl in bullets:
		bl.life -= dt
		if bl.has("home") and bl.home > 0.0:
			bl.home -= dt
			var want: Vector2 = (c - bl.p).normalized() * bl.v.length()
			bl.v = bl.v.lerp(want, minf(1.0, dt * 1.8))
		if bl.has("g"): bl.v.y += float(bl.g) * dt
		bl.p += bl.v * dt
		bl.spin += dt * 3.0
		if bl.k == "turd" and bl.p.y > m.FH - 12.0:
			# v41: soft body, no bounce. It flattens and stays on the floor a few seconds (squash settles), a noise-edged
			# puddle and smear spread under it the way it was moving, and wet chunks and droplets spatter and bead
			bl.life = 0.0; m.snd.sfx("splat", 0.45)
			var fy: float = m.FH - 9.0
			var dir := signf(bl.v.x) if absf(bl.v.x) > 1.0 else 1.0
			var sd: float = float(bl.get("sd", 0.0))
			sparks.append({"p": Vector2(bl.p.x, fy), "v": Vector2.ZERO, "life": 3.6, "k": "splat", "c": POO[1], "sd": sd, "dir": -dir})
			sparks.append({"p": Vector2(bl.p.x + dir * 2.0, fy - 2.0), "v": Vector2.ZERO, "life": 3.6, "k": "log", "c": POO[2], "sd": sd,
				"ang": randf_range(-0.12, 0.12) + (PI if dir < 0.0 else 0.0), "age": 0.0})
			for k in 4: sparks.append({"p": bl.p, "v": Vector2(randf_range(-70, 70), randf_range(-90, -30)), "life": 2.2, "k": "chunk", "c": POO[randi() % 3 + 1], "g": 420.0, "floor": fy, "r": randf_range(1.2, 2.2), "sd": randf() * 9.0})
			for k in 6: sparks.append({"p": bl.p, "v": Vector2(randf_range(-110, 110), randf_range(-120, -40)), "life": 1.4, "k": "drip", "c": POO[1], "g": 480.0, "floor": fy, "r": randf_range(0.6, 1.1)})
			continue
		if bl.k == "tape":
			var lp: Vector2 = (c - bl.p).rotated(-float(bl.ang))
			if absf(lp.x) < bl.r + HERO_R and absf(lp.y) < 5.0 + HERO_R:
				if stuck <= 0.0: _call("STUCK!")
				stuck = 1.4; bl.life = 0.0
			continue
		if inv <= 0.0 and bl.p.distance_to(c) < bl.r * 0.8 + HERO_R:
			bl.life = 0.0
			hit_log.append([snappedf(t, 0.01), bl.k])
			_hurt(float(bl.get("dmg", DMG)))
	bullets = bullets.filter(func(bl): return bl.life > 0.0 and bl.p.x > -40.0 and bl.p.x < R + 40.0 and bl.p.y < m.FH + 40.0 and bl.p.y > -120.0)

func _hurt(d: float) -> void:
	if int(m.deck.st.shield) > 0:
		m.deck.st.shield -= 1; inv = IFRAMES; return
	m.hp -= d; inv = IFRAMES; hits_taken += 1; dmg_taken += d
	if has_meta("god"): m.hp = maxf(m.hp, 1.0)   # test harness: count the hits, never die
	if m.hero3d: m.hero3d.react("pain", 0.6); m.hero3d.arm_kick("flinch", 0.5)

# the bars: your hits drain them, but never past a floor that follows the song (they cannot really be hurt)
func _bars() -> void:
	var fj := 0.05 + 0.95 * pow(clampf(1.0 - t / 80.0, 0.0, 1.0), 1.15)
	var fp := 0.05 + 0.95 * pow(clampf(1.0 - (t - 8.4) / 72.0, 0.0, 1.0), 1.15)
	var tj := 0.0 if dead_j else maxf(1.0 - dmg_j / HP_J, fj)
	var tp := 0.0 if dead_p else maxf(1.0 - dmg_p / HP_P, fp)
	bar_j = lerpf(bar_j, tj, 0.08)
	bar_p = lerpf(bar_p, tp, 0.08)

# ---------------------------------------------------------------- drawing (main.gd calls these)
func draw_bg(R: float) -> void:
	if FP:                                     # the 16:9 3D field covers only the top FH units; fill taller viewports with the hall's bg
		var hh: float = m._vis_h()
		if hh > m.FH: m.draw_rect(Rect2(0, 0, R, hh), Color("07030b"))
		return
	var h: float = m._vis_h()
	# a still disco stage in the sky: no scrolling during the fight
	for i in int(ceil(h / 10.0)):
		var u := clampf(i / 35.0, 0.0, 1.0)
		m.draw_rect(Rect2(0, i * 10, R, 10), Color("2a0f3d").lerp(Color("7a2a6e"), u))
	for k in 40:
		var sx := fmod(k * 97.3, R); var sy := fmod(k * 53.1, m.FH - 40.0)
		var tw := 0.4 + 0.6 * absf(sin(t * 2.0 + k))
		m.draw_circle(Vector2(sx, sy), 1.2, Color(1, 1, 1, 0.5 * tw))
	for k in 3:   # spotlights sweeping on the beat
		var a := sin(t * 0.9 + k * 2.1) * 0.35
		var top := Vector2(R * (0.2 + 0.3 * k), -10)
		var bot := Vector2(R * 0.5 + tan(a) * 260.0, FOOT_Y + 6)
		var cols: Array = [Color(1, 0.3, 0.7, 0.10), Color(0.5, 0.4, 1, 0.10), Color(1, 0.9, 0.3, 0.08)]
		var col: Color = cols[k]
		m.draw_colored_polygon(PackedVector2Array([top, bot + Vector2(-55, 0), bot + Vector2(55, 0)]), col)
	# the neon stage the bosses stand on
	var x0 := R * 0.5 - 230.0; var x1 := R * 0.5 + 230.0
	m.draw_colored_polygon(PackedVector2Array([Vector2(x0, FOOT_Y), Vector2(x1, FOOT_Y), Vector2(x1 - 30, FOOT_Y + 16), Vector2(x0 + 30, FOOT_Y + 16)]), Color("3b1550"))
	var pulse := 0.6 + 0.4 * absf(sin(t * PI / BEAT))
	m.draw_line(Vector2(x0, FOOT_Y), Vector2(x1, FOOT_Y), Color(1, 0.35, 0.8, pulse), 2.5)
	m.draw_line(Vector2(x0 + 30, FOOT_Y + 16), Vector2(x1 - 30, FOOT_Y + 16), Color(0.6, 0.5, 1, 0.6), 1.5)

func draw_field(R: float) -> void:
	if FP: _fp_field(R); return
	m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, m.FH), false)
	_props_draw(true)
	for s in sparks:
		var a := clampf(s.life * 2.0, 0.0, 1.0)
		if s.k == "heart": _heart(s.p, 5.0, Color(s.c, a))
		elif s.k == "star": _star(s.p, 5.0, s.life * 6.0, Color(s.c, a))
		elif s.k == "splat":                     # v41: the puddle and smear under a landed turd (spreads, then fades)
			var fa := clampf(s.life / 0.6, 0.0, 1.0)
			var grow := 1.0 - exp(-(3.6 - s.life) * 6.0)
			_puddle(s.p, 6.0 + 5.0 * grow, 1.6 + 1.0 * grow, float(s.sd), float(s.dir), fa)
		elif s.k == "log":                       # v41: the landed turd, squashed on impact and settling soft
			var fa := clampf(s.life / 0.6, 0.0, 1.0)
			var sq := 0.22 + 0.3 * exp(-float(s.age) * 9.0) * cos(float(s.age) * 26.0)
			_turd(s.p, 6.0, float(s.ang), float(s.sd), sq, fa)
		elif s.k == "chunk":                     # v41: a lumpy wet chunk
			var fa := clampf(s.life / 0.5, 0.0, 1.0)
			var r: float = s.r
			m.draw_circle(s.p, r + 0.6, Color(POO[0], fa))
			m.draw_circle(s.p, r, Color(s.c, fa)); m.draw_circle(s.p + Vector2(r * 0.6, r * 0.2).rotated(float(s.sd)), r * 0.7, Color(s.c, fa))
			m.draw_circle(s.p + Vector2(-r * 0.3, -r * 0.35), r * 0.3, Color(POO_SHEEN, POO_SHEEN.a * fa))
		elif s.k == "drip":                      # v41: a droplet, stretched while falling, beaded once landed
			var fa := clampf(s.life / 0.5, 0.0, 1.0)
			var r: float = s.r
			var st := clampf(s.v.length() / 160.0, 0.0, 1.5)
			_ell(s.p, r * (1.0 - 0.25 * st), r * (1.0 + st), Color(s.c, fa))
			m.draw_circle(s.p + Vector2(-r * 0.3, -r * 0.3), r * 0.35, Color(POO_SHEEN, POO_SHEEN.a * fa))
		else: m.draw_circle(s.p, 2.0, Color(s.c, a))
	for s in m.shots: m.draw_rect(Rect2(s.p - Vector2(2, 8), Vector2(4, 16)), Color(1, 0.9, 0.3))
	for bl in bullets:
		match bl.k:
			"heart": _heart(bl.p, bl.r, bl.c)
			"kiss":
				_heart(bl.p, bl.r + 2.0 + sin(t * 10.0), Color(1, 1, 1, 0.8)); _heart(bl.p, bl.r, bl.c)
			"star": _star(bl.p, bl.r + 1.0, bl.spin, bl.c)
			"turd":
				m.draw_circle(bl.p, bl.r * 1.6, Color(1, 0.85, 0.5, 0.22))
				_turd(bl.p, bl.r, float(bl.spin) * 0.7, float(bl.get("sd", 0.0)), 0.0, 1.0)   # tumbling end over end
			"stink":
				for k in 3:
					var o2: Vector2 = Vector2.from_angle(float(bl.spin) + TAU * k / 3.0) * float(bl.r) * 0.45
					m.draw_circle(bl.p + o2, bl.r * 0.75, Color(0.5, 0.72, 0.18, 0.42))
				m.draw_circle(bl.p, bl.r * 0.5, Color(0.72, 0.88, 0.3, 0.6))
			"tape":
				var xf := Transform2D(float(bl.ang), bl.p + m.draw_off)
				m.draw_set_transform_matrix(xf)
				m.draw_rect(Rect2(-bl.r, -5, bl.r * 2.0, 10), bl.c)
				m.draw_rect(Rect2(-bl.r, -5, bl.r * 2.0, 10), Color(1, 1, 1, 0.8), false, 1.0)
				m.draw_set_transform(m.draw_off)
			_:
				m.draw_circle(bl.p, bl.r + 1.5, Color(bl.c, 0.35)); m.draw_circle(bl.p, bl.r, bl.c); m.draw_circle(bl.p, bl.r * 0.45, Color(1, 1, 1, 0.9))
	var blink := inv > 0.0 and int(t * 20.0) % 2 == 0
	if not blink:
		m.hero3d.back = true          # facing away from the camera for the boss fight
		m._hero(m.player, m.t)
		m.hero3d.back = false
	if stuck > 0.0: m.draw_rect(Rect2(m.player - Vector2(26, 6), Vector2(52, 12)), Color(0.85, 0.95, 1.0, 0.45))

# one seven-segment LED digit (ghost segments faint, lit ones with a soft glow): the anthem's countdown, same look
func _seg7(cv: CanvasItem, cx: float, cy: float, h: float, digit: int, col: Color) -> void:
	var w := h * 0.56; var th := h * 0.14
	var lit := {0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgecd", 7: "abc", 8: "abcdefg", 9: "abcdfg"}
	var on: String = lit[digit]
	var l := cx - w * 0.5; var r := cx + w * 0.5; var tp := cy - h * 0.5; var bt := cy + h * 0.5; var md := cy
	var defs := {
		"a": Rect2(l + th * 1.1, tp, w - 2.2 * th, th), "g": Rect2(l + th * 1.1, md - th * 0.5, w - 2.2 * th, th),
		"d": Rect2(l + th * 1.1, bt - th, w - 2.2 * th, th),
		"f": Rect2(l, tp + th, th, h * 0.5 - th * 1.6), "b": Rect2(r - th, tp + th, th, h * 0.5 - th * 1.6),
		"e": Rect2(l, md + th * 0.6, th, h * 0.5 - th * 1.6), "c": Rect2(r - th, md + th * 0.6, th, h * 0.5 - th * 1.6)}
	for key in "abcdefg":
		var rc: Rect2 = defs[key]
		if on.contains(key):
			cv.draw_rect(Rect2(rc.position - Vector2(2.0, 2.0), rc.size + Vector2(4.0, 4.0)), Color(col.r, col.g, col.b, 0.22))
			cv.draw_rect(rc, col)
		else:
			cv.draw_rect(rc, Color(col.r, col.g, col.b, 0.08))
func _clock(cv: CanvasItem, cx: float, cy: float, h: float, rem: int, tl: float) -> void:
	var dw := h * 0.56; var gap := 10.0; var cwid := 14.0
	var x := cx - (dw * 3.0 + cwid + gap * 3.0) * 0.5
	var col := Color(1.0, 0.26, 0.18)
	for chr in "0:%02d" % rem:
		if chr == ":":
			var ca := 1.0 if fposmod(tl, 1.0) < 0.55 else 0.25
			var s2 := h * 0.115
			cv.draw_rect(Rect2(x + cwid * 0.5 - s2 * 0.5, cy - h * 0.22 - s2 * 0.5, s2, s2), Color(col.r, col.g, col.b, ca))
			cv.draw_rect(Rect2(x + cwid * 0.5 - s2 * 0.5, cy + h * 0.22 - s2 * 0.5, s2, s2), Color(col.r, col.g, col.b, ca))
			x += cwid + gap
		else:
			_seg7(cv, x + dw * 0.5, cy, h, int(chr), col)
			x += dw + gap

func draw_hud(R: float) -> void:
	var f := ThemeDB.fallback_font
	# no boss health bars (user: "Get rid of their health bars")
	if call_t > 0.0:
		var a := clampf(call_t, 0.0, 1.0)
		# under the stage line, between the bosses' feet and the hero's zone: at y 70 it sat across their faces (Wren v37)
		var tw := call_w
		var cy := FOOT_Y + 26.0
		if FP: cy = clampf(_pj(Vector3(0, DECK - 1.2, EDGE)).y + 6.0, 36.0, m.FH - 48.0)   # v47: on the stage's front; stays on screen when he looks up/sideways
		m.draw_string(f, Vector2(R * 0.5 - tw * 0.5 + 2, cy + 2), call_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color(0, 0, 0, a * 0.6))
		m.draw_string(f, Vector2(R * 0.5 - tw * 0.5, cy), call_txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color(1, 0.85, 0.3, a))
	# the line being sung, word by word, at the foot of the screen
	if lyric != "" and t - lyric_t0 < lyric_dur:
		var x := R * 0.5 - _lyr_tot * 0.5
		for i in lyric_words.size():
			var on := t - lyric_t0 >= float(lyric_words[i][1])
			m.draw_string(f, Vector2(x, m.FH - 10), String(lyric_words[i][0]), HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("ffd32a") if on else Color(1, 1, 1, 0.45))
			x += float(_lyr_w[i]) if i < _lyr_w.size() else 0.0

func _heart(p: Vector2, r: float, col: Color) -> void:
	if _heart_tex == null: _heart_tex = _heart_make()
	m.draw_texture_rect(_heart_tex, Rect2(p.x - r * 1.05, p.y - r * 0.75, r * 2.1, r * 1.8), false, col)

# the same silhouette as the old 2 circles + triangle, rasterised once (white + alpha, tinted by modulate)
func _heart_make() -> Texture2D:
	var n := 48
	var img := Image.create_empty(n, n, true, Image.FORMAT_RGBA8)
	for y in n:
		for x in n:
			var cov := 0.0
			for sy in 2:
				for sx in 2:
					var q := Vector2(lerpf(-1.05, 1.05, (x + (sx + 0.5) * 0.5) / n), lerpf(-0.75, 1.05, (y + (sy + 0.5) * 0.5) / n))
					var inside := q.distance_to(Vector2(-0.5, -0.2)) <= 0.55 or q.distance_to(Vector2(0.5, -0.2)) <= 0.55 or (q.y >= 0.0 and absf(q.x) <= 1.0 - q.y / 1.05)
					if inside: cov += 0.25
			img.set_pixel(x, y, Color(1, 1, 1, cov))
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)
func _star(p: Vector2, r: float, rot: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for i in 10:
		var rr := r if i % 2 == 0 else r * 0.45
		pts.append(p + Vector2.from_angle(rot + TAU * i / 10.0) * rr)
	m.draw_colored_polygon(pts, col)

# ---------------------------------------------------------------- v43 first person
func _fp_stage(p: Vector2, z := 0.0) -> Vector3:
	return Vector3((p.x - _cx) / U * BOSS_S, DECK + (FOOT_Y - p.y) / U * BOSS_S, z)
func _fp_plane(p: Vector2) -> Vector3:
	return Vector3((p.x - m._right() * 0.5) * KH, EYE + plane_up + (FP_YC - p.y) * KH - _hov(), EYE_Z - fp_back)
# v49: the stage hovers; the hero's seat (the room, his camera and plane) moves by -hover instead (boss_hall.gd)
func _hov() -> float:
	return hall.hover if hall else 0.0
# a point on the hero's plane -> field
func _plane_field(w: Vector3) -> Vector2:
	return Vector2(_cx + w.x / KH, FP_YC - (w.y + _hov() - EYE - plane_up) / KH)
# how far a bullet has come from the stage plane (0) to the hero's (1): by its drop from its spawn height to the hero's
func _fp_s(p: Vector2, y0: float) -> float:
	if p.y <= y0: return 0.0
	return clampf((p.y - y0) / maxf(1.0, maxf(m.player.y, HERO_TOP) - y0), 0.0, 1.0)
func _fp_w(p: Vector2, s: float) -> Vector3:
	return _fp_stage(p).lerp(_fp_plane(p), s)
func _fp_cam() -> void:
	var e := _fp_plane(core()) + Vector3(0, -plane_up, fp_back)
	var d := Vector3(e.x * 0.35, EYE - _hov() + EYE_Z * tan(deg_to_rad(LOOK_UP)), 0.0) - e
	var hz := Vector2(d.x, d.z).length()
	var pt := atan2(d.y, hz) + deg_to_rad(look)                        # v48: the look-up on top of the stage tilt
	var dir := Vector3(d.x / hz * cos(pt), sin(pt), d.z / hz * cos(pt)).rotated(Vector3.UP, deg_to_rad(look_yaw))   # v50: sideways look
	if cam.is_inside_tree(): cam.look_at_from_position(e, e + dir * 10.0, Vector3.UP)
	else: cam.position = e
	_cpos = cam.position; _cfw = -cam.transform.basis.z

# v55 (user: "Timer should be attached to the screen. It should read The Jeff and Patrick gay show with the timer underneath it"):
# the big screen shows this card (a 2D layer in the close-up viewport, over the transparent picture) through the countdown
class ScreenCard extends Node2D:
	var b
	func _draw() -> void:
		if b != null: b._draw_card(self)
var card: ScreenCard
var card_a := 0.0
func _draw_card(cv: CanvasItem) -> void:
	var f := ThemeDB.fallback_font
	var a := 1.0                                                    # the layer's modulate carries the fade
	cv.draw_rect(Rect2(0, 0, 640, 360), Color(0.05, 0.025, 0.11, a))
	for i in 5:
		cv.draw_rect(Rect2(0, 14 + i * 9, 640, 9), Color(0.86, 0.13, 0.18, (0.55 - i * 0.09) * a))
		cv.draw_rect(Rect2(0, 300 + i * 9, 640, 9), Color(0.14, 0.22, 0.62, (0.45 - i * 0.08) * a))
	# the lower strip is the part the hero's seat sees by default (as on the anthem's screen): the title, the timer underneath
	cv.draw_rect(Rect2(0, 240, 640, 120), Color(0.03, 0.015, 0.08, 0.86 * a))
	var l1 := "THE JEFF AND PATRICK GAY SHOW"
	var w1 := f.get_string_size(l1, HORIZONTAL_ALIGNMENT_LEFT, -1, 26).x
	cv.draw_string_outline(f, Vector2(320.0 - w1 * 0.5, 274), l1, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, 6, Color(0.25, 0.0, 0.15, a))
	cv.draw_string(f, Vector2(320.0 - w1 * 0.5, 274), l1, HORIZONTAL_ALIGNMENT_LEFT, -1, 26, Color(1.0, 0.83, 0.16, a))
	var rem := clampi(int(ceil(CD_T0 + CD_SECS - t)), 0, int(CD_SECS))
	if rem > 0 or fposmod(t - LID_T0, 0.4) < 0.25:                # at 0:00 it blinks
		_clock(cv, 320.0, 322.0, 54.0, rem, t - CD_T0)
func _card_tick() -> void:
	if card == null: return
	var want := 1.0 if (intro_on and t < LID_T1 + 1.5) else 0.0
	card_a = move_toward(card_a, want, 1.2 * get_process_delta_time())
	card.visible = card_a > 0.002; card.modulate.a = card_a
	if card.visible: card.queue_redraw()
	hall.panel_on = card_a

# ---------------------------------------------------------------- v48 the big screen's close-up
func _close_setup() -> void:
	close_vp = SubViewport.new()
	close_vp.size = Vector2i(int(640.0 * VS / 2.0), int(360.0 * VS / 2.0))
	close_vp.transparent_bg = true
	close_vp.world_3d = vp.world_3d
	close_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(close_vp)
	close_cam = Camera3D.new(); close_cam.fov = CLOSE_FOV; close_cam.cull_mask = 1   # the bosses only, not the hall
	close_cam.near = 0.3; close_cam.far = 30.0
	var env := Environment.new(); env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color("c9b3ff"); env.ambient_light_energy = 0.55
	close_cam.environment = env
	close_vp.add_child(close_cam)
	card = ScreenCard.new(); card.b = self; card.scale = Vector2(VS / 2.0, VS / 2.0); close_vp.add_child(card)
	close_cam.position = Vector3(0, DECK + 5.0, 6.0)
	_close_visible = true; _close_prev = true; _close_resume = false

# pause menu: the boss viewports are not process callbacks, so freeze them explicitly (the last
# frame is still on screen behind the overlay; nothing can change while the clock is stopped)
func set_viewports_frozen(on: bool) -> void:
	_frozen = on
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if on else SubViewport.UPDATE_ALWAYS
	if close_vp:
		close_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED if (on or not _close_visible) else SubViewport.UPDATE_ALWAYS
# main._finish: stop ticking on the result screen — drop the particles and stop both 3D passes (the last frame stays in the textures)
func on_finish() -> void:
	sparks.clear(); smears.clear(); trails.clear(); slaps.clear(); emit.clear()
	if J.get("ap"): (J.ap as AnimationPlayer).active = false
	if P.get("ap"): (P.ap as AnimationPlayer).active = false
	if spring_hook: spring_hook.set_process(false)
	if vp: vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
	if close_vp: close_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED

# the singer now: whoever's clip is playing (the later start if both); else whoever sang last; Jeff before anyone has
func _singer() -> Dictionary:
	var best: Dictionary = {}; var bt := -1e9
	for c in [J, P]:
		var k: String = c.get("clip", "")
		if k == "" or not lips.has(k) or not (c.node as Node3D).visible or float(c.get("alpha", 1.0)) < 0.99: continue
		if (is_same(c, J) and dead_j) or (is_same(c, P) and dead_p): continue
		var t0 := float(c.get("clip_t0", -1e9))
		var dur := float(lips[k].frames.size()) / maxf(1.0, float(lips[k].fps))
		if t >= t0 and t < t0 + dur + 0.3 and t0 > bt: best = c; bt = t0
	if best.is_empty():
		var prev_ok: bool = not singer.is_empty() and (singer.node as Node3D).visible and float(singer.get("alpha", 1.0)) >= 0.99 \
			and not ((is_same(singer, J) and dead_j) or (is_same(singer, P) and dead_p))
		if prev_ok: best = singer
		else:
			var other: Dictionary = P if is_same(singer, J) else J
			best = other if ((other.node as Node3D).visible and float(other.get("alpha", 1.0)) >= 0.99 and not ((is_same(other, J) and dead_j) or (is_same(other, P) and dead_p))) else singer
			if best.is_empty(): best = J
	return best
func _close_cam(dt: float) -> void:
	if close_cam == null or not close_cam.is_inside_tree(): return
	var c := _singer()
	var cut := not is_same(c, singer)
	singer = c
	# the head bone sits at the base of the skull (Jeff 1.66 m, Patrick 1.30 m in model space): aim a bit up the bone at the
	# face itself or the 2.6 m frame only showed neck-to-waist. Offset is in model metres and follows head tilts.
	var head := _bone_w(c, "head", Vector3(0, 0.22 if is_same(c, J) else 0.23, 0))
	var dist := CLOSE_SPAN * 0.5 / tan(deg_to_rad(CLOSE_FOV * 0.5))
	var sway := Vector3(sin(t * 0.7) * 0.25, sin(t * 0.53) * 0.12, 0.0)          # a camera op, not a tripod
	# Low-angle hero shot: camera at chin level tilting up so the face sits in the lower part of the 16:9 feed, which is the
	# portion of the big screen the hero actually sees from his seat without dragging the look up; the real bosses overlap
	# the feed's bottom edge below his chin.
	var want := head + Vector3(0, -0.05, dist) + sway
	var k := 1.0 if cut else 1.0 - pow(0.02, dt)
	close_cam.position = close_cam.position.lerp(want, k)
	var lo := head + Vector3(0, 0.57, 0)
	var aim: Vector3 = lo if (cut or _close_resume) else _close_aim
	if _close_resume:
		close_cam.position = want; _close_resume = false
	aim = aim.lerp(lo, k); _close_aim = aim
	close_cam.look_at(aim, Vector3.UP)
# world point -> screen x, y and the screen size of one field unit there (z <= 0: behind the eye)
func _pj(w: Vector3) -> Vector3:
	var d := (w - _cpos).dot(_cfw)
	if d < 0.2: return Vector3.ZERO
	var sp := cam.unproject_position(w) / VS
	return Vector3(sp.x, sp.y, fp_f / (U * d))
func _pl(a: Vector3, b: Vector3, col: Color, w: float) -> void:
	# v44: clipped at the near plane (an end behind the eye used to drop the whole line as the view turned)
	var da := (a - _cpos).dot(_cfw); var db := (b - _cpos).dot(_cfw)
	if da < 0.3 and db < 0.3: return
	if da < 0.3: a = a.lerp(b, (0.3 - da) / (db - da))
	elif db < 0.3: b = b.lerp(a, (0.3 - db) / (da - db))
	var qa := _pj(a); var qb := _pj(b)
	if qa.z > 0.0 and qb.z > 0.0: m.draw_line(Vector2(qa.x, qa.y), Vector2(qb.x, qb.y), col, w)
func _pq(pts: Array, col: Color) -> void:
	var out := PackedVector2Array()
	for w in pts:
		var q := _pj(w)
		if q.z <= 0.0: return
		out.append(Vector2(q.x, q.y))
	m.draw_colored_polygon(out, col)

# ---------------------------------------------------------------- v47 turds on the stage, Patrick's lobs
# (user: "Jeff shits should land on the stage, and Patrick throws the turds at the hero"). Jeff's turds fall under
# gravity onto the deck and lie there (a log on a wet puddle). Patrick's "throw" (tools/boss_duet/build_duet.py: a stoop
# pick-up at arm's length, then an underhand lob; research: docs/research/boss_hall.md) picks the log nearest his hand on
# its first touch and lets go on its second; the lob flies a parabola to where the hero was at the release (a ring marks
# it there, closing as it comes) and hits if it crosses the hero's plane within reach of him.
func _anus3() -> Vector3:
	return _fp_stage(anus(J), float(J.z)) + Vector3(0, 0, 0.05)
func _hand3() -> Vector3:
	if P.has("skel") and hand_bi >= 0 and (P.skel as Node3D).is_inside_tree():
		var sk: Skeleton3D = P.skel
		return (sk.global_transform * sk.get_bone_global_pose(hand_bi)) * Vector3(0, 0.15, 0)   # at his fingertips (the pinch)
	return _fp_stage(P.pos + Vector2(-0.3 * U, -0.9 * U), float(P.z))
func _drop3(w: Vector3, v: Vector3) -> void:
	props.append({"k": "fall", "w": w, "v": v, "sd": randf() * 100.0, "ang": randf() * TAU, "spin": randf_range(-4.0, 4.0), "life": 60.0, "age": 0.0})
# v57: Patrick's finish in the intro blow (duo_blow): white spurts out of the exposed cock tip, onto Jeff, then down to
# bead on the deck
func _spurt3() -> void:
	var src: Vector3 = _bone_w(P, "hips") + Vector3(-0.20, -0.03, 0.12)
	if P.has("skel") and cock_bi >= 0 and (P.skel as Node3D).is_inside_tree():
		var sk: Skeleton3D = P.skel
		src = (sk.global_transform * sk.get_bone_global_pose(cock_bi)) * cock_tip
	var aim: Vector3 = _bone_w(J, "head", Vector3(0.0, 0.03, 0.13)) - src
	if aim.length() < 0.05: aim = Vector3(-0.75, 0.15, 0.55)
	aim = aim.normalized()
	for i in 9:
		var v := aim * randf_range(0.7, 2.2) + Vector3(randf_range(-0.45, 0.45), randf_range(0.15, 0.9), randf_range(-0.35, 0.45))
		props.append({"k": "drip", "w": src + Vector3(randf_range(-0.012, 0.012), randf_range(-0.012, 0.012), randf_range(-0.012, 0.012)),
			"v": v, "life": randf_range(0.9, 1.6), "age": 0.0, "r": randf_range(0.020, 0.042), "c": Color("fff7fb")})
# v56 (user: "There should be some of the liquid left on Jeff's lip after the first animation"): a bead of Patrick's cum
# caught on the corner of Jeff's mouth. BoneAttachment3D on the head bone carries it through the blow, the notice, the
# walk home, the count-in and his first verse (A0, A2) in both the stage view and the big screen close-up; it melts away at 8.4.
func _lipdrop_build() -> void:
	if J.is_empty() or J.get("sk") == null: return
	var sk: Skeleton3D = J.sk
	var ba := BoneAttachment3D.new(); ba.name = "LipDrop"
	ba.bone_name = "head"; ba.bone_idx = sk.find_bone("head")
	sk.add_child(ba)
	lip_drop = ba
	var mt := _cmat(Color("ffffff"), 0.0, 0.12)
	mt.emission_enabled = true; mt.emission = Color("ffffff"); mt.emission_energy_multiplier = 0.45
	# the bead on the corner of his lower lip and one heavier drop hanging toward the goatee
	for d in [[0.0098, LIPDROP], [0.0062, LIPDROP + Vector3(0.003, -0.017, -0.002)]]:
		var sp := SphereMesh.new(); sp.radius = float(d[0]); sp.height = float(d[0]) * 2.0
		sp.radial_segments = 16; sp.rings = 8
		var mi := MeshInstance3D.new(); mi.mesh = sp; mi.material_override = mt; mi.position = d[1]
		mi.layers = 1
		ba.add_child(mi); lip_drop_parts.append(mi)
	lip_drop.visible = false
func _lipdrop(on: bool) -> void:
	lipdrop_want = 1.0 if on else 0.0
	if lip_drop != null and on: lip_drop.visible = true
func _lipdrop_tick(dt: float) -> void:
	if lip_drop == null: return
	lipdrop_s = move_toward(lipdrop_s, lipdrop_want, dt / (0.25 if lipdrop_want > lipdrop_s else 1.1))   # grows in at the finish, melts slowly after his verse
	var sc := maxf(0.001, lipdrop_s)
	for mi in lip_drop_parts: (mi as MeshInstance3D).scale = Vector3.ONE * sc
	if lipdrop_want <= 0.0 and lipdrop_s <= 0.001: lip_drop.visible = false
# v57: the exposed cock for duo_blow (dark open fly + skin-toned shaft/glans out of Patrick's jeans bulge), on his hips
# bone in rest-model coords so it follows the thrusts and bob. Built once; springs out when the pair rise into view and
# tucks back into the jeans as they straighten up after the finish.
func _cock_build() -> void:
	if P.is_empty() or P.get("sk") == null: return
	var sk: Skeleton3D = P.sk
	var bi := sk.find_bone("hips")
	if bi < 0: return
	cock_bi = bi
	var rest := sk.get_bone_global_rest(bi)
	var ba := BoneAttachment3D.new(); ba.name = "Cock"
	ba.bone_name = "hips"; ba.bone_idx = bi
	sk.add_child(ba)
	cock = ba
	var holder := Node3D.new(); holder.name = "CockFrame"; holder.transform = rest.affine_inverse()
	ba.add_child(holder)
	cock_tip = rest.affine_inverse() * (COCK_ROOT + COCK_AXIS * COCK_LEN)     # hips-local tip for _spurt3
	# open fly: dark slit of denim over the bulge, behind the shaft base (its own pivot so it can shut after the shaft)
	var flyp := Node3D.new(); flyp.name = "FlyPivot"; flyp.position = COCK_ROOT
	holder.add_child(flyp)
	cock_fly = flyp
	var sp := SphereMesh.new(); sp.radius = 1.0; sp.height = 2.0; sp.radial_segments = 20; sp.rings = 10
	var flym := MeshInstance3D.new(); flym.mesh = sp; flym.material_override = _cmat(Color("0c0208"), 0.0, 0.9)
	flym.position = Vector3(0.0, 0.716, 0.141) - COCK_ROOT; flym.scale = Vector3(0.034, 0.070, 0.016)
	flyp.add_child(flym)
	flyp.scale = Vector3.ONE * 0.001
	# the shaft + glans: lathed tube along local +Z, rotated onto COCK_AXIS
	var pivot := Node3D.new(); pivot.name = "CockPivot"; pivot.position = COCK_ROOT
	holder.add_child(pivot)
	cock_pivot = pivot
	var mt := _cmat(Color(0.3392, 0.0097, 0.2428).linear_to_srgb(), 0.0, 0.32)
	mt.cull_mode = BaseMaterial3D.CULL_DISABLED
	var cm := MeshInstance3D.new(); cm.mesh = _cock_mesh(); cm.material_override = mt
	cm.position = COCK_AXIS * 0.002
	cm.basis = Basis(Vector3(1, 0, 0), -atan2(COCK_AXIS.y, COCK_AXIS.z))
	pivot.add_child(cm)
	pivot.scale = Vector3.ONE * 0.001
	ba.visible = false
func _cock_mesh() -> ArrayMesh:
	# 0.66x radial vs v57: glans 4.3 cm across, shaft 3.5 cm - fits between Jeff's lips when his jaw is open (was 6.5 cm and stayed outside
	# the closed mouth / poked past the chin)
	var prof := [[0.0, 0.0127], [0.016, 0.0169], [0.058, 0.0172], [0.106, 0.0164], [0.120, 0.0166], [0.128, 0.0203],
		[0.139, 0.0214], [0.151, 0.0198], [0.163, 0.0153], [0.174, 0.0095], [0.182, 0.0040]]
	var seg := 18
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings: Array = []
	var vn := 0
	for i in prof.size():
		var j0: int = maxi(i - 1, 0); var j1: int = mini(i + 1, prof.size() - 1)
		var slope: float = -(float(prof[j1][1]) - float(prof[j0][1])) / maxf(0.0001, float(prof[j1][0]) - float(prof[j0][0]))
		var ring: Array = []
		for k in seg:
			var a := TAU * float(k) / float(seg)
			st.set_normal(Vector3(cos(a), sin(a), slope).normalized())
			st.add_vertex(Vector3(cos(a) * float(prof[i][1]), sin(a) * float(prof[i][1]), float(prof[i][0])))
			ring.append(vn); vn += 1
		rings.append(ring)
	st.set_normal(Vector3(0, 0, 1)); st.add_vertex(Vector3(0, 0, COCK_LEN)); var tipi := vn; vn += 1
	st.set_normal(Vector3(0, 0, -1)); st.add_vertex(Vector3(0, 0, 0)); var basei := vn; vn += 1
	for i in prof.size() - 1:
		for k in seg:
			var a0: int = rings[i][k]; var a1: int = rings[i][(k + 1) % seg]
			var b0: int = rings[i + 1][k]; var b1: int = rings[i + 1][(k + 1) % seg]
			st.add_index(a0); st.add_index(b0); st.add_index(a1)
			st.add_index(a1); st.add_index(b0); st.add_index(b1)
	for k in seg:
		st.add_index(int(rings[prof.size() - 1][k])); st.add_index(tipi); st.add_index(int(rings[prof.size() - 1][(k + 1) % seg]))
		st.add_index(int(rings[0][(k + 1) % seg])); st.add_index(basei); st.add_index(int(rings[0][k]))
	return st.commit()
func _cock_whip() -> void:
	cock_whip_t = cock_clock
	cock_tuck_t = 1e9
	if cock != null: cock.visible = true
	if FP and m.snd != null: m.snd.sfx("pop", 0.55)
func _cock_tuck() -> void:
	cock_tuck_t = cock_clock
func _cock_tick(dt: float) -> void:
	if cock == null or cock_pivot == null or cock_fly == null: return
	cock_clock += dt
	var s := 0.0; var f := 0.0
	var wt := cock_clock - cock_whip_t
	var tt := cock_clock - cock_tuck_t
	if tt >= 0.0:
		var u := clampf(tt / 0.32, 0.0, 1.0)
		s = 1.0 - u * u * (3.0 - 2.0 * u)                     # slides back inside the jeans
		f = 1.0 - clampf((tt - 0.12) / 0.24, 0.0, 1.0)        # fly shuts behind it
	elif wt >= 0.0:
		var u := clampf(wt / 0.26, 0.0, 1.0)
		var b := u - 1.0
		s = 1.0 + 2.70158 * b * b * b + 1.70158 * b * b       # ease-out-back: springs out past full, settles with a wobble
		f = clampf(wt / 0.14, 0.0, 1.0)
	cock_pivot.scale = Vector3.ONE * (s if s > 0.001 else 0.001)
	cock_fly.scale = Vector3.ONE * (f if f > 0.001 else 0.001)
	if s <= 0.001 and f <= 0.001: cock.visible = false
# v58 (user: "Spit should be leaking out of Jeff's mouth too. More when the item is all the way pushed in"): clear saliva
# drips off Jeff's lower lip corners through the blow; the drip rate follows the animation's depth curve (intro_blow.py
# j_depth: BOB_PERIODS/BOB_AMPS per cycle up to BOB_END, held deep after the swallow) so it pours at full push-in.
const SPIT_PERIODS := [0.68, 0.64, 0.60, 0.57, 0.54, 0.52, 0.50, 0.48, 0.46, 0.44, 0.42, 0.40, 0.40]
const SPIT_AMPS := [0.70, 0.84, 0.96, 0.94, 1.02, 1.00, 1.06, 1.12, 1.16, 1.24, 1.32, 1.42, 1.52]
const SPIT_BOB0 := 0.70
const SPIT_BOB_END := 7.35
const SPIT_T1 := 7.68
const SPIT_PULL0 := 8.58
const SPIT_PULL1 := 8.96
var spit_root: Node3D
var spit_mesh: SphereMesh
var spit_mat: StandardMaterial3D
var spit_drops: Array = []
var spit_bead: BoneAttachment3D
var spit_bead_parts: Array = []
var spit_wet := 0.0
var spit_acc := 0.0
func _blow_depth(u: float) -> float:
	if u <= SPIT_BOB0: return 0.0
	if u < SPIT_BOB_END:
		var acc := SPIT_BOB0
		for i in SPIT_PERIODS.size():
			var T: float = float(SPIT_PERIODS[i])
			if u < acc + T or i == SPIT_PERIODS.size() - 1:
				var f := clampf((u - acc) / T, 0.0, 1.0)
				return (0.5 - 0.5 * cos(TAU * f)) * float(SPIT_AMPS[i])
			acc += T
	if u < SPIT_T1: return 1.10 * smoothstep(SPIT_BOB_END, SPIT_T1, u)
	if u < SPIT_PULL0: return 1.10 + 0.02 * sin(TAU * 1.6 * (u - SPIT_T1))
	if u < SPIT_PULL1: return 1.10 + (0.10 - 1.10) * smoothstep(SPIT_PULL0, SPIT_PULL1, u)
	return 0.10 - 0.03 * smoothstep(9.2, 9.8, u)
# 3D droplets under vp (layer 1) so they show in the stage view and the big-screen close-up alike
func _spit_build() -> void:
	spit_root = Node3D.new(); spit_root.name = "Spit"; vp.add_child(spit_root)
	spit_mesh = SphereMesh.new(); spit_mesh.radius = 1.0; spit_mesh.height = 2.0; spit_mesh.radial_segments = 16; spit_mesh.rings = 8
	spit_mat = _cmat(Color("eef8ff"), 0.0, 0.08)
	spit_mat.emission_enabled = true; spit_mat.emission = Color("cfe8ff"); spit_mat.emission_energy_multiplier = 0.35
	# a wet bead welling on the lower-lip corners and hanging under it (carried by the head bone like the cum bead)
	if J.is_empty() or J.get("sk") == null: return
	var sk: Skeleton3D = J.sk
	spit_bead = BoneAttachment3D.new(); spit_bead.name = "SpitBead"
	spit_bead.bone_name = "head"; spit_bead.bone_idx = sk.find_bone("head")
	sk.add_child(spit_bead)
	for d in [[Vector3(-0.025, 0.049, 0.138), 0.0095], [Vector3(-0.027, 0.028, 0.136), 0.0070],
			[Vector3(0.024, 0.051, 0.138), 0.0075], [Vector3(0.025, 0.034, 0.137), 0.0055]]:
		var sp := MeshInstance3D.new(); sp.mesh = spit_mesh; sp.material_override = spit_mat; sp.layers = 1
		sp.position = d[0]; sp.scale = Vector3.ONE * 0.001
		spit_bead.add_child(sp); spit_bead_parts.append([sp, float(d[1])])
	spit_bead.visible = false
func _spit_drop(off: Vector3, r: float, deep: float) -> void:
	if spit_root == null: return
	var mi := MeshInstance3D.new(); mi.mesh = spit_mesh; mi.material_override = spit_mat; mi.layers = 1
	var w: Vector3 = _bone_w(J, "head", off)
	mi.position = w; mi.scale = Vector3(r, r * (1.2 + 0.8 * deep), r)
	spit_root.add_child(mi)
	spit_drops.append({"mi": mi, "w": w, "r": r, "life": randf_range(0.85, 1.2),
		"v": Vector3(randf_range(-0.25, 0.25), randf_range(-0.55, -0.15), randf_range(-0.25, 0.25))})
func _spit_tick(dt: float) -> void:
	if spit_root != null:
		var live: Array = []
		for o in spit_drops:
			o.life = float(o.life) - dt
			var w: Vector3 = o.w; var v: Vector3 = o.v
			if w.y > DECK + 0.015:
				v.y -= 9.8 * dt; w += v * dt
				if w.y <= DECK + 0.015: w.y = DECK + 0.015; v = Vector3.ZERO
				o.w = w; o.v = v
			var mi: MeshInstance3D = o.mi
			mi.position = w
			var s: float = float(o.r) * clampf(float(o.life) / 0.22, 0.0, 1.0)
			mi.scale = Vector3(s, s * (1.25 + minf(1.4, v.length() * 0.6)), s)
			if float(o.life) > 0.0: live.append(o)
			else: mi.queue_free()
		spit_drops = live
	var u: float = t - RISE_T0                 # visible blow action clock (intro_blow.py)
	var deep := 0.0; var fade := 0.0
	if u >= 3.82 and u <= 8.92:
		var dep: float = _blow_depth(u)
		deep = clampf((dep - 0.30) / 0.72, 0.0, 1.0)               # 0 on out-strokes, 1 all the way pushed in / held
		fade = smoothstep(3.82, 4.06, u) * (1.0 - smoothstep(8.58, 8.90, u))
	if fade > 0.0 and not dead_p:
		spit_wet = minf(1.35, spit_wet + dt * (0.25 + 2.4 * deep) * fade)
	else:
		spit_wet = maxf(0.0, spit_wet - dt * 2.2)
	var ws := clampf(spit_wet, 0.0, 1.35)
	if spit_bead != null:
		spit_bead.visible = ws > 0.02
		for p in spit_bead_parts: (p[0] as MeshInstance3D).scale = Vector3.ONE * float(p[1]) * ws
	if fade <= 0.0: return
	var rate: float = (1.5 + 42.0 * pow(deep, 1.4)) * fade
	if rate <= 0.05: return
	spit_acc += rate * dt
	while spit_acc >= 1.0:
		spit_acc -= 1.0
		var off: Vector3
		var pick := randf()
		if pick < 0.42: off = Vector3(-0.025, 0.043, 0.140)             # his right corner (near camera)
		elif pick < 0.78: off = Vector3(0.024, 0.047, 0.138)            # his left corner
		else: off = Vector3(randf_range(-0.018, 0.018), 0.033, 0.146)   # hangs off the lower lip
		off += Vector3(randf_range(-0.005, 0.005), randf_range(-0.005, 0.005), randf_range(-0.004, 0.004))
		_spit_drop(off, randf_range(0.018, 0.030) + 0.014 * deep, deep)
		spit_wet = maxf(0.25, spit_wet - randf_range(0.08, 0.16))
func _pile() -> Array:
	return props.filter(func(o): return o.k == "log")
func _props(dt: float) -> void:
	var zp := EYE_Z - fp_back
	var add: Array = []
	for o in props:
		o.life -= dt; o.age = float(o.get("age", 0.0)) + dt
		match String(o.k):
			"fall":
				o.v.y -= G_DROP * dt; o.w += o.v * dt; o.ang += o.spin * dt
				if o.w.y <= DECK + TURD_R * 0.6:
					# soft body, no bounce: it flattens on the deck and stays (the squash settles), a puddle spreads under it the
					# way it was moving, wet bits spatter and bead
					var dir := signf(o.v.x) if absf(o.v.x) > 0.05 else 1.0
					o.k = "log"; o.w.y = DECK + TURD_R * 0.6; o.age = 0.0; o.life = 50.0
					o.ang = randf_range(-0.12, 0.12) + (PI if dir < 0.0 else 0.0)
					m.snd.sfx("splat", 0.45)
					add.append({"k": "splat", "w": Vector3(o.w.x, DECK + 0.002, o.w.z - 0.01), "life": 50.0, "age": 0.0, "sd": o.sd, "dir": -dir})
					for j in 4: add.append({"k": "bit", "w": o.w, "v": Vector3(randf_range(-0.8, 0.8), randf_range(0.6, 1.5), randf_range(-0.4, 0.4)), "life": 2.2, "age": 0.0, "r": randf_range(0.012, 0.024), "c": POO[randi() % 3 + 1]})
					for j in 6: add.append({"k": "bit", "w": o.w, "v": Vector3(randf_range(-1.2, 1.2), randf_range(0.8, 1.8), randf_range(-0.5, 0.5)), "life": 1.4, "age": 0.0, "r": randf_range(0.006, 0.011), "c": POO[1]})
			"bit", "drip":
				if o.w.y > DECK:
					o.v.y -= G_DROP * dt; o.w += o.v * dt
					if o.w.y <= DECK: o.w.y = DECK; o.v = Vector3.ZERO
			"held":
				o.w = o.w.lerp(_hand3(), minf(1.0, dt * 40.0)); o.ang = lerp_angle(float(o.ang), -0.6, minf(1.0, dt * 8.0))
			"toss":
				var dpu := plane_up - float(o.get("pu", plane_up)); o.pu = plane_up       # v48: the plane rose with the look
				if dpu != 0.0:
					o.aim.y += dpu
					o.w.y += dpu * clampf((o.w.z - float(o.z0)) / maxf(0.01, zp - float(o.z0)), 0.0, 1.0)
				var w0: Vector3 = o.w
				o.v.y -= G_TOSS * dt; o.w += o.v * dt; o.ang += o.spin * dt
				if w0.z < zp and o.w.z >= zp and not o.get("done", false):
					o.done = true
					var x: Vector3 = w0.lerp(o.w, (zp - w0.z) / maxf(0.0001, o.w.z - w0.z))
					var f := _plane_field(x)
					if inv <= 0.0 and not peace and f.distance_to(core()) < TOSS_R / KH * 0.6 + HERO_R:
						o.life = 0.0
						hit_log.append([snappedf(t, 0.01), "toss"]); _hurt(DMG * 1.3)
						smears.append({"life": 1.6, "sd": randf() * 10.0}); m.snd.sfx("splat", 1.0); m.shake = maxf(m.shake, 0.2)
				# a miss flies on past him but is gone before the eye: drawn at perspective scale, one near the camera filled
				# the view (a dark band over the bosses)
				if o.w.z > EYE_Z - TOSS_GONE or o.w.y < -0.5: o.life = 0.0
			"shirt":                                                   # v49: on a straight line with a little rise
				var u := clampf((t - float(o.t0)) / SHIRT_T, 0.0, 1.0)
				o.w = (o.w0 as Vector3).lerp(o.to, u) + Vector3(0, SHIRT_ARC * 4.0 * u * (1.0 - u), 0)
				o.ang += o.spin * dt
				(o.trail as Array).push_front(o.w)
				if (o.trail as Array).size() > 6: (o.trail as Array).pop_back()
				if u >= 1.0 and not o.get("done", false):
					o.done = true; o.life = 0.0
					add.append_array(_fan_hit(o))
			"shirt_fall", "fx3":                                       # a saved shirt fluttering down, puffs and debris
				o.v.y -= float(o.get("g", 2.5)) * dt; o.v *= pow(float(o.get("drag", 0.35)), dt)
				o.w += o.v * dt; o.ang = float(o.get("ang", 0.0)) + float(o.get("spin", 0.0)) * dt
				if o.w.y < float(o.get("floor", 0.05)): o.w.y = float(o.get("floor", 0.05)); o.v = Vector3.ZERO; o.spin = 0.0
	if not add.is_empty(): props.append_array(add)
	if not props.is_empty(): props = props.filter(func(o): return o.life > 0.0)
	if not smears.is_empty():
		for sm in smears: sm.life -= dt
		smears = smears.filter(func(sm): return sm.life > 0.0)
# stage things (stage = true: under the seats and fans) or the lobs in the air (false: over everything but the HUD)
func _props_draw(stage: bool) -> void:
	var list: Array = []
	for o in props:
		if (o.k in AIR) != stage: list.append(o)
	if list.size() > 1: list.sort_custom(func(a, b): return a.w.z < b.w.z)
	var R: float = m._right()
	for o in list:
		var q := _pj(o.w)
		if q.z <= 0.0 or q.x < -90.0 or q.x > R + 90.0 or q.y < -90.0 or q.y > m.FH + 90.0: continue
		var p := Vector2(q.x, q.y); var px: float = U * q.z               # screen units per metre here
		var fa := clampf(float(o.life) / 0.6, 0.0, 1.0)
		match String(o.k):
			"splat":
				var grow := 1.0 - exp(-float(o.age) * 6.0)
				var rx := (0.09 + 0.07 * grow) * px
				_puddle(p, rx, maxf(0.6, rx * 0.16), float(o.sd), float(o.dir), fa)
			"log":
				var sq := 0.22 + 0.3 * exp(-float(o.age) * 9.0) * cos(float(o.age) * 26.0)
				_turd(p, TURD_R * px, float(o.ang), float(o.sd), sq, fa)
			"fall", "held":
				_turd(p, TURD_R * px, float(o.ang), float(o.sd), 0.0, 1.0)
			"bit", "drip":
				m.draw_circle(p, maxf(0.5, float(o.r) * px), Color(o.c, fa))
			"toss":
				var mk := _pj(o.aim)                                          # where it is headed: a ring closing on it
				if mk.z > 0.0 and not o.get("done", false):
					var left := clampf((float(o.t_hit) - t) / float(o.get("T", TOSS_T)), 0.0, 1.0)
					var rr := (TOSS_R / KH * 0.6 + HERO_R) * (1.0 + 1.5 * left)
					m.draw_arc(Vector2(mk.x, mk.y), rr, 0.0, TAU, 28, Color(0.55, 0.32, 0.12, 0.85), 2.0)
					m.draw_arc(Vector2(mk.x, mk.y), rr + 2.0, 0.0, TAU, 28, Color(1, 0.8, 0.4, 0.35), 1.0)
				var ta := clampf((EYE_Z - TOSS_GONE - o.w.z) / TOSS_FADE, 0.0, 1.0)   # fades out past the hero's plane
				_shadow(o.w, TURD_R * px * 1.3)
				m.draw_circle(p, TURD_R * px * 1.9, Color(1, 0.85, 0.5, 0.18 * ta))
				_turd(p, TURD_R * px, float(o.ang), float(o.sd), 0.0, ta)
			"shirt":
				var tr: Array = o.trail                                     # speed streaks behind it
				for j in range(1, tr.size()):
					var qa := _pj(tr[j - 1]); var qb := _pj(tr[j])
					if qa.z > 0.0 and qb.z > 0.0:
						m.draw_line(Vector2(qa.x, qa.y), Vector2(qb.x, qb.y), Color(1, 1, 1, 0.35 * (1.0 - j / 6.0)), maxf(1.0, SHIRT_W * 0.35 * px * (1.0 - j / 6.0)))
				_shadow(o.w, SHIRT_W * 0.4 * px)
				m.draw_circle(p, SHIRT_W * 0.7 * px, Color(1, 1, 1, 0.12))
				_tshirt(p, SHIRT_W * px, float(o.ang), o.c, 1.0)
			"shirt_fall":
				_tshirt(p, SHIRT_W * px, float(o.ang), o.c, fa)
			"fx3":
				var r3 := maxf(0.7, float(o.r) * px)
				match String(o.get("look", "")):
					"puff": m.draw_circle(p, r3 * (1.0 + 2.5 * float(o.age)), Color(1, 1, 1, 0.45 * fa * clampf(1.0 - float(o.age) * 1.6, 0.0, 1.0)))
					"star": _star(p, r3, float(o.ang), Color(o.c, fa))
					_: m.draw_circle(p, r3, Color(o.c, fa))
# v49 the stands: the tread height under a point (0 on the arena floor, in front of row 1 or behind the stands)
func _tread(w: Vector3) -> float:
	var r := Vector2(w.x, w.z).length()
	if w.z < -0.5: return 0.0
	var i := int(floor((r - (EDGE + ROW0) + 0.5) / ROW_P))                 # row i + 1's tread runs 0.5 in front of its seat to ROW_P - 0.5 behind
	if i < 0: return 0.0
	if i < ROWS: return i * ROW_RISE
	var y_c := (ROWS - 1) * ROW_RISE + UP_STEP                             # the concourse, then the upper tier
	var j := int(floor((r - (EDGE + ROW0 + ROWS * ROW_P + UP_GAP) + 0.5) / ROW_P))
	if j < 0: return y_c
	if j >= UP_ROWS: return 0.0
	return y_c + j * UP_RISE
# a soft shadow on the seat tops under something flying over the seats (the depth cue)
func _shadow(w: Vector3, r: float) -> void:
	var st := _tread(w) + SEAT_TOP
	if Vector2(w.x, w.z).length() < EDGE + ROW0 - 0.4 or w.y < st + 0.05: return
	var q := _pj(Vector3(w.x, st, w.z))
	if q.z <= 0.0: return
	var a := clampf(0.4 - (w.y - st) * 0.08, 0.1, 0.4)
	_ell(Vector2(q.x, q.y), r * 0.9, maxf(0.8, r * 0.25), Color(0, 0, 0, a))
# Patrick lobs a turd so it lets go at tr: the throw starts so its release touch lands there
func _toss_at(tr: float) -> void:
	var rel := hit_of("throw", 1) if moves.has("throw") else 0.6
	var pick := hit_of("throw", 0) if moves.has("throw") else 0.1
	var t0 := tr - rel
	at(t0, func():
		if dead_p or peace or P.alpha < 0.9 or _pile().is_empty(): return
		P.yaw = 0.0; _shot(P, "throw", 0.12); P.tossing = true)
	at(t0 + pick, _pick)
	at(tr, _release)
func _pick() -> void:
	if not P.get("tossing", false): return
	var h := _hand3(); var best = null; var bd := 1e9
	for o in _pile():
		var d := (o.w as Vector3).distance_to(h)
		if d < bd: bd = d; best = o
	if best != null and bd <= 0.16:
		best.k = "held"; best.life = 30.0
	else:
		# v55 (user: "a lot of times the poop warps to patricks hand when he is about to throw it"): only pick a log that is
		# actually at his fingertips; otherwise the turd is pinched from where his hand is (never dragged across the stage)
		best = {"k": "held", "w": h, "sd": randf() * 100.0, "ang": randf() * TAU, "life": 30.0, "age": 0.0, "v": Vector3.ZERO}
		props.append(best)
	m.snd.sfx("plop", 0.5); _face(P, "frown", 1.0, 1.0); _face(P, "look_left", 0.8, 0.8)
func _release() -> void:
	P.tossing = false
	for o in props:
		if o.k != "held": continue
		var aim := _fp_plane(core())
		var w0: Vector3 = o.w
		var T := maxf(0.2, aim.distance_to(w0) / TOSS_SPEED)           # v51: a 115 mph fastball, so the flight is short (the ring and the wind-up telegraph it)
		o.k = "toss"; o.aim = aim; o.pu = plane_up; o.z0 = w0.z; o.t_hit = t + T; o.T = T; o.life = T + 3.0; o.spin = randf_range(-6.0, 6.0)
		o.v = Vector3((aim.x - w0.x) / T, (aim.y - w0.y + 0.5 * G_TOSS * T * T) / T, (aim.z - w0.z) / T)
		_call("TURD TOSS"); m.snd.sfx("pop", 0.7); _face(P, "smile", 1.0, 1.2)
		return

# ---------------------------------------------------------------- v49 Patrick's t-shirt cannon
# Through the chorus lines Jeff sings (E2, E3) Patrick pulls a t-shirt cannon from behind his back and fires a shirt at a
# fan every CAN_EVERY s. A red laser shows who is next. The shirt flies so fast it kills them: the fan is gone
# (boss_hall.gd kill_fan). A tap on a shirt in flight snatches it (main.gd calls tap), and the fan lives.
# The cannon is primitive meshes held by both hands: TwoBoneIK3D puts his arms on its grips over whatever he is playing.
const SPREAD_SLIDE := 0.032              # m butt.L slides on Patrick's spread = "spread" 1 (build_duet BUTT_SLIDE)
const TOSS_GONE := 1.4                 # a missed lob is dropped this far in front of the eye (m)...
const TOSS_FADE := 0.8                 # ...after fading out over this (m)
const AIR := ["toss", "shirt", "shirt_fall", "fx3"]   # props drawn over everything (the rest lie on the stage)
func _cannon_build() -> void:
	cannon = Node3D.new(); cannon.visible = false; vp.add_child(cannon)
	var red := _cmat(Color("e0262f"), 0.2, 0.35); var gold := _cmat(Color("ffcc33"), 0.8, 0.3)
	var steel := _cmat(Color("c8ccd4"), 0.9, 0.25); var blk := _cmat(Color("1a1a1e"), 0.0, 0.7)
	var pink := _cmat(Color("ff5fae"), 0.0, 0.5)
	# the frame: -z is the muzzle; the rear grip (his right hand) is at the origin
	_cpart(_cyl(0.055, 0.66), Vector3(0, 0, -0.27), Vector3(90, 0, 0), red)            # barrel
	_cpart(_cyl(0.072, 0.08), Vector3(0, 0, -0.62), Vector3(90, 0, 0), gold)           # muzzle
	_cpart(_cyl(0.061, 0.035), Vector3(0, 0, -0.42), Vector3(90, 0, 0), pink)          # stripes
	_cpart(_cyl(0.061, 0.035), Vector3(0, 0, -0.12), Vector3(90, 0, 0), pink)
	_cpart(_cyl(0.042, 0.3), Vector3(0, -0.095, -0.1), Vector3(90, 0, 0), steel)       # CO2 tank under it
	_cpart(_cyl(0.02, 0.05), Vector3(0, -0.095, 0.075), Vector3(90, 0, 0), gold)       # its valve
	_cpart(_bxm(Vector3(0.035, 0.13, 0.05)), Vector3(0, -0.1, 0.02), Vector3(-15, 0, 0), blk)    # rear grip
	_cpart(_bxm(Vector3(0.03, 0.11, 0.045)), Vector3(0, -0.11, -0.3), Vector3(10, 0, 0), blk)    # fore grip
	_cpart(_cyl(0.03, 0.03), Vector3(0, 0.07, -0.05), Vector3(0, 0, 0), steel)         # pressure gauge
	var sk: Skeleton3D = P.skel
	var ik := TwoBoneIK3D.new(); sk.add_child(ik); can_ik = ik
	ik.set_setting_count(2)
	var grips := [Vector3(0, -0.12, 0.03), Vector3(0, -0.13, -0.3)]
	for i in 2:
		var s := "R" if i == 0 else "L"
		ik.set_root_bone_name(i, "upperarm." + s); ik.set_middle_bone_name(i, "forearm." + s); ik.set_end_bone_name(i, "hand." + s)
		ik.set_extend_end_bone(i, true); ik.set_end_bone_length(i, 0.07)        # the palm, not the wrist, on the grip
		var tg := Node3D.new(); tg.position = grips[i]; cannon.add_child(tg)
		var pl := Node3D.new(); pl.position = Vector3(-0.55 if i == 0 else 0.55, 0.55, -0.25); (P.node as Node3D).add_child(pl)   # elbows out and down
		ik.set_target_node(i, ik.get_path_to(tg)); ik.set_pole_node(i, ik.get_path_to(pl))
	ik.influence = 0.0
func _cmat(c: Color, metal: float, rough: float) -> StandardMaterial3D:
	var mt := StandardMaterial3D.new(); mt.albedo_color = c; mt.metallic = metal; mt.roughness = rough
	return mt
func _cyl(r: float, h: float) -> CylinderMesh:
	var cy := CylinderMesh.new(); cy.top_radius = r; cy.bottom_radius = r; cy.height = h; cy.radial_segments = 16; cy.rings = 1
	return cy
func _bxm(s: Vector3) -> BoxMesh:
	var bx := BoxMesh.new(); bx.size = s
	return bx
func _cpart(msh: Mesh, pos: Vector3, rot_deg: Vector3, mt: Material) -> void:
	var mi := MeshInstance3D.new(); mi.mesh = msh; mi.material_override = mt
	mi.position = pos; mi.rotation_degrees = rot_deg; cannon.add_child(mi)

# the cannon from t0 to t1: out, a shot every CAN_EVERY (each aimed 1.1 s ahead), away again
func _cannon_at(t0: float, t1: float) -> void:
	at(t0, _cannon_draw)
	var ts := t0 + 0.95
	while ts + SHIRT_T <= t1:
		at(maxf(t0 + 0.05, ts - 1.1), _cannon_aim)
		at(ts, _cannon_fire)
		ts += CAN_EVERY
	at(t1, _cannon_stow)
func _cannon_draw() -> void:
	if dead_p or peace or cannon == null: return
	can.on = true; can.fan = -1
	P.shot = ""; P.hold = false; P.yaw = 0.0; P.aim_yaw = 0.0; _base(P, "idle")
	m.snd.sfx("cock"); _call("T-SHIRT CANNON"); _face(P, "smile", 1.0, 1.5); _face(P, "derp", 0.5, 1.5)
func _cannon_aim() -> void:
	if not can.on: return
	can.fan = _pick_fan(); hall.set_hop(can.fan, true)                     # the fan jumps up for it
func _cannon_fire() -> void:
	if not can.on or dead_p or peace or can.k < 0.8: return
	var f: int = can.fan
	if f < 0 or not hall.fans[f].alive: f = _pick_fan()
	if f < 0: return
	var mz := cannon.global_transform * Vector3(0, 0, -0.66)
	var dir := (_fan_chest(f) - mz).normalized()
	props.append({"k": "shirt", "w": mz, "w0": mz, "to": _fan_chest(f), "fan": f, "t0": t, "life": SHIRT_T + 1.0, "age": 0.0,
		"ang": randf() * TAU, "spin": randf_range(7.0, 11.0) * (1.0 if randf() < 0.5 else -1.0), "c": SHIRT_COLS[randi() % SHIRT_COLS.size()], "trail": []})
	for j in 5:                                                                # the muzzle's puff of gas
		props.append({"k": "fx3", "look": "puff", "w": mz, "v": dir * randf_range(1.0, 3.0) + Vector3(randf_range(-0.6, 0.6), randf_range(0.0, 0.8), randf_range(-0.6, 0.6)),
			"g": -0.4, "drag": 0.05, "life": 0.6, "age": 0.0, "r": randf_range(0.12, 0.22), "floor": -9.0})
	can.kick = 1.0; can.fan = -1
	m.snd.sfx("cannon"); m.snd.sfx("whoosh", 0.9)
	_face(P, "smile", 1.0, 0.7); _face(P, "tongue_out", 0.5, 0.5)
func _cannon_stow() -> void:
	can.on = false; can.fan = -1
	var flying := {}
	for o in props: if o.k == "shirt": flying[int(o.fan)] = true
	for i in hall.hop.keys(): if not flying.has(i): hall.set_hop(i, false)
	if dead_p or peace: return
	P.yaw = 0.0; P.aim_yaw = 0.0
	at_now(0.45, func(): if not can.on and not dead_p and not peace and P.mv.size() != 4: _base(P, "duo_groove"))
func _fan_chest(i: int) -> Vector3:
	return (hall.fans[i].w as Vector3) + Vector3(0, 0.9 + (0.5 if hall.hop.has(i) else 0.0), 0)
# a live fan in front of the hero's aisle, near the middle; one he can see if there is one
func _pick_fan() -> int:
	var R: float = m._right()
	var seen: Array = []; var any: Array = []
	var aimed := {}
	for o in props: if o.k == "shirt": aimed[int(o.fan)] = true
	for i in hall.fans.size():
		var f: Dictionary = hall.fans[i]
		if not f.alive or aimed.has(i) or int(f.row) > HERO_ROW - 5 or int(f.row) < 3 or absf(f.w.x) > 9.0: continue
		any.append(i)
		var q := _pj((f.w as Vector3) + Vector3(0, 1.22, 0))
		if q.z > 0.0 and q.x > 30.0 and q.x < R - 30.0 and q.y > 20.0 and q.y < m.FH - 8.0: seen.append(i)
	var l: Array = seen if seen.size() > 0 else any
	return int(l[randi() % l.size()]) if l.size() > 0 else -1
# a shirt arrives: the fan is gone, the shirt drops onto the empty seat, bits of popcorn fly
func _fan_hit(o: Dictionary) -> Array:
	var out: Array = []
	var f: int = o.fan
	if not hall.fans[f].alive: return out
	hall.kill_fan(f); fans_lost += 1
	m.snd.sfx("thud", 1.0); _call("FAN DOWN!")
	var w: Vector3 = o.to
	var dir := ((o.to as Vector3) - (o.w0 as Vector3)).normalized()
	out.append({"k": "shirt_fall", "w": w, "v": dir * 2.0 + Vector3(0, 0.6, 0), "g": 6.0, "drag": 0.2, "life": 3.5, "age": 0.0,
		"ang": o.ang, "spin": 4.0, "c": o.c, "floor": _tread(w) + 0.5})
	for j in 14:
		var c: Color = Color("fff3c4") if j % 3 != 0 else Color("2a1a30")
		out.append({"k": "fx3", "w": w, "v": dir * randf_range(0.5, 2.5) + Vector3(randf_range(-1.5, 1.5), randf_range(1.0, 3.0), randf_range(-1.0, 1.0)),
			"g": 9.8, "drag": 0.6, "life": 1.8, "age": 0.0, "r": randf_range(0.03, 0.06), "c": c, "floor": _tread(w) + 0.02})
	for j in 3:
		out.append({"k": "fx3", "look": "puff", "w": w, "v": Vector3(randf_range(-0.5, 0.5), randf_range(0.2, 0.8), 0), "g": -0.2, "drag": 0.1,
			"life": 0.7, "age": 0.0, "r": 0.25, "floor": -9.0})
	return out
# main.gd: a touch went down at field point p. A shirt in flight under it is snatched (the touch is used up)
func tap(p: Vector2) -> bool:
	if not FP: return false
	var best = null; var bd := 1e9
	for o in props:
		if o.k != "shirt" or o.get("done", false): continue
		var q := _pj(o.w)
		if q.z <= 0.0: continue
		var d := p.distance_to(Vector2(q.x, q.y))
		if d < maxf(22.0, SHIRT_W * 0.5 * U * q.z) + 10.0 and d < bd: bd = d; best = o
	if best == null: return false
	_save(best)
	return true
func _save(o: Dictionary) -> void:
	o.done = true; o.k = "shirt_fall"; o.life = 2.2; o.age = 0.0
	hall.set_hop(int(o.fan), false)
	o.v = Vector3(randf_range(-0.6, 0.6), 1.6, -0.4); o.g = 2.0; o.drag = 0.3; o.spin = 3.0; o.floor = _tread(o.w) + 0.5
	shirts_saved += 1; m.score += 10
	m.snd.sfx("snatch", 1.0); _call("SAVED!")
	for j in 8:
		props.append({"k": "fx3", "look": "star", "w": o.w, "v": Vector3(cos(TAU * j / 8.0), sin(TAU * j / 8.0), 0.0) * 1.6,
			"g": 0.0, "drag": 0.05, "life": 0.6, "age": 0.0, "r": 0.09, "c": Color("fff36b"), "ang": 0.0, "spin": 6.0, "floor": -9.0})
func _cannon_tick(dt: float) -> void:
	if cannon == null: return
	var want_can: bool = bool(can.on) and String(P.get("shot", "")) == ""
	can.k = move_toward(float(can.k), 1.0 if want_can else 0.0, dt / (0.45 if want_can else 0.12))
	var k: float = can.k
	var e := k * k * (3.0 - 2.0 * k)
	can_ik.influence = e
	cannon.visible = k > 0.01 and (P.node as Node3D).visible and String(P.get("shot", "")) == ""
	if not cannon.visible: return
	can.kick = maxf(0.0, float(can.kick) - dt * 5.0)
	var pn: Node3D = P.node
	var rear := pn.global_transform * CAN_REAR
	var tgt := _fan_chest(can.fan) if int(can.fan) >= 0 else pn.global_transform * Vector3(0, 0.0, 3.0)
	# v53: the cannon no longer pins him to one spot. While firing he keeps the last aim between shots (so the dance
	# travel's own facing does not snap him back and forth every 0.1 s); _duo sets yaw 0 for the chorus-1 honk.
	if can.on and P.shot == "":
		if int(can.fan) >= 0:
			P.yaw = clampf(atan2(tgt.x - pn.global_position.x, tgt.z - pn.global_position.z), -0.7, 0.7)
			P.aim_yaw = P.yaw
		elif P.has("aim_yaw"):
			P.yaw = float(P.aim_yaw)
	var aim := Basis.looking_at(tgt - rear, Vector3.UP)
	var kb := float(can.kick)
	aim = aim * Basis(Vector3.RIGHT, 0.35 * kb * kb)                         # the recoil: muzzle up, back into him
	var hold := Transform3D(aim.scaled(Vector3.ONE * BOSS_S * CAN_S), rear + aim.z * (0.1 * BOSS_S * kb))   # basis z points back
	var stow := pn.global_transform * Transform3D(Basis(Vector3.RIGHT, PI * 0.5).scaled(Vector3.ONE * CAN_S), CAN_STOW)
	cannon.global_transform = stow.interpolate_with(hold, e)
# the aim: a red laser from the muzzle to the next fan's chest, blinking faster as the shot nears
func _laser_draw() -> void:
	if cannon == null or not cannon.visible or not can.on or int(can.fan) < 0 or float(can.k) < 0.9: return
	var mz := cannon.global_transform * Vector3(0, 0, -0.66)
	var to := _fan_chest(can.fan)
	var a := 0.55 + 0.35 * sin(t * 30.0)
	_pl(mz, to, Color(1, 0.1, 0.15, 0.25 * a), 4.0)
	_pl(mz, to, Color(1, 0.25, 0.3, 0.8 * a), 1.2)
	var q := _pj(to)
	if q.z > 0.0:
		m.draw_circle(Vector2(q.x, q.y), 4.0, Color(1, 0.1, 0.15, 0.5 * a)); m.draw_circle(Vector2(q.x, q.y), 2.0, Color(1, 0.6, 0.6, a))
# a t-shirt at p, w wide, turned by ang: a white rim, the colour, a heart print
func _tshirt(p: Vector2, w: float, ang: float, col: Color, a: float) -> void:
	const S := [Vector2(-0.14, -0.45), Vector2(-0.32, -0.41), Vector2(-0.5, -0.27), Vector2(-0.41, -0.07), Vector2(-0.29, -0.13),
		Vector2(-0.29, 0.45), Vector2(0.29, 0.45), Vector2(0.29, -0.13), Vector2(0.41, -0.07), Vector2(0.5, -0.27),
		Vector2(0.32, -0.41), Vector2(0.14, -0.45), Vector2(0.0, -0.36)]
	var pts := PackedVector2Array()
	for v in S: pts.append(p + (v as Vector2).rotated(ang) * w)
	m.draw_colored_polygon(pts, Color(col, a))
	pts.append(pts[0])
	m.draw_polyline(pts, Color(col.darkened(0.45), a), maxf(1.0, w * 0.04))
	_heart(p + Vector2(0, 0.06).rotated(ang) * w, w * 0.11, Color(1, 0.2, 0.5, a) if col != SHIRT_COLS[2] else Color(1, 1, 1, a))

func _fp_ss(p: Vector2) -> float:
	return clampf((p.y - FOOT_Y) / (HERO_TOP - FOOT_Y), 0.0, 1.0)

func _fp_field(R: float) -> void:
	m.draw_texture_rect(vp.get_texture(), Rect2(0, 0, R, m.FH), false)
	_props_draw(true)
	for s in sparks:
		var q := _pj(_fp_w(s.p, _fp_ss(s.p)))
		if q.z <= 0.0 or q.x < -90.0 or q.x > R + 90.0 or q.y < -90.0 or q.y > m.FH + 90.0: continue
		var p := Vector2(q.x, q.y); var k: float = q.z
		var a := clampf(s.life * 2.0, 0.0, 1.0)
		if s.k == "heart": _heart(p, 5.0 * k, Color(s.c, a))
		elif s.k == "star": _star(p, 5.0 * k, s.life * 6.0, Color(s.c, a))
		elif s.k == "splat":
			var fa := clampf(s.life / 0.6, 0.0, 1.0)
			var grow := 1.0 - exp(-(3.6 - s.life) * 6.0)
			_puddle(p, (6.0 + 5.0 * grow) * k, (1.6 + 1.0 * grow) * k, float(s.sd), float(s.dir), fa)
		elif s.k == "log":
			var fa := clampf(s.life / 0.6, 0.0, 1.0)
			var sq := 0.22 + 0.3 * exp(-float(s.age) * 9.0) * cos(float(s.age) * 26.0)
			_turd(p, 6.0 * k, float(s.ang), float(s.sd), sq, fa)
		elif s.k == "chunk":
			var fa := clampf(s.life / 0.5, 0.0, 1.0)
			var r: float = s.r * k
			m.draw_circle(p, r + 0.6, Color(POO[0], fa))
			m.draw_circle(p, r, Color(s.c, fa)); m.draw_circle(p + Vector2(r * 0.6, r * 0.2).rotated(float(s.sd)), r * 0.7, Color(s.c, fa))
		elif s.k == "drip":
			var fa := clampf(s.life / 0.5, 0.0, 1.0)
			var r: float = s.r * k
			var st := clampf(s.v.length() / 160.0, 0.0, 1.5)
			_ell(p, r * (1.0 - 0.25 * st), r * (1.0 + st), Color(s.c, fa))
		else: m.draw_circle(p, 2.0 * k, Color(s.c, a))
	# bullets far to near, each at its depth: they swell as they come at you
	var list: Array = []
	for bl in bullets:
		var y0: float = float(bl.get("y0", FOOT_Y))
		var s := _fp_s(bl.p, y0)
		# v44: the stage end of the path never drops below the spawn height, so a shot aimed down at the hero flies
		# straight out at the eye instead of diving under the stage and climbing back up (user: "bounces off the stage")
		var w := _fp_stage(Vector2(bl.p.x, minf(bl.p.y, y0))).lerp(_fp_plane(bl.p), s)
		var q := _pj(w)
		if q.z > 0.0 and q.x > -90.0 and q.x < R + 90.0 and q.y > -90.0 and q.y < m.FH + 90.0: list.append([s, q, bl, w])
	if list.size() > 1: list.sort_custom(func(x, y): return x[0] < y[0])
	for it in list:
		var bl: Dictionary = it[2]; var q: Vector3 = it[1]
		var p := Vector2(q.x, q.y)
		# v47: true perspective growth on top of a base size: about 0.8x the field size leaving the stage, 1.6x at the
		# hero's plane (the hitbox stays the field's, smaller than the sprite), more as it flies past
		var k: float = 0.6 + minf(KH * U * q.z, 3.0)
		var r: float = bl.r * k
		_shadow(it[3], r)
		match bl.k:
			"heart": _heart(p, r, bl.c)
			"kiss":
				_heart(p, r + (2.0 + sin(t * 10.0)) * k, Color(1, 1, 1, 0.8)); _heart(p, r, bl.c)
			"star": _star(p, r + k, bl.spin, bl.c)
			"turd":
				m.draw_circle(p, r * 1.6, Color(1, 0.85, 0.5, 0.22))
				_turd(p, r, float(bl.spin) * 0.7, float(bl.get("sd", 0.0)), 0.0, 1.0)
			"stink":
				for j in 3:
					var o2: Vector2 = Vector2.from_angle(float(bl.spin) + TAU * j / 3.0) * r * 0.45
					m.draw_circle(p + o2, r * 0.75, Color(0.5, 0.72, 0.18, 0.42))
				m.draw_circle(p, r * 0.5, Color(0.72, 0.88, 0.3, 0.6))
			"tape":
				m.draw_set_transform_matrix(Transform2D(float(bl.ang), p + m.draw_off))
				m.draw_rect(Rect2(-r, -5 * k, r * 2.0, 10 * k), bl.c)
				m.draw_rect(Rect2(-r, -5 * k, r * 2.0, 10 * k), Color(1, 1, 1, 0.8), false, 1.0)
				m.draw_set_transform(m.draw_off)
			_:
				m.draw_circle(p, r + 1.5 * k, Color(bl.c, 0.35)); m.draw_circle(p, r, bl.c); m.draw_circle(p, r * 0.45, Color(1, 1, 1, 0.9))
	_laser_draw()
	_props_draw(false)
	_slap_draw()
	# the hero is the camera: a reticle marks where a hit lands, the screen edge flashes red on a hit
	var cq := _pj(_fp_plane(core()))
	var c := Vector2(cq.x, cq.y)
	for sm in smears:                                                      # v47: a lob that hit, splattered on the view
		var fa := clampf(float(sm.life) / 0.8, 0.0, 1.0)
		for j in 7:
			var o := Vector2.from_angle(float(sm.sd) + j * 2.4) * (8.0 + 14.0 * fposmod(float(sm.sd) * (j + 1), 1.0))
			var rr := 9.0 + 7.0 * fposmod(float(sm.sd) * 3.1 * (j + 2), 1.0)
			var run := (1.6 - float(sm.life)) * 12.0 * fposmod(float(sm.sd) * 7.3 * (j + 1), 1.0)
			_ell(c + o + Vector2(0, run * 0.5), rr, rr + run * 0.5, Color(POO[1 + j % 3], 0.85 * fa))
		_ell(c + Vector2(-4, -5), 6.0, 3.5, Color(POO_SHEEN, 0.4 * fa))
	var blink := inv > 0.0 and int(t * 20.0) % 2 == 0
	var rc := Color(1, 0.3, 0.3, 0.9) if blink else Color(1, 1, 1, 0.75)
	m.draw_arc(c, HERO_R + 3.0, 0.0, TAU, 24, rc, 1.5)
	for j in 4:
		var dv := Vector2.from_angle(TAU * j / 4.0 + PI * 0.25)
		m.draw_line(c + dv * (HERO_R + 6.0), c + dv * (HERO_R + 12.0), rc, 1.5)
	m.draw_circle(c, 1.5, rc)
	if inv > 0.0:
		var va := 0.35 * inv / IFRAMES
		for j in 6:
			var e := 6.0 + j * 7.0
			var col := Color(0.9, 0.05, 0.1, va * (1.0 - j / 6.0))
			m.draw_rect(Rect2(0, 0, R, e), col); m.draw_rect(Rect2(0, m.FH - e, R, e), col)
			m.draw_rect(Rect2(0, 0, e, m.FH), col); m.draw_rect(Rect2(R - e, 0, e, m.FH), col)
	if stuck > 0.0:                                                        # taped up: strips across the view
		var sa := clampf(stuck, 0.0, 1.0) * 0.5
		m.draw_set_transform_matrix(Transform2D(-0.35, c + m.draw_off))
		m.draw_rect(Rect2(-R, -14, R * 2.0, 28), Color(0.85, 0.95, 1.0, sa))
		m.draw_set_transform_matrix(Transform2D(0.3, c + Vector2(0, 40) + m.draw_off))
		m.draw_rect(Rect2(-R, -10, R * 2.0, 20), Color(0.85, 0.95, 1.0, sa * 0.8))
		m.draw_set_transform(m.draw_off)
