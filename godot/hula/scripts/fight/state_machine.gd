extends Node
# Which script runs each state. A state name is what me.st holds; several names may share a script.
const STATES := {"idle": "idle", "walk": "walk", "dash": "run", "run": "run", "skid": "run", "crouch": "crouch", "squat": "jump", "air": "fall", "land": "land", "attack": "attack",
	"hurt": "hitstun", "tumble": "hitstun", "down": "hitstun", "getup": "hitstun", "dodge": "dodge", "roll": "dodge", "airdodge": "dodge", "guard": "shield", "guardhit": "shield", "stun": "shield", "gdrop": "shield", "pdash": "shield", "reset": "hitstun",
	"glide": "glide", "gift": "gift", "grab": "grab", "hold": "grab", "pummel": "grab", "throw": "grab", "held": "grab", "ledge": "ledge_grab", "ledgeup": "ledge_grab", "ledgeroll": "ledge_grab", "charge": "power", "power": "power", "taunt": "power", "toss": "power", "dead": "away", "scene": "away", "float": "away"}
var _states := {}

func _init() -> void:
	for n in STATES: _states[n] = load("res://scripts/fight/states/%s.gd" % STATES[n]).new()
func step(me) -> void: _states[me.st].step(me)
