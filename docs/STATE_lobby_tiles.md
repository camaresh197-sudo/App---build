# STATE lobby tiles (character select)

Confirmed: `godot/hula/scripts/fight/lobby.gd` draws the select screen as a dark hall with the mode tabs at the top (unchanged: PRACTICE / ALL VS JAKE / FREE-FOR-ALL / TEAMS, LB/RB) and a row of five portrait tiles under them, one per `Roster.LIST` key (hero, jake, patrick, jeff, mama). Each tile: 320x320 portrait from `hero.png` etc., tinted body + outline in `TILE_COL[who]`, nameplate, seat badges (`P1`..`P4` / `CPU`, team colour in teams). Every human seat has a pointing-glove hand in its seat (or team) colour that sits on its fighter's tile and slides (`hand_x` lerp in `tick`) with `hand_pop` on a change; several hands on one tile stand side by side. A tile for a fighter with `coop: false` is dimmed/locked with a padlock in practice / vs Jake; currently every roster fighter has `coop: true`, so no tile is locked and Jake can be picked there too (gold twin, skin 5). Bottom seat cards kept (name, team tab, READY/REMOVE) with the arrow buttons removed.

Input: controllers/keyboard left/right = `swap()` moves the hand to the next allowed tile and takes it; A = ready; Y = add CPU; X = CPU's fighter; B = back. Touch/mouse: `lobby.touch(e,pos)` (called from `level.handle_touch` for ScreenTouch press/release and ScreenDrag): press on a portrait picks it for the `Pad.LOCAL` (else `Pad.ANY`) seat not ready, dragging across portraits picks each tile it crosses; other taps go to `tap(pos)` buttons. `tiles_hit` is rebuilt each `draw()`.

Portraits: `qa.gd` mode `portraits` (windowed, not headless) builds each roster fighter in the lobby, hides fx, frames a camera on `rig.pts["HD"]` per-fighter (`framing` dict in `_portraits`) and saves a 320x320 PNG to `art/fight/portraits/KEY.png`. Assets + their `.import` files are new and tracked.

Verified: `--import` 0 errors; qa `party pics` all PASS (incl. new checks: 5 tiles, click portrait picks jeff + hand tile 3 + pop, drag hand to mama tile 4, hand settles, top tabs switch teams then practice, locked Jake says "JAKE IS WHO YOU FIGHT HERE"); `brawl 1` HOW=1 PASS; pictures in `%TEMP%\opencode\qa_lobby_new2\`.

Ruled out: hand at tile centre (covered the face), hand at +.22 tile width (covered the nameplate); live 3D models left visible behind the tiles (clashed; covered by the dark select hall).

Next: optional visual polish from user feedback (portrait zoom, hand size/art).
Worktree only (%TEMP%\opencode\levels_wt), branch greg-custom-levels, not pushed.
