# The Pillar of Jeff (v51) — first-person robot-suit boss level

Map node `a3_4b` ("THE PILLAR OF JEFF", `"pillar": true`), right after the `a3_4` boss duet and before `a3_5`.
Level script: `godot/hula/scripts/pillar.gd` (extends Node; owned by `main.gd`'s `boss` slot like `boss.gd`/`anthem.gd`).
Quick start: `godot --path godot/hula -- --pillar` (or via the map: The Reckoning → THE PILLAR OF JEFF → RIDE!).

## What it is

First-person boss fight vs **GIANT ROBOT JEFF** as our hero's robot suit (**STEEL SUIT**, the vaquero as a 1980s super-robot,
`art/robot_suit.glb`):

1. **Opening cutscene (50.0 s, skippable)** — a crazy singing mech-anthem intro in the style of the reference robot-transformation
   opening, rendered live in the level's own 3D SubViewport with lyric cards from `data/data_pillar_audio.json` (168 BPM,
   song starts at 4.0 s; hook "GO! GO! GO!", move-name punchline "PILLAR PUNCH!"):
   - 0.0–4.0 **dusk / Jeff is alive**: the lights stutter on and the **centre stage rises out of the pillar carrying Jeff, who lies
     flat "dead" on the deck**; he slowly gets back up, lifts his head, points and sings **"Gayness is the best trait of all!"**
     (2.0–3.85 s) — then the green fog swallows the screen.
   - 4.0–9.71 green-fog suit face → blue spiral descent (hooking "GO! GO! GO!").
   - 9.71–15.43 black-spotlight object study: the Steel Suit assembles part by part (torso → core/beads → backpack/thrusters →
     head/visor/crest/ears → shoulders/arms/forearms → fists → legs/boots) with clanks + flashes.
   - 15.43–21.14 spinning top → white flash → sunburst hero pose on the 3D disc.
   - 21.14–26.86 whip-cut part study (boot, head, fist, back/thrusters, wide) with colour bars → "PILLAR PUNCH!" punch + flash.
   - 26.86–32.57 race up the pillar → Jeff's verse on center stage (wide + close-up, Jeff pointing down; still normal-sized Jeff).
   - 32.57–38.29 sunburst hero pose with pink petals ("I'm the best — yes, I'm coming for Jeff!").
   - 38.29–44.0 hook montage (arm-pump sunburst ↔ racing up to Jeff).
   - 44.0–50.0 **face-off → the transformation**: normal-sized Jeff cackles and points… then at 46.0 s he **grows into GIANT ROBOT
     JEFF** (pink/gold/heart mech armour clanks on group by group, scale swells 1.55 → 2.6, flashes + shake, he flexes/points) →
     white flash → gameplay.
2. **Climb ("stage lift")** — you **start the level seated in your ride seat**: the center-stage lift pod (vaquero-coloured seat
   with joysticks, cup holders, hover skirt and a roll-cage canopy arch that frames the view) circles the 41 m pillar at r = 17.5 m
   (A/D or ◀ ▶ circle; hold W/Space/▲ to rise at 2 m/s, S/↓ descend). Giant Robot Jeff roams the stage lip tracking you around the rim
   and attacks:
   - **note bolts** (fan of sound bolts aimed with lead) — circle to dodge,
   - **note rain** (falling drops with ring markers at your height — stay off the ring),
   - **SHIT STORM!** (`pillar_shit` animation + `shit_call` vocal: brown turd drops, bigger radius, splats the visor),
   - **spotlight sweep** (a pink beam column sweeping the orbit at your height — circle the other way).
   Shooting Jeff (click/F/FIRE, auto-aimed reticle) scores; after 6–4 hits (by stage) he is **STAGGERED!** (cancels attacks).
   Three **DUETS** trigger by height (7 / 17 / 28 m): Jeff sings a call, a karaoke card + SING button appear; press E / tap / SING
   before the bar empties and the suit sings the answer back → heal +8, score, "PERFECT HARMONY!", Jeff staggered. Missed duets retry 4 m higher.
   Reaching the top leaps you out of the seat onto the center stage.
