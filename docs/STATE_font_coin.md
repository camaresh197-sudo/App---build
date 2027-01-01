# Silver coin style + Great Fighter brush font (2027-01-01)

User requests:
- "Make the coin look like this. Slightly different tint for each player/Com" (reference: silver coin, milled edge, beaded ring, plain face).
- "Make all text in the level and menu this" (reference: Great Fighter brush calligraphy title).

## Changed files
- `godot/hula/scripts/fight/lobby.gd`: `_coin_tint(owner)` (silver base c9cdd4 lerped 22-26% toward player/team/CPU colour) and `_coin_icon` redrawn as silver coin: dark milled edge ticks (32), raised rim, 16-bead ring, plain face with highlight arc, small owner tag P1..P4/CPU.
- `godot/hula/fonts/great_fighter.ttf` + `great_fighter_README.txt` (Khurasan Great Fighter Demo; free for personal use, commercial needs licence).
- `godot/hula/fonts/game_font.tres`: FontVariation, base great_fighter.ttf with fallback anton.ttf (covers glyphs missing from demo, e.g. `/`, `+`).
- `godot/hula/project.godot`: `[gui] theme/custom_font="res://fonts/game_font.tres"` (all default ThemeDB text: main menu, map, pause, cutscenes, boss, pillar).
- `godot/hula/scripts/fight/level.gd` FONT, `scripts/fight/pad_ui.gd`, `scripts/jake_level.gd` HUD font, `scripts/title_card.gd` FT+FA now load `res://fonts/game_font.tres`.

## Verification
- `--import` then `--smoke` rc 0.
- headless QA: play 133/0, cannon 6/0; windowed party 90 pass + 1 pre-existing unrelated FAIL (`freshtoast2 down B`, also fails on clean HEAD).
- Screenshots: `%TEMP%\opencode\qa_font\coin_lobby.jpg`, `lobby4.jpg`, `cheater_hat.jpg`.
