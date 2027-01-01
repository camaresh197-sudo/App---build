# STATE toon shading + custom shadow ramps (fight)

Task (user 2027-01-01): "You should add in Toon Shading with Custom Shadow Ramps" (smash fight level, all fighters + arena).

## Status: DONE (verified 2027-01-01, not pushed)

## Confirmed
- Worktree `E:\wt_autori_push`, branch `greg-chili-v4-audit` (base `47fe2162`), Godot 4.6.3 GL Compatibility (`gl_compatibility`).
- Godot exe `C:\Users\Camden\Documents\Default Project\sandbox\godot\Godot_v4.6.3-stable_win64_console.exe`; windowed runs take `%TEMP%\opencode\heavy.lock`.

## What was added
- `godot/hula/scripts/fight/toon.gd` (new): wraps every lit `BaseMaterial3D` in the fight subtree in a `ShaderMaterial` whose `light()` samples a 1D ramp texture at `N.L` (cel bands; `LIGHT_COLOR * ATTENUATION`), and whose `EMISSION` is the ramp's shadow colour x albedo (so the ramped shadow side is also the ambient/cast-shadow colour; `ambient_light_disabled`). Carries over albedo texture/colour, `uv1_scale/offset`, vertex colour, alpha scissor/blend, cull mode, emission colour/texture/energy/operator. Skips unshaded and non-BaseMaterial (custom shaders). Handles `MeshInstance3D` (material_override + surface overrides) and `MultiMeshInstance3D`.
- Ramp pick per material (name/texture/metallic): `skin`, `cloth`, `metal`, else the caller's kind (`default` for fighters, `env` for arena).
- Custom ramps: `tools/jake_fight/make_toon_ramps.py` -> `godot/hula/art/fight/toon/ramp_{default,skin,cloth,metal,env}.png` (128x8, feathered band edges). Bands (sRGB multipliers of albedo, shadow -> lit): default 4 bands 55457f/7e6fae/b8abd8/fff0d6; skin 4 warm 8a5c66/b97f7a/e3ae94/fff0d4; cloth 3 4f4179/8d7fbd/fff1db; metal 5 3c3858/6d6990/aaa5c8/ebe4d4/ffffff; env 3 544682/9889c8/ffefd8. GDScript `FALLBACK` in toon.gd repeats them for a not-yet-imported PNG.
- `level.gd`: `Toon.apply(arena, "env")` after `arena.build`; `Toon.apply(rg, "default")` after `rg.outfit(b.skin)` in `enlist()` (single path for every fighter).
- `roster.gd` `dye()`: unwraps a toon surface override to its `was` base before re-dyeing, then re-wraps in the same ramp kind (lobby skins keep the toon look).
- `rig_freshtoast2.gd`: `Toon.sync()` after skin tint and after heat-glow emission changes (same hook is there for any code that mutates a wrapped material).
- `arena.gd`: cyan/pink fill lights lowered `.75/.45` -> `.45/.28` so the secondary lights do not wash out the cel bands; sun, ambient, SSAO, soft shadow and contact blobs unchanged from `1ac0feb4`.

## Brightness pass (user: "Game is too bright now")
- First toon pass (`AMBIENT_GAIN 1.0`, `LIGHT_GAIN 0.42`) had the same whole-frame mean as before (67.4 vs 67.4) but lifted highlights (hover saucer region +20, Jake +6) and read brighter in play.
- Dimmed in `toon.gd`: `AMBIENT_GAIN 1.0 -> 0.80`, `LIGHT_GAIN 0.42 -> 0.30`. Same 5.0 s frame now mean 62.9 (-6.7% vs before, -6.7% vs first toon): Jake region 94.0 vs base 96.6, plants -7.0, floor -10.3, hover saucer still +10 (stylised purple object, kept). Compare `toon_v3_cmp5.jpg` / `toon_v3_jake_cmp.jpg`; video + sheet re-rendered with the dimmer values.

## Verification
- `--import` rc 0, no parse errors; all 5 ramp PNGs load as `CompressedTexture2D` (`ResourceLoader.exists` true).
- Headless: `fight jakejab` 11 PASS / 0 FAIL; `fight play` 133 / 0; `fight cam` 8 / 0; `fight party` 71 / 0; `--smoke` exit 0, 0 SCRIPT ERROR.
- Perf (temp `fps` + `lineup` qa.gd modes and `TOON_OFF` gate, all reverted): 1544x720, vsync off, 360 frames after 30 warm-up, 2 passes: toon OFF 4.327 / 4.315 ms (~231 fps); toon ON 4.162 / 4.115 ms (~240-243 fps). No cost, slightly faster (custom light() is cheaper than StandardMaterial3D PBR).
- Visuals (`E:\autori_work\arena_look\`): `toon_v2_cmp5.jpg` + `toon_v2_jake_cmp.jpg` (before/after same 5.0 s frame: mean brightness 67.4 vs 67.4, abs diff 8.6), `toon_lineup_zoom.jpg` (all 9 fighters: hero, jake, patrick, jeff, mama, cannon, autori, freshtoast2, cam in the toon arena), `toon_halfspeed.mp4` (4.0 s = 2 s bots clip at 30 fps half speed, labelled SEG 1/2/3), `toon_clip_sheet.jpg` (contact sheet, every 10th of 120 frames), `toon_video_check1/2.jpg`.

## Next
1. Commit locally; push to `godot` only on user go-ahead.
2. Tuning knobs if asked: `AMBIENT_GAIN` / `LIGHT_GAIN` in `toon.gd` (0.80 / 0.30) and band colours/edges in `make_toon_ramps.py` (+ `FALLBACK` in toon.gd). A material can be skipped by making it `SHADING_MODE_UNSHADED` or a custom ShaderMaterial.
