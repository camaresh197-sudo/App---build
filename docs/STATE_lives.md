# Lives selector 1..infinite in the fight lobby — 2027-01-01

User (2027-01-01, verbatim): "Lives should be a selectable amount. From 1 to infinite."

## What was built
- `godot/hula/scripts/fight/lobby.gd`: `LIVES_OPTS := [1..10, -1]` (-1 = infinite), `static var lives_sel := 2` (default 3, kept for the session / rematch). `lives()`, `lives_text()` ("∞"), `step_lives(d)` wraps round. On-screen box at top-left under the tabs (`_lives_box`: `- LIVES 3 +`, tap targets via `_press`); gamepad LT / RT (`InputEventJoypadMotion axis 4/5`, one step per press via `trig_down`), keyboard `-` / `=` (also numpad), plus the box buttons on touch/mouse. `go()` passes `lives()` into `L.begin(mode, them, ready_, stage_id, lives())`.
- `godot/hula/scripts/fight/level.gd`: `begin(..., lives := 3)`, `lives_set` (-1 infinite), `const ENDLESS := 1000000`. Normal / FFA / teams: every fighter gets the chosen lives. Coop: every human gets the chosen lives, Jake gets chosen + one per extra human (as before, was 3 + more). Infinite: all fighters start at ENDLESS. `_ko` now always decrements stocks (practice no longer exempt); infinite prints "∞ LEFT" and the HUD shows "∞" when `b.lives >= ENDLESS`, else draws up to 10 pips scaled to fit. `practice` is now only dummy Jake / no intro (its old infinite lives come from the selector). QA helper `make_endless()` for qa_ko.
- `godot/hula/scripts/fight/qa_ko.gd`: `L.practice = true` replaced by `L.make_endless()`.
- `godot/hula/scripts/map.gd`: test node line "TEST: DUMMY JAKE, PICK YOUR LIVES".
- `godot/hula/scripts/fight/qa.gd` `_party`: 12 new checks — default 3, RT/LT step once per press (hold does not repeat), 1 life, infinite, wrap-round, one-life fight ends on a single fall, infinite fight survives a fall (999999 left), coop two players at 2 lives -> Jake 3. Screenshots `lives_one`, `lives_inf`.

## Verification
- `--import` rc 0, `--smoke` rc 0 (no SCRIPT ERROR / Parse Error).
- headless + windowed `fight party [pics]`: all new lives checks PASS; only the pre-existing `freshtoast2 down B` FAIL (same on clean HEAD).
- `fight play` 133 pass / 0 fail; `fight nonsmash` 9 pass / 0 fail; `fight kopct` no errors.
- Visual: `%TEMP%\opencode\qa_lives\lives_one.jpg`, `lives_inf.jpg` — box sits left of the mode description, no overlap, ∞ renders in the brush font.

## Follow-up fix: stage card tap (user: "It's not possible to select the stage. Clicking on the other stage instantly takes you to the ballfield one")
- Cause: on the stage page `lobby.touch()` confirmed on the first press of any card, and `_confirm_stage()` read `hand_pos` (still on card 0 on a touch screen, no hover) so tapping Starship started Temple Roof at once.
- Fix (`lobby.gd` touch stage branch): pressing a card moves the hand there and only selects it; pressing the already-selected card starts it (mouse hover selects, so one click on the hovered card still starts); releasing/dragging never starts. `FIGHT!` button / A / START still confirm the selected card.
- QA (`qa.gd` _party, touch flow): tapping the other card selects Starship and stays in the lobby, release stays, second tap starts `ship` (not `temple`); party 115 pass / 1 pre-existing fail; smoke rc0.

## Not done / notes
- Selector lives in the 2-1 test lobby only; the story fight (`a2_4b`) still starts at 3 as before.
- Pushed to godot: d5886b57 (rebased onto 5033ee2f; combined-tree rerun: import+smoke rc0, party 113 pass / 1 pre-existing fail, play 133/0, nonsmash 9/0).