3. **Center stage duel** — camera on the stage (r = 8.4 m, 3/4 front arc, Jeff drifting on a 1.25 m sway):
   - A/D or ◀ ▶ strafe, SPACE/SHIFT or DASH: 3.8 m dash with 0.36 s i-frames (22 oil), Q or GUARD: block (16 oil/s, damage ×0.22),
     click/F/FIRE: arm blaster (22 dmg, 0.28 s cadence, 1.5× on staggered Jeff), E/tap/SING: duet.
   - Jeff HP 2000 (7-seg plaque) vs the suit's armour (main's HP bar, 100). **No timer** — you only lose when the armour hits 0.
   - Jeff's moves cycle: **rings** (3 aiming orbs, lead on your strafe), **LASER LOCK!** (tracks 0.95 s, locks, fires — move after the lock),
     **SHIT STORM!** (3 lobbed turds at your lead position), **BASS DROP! GUARD!** (twerk → shockwave: guard, dash or eat 16).
   - At 1300 HP: **SOUND CAGE!** — a pink neon cage shields Jeff; shoot the 3 glowing amps around the stage (5 hits each) to break it
     (Jeff −150, long stagger, +500).
   - At ≤ 850 HP: **duet 4** ("Gayness trumps all — now take your best shot!") — hit it for −220 + stagger ("DUET CRITICAL!").
   - At 0 HP: **SUPER PUNCH!!!** — camera lunges in, white-pink flash, confetti, Jeff plays `pillar_defeat` (sits down dazed, held) →
     `main._finish(true)` (stars from remaining armour: 3 at ≥70, 2 at ≥40).
   - Armour 0 → `main._finish(false)`.

## Controls

| Action | Desktop | Touch |
|---|---|---|
| Circle / strafe | A/D or ←/→ | ◀ ▶ buttons (hold) |
| Rise / descend (climb) | hold W / ↑ / SPACE; S / ↓ down | hold ▲ CLIMB; (no down button) |
| Fire | click, hold LMB, or F | tap anywhere or hold FIRE |
| Aim / look | RMB-drag | drag outside the buttons |
| Dash (fight) | SPACE or SHIFT | DASH button |
| Guard (fight) | hold Q | hold GUARD |
| Duet answer | E (or click) | SING button (or tap) |
| Skip intro | SPACE / ENTER / click | SKIP button (top right) |
| Pause | ESC / P | main's pause button (not shown during the intro) |

`main.gd` additions: `handle_touch` hook in `_input` (hold zones on screen), `hud_hidden()` hides main's HP/SCORE HUD during the intro,
`--pillar` test flag, `PILLAR_*` env aliases, `data_map` node `a3_4b`, `map.gd` label "BOSS: CLIMB THE PILLAR & SING",
`sound.gd` SFX_LVL + gap entries for the new SFX.

## Audio (`data/data_pillar_audio.json`, `audio/pillar/`, `audio/sfx_<name>.ogg`)

- `pillar_intro.ogg` — the opening song (50.0 s, 168 BPM): quiet wind bed with JEFF singing "Gayness is the best trait of all!"
  (~2.0–3.85 s), beat drop at 4.0 with SUIT's "GO! GO! GO!" hook, synth-rock bed, SUIT robot-vocoder lines and Jeff's verse
  ("Jeff is gay, so gay — I'm the king of the show! / Gayness trumps all, and I'm not letting go!") in Jeff's own voice.
  Captions (exact text + times) live in `intro.captions`; the level prepends a narrative line "The pillar stands silent at dusk..."
  (0.25–1.85 s) if the JSON has none before 0.8 s.
- `pillar_fight_loop.ogg` — seamless 16-bar instrumental loop (22.857 s) played from the start of the climb through the duel.
- `vox_jeff_*.ogg` — new Jeff lines (same voice as his victory-song vocals): `taunt_1..6`, `shit_call`, `duet_1..4_jeff`.
- `vox_suit_*.ogg` — the suit's robot-processed answers: `duet_1..4_suit`, barks `bark_punch`, `bark_redline`, `bark_hurt`, `bark_win`.
- New SFX: `suitup`, `charge`, `punchfire`, `clank`, `servo`, `boost`, `spark`, `bonk`, `block`, `alarm` (plus reused `fart`, `plop`,
  `splat`, `thud`, `whoosh`, `power`). Regenerate: `tools/pillar_audio/README.md`.
