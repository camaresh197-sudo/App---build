# Coin-select lobby + cheat penalty (2027-01-01)

User request: cursor holds a coin; place coin on a character to select; cursor never locked; press A on a coin to pick it up and drop on another character; stealing another human's coin and changing their fighter secretly makes the thief lose 50% speed for one stock and wear a big CHEATER dunce hat on their first life only, unless the victim changes their own pick before the battle starts; CPU coins are draggable with no penalty.

## Changed files
- `godot/hula/scripts/fight/lobby.gd`: `carrying[4]`, `tampered_by`, `tamper_who`; `_rest_coin_pos`, `_coin_at`, `_pick_coin`, `_drop_coin`, `_return_coin`; `select_at_cursor`/`_finger`/`deselect`/`touch`/`tick` updated; `_coins`/`_coin_icon` draw gold coins rimmed in owner colour (P1..P4 / CPU), carried coin drawn in the cursor hand; footer hint updated; go() sets `cheater` on thief seats unless victim still has tampered pick.
- `godot/hula/scripts/fight/fighter.gd`: `cheater`, `dunce`; `spd()` multiplies by 0.5 while `cheater and stocks == lives`.
- `godot/hula/scripts/fight/level.gd`: carries `cheater` from seat dict into enlist/begin; `_dress` keeps `_dunce_hat` (yellow cone + brim + red/white `CHEATER` Label3D) visible while stocks == lives (>0, not dead/hidden), hidden after the first stock.
- `godot/hula/scripts/fight/qa.gd`: `_party` existing assertions updated to coin semantics + coin/cheat/dunce tests appended (party 90 PASS, 1 pre-existing FAIL `freshtoast2 down B` that also fails on clean HEAD). Optional pics: `coin_lobby.jpg`, `cheater_hat.jpg`.

## Verification
- Headless smoke: rc 0, no SCRIPT ERROR.
- play 133/0, cannon 6/0, jakejab 11/0, mamababy 18/0, cam 8/0.
- Windowed party pics: PASS 90 + 1 pre-existing fail; shots in `C:\Users\Camden\AppData\Local\Temp\opencode\qa_coin_pics\coin_lobby.jpg` and `cheater_hat.jpg`.
