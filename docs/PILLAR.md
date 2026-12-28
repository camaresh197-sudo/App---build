# The Pillar of Jeff (v57) — first-person robot-suit boss level

Map node `a3_4b` ("THE PILLAR OF JEFF", `"pillar": true`), right after the `a3_4` boss duet and before `a3_5`.
Level script: `godot/hula/scripts/pillar.gd` (extends Node; owned by `main.gd`'s `boss` slot like `boss.gd`/`anthem.gd`).
Quick start: `godot --path godot/hula -- --pillar` (or via the map: The Reckoning → THE PILLAR OF JEFF → RIDE!).

## What it is

First-person boss fight vs **GIANT ROBOT JEFF** as the hero's robot suit (**STEEL SUIT**, the Hula Vaquero hero as a chunky
super-robot, `art/robot_suit.glb`), set inside the **Jeff & Patrick song hall** reused as the Pillar stadium (`scripts/boss_hall.gd` in `pillar_mode`; the open `art/pillar_arena.glb` stadium is no longer loaded).

### Opening cutscene (150.57 s, skippable) — restaged 2026-12-22

Rendered live in the level's own SubViewport. 134.4 BPM, beat 0.4464 s, 32 beats (14.2857 s) per section.
**Code:** `scripts/pillar_show.gd` stages everything from the drop on (`scene(tm)`; Act 1 and S2 stay in `pillar.gd _intro_scene`);
`scripts/pillar_moves.gd` is the dance engine (key poses + 2-bone IK, planted feet, one pose per beat, used by the crew and the suit);
`scripts/robot_shell.gd` dresses robot Jeff and the hero suit. `_start_climb()` calls `show.stop()`: everything the show moves or
shows must be put back there (skipping and playing to the end must leave the same state).
**Voices:** Jeff = SoulX-Singer Jeff; every hero line = the suit's robot voice. Texts: `data/data_pillar_audio.json` `intro.captions` (30 cards)
and `FALL_CAPS` in pillar.gd (same list, fallback). Section times: `intro.marks`.
**Mouths:** `data/data_pillar_lips.json` (made by `tools/pillar_audio/lips.py` from the vocal takes) moves Jeff's jaw and the suit's LED mouth.
**Crew:** (slot 1 = El-Taquito Hombre, `scripts/pillar_taquito.gd`, 30k model from `tools/taquito`) 8 dancers in formations (V, line, wings, arc), one move for all per 8-beat block (`CREW` table), the two sides mirrored.
Bloom (`_glow_set`) is for the hero shots only and is off in gameplay.

| Time (s) | Beat | What you see |
|---|---|---|
| 0.0–22.0 | **Act 1 — the 238 m pillar rises through the hall roof / Jeff is alive** | Enclosed duet-hall stadium: steep horseshoe stands full of fans, walls, roof trusses + a breakable roof cap (lamp-bead ring) over the centre. 0–1.5 s: wide empty-hall shot from the upper tier (roof cap intact, pillar hidden below the floor at `RISE_DROP = -(TOP_Y+16) = -254`, nothing peeks over the pit). 1.5–8.8 s: the pillar rises **~254 m in one smooth continuous push** (C2 smootherstep + 1.8 % settle, no stepped bursts; streaming shockwave rings every 0.62 s, 44 rock chunks with scaled arcs, fast dust columns, glowing base cracks, rumble + continuous shake); at `ROOF_BREAK_RU` 0.172 (≈3.7 s, `ROOF_TOP_HIT` 36.5) the stage crest **punches through the roof cap** — cap hidden, 34 roof shards burst/rain down, dust puffs at the hole, shockwave ring, flash + strong shake, a dusk light shaft pours through the torn hole and the ragged truss rim stays open while the stage shoots ~200 m up into the sky. Camera ride: opening spectator shot in the upper tier → drift in to the roof break → dart up through the hole and chase the stage up the shaft (~3.6 m above the deck, wind streaks) → settle on the stage-front framing by ≈10.5 s; lamps come on at 9.2 s. **Jeff lies face-down/hunched in the end pose of `duo_punch`** (how Patrick's groin punch left him, held frozen), then rewinds the clip to push himself up (11.6–13.1 s), points and sings **"I'm not dead mother fucker. I'm gayest of all!"** (14.6–20.4 s); green fog 20.6–22.0 s. From 10.3 s `show.act1()` covers him close: low on him face-down, orbit as he pushes up, face close-up while he sings, hero shot, crane up (no green fog). |
| 22.0–36.3 | **S1 the show opens** | LED dance floor, thin beams, a sea of clouds. The crew comes up on lifts pair by pair into a V; tracking shot; Jeff close-up; low shot with everyone in one line. |
| 36.3–50.6 | **S2 Jeff reprise — GIANT ROBOT JEFF** | "Gayness is the best trait of all!" / "I am the king — and I'm ten feet tall!" — from —41.7 s his mech armour **slams on group by group** (5 stages): each group pops in with an overshoot bounce (scale 0.2–1.18–1), spin/offset, flash, shockwave ring, sparks, "CLANK!" popups, camera kick/FOV/roll; his scale swells 1.55 — 2.6 and he flexes. **No hero suit on screen.** |
| 50.6–64.9 | **S3 taunts, one picture per line** | "tall tall tall": he grows on each word. "Robot anus": rocket blast knocks his left side of the crew over. "Try to climb": a googly-eyed turd falls down the shaft and lands by the hero's chair. "Rainbow": rainbow over the stage, the crew bows in a ripple. |
| 64.9–79.1 | **S4 why he gets the suit** | Red alert at the chair; suit parts come down along the tower like meteors; Jeff and the crew shout GO; the parts dive round the pillar into the arena. |
| 79.1–93.4 | **S5 the suit is built on the hero** | In the hangar the real hero dances (`S5A`) and sings; the helmet drops on first (`PRE` = 3 beats before the section, so it is on, lit and singing in the suit voice at the first word), then boots, shins, hips, the groin guard (its own part, `groin`, locks on the belt), chest, pack and arms; each locks onto the limb it belongs to, at his size, and moves with it. `Moves.hero_joints()` poses him, `Moves.worn_globals()` puts the parts on the same joints (`WEAR`: joint, scale, offset per part). |
| 93.4–107.7 | **S6 suit up, sunburst dance** | The fists close the suit ("SUIT UP!"; from there he is inside); four ratchets grow the worn suit to full height (`suit(..., own)` 0 → 1); spin, then the dance in front of the sunburst. |
| 107.7–122.0 | **S7 parts check, launch** | Fist / boot / chest checks, charge, out through the hangar roof and up through the arena floor. |
| 122.0–136.3 | **S8 dance battle** | Landing; suit and Jeff answer each other line by line; "THRUSTERS ON!"; launch. |
| 136.3–150.6 | **S9 why he takes the lift** | Liftoff from the dance-off; he never gets more than a third of the way. Jeff looks over the lip, backs to the edge and shits on him (the S3 threat), "Get off my stage, bitch!"; it splats the suit, thrusters die, he drops back down into the seat lift still suited: "Ow! My ass!", "THRUSTERS OFFLINE. TAKE THE LIFT!" White flash, gameplay. |

### Gameplay

**Dressing** (`pillar.gd dress` = a second `pillar_show.gd`): the climb's sky changes with height (`CLIMB_SKY`: dusk, pink, violet with
stars, blue, sunset) and passes a cloud layer, quarter-height rings, balloons, the show's blimp, a mirror ball and fireworks. In view are
the suit's forearms and fists (`fp_hands`, a jab per shot, raised on guard). The duel has the cutscene's LED floor, beams and cloud sea, and the
crew dancing in one unison arc behind Jeff. 