- Buses: intro/vox on `AnthemVox`, loop on `AnthemMusic` (clean, music-slider controlled), SFX via `m.snd.sfx` on `SFX`.
  Everything is paused by `set_viewports_frozen` on the pause menu.

## Models

- `art/robot_suit.glb` — **STEEL SUIT**, the hero as a giant robot (rigid nodes, 27 parts used by `PART_NAMES`, identity rest
  rotations, origin between feet, height ~2.67 m). Built by `tools/pillar_suit/build_suit.py`; hierarchy/pivots/pose recipes in
  `docs/PILLAR_ROBOT_SUIT.md`; previews `preview/pillar_suit/`. Note: in Godot the face looks toward **+Z** at rotation 0, so the
  level rotates the suit by PI to face the +Z camera.
- `art/jeff_boss.glb` — Jeff + 8 new Pillar clips appended at the glTF level by `tools/pillar_anims/` (`pillar_point`,
  `pillar_beckon`, `pillar_clap_sing`, `pillar_cast`, `pillar_throw`, `pillar_stagger`, `pillar_defeat`, `pillar_shit`;
  see its README). If a clip is missing, `pillar.gd` falls back to an existing one (`JFALL`).
- **GIANT ROBOT JEFF** (`_build_robot_jeff` in `pillar.gd`): ~80 pink/gold/heart mech armour primitives bolted onto Jeff's
  skeleton bones with `BoneAttachment3D` (chest plate + heart core + rainbow stripes + collar + backpack/thrusters, heart shoulder
  discs, gauntlets + giant round fists, hips/legs/rocket boots, robot brow bar + crown brim + antennae), so the armour follows every
  animation (`pillar_point`, `pillar_cast`, `pillar_shit`, `pillar_defeat`…). Scale `JSCALE = 2.6` (~5.65 m) in gameplay, `JSCALE_SMALL = 1.55`
  for normal Jeff in the cutscene before the transformation. `_armor_stage(0..4)` reveals it group by group.
- Everything else (sunset sky, sun disc, stadium stands, floodlight towers, hills, pillar, centre stage in `stage_grp` that rises
  in shot A, speakers, neon, sign, sound cage, amps, burst, projectiles, the seat-lift pod) is built from primitives in `pillar.gd`
  (`_build_world`, `_build_seat_lift`, `_build_burst`, `_build_cage`, `_build_amps`) inside the level's own `SubViewport`/`World3D`
  (Compatibility-renderer friendly; MSAA off; `PILLAR_VS` env scales 3D pixels per field unit, default 2).

## QA / render

- Headless bot run (fast, no display): `godot --headless --fixed-fps 60 --path godot/hula -- OUT 0 pillar - bot god` (add `PILLAR_DBG=1`
  for duet/attack logs). Prints `pillar: end state=… won=… armor=… hits=… score=… duets=…` and `pillar: info …` (anim count, new clips,
  suit source, audio loaded, duets/captions). `touch` arg runs a headless handle_touch/tap/look_by self-test.
- Frames: `godot --fixed-fps 60 --path godot/hula -- OUT 0 pillar "1.2,4.6,30.4"` (intro times; `skip=S` jumps `intro_t`/`t` to S);
  `… OUT 0 pillar "1.0,6.0,12.0" climb bot god`; `fight bot god`; `cage bot god`; `finish god`; `climb=30` / `fight=1400` jump straight in.
- Video/audio render: `py tools/render_pillar.py out.mp4 --end 100` (two-pass MovieMaker pipeline cloned from `render_boss.py`;
  the bot plays the whole level with `nointroskip` so the full 50 s cutscene is in the video; `PILLAR_AUDIO_ONLY`,
  `PILLAR_SKIP_HERO`, `PILLAR_VS`).
- Godot import + smoke gate before any push: `godot --headless --path godot/hula --import` then
  `godot --headless --path godot/hula --quit-after 120 -- --smoke` (look for SCRIPT ERROR).
