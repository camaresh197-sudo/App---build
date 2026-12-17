# Anthem fast-render + audio-only Godot patches

**Source commit on `godot`:** `d8c3b69` (range `1a648cd..d8c3b69`; earlier related commit `6d8b1e9` is included in this range).

Files in this patch:
- `godot/hula/scripts/anthem.gd` ? clean AnthemVox/AnthemMusic routing; `qa_audio_only` (`ANTHEM_AUDIO_ONLY=1`) disables SubViewports / skips visual-only updates for the 3.8 s audio-only MovieMaker pass.
- `godot/hula/scripts/main.gd` ? `ANTHEM_SKIP_HERO=1` skips hero3d/menu art/cutscene startup for the anthem QA passes; audio-only RNG parity; skip-hero title draw guard.
- `godot/hula/scripts/shotter.gd` ? `ANTHEM_QA_STILLS=0` skips PNG stills; `ANTHEM_AUDIO_ONLY=1` hides main/disables root 3D + SubViewports.
- `godot/hula/scripts/boss_hall.gd` ? hover/moving-light time uses tick time `t` instead of wall clock (deterministic offline renders).
- `godot/hula/scripts/sound.gd` ? clean AnthemVox/AnthemMusic buses.

Raw-pipe renderer tool (already on `godot`): `tools/render_anthem.py`
- `python tools/render_anthem.py fail` (~20 s) / `kill` (~46 s)
- sets `ANTHEM_AUDIO_ONLY=1` on the audio pass only, `ANTHEM_SKIP_HERO=1` and `ANTHEM_QA_STILLS=0` on both.
- `--method raw` (default) pipes RGBA viewport frames to ffmpeg/libx264; `--method movie` keeps old MovieMaker path.

Apply the GDScript patch (base `1a648cd`):
```
git apply docs/patches/anthem_fast_render.gd.patch
```
Or pull/cherry-pick from `godot`: `git pull origin godot` (`d8c3b69`).

The transient GDScript edits are env-gated; normal game launches are unchanged.
