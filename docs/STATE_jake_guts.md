# STATE Jake explosion guts cleanup (Chili Run / jake_level.gd)

Request (user 2027-01-01): "No. The body parts on the stage that are present from Jake exploding in the chili dogs level" (correcting an earlier fix that touched fight/fx.gd instead).

## Status: DONE (verified 2027-01-01, not pushed)

## What changed (`godot/hula/scripts/jake_level.gd`)
- `_tick_entities` guts loop: each landed piece (84 gut/chili/bun/confetti meshes from `_trigger_jake_explosion`) gets `rest = 0.0` on landing and `base = nd.scale` (the flattened landing scale). After resting 0.55 s it shrinks to zero over 0.40 s (`scale = base * k*k`, k = 1 -> 0) and is `queue_free()`d and dropped from `guts` (filtered via `keep_guts`). Worst case all gone ~2.35 s after EXPLODE_T (116.75 -> ~119.1), before SONG_LEN 119.25.
- `_tick_jake`: `splat_decal` (the floor splat alpha texture, `material_override` StandardMaterial3D) fades `albedo_color.a` 1 -> 0 from `explode_t` 1.65 to 2.20, then hidden. It is created in `_build_telegraph_and_fx` with `Color.WHITE`.
- `qa_jump`: frees leftover `guts`, clears array, hides `splat_decal` and resets its albedo alpha to 1.0, re-arms `jake_exploded = false`, `explode_t = 0.0`, restores `jake_model`/`jake_shadow` visible, hides `exp_flash_sph` (clean QA stills, repeatable).
- `on_finish`: frees remaining `guts`, clears array, hides `splat_decal` (nothing debris-like can show behind the result overlay).
- `qa_info`: now also reports `guts=<n> splat=<true|false>`.

## Verification (heavy.lock held)
- `jake fail` headless: `failtest g1=1 after_boost=0 final_gap=3 state=2 won=false`, exit 0.
- `jake bot` headless full playthrough: `bot end state=2 won=true stars=3 t=119.26 ... guts=0 splat=false`, exit 0.
- `jake stills` windowed: 13 PNGs in `E:\autori_work\jake_guts_stills\`; `09_explosion_guts` draws=447 `t=117.27 ... guts=84 splat=true` (burst unchanged).
- `jake film` FROM=116.6 windowed: 60 frames in `%TEMP%\opencode\jake_film_tail\`; contact sheet `E:\autori_work\jake_guts_film_sheet.jpg` (t 117.40 -> 119.23): pieces fly/land by ~117.9, shrink away 118.1-118.7, stage clean by ~118.9, splat gone by 119.07.

## Notes
- Earlier commit de724acf (fight/fx.gd gibs + win-pose fx.clear + toon blob shadow + qa.gd cannon palette unwrap) is unrelated to this request but was kept.
- Timing knobs: rest 0.55 s, shrink 0.40 s in `_tick_entities`; splat fade 1.65 -> 2.20 s in `_tick_jake`.