**Climb course and boss rounds** (2026-12-22, `scripts/pillar_play.gd` = `pillar.gd play`; meshes and shaders in `scripts/pillar_fx.gd`):
- *Climb* (`COURSE`): lines of boost rings (+speed, +TURBO), mirror-tile walls (circle to the gap or PUNCH through), laser spinners, a mirror
  ball to punch to pieces, gold notes to punch back at Jeff (never below `CLIMB_FLOOR`). TURBO (SHIFT / button, meter full) = a ram through everything.
  Behind it all the aurora vortex (`Fx.VORTEX`, colours by height in `VCOL`, noise baked once in a 128 px texture).
- *Boss*, 3 x 1000 HP, a 4 s transition between rounds (`start_trans`), own sky, floor, attack list (`SEQ`) and music layer each:
  1 **POPSTAR JEFF** notes, laser, shit, bass; gold notes go back with a well-timed GUARD. 2 **DJ JEFF** plays behind decks with headphones on
  (`_booth_tick`): sound cage + 3 amps (twice), throws records, dance-floor lanes burn on the beat (strip above the hands shows them).
  3 **HEARTBREAKER JEFF** the shell blows off, his real head and arms, heart exposed: guard on the ring as he lunges = parry, heart open, big damage;
  dash the heartquake rings and the sweeping love beam. HP 0: mash (F / E / SPACE / tap) to grab the heart.
- *Outro* (`scripts/pillar_outro.gd`, 46.1 s, skippable): he rips the heart out, Jeff shrinks and sings himself to death over it with the crew holding
  candles, the hero crushes it (glitter), Jeff drops, lifts only his head for "...Encore?", drops again. Song, captions, lips and marks come from
  `tools/pillar_audio/build_outro.py WORK` (`data/data_pillar_outro.json`); every cut is on a mark. In the outro Jeff's AnimationPlayer runs in MANUAL
  mode: poses are held frames and bones may be moved on top.
  Since the user's 2026-12-22 notes: his chest gushes cartoon blood (`_blood`: drop pool, two streams, splats, growing puddle), he sways (`_sway`) and his
  knees give (`_legs`, foot IK); he drops to his knees in "So cold... so gay...", sings "Gayness never dies" there, never stands again and falls on his face from them. Lying = `_lie()` + `_nod()`
  (chest and cheek ON the show deck, `DECK` = TOP + 0.078, checked per frame against the skinned vertices).
  The heart is the glossy showman's heart (gold valves, rhinestones); a flesh one was tried and dropped by the user (commit ec98bd8c, W374). It beats the hook "I am Jeff and I'm so gay" (`HOOK`: 7 even beats + rest = one
  bar, on the hook's notes G B D G A F# D) from a CC0 heartbeat recording: one bar alone and loud (mark `beat` 5.0 s), then quiet under the song until `squeeze`. Length 46.1 s.

2. **Climb ("stage lift")** — you start seated in the ride seat: the parked seat pod lifts off at the pillar base and circles the
   238 m pillar (TOP_Y 238 = ~200 m above the hall roof hub) at r = 17.5 m (**about a minute to the top**: A/D or ◀ ▶ circle; hold W/Space/▲ to rise at 3.94 m/s = 236 m in ~60 s; hold S/↓ at 8 m/s for a fast vertical drop (dodges a lane/volley but costs ~2 s to regain).
   **The top is hidden at first**: a warm golden sunset haze (`CLIMB_FOG_TOP` 0.011, depth fog + sky blend, `_climb_haze()`) hides the
   stage 236 m up (~7% visible through 236 m of fog) and the shaft recedes into the glow; the haze stays full to `CLIMB_CLEAR_Y − 70`
   (148.6 m) then fades over the last 70 m and is clear at `CLIMB_CLEAR_Y = CLIMB_Y1 − 20` (218.6 m) — cleared on `_enter_fight()`.
   `_climb_cam` aims up the shaft but clamps pitch to ≤66° above horizontal (a raw look-at from 236 m below would point at the zenith
   and spin the world); the shooting reticle/lock-on brackets appear only in the duel.
   Giant Robot Jeff roams the stage lip tracking you around the rim. **The climb is climbing + dodging only — no shooting and no
   shoot-stagger** (reticle/FIRE button/firing are off until the duel; Jeff staggers only from duets / cage break). Scripted attack
   order in 3 phases by height (`CLIMB_SEQ`, boundaries `CLIMB_STAGE_H` = 0.36/0.70 of the span ≈ 87.6/167.8 m): **<87.6 m**
   `shit, bolts, notes, sweep` · **87.6–167.8 m** `sweep, volley, shit, notes, twin_sweep, bolts` · **167.8–238 m**
   `twin_sweep, shit, volley, notes, sweep, bolts` (shorter windups each phase; ~10 releases in 60 s: ≈6.1/11.4/16.1/23.3/28.3/
   34.3/41.0/46.0/54.9/59.9 s, beams restart ~1.2 s after they end and duets re-arm within ~1.8 s, SHIT STORM at ≈17/85/155/209 m,
   last release ~2.7 s before the top). Hazards are scaled to the 3.94 m/s climb: the note fan keeps a constant ~1.0–1.2 s flight
   (speed = distance/flight, 4–260 m/s; climbs from Jeff, trails as 2D streaks), climb notes hit on horizontal radius + a ±3.3 m
   vertical window around the eye, drops aim at eye + 0.6·climb_vel·fall_time with a ±3.4 m impact window, NOTE WALL targets the
   predicted eye height, and SWEEP beams track the player's height (`beam_y = climb_h` every tick) so you cannot out-climb them.
   Attacks: **SHIT STORM!** (`pillar_shit` + `shit_call` + `fart`, amber screen flash, brown turd
   drops with amber warning columns / dark-outlined rings + splat overlay; 1 wave in phase 0, 2 live-aimed waves in phases 1–2 —
   wave 2 re-farts, re-flashes and banners "SHIT STORM! WAVE 2!"), **note bolts** (lead-aimed fan), **note rain** (3–4 ring-marked
   drops), **NOTE WALL** (ring volley from the pillar with one safe gap: HUD "DODGE ◀/▶" + big arrow + green SAFE GAP ring +
   bottom compass strip "L · you · GAP · R"), **SPOTLIGHT SWEEP** (pink beam) and **TWIN SWEEP** (pink + cyan beams 180° apart) —
   big pulsing HUD arrow + "CIRCLE ▶/◀ WITH THE BEAM(S)!" (beams start 1.35 rad behind and sweep at 0.9/0.82 rad/s vs your
   1.15 rad/s circle; because they follow your height the dodge is circling with them — a fast S-drop slips lanes/volleys/notes
   vertically but not the beams). Readability in the haze: amber lane columns + outlined rings on drops, a bottom lane strip
   "L · YOU · R" showing amber (turd) / yellow (note) / pink (falling note bolt) danger markers or the green NOTE WALL GAP,
   "◀◀ / ▶▶ / ▼" lane arrows from the reticle, "SHIT STORM! MOVE OUT OF THE LANE!" / "DODGE!" prompts, thick red screen-edge
   pulse + white flash on a hit (11–12 dmg, 0.7 s mercy window), clean dodges pop "NICE DODGE! +60".
   **Ascent feel**: every 3rd neon shaft band (12 m gameplay bands at y = 6, 18, …, 234, `CLIMB_BANDS` 20) pulses the HUD ruler
   + a light line sweeps up the screen with a low clank/servo tick (alternating); milestones at 25/50/75/93% of the span
   (≈61.5/120.5/179.5/222 m) banner "25% — HEATING UP!" (+150), "50% — HALFWAY!" (+250), "75% — FINAL RUSH!" (+350),
   "93% — ALMOST THERE!" (+400); the top HUD has a 236 m altitude ruler under the Jeff plaque (stage-coloured fill, 20 band ticks,
   duet diamonds, milestone pips, player cursor + "x m" readout, pink Jeff marker at the top);
   `_play_draw` adds faint sweeping searchlight wedges, wind streaks that grow with speed/stage, and `_climb_cam` gets a small
   lateral/roll/fov kick on attack releases, band crossings and hits; the lift opens with "STAGE LIFT RISING!" then
   "DODGE! DON'T GET HIT — REACH THE TOP!". Three **DUETS** at 30/56/81% of the climb (≈73.4/134.8/193.8 m, ~18.1 / 33.6 /
   48.6 s): karaoke card + SING button; answer in time for PERFECT/NICE HARMONY (heal +8, score, 1.8 s stagger); a missed duet
   retries 3.5% (~8.3 m) higher. Reaching the top
   leaps you out onto the centre stage.
   **Night-sky / lift visuals** (cheap 2D overlay + 9 lazily built neon tori under `world`): 52 twinkling stars that come out as
   the haze thins, a ringed planet, slow drifting cloud bands, twinkling far LED strips, an altitude wash (cool violet low, warm
   gold high), passing floor-light bars + heat-haze shimmer near the bottom, thruster sparkles at the seat-pod corners, and 9
   pulsing energy rings scrolling the full 238 m shaft (`_ensure_climb_fx` / `_climb_fx_tick`).

### Backup dancers (anime pop-idol troupe)

- **8 random low-poly, low-res dancers** on the centre stage flanks around Jeff (`_build_dancers` / `_dancer_build` / `_dance_tick`,
  parented under `stage_grp` so they rise with the stage and stay hidden in the black-void shots). Flank arcs 1.30–2.04 rad left
  and right, r 5.75–7.5 m — the front cone stays clear of Jeff, the duel camera arc and the amps/speakers.
- **Random each run** (`PILLAR_SEED=N` for a repeatable set): skin tone, dyed hair, top/bottoms/boots/accessory colours (camp palette
  + skin/harness shirtless option), husky vs slim build, height 0.9–1.1, mustache, lips, shutter shades, hat (none / sombrero /
  cap / party cone / leather cap / headband+bow), and a glowing **penlight** in one hand on ~72% of them (unshaded neon stick).
- *(The three points below are GAMEPLAY only; in the cutscene `pillar_show.gd crew()` drives the dancers.)*
- **Dance to the beat (134.4 BPM, `BEAT2`)**: intro beat = `(intro_t − mk_drop) / BEAT2` (they pop in at the drop 22.0 s; hidden
  before it), gameplay beat = `loop_t` since `_loop_start()` (reset on each loop wrap, 16 bars). 10 styles → 8 picked per show:
  step-touch + side raise, overhead clap + hip pop, disco point (Saturday-night fever), vogue arm frames, twerk (turned round,
  double-time booty bounce), running man, shimmy + jazz hands, the robot, **idol frame-face** (hand beside the eye, hip out,
  back-leg flick) and **heart hands** (overhead heart pushed on the beat). Every move uses beat-snapped envelopes (`pulse`, `up`, `sgn`,
  `quad`) so feet/arms land on the 1/3 and 2/4.
- **Formation regrid every 8 bars** (32 beats): front/back rows swap (`pa` → `pb`) with a 3-beat smoothstep slide; every dancer
  faces the audience angled ~24° toward Jeff.
- Idol-trope brief: frame-face + back-leg flick, heart hands, member-colour penlights, V/row formations regridded every 8 bars,
  "centre" Jeff flanked by the unit (sources: Wotagei, Japanese idol, TV Tropes IdolGenre/IdolSinger, Love Live!, Idolmaster,
  Uma Musume, Zombie Land Saga, Macross Delta, PriPara).
3. **Center stage duel** — camera on the stage (r = 8.4 m, 3/4 front arc, Jeff drifting on a 1.25 m sway):
   A/D or ◀ ▶ strafe, SPACE/SHIFT or DASH (3.8 m, 0.36 s i-frames, 22 oil), Q or GUARD (16 oil/s, ×0.22), click/F/FIRE (22 dmg, 0.28 s,
   ×1.5 on staggered Jeff, +combo score), E/tap/SING: duet. **No timer** — only armour 0 loses (main's HP bar, 100).
   Jeff HP 3 x 1000 (see *Climb course and boss rounds*) + COMBO counter. Moves: **rings** (3 lead-aimed orbs — "DODGE!" prompt when one is close), **LASER LOCK!**
   (warn "MOVE!" → lock "LOCKED — DODGE!" → fire), **SHIT STORM!** (3 lobbed turds), **BASS DROP! GUARD!** (twerk → shockwave with
   shrinking guard ring + "GUARD! [Q] or DASH" prompt; guard/dash or −16). In round 2: **SOUND CAGE!** — pink cage + 3 amps (5 hits each,
   ring-pip HUD meters); break all → −150, stagger, +500; **duet 4** (−220 + stagger on answer). At 0: mash, outro → `main._finish(true)`. Stars from armour (3 at ≥70, 2 at ≥40).
   Duel ambience: two beat-synced 3D stage rings breathing on `loop_t`/`BEAT2` (`_ensure_fight_fx` / `_fight_fx_tick`), a faint
   rotating 2D stage-spotlight cross, warm beat bloom + stage-rim arcs, a pink SOUND CAGE frame pulse.

## Controls

| Action | Desktop | Touch |
|---|---|---|
| Circle / strafe | A/D or ←/→ | ◀ ▶ buttons (hold) |
| Rise / descend (climb) | hold W / ↑ / SPACE; S / ↓ down | hold ▲ CLIMB; (no down button) |
| Fire (duel only) | click, hold LMB, or F | tap anywhere or hold FIRE (not shown in climb) |
| Aim / look | RMB-drag | drag outside the buttons |
| Punch / TURBO (climb) | F or click / SHIFT | PUNCH / TURBO buttons |
| Dash (fight) | SPACE or SHIFT | DASH button |
| Guard (fight) | hold Q | hold GUARD |
| Duet answer | E (or click) | SING button (or tap) |
| Skip intro / outro | SPACE / ENTER / click | SKIP button (top right) |
| Pause | ESC / P | main's pause button (not shown during the intro) |

`main.gd`: `handle_touch` hook in `_input` (hold zones), `hud_hidden()` hides main's HP/SCORE HUD during the intro, `--pillar` flag,
`PILLAR_*` env aliases, `data_map` node `a3_4b`, `map.gd` label, `sound.gd` SFX_LVL + gap entries.

## Audio (`data/data_pillar_audio.json`, `audio/pillar/`, `audio/sfx_*.ogg`)

- `pillar_intro.ogg` — 150.5714 s, 134.4 BPM (the 168 BPM song slowed 20 %), vocal-forward mix at RMS ≈ −19 dBFS, peak 0.82
  (bed auto-balanced to +5.5 dB under the vocal; thinner/calmer than v1 because the first mix was overwhelming).
  Act 1: wind, rising machinery rumble 1.5–8.8, settling thud, light flicker, pad, JEFF sings "I'm not dead mother fucker. I'm gayest of all!"
  14.6–20.4, riser, drop 22.0. Sections s1–s9 in the table order (s1 = Jeff verse, s2 = reprise + "ten feet tall", s3 = 4 new crude
  tower taunts, s4 = GO hook, s5–s8 hero verses, s9 = finale hook "GO! GO! GO!" ×2 + "GO! GO! GO! — REDLINE ROCKET!" + crash).
  **Voices:** Jeff's lines (Act 1, S1-S3, GO hooks, taunts, duet calls) are SoulX-Singer Jeff; hero lines (S5-S8 + last S9 card) and the suit barks/duet answers are the robot-vocoder SUIT voice (Piper ryan-high + ring-mod).
- `pillar_fight_loop.ogg` — 134.4 BPM, 16 bars, 28.5714 s (1,260,000 samples), seamless, quiet background bed (RMS ≈ −21.4 dBFS).
- `jeff_vox` (13, all SoulX Jeff, crude/vulgar/gay-bragging): `taunt_1..12` + `shit_call`. Duet calls (Jeff) + suit answers (vocoder).
- SFX: `suitup`, `charge`, `punchfire`, `clank`, `servo`, `boost`, `spark`, `bonk`, `block`, `alarm` (+ reused `fart`, `plop`, `splat`,
  `thud`, `whoosh`, `power`). In-level levels: intro −3.5 dB (`AnthemVox`), loop −11 dB (`AnthemMusic`), Jeff vox 0 dB, suit answer −1 dB.
- Regenerate: `tools/pillar_audio/README.md`.

## Models / set pieces
- `art/robot_suit.glb` — **STEEL SUIT** hero mech (charro sombrero, bronze face + mustache + black hair, cyan robot eyes, crimson charro
  jacket with gold vines, serape roll, saddle-pack + thrusters; 29 mesh nodes, **300,936 tris**, 6.4 MB). Detail passes:
  v2 per-face smooth shading for round primitives (boxes/prisms stay crisp), sombrero 24-seg, beads ico 2, mustache smooth tubes,
  Gold/Steel metallic .45/.55 (18,148 tris); **v3**: proper gauntlet fists (rounded palm/back-of-hand, 4 curled 3-segment fingers
  with knuckle row + gold studs, wrapping thumb, leather back plate with conchos, gold wrist cuff), 18-sided oval faceplate with
  sculpted eye sockets, arched tube eyebrows, nose + smile arc tubes, continuous Catmull-Rom gold vines with tendrils/leaf diamonds,
  hat-band conchos, layered belt buckle, 16-seg serape roll / thrusters with nozzle rings + rivets / shoulder discs with conchos,
  boots with gold toe guards + spurs (26,252 tris); **v4 300k-face pass**: tessellation up via helper multipliers (cyl x5, lathe x6,
  torus maj x4/min x2, tubes x3 sides x3 samples, ico +1, rounded-box bevels 5-7 seg, rounded-corner block lofts) plus fine detail:
  braided gold ropes (brim/hat band/inner brim/collar/hem/sleeves/cuffs/wrists/shoulders/boots), gold zigzag ribbon + 12 conchos +
  beads + crown diamonds + weave ridge rings on the sombrero, ico-5 smooth eyes with iris rings, combed 5-strand mustache + brow/hair
  strand grooves, eyelids, smile dimples, individual robot teeth, 36-sided faceplate, necklace cord + gold spacer beads, 3-strand
  serape braid + spiral ends, 16 thruster fins + nozzle bolts, shoulder/hub filigree, knuckle rings + curved glove ribbing +
  nail-fold arcs + leather plate stitch studs + steel diamond inlay on the fists, belt/boot/spur/concho bead rows + sole tread lugs, sun-brooch bead ring
  (300,520 tris). **Hoop removal:** the green striped hula hoop was removed per user (no hoop geometry; belt/serape/waist intact;
  hoop material defs left unused, GLB carries 10 used materials; freed tris re-spent with cylinder segs x6 -> **300,936 tris**, 6.36 MB).
  `tools/pillar_suit/build_suit.py`, `docs/PILLAR_ROBOT_SUIT.md`, previews
  `preview/pillar_suit/`. Raw GLB faces −Z; the level rotates it PI to face the +Z camera (docs are right; the old "renders toward +Z
  at rotation 0" finding note was wrong).
- `art/jeff_boss.glb` — Jeff + 8 new `pillar_*` clips (50 anims total), `tools/pillar_anims/`. **GIANT ROBOT JEFF** = 193 mech armour
  primitives bolted onto Jeff's bones via BoneAttachment3D (`_build_robot_jeff`), `JSCALE = 2.6` (~5.65 m), `JSCALE_SMALL = 1.55` before
  growth, `_jchest()` = 1.26·scale + 0.22; `_armor_stage(0..4)` reveals it. **500,358 tris total** = Jeff's own 38 meshes / 215,818 tris
  (GLB untouched) + 284,540 tris in the armour; `_build_robot_jeff` prints a `pillar: robotjeff armour=... jeff=... total=... prims=...`
  line at load. Every part still goes through `_aj` -> `[mesh, grp, rest]` so `_armor_slam` / `_armor_stage` / `_robot_set` pop each
  group unchanged. **v4 IDENTITY REDESIGN (Jeff as a camp super-robot, his own look preserved):**
  - HEAD: his own pink hat mesh stays the dominant silhouette; removed the old crown band/3-spike tiara/opaque cyan goggle visor/ear
    pods/boom mic/halo. Hat robot-ified instead: gold hat band torus around the crown base + 4 gold conchos + gold heart-buckle
    ring/gem at the front + 2 slim gold antennae with pink/cyan orbs at the sides. His face stays clear: his pink heart sunglasses
    are kept visible inside thin glowing cyan robot EYE-RIMS (oval tori around each lens), open gold headset arms run from the
    lens temples back over the ears to a cyan ear bead, and two small pink cheek-guard fins sit behind the jaw (no plate over
    eyes/brows/lips/mustache or hair; note the actual Jeff model has platinum/blonde hair, not dark).
  - OUTFIT ECHO: hot-pink + deep-magenta strapless bustier plate (his crop top) with rounded bust bulge, gold sweetheart-neckline
    V bars, big dark-gold 3-lobe HEART emblem with glowing pink core + shine (his top's heart, replaces the old ringed red
    reactor), gold hem band, 4 rainbow serape glow stripes, pink open-jacket lapels with gold braid + embroidery swirl rings +
    conchos, gold bolo/brooch heart gem at the neckline; cream robot torso + bare-midriff cream belly with ab plate and waist
    pistons; gold metallic shorts (G2 ellipsoid) + oval gold belt torus + heart buckle ring/gem + belt studs + pink tassets/chaps
    with gold hems + heart studs; pink thigh-high sock cuisses/greaves with white sock bands and white 3-lobe HEART emblems on
    the shins (his socks), gold knee caps + heart gems, gold ankle cuffs, steel knee/elbow ball joints, pistons + gold rings;
    WHITE robot cowboy boots with gold sole + gold toe cap, cyan toe light, gold buckle ring + heart gem, gold spur straps +
    gold rowel rings + heart rowel studs at the heels; pink sleeve gauntlets + cream cuff plates + gold elbow cuffs, ASYMMETRIC
    bracelet cuffs (right wrist gold, left wrist blue — his wristbands), cream boxing-glove fists with gold glove cuffs, pink
    knuckle plates + heart gems + gold studs; pauldrons = big pink 96x48 domes with gold equator tori, a MINI PINK COWBOY HAT
    (brim disc, crown, gold band, heart gem, pink feather) on each shoulder, gold spike fins + heart poms, gold-ringed heart
    emblems; rainbow SERAPE FAN on the back = 6 angled panels (red, orange, yellow, green, blue, violet = his cape order) with
    gold tassel orbs and a gold clasp bar behind the shoulders, plus dark jetpack + twin steel thrusters (flame cones + cyan cores)
    and back orange/cyan thruster flames under the serape.
  - GROUPS: grp0 torso core (bustier + heart + belly + jetpack/thrusters); grp1 jacket/trim (sweetheart bars, hem, serape stripes,
    lapels, braid, swirls, conchos, brooch); grp2 pauldrons (joints, domes, equator, mini hats, spikes, poms, emblems) + arms
    (pistons, gauntlets, cuffs/bracelets, gloves, knuckles, studs); grp3 hips/legs/boots (shorts, belt, buckle, tassets, leg
    pistons, sock cuisses/greaves, white hearts, knee caps, ankle cuffs, white/gold boots, buckles, spurs); grp4 head/hat/serape
    (hat band, conchos, heart buckle, antennae, eye-rims, headset arms, cheek fins, rainbow fan panels + tassels + clasp, back
    thruster nozzles/flames).
  - TESSELATION (500k): `_amesh_ell` LOD table extended to res 0..7 (16x8=288, 24x12=624, 32x16=1088, 48x24=2400, 64x32=4224,
    96x48=9408, 128x64=16512, 56x28=3248): 128x64 glove fists, 96x48 torso barrel / bustier / heart centre / gold shorts / sock
    cuisses / pauldron domes, 64x32 bust bulge / gold heart lobes / belly barrel, 56x28 serape panels, 32x16 serape tassels; torus
    rings/rseg up to 64x24 (hat band, equator, belt), 48x16 (cuffs, bracelet cuffs, buckle, sock bands, ankle cuffs, eye rims,
    brooch); cylinders seg 40-48 with rings 6-8 (thrusters, pistons, knee balls, flame cones); `_amesh_tor` now takes an optional
    `scl` (oval belt + oval eye-rims) and `_amesh_rbox` beveled plates (12*n*n tris, n 5-10) for the bustier plate, sweetheart bars,
    gold hem, lapels + braids, ab plate, backpack body/cap/vent, gauntlets, cuff plates, knuckle plates, back plate, tasset/chaps
    plates + hems, greave, boots, soles, toe caps, spur straps, serape clasp and cheek fins.
  38 Jeff meshes + 193 armour = 231 MeshInstances; ~22 cached flat materials.
- `art/pillar_sunburst.glb` + `.json` — layered sunburst set (13,402 tris, 19 nodes: 3 ray families, discs, rings, bead halo, stars,
  clouds, pedestal; spin/pulse metadata). `tools/pillar_sunburst/`, `docs/PILLAR_SUNBURST.md`, previews `preview/pillar_sunburst/`.
  Loaded by `_load_sunburst()` (palette-recoloured with unshaded materials); legacy primitive burst fallback `_build_burst_legacy()`.
- **Stadium = the duet hall** (`scripts/boss_hall.gd` in `pillar_mode`, `_build_hall()`): the Jeff & Patrick song venue reused as the Pillar arena — horseshoe stands full of MultiMesh fans (shader bobbing on the beat, 8 cull cells in pillar mode), floor, walls/columns/catwalk, roof trusses + outer roof skin + a breakable inner roof cap (`roof_cap_root`: skin, cap trusses/ribs, 24 warm lamp beads) over the centre. The lowest 6 seating rows are omitted (`PILLAR_INNER_ROWS`) so the arena floor + the r 17.5 seat-lift orbit stay clear; the roof/truss hole radius is `HALL_ROOF_R = 21` m, cut in `_ceiling()` with ragged rim stubs/panels. Roof break: `_roof_break_time()` (bisection on `_rise_progress` at `ROOF_BREAK_RU = 0.78`) hides the cap and fires 34 roof shards + 10 hole dust puffs + flat/vertical shockwave rings + a dusk light shaft (`_update_rise_fx`), with crash sfx/flash/shake. `_hall_aftermath()` in `_start_climb()` puts the hall in its after-break state (hole open, cap hidden, debris gone) for every path into climb/fight; the hall lives under `world`, so `_void(true)` (S4b/S5–S8 black shots) hides it completely. Hall lights are 4 unshadowed omni washes in pillar mode; `_update_fx()` calls `hall.tick(t)` for the crowd shader. **Height (v60):** `TOP_Y = 238.0` (stage deck ~200 m above the hall roof hub), `CLIMB_Y1 = TOP_Y + 0.6`; shaft `ph = TOP_Y - 0.8` (237.2 m) carries **58 neon bands every 4 m** (y = 6 … 234; top ones tuck under the stage skirt) + the full-height vertical strips; `RISE_DROP = -(TOP_Y + 16) = -254`, roof break solved from `ROOF_TOP_HIT = 36.5` → `ROOF_BREAK_RU = 0.172` (`_roof_break_time()` ≈ 3.7 s); the Act 1 camera chases the rising stage up the shaft after darting through the hole; sun disc is offset by `+TOP_Y` and the 3D sky dressing (`_stars_root`: 84 stars + ringed planet) sits at `y = TOP_Y - 30` so stage-level S1–S9 keep their sunset sky + stars, while S3's wide card now looks along the 238 m tower; S4c's comet dives from y 120 through the hole.
- `art/pillar_arena.glb` + `.json` (legacy — no longer loaded; kept in repo) — sunset stadium (56,696 tris, 35 nodes: floor + emblem + hazard pit ring, lower/upper stands, 856
  crowd, roof ring + neon, 8 floodlight towers, 4 gate arches, LED boards, 2 jumbotrons, banners, mesas; centre clear r<21 m).
  `tools/pillar_arena/`, `docs/PILLAR_ARENA.md`, previews `preview/pillar_arena/`. Loaded by `_load_arena()` at the top of
  `_build_world()`; when loaded, the legacy primitive floor/stands/towers/hills/ridge are skipped (the outer ground disc, dark pit disc
  and yellow pit rim stay). `pillar_grp` (shaft + base + bands + neon strips; child `stage_grp` with deck, rings, skirt, speakers,
  spotlight cones, neon sign + Label3D) is the part that rises in Act 1.
- Seat-lift pod (`_build_seat_lift`) is parked at (0, 0, 13) in the cutscene and becomes the climb camera rig (`SEAT_EYE` 1.15).
- Compat: `SubViewport`/`World3D`, MSAA off, flat unshaded palette materials, `PILLAR_VS` env scales 3D pixels/unit (default 2).
- Hero-suit lifetime: the 300k-tri Steel Suit is only shown/processed in the intro cutscene (S5-S9a); `_start_climb()` calls `_suit_disable()` (hidden + `process_mode = DISABLED`, subtree never drawn, zero render/process cost in climb/fight) on every path into gameplay and prints `pillar: suit_off visible=false process_mode=4 in_tree=true children=1`; `_suit_*` entry points refuse to pose/show a disabled suit, `qa_info()` reports `suit_on/suit_pm/suit_vis`, and a fresh intro pass (`state == "intro"`) restores it.

## QA / render

- Headless bot: `godot --headless --fixed-fps 60 --path godot/hula -- OUT 0 pillar - bot god` (auto-skips the intro; the climb is a
  ~60 s dodge gauntlet up 236 m with 10 releases over 3 phases at 3.94 m/s, bot circles with the beams — no S-descent needed, so the
  non-god bot wins at ≈89.9 s / 97 armour / 0 hits / clean 10, `atks={shit:4,bolts:1,notes:1,sweep:1,volley:2,twin_sweep:1}`, miles 4,
  bands 20; `PILLAR_BOT_NODGE=1` strafes-climbs in-lane and takes 10 hits: SPLAT ×4, note-fan HIT, note-rain HIT, NOTE WALL HIT ×2,
  SWEPT, TWIN SWEEP SWEPT, proving every hazard connects; `PILLAR_BOT_NODESC` is now a no-op; full `nointroskip` run wins at ≈255 s
  under the 320 s shotter timeout). `climb bot god touch` passes (tap shows `fired=false` in climb by design); `fight bot god` wins
  at 27.5 s; `--import` rc 0 and `--smoke` 0 SCRIPT ERROR; `PILLAR_DBG=1` logs duets/attacks; `qa_info` prints atk counts/clean
  dodges/milestones/bands.
  (Never pass frame `times` with `--headless`: screenshots await `RenderingServer.frame_post_draw`, pass `-` instead.)
- Since 2026-12-22 the bot also plays the course and the rounds (`bot_climb`, `bot_fight`): full climb + fight + outro wins at t ≈ 154 s without god,
  100 HP left; `PILLAR_BOT_LAZY=1` (never punches or parries) wins with 39 HP; no input at all dies in 13-22 s in any round (`_hurt` scales damage per round). Args: `trans=2|3`, `grab`, `finish=SEC`, and `ocut` + times = outro stills by song time.
- Frames: `… OUT 0 pillar "1.2,4.6,25.0"` with a display (`skip=S` jumps `intro_t`/`t` to S); `climb bot god`, `fight bot god`, `cage`,
  `finish`, `climb=30`, `fight=1400`.
- Video/audio: `py tools/render_pillar.py out.mp4 --end 248 [--scale 1.0]` (`bot god nointroskip`, full cutscene + 60 s climb to the 238 m stage + duel; v9 preview `preview/pillar_qa/pillar_preview_v9.mp4`, 248 s window, audio 238.38 s, RMS -19.3 dBFS, peak -0.93 dBFS, 0 clipped).
  descends under twin sweeps) + duel; v5 preview `preview/pillar_qa/pillar_preview_v5.mp4`, 264 s window, 247.9 s audio, peak
  −0.83 dBFS, 0 clipped).
- Push gate: `godot --headless --path godot/hula --import` then `godot --headless --path godot/hula --quit-after 120 -- --smoke`.

## Audit of the trashy mama's model, 2026-12-28 (user: "audit trashy mama's model")
Checked: `tools/pillar_dancers/mama/mama.blend` (rest, 18 face shapes, 11 clips), the glb's numbers, 15 cutscene stills. 36,494 tris, weights clean, no flipped faces.
1. Moves that snap: `mama_pop` frames 82-83 (head 48 cm in 1/30 s) and `mama_drop` 88-89 (hands 60 cm); `mama_stomp` 57 is fast too (37 cm).
2. Fingertips inside the belly in `mama_idle` (about 4 cm, whole clip). The script flags other clips as well, but its nearest-face test also counts hands resting on thighs.
3. The scrunchie sits 22 mm off the scalp and nothing joins the ponytail to the head; the swept fringe ends in a cut edge that hovers over the crown.
4. FIXED: a skin-coloured point above each ear (the hair paint skipped a box around the ear; now an oval).
5. The tube top pulls into a hanging strip at the back edge when she bends (`mama_drop` 76); nipple bumps are sculpted into it.
6. Smaller: smeared, uneven soles, 11 mm above the floor in nearly every clip; v_EE, v_IH and v_S look nearly the same; stray lower lashes.
User, 2026-12-28: "Her face looks very plastic". DONE in `tex.py` `human()`: pores, faint creases, blood colour, spots, shine only on nose, forehead, cheekbones and chin; chapped, less glossy lips
with a round outline; face normal map now 2048. Only the head textures changed (mesh, weights, shapes compared equal). Hair is still very glossy.
User, 2026-12-28: "Fix her hair and the other faults". DONE (now 37,012 tris; measured on the rebuilt `mama.blend`, pose cleared between clips):
- Hair: matte (roughness .62, scalp .60, finer relief), a gathered cone joins the scalp to the scrunchie, fringe and face strands start under the hair at the tie.
- 1: fastest bone per 1/30 s now pop 23 cm (was 48), drop 25 (60), stomp 31 (37.5, the slap), rest 20 or less. Soft-start easings, longer moves, smoother ponytail.
- 2: `moves.py` `collide()` pushes a hand out of torso and legs, the elbow follows (`rig.body`, set by `build.py`). Pop and stomp (user: "Fix the hands going through her sides") now carry the arms out and round the hips (`side` pose), and `collide()` has a way out when it is pushed to and fro. The hands are now placed LAST in `bake()` (`arms_last()`: smooth arms, add jiggle, push out, spread the push over neighbouring frames), within the arm's reach; knee contacts sit on the lower thigh. Every frame of all 11 clips checked against the whole body: 0 mm.
- 5: straight smooth hem and top edge, cups fitted to a smooth dome. 6: painted tread on flat soles, mouth shapes EE, IH and S redrawn, lashes painted solid (they were rows of dots), short lower ones.
- CORRECTION to 6: the soles were never above the floor. The audit script kept the previous clip's root height.
In the game she is small; she is largest at about 40, 46 and 72 s, where 1 shows most.
