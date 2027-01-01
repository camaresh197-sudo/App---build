# Jake moveset (2027-01-01)
Format (user): startup / FAF. Table below was the draft; what was built is at the end. "Now" = current game (`tools/fight_score/data/ours_moves.csv`: startup = first, FAF = end+2).
Theme: gamer boxing with a Pretendo Bitch 2 controller in each fist (straps round the wrists), belly first, visor, chili.

## New (shared with other fighters today)
| Move | Idea | Draft | Now | Job |
|---|---|---|---|---|
| Forward tilt | strap whip: one controller flung out on its strap | 8/30 | 7/34 | reach (scores 0: range) |
| Down tilt | charger-cord sweep | 6/26 | 5/28 | trips, low |
| Neutral air | spins, both controllers swinging on the straps | 6/38 | 4/40 | all round |
| Forward air | visor headbutt, lunging | 12/40 | 11/46 | kills off the side |
| Back air | butt bump | 8/34 | 7/38 | strong, short |
| Pummel | bonks them with a controller | | | |
| Forward throw | bounces them off his gut | | | |
| Back throw | swings them round behind by the strap | | | |
| Up throw | chili burp sends them up | | | |
| Down throw | belly flops on top of them | | | |
Before building these, freeze Jake's old clips for Patrick, Jeff, Mama, Cannon (FIGHT_PLAN).

## His own already (keep unless the user says)
Rapid jab (user's numbers: 2, flurry every 3, finisher 3/35), up tilt (3/24), belly slide dash attack (6/38), up smash (13), lariat down smash (12), up air (4/26), belly flop down air (12/56). Specials unchanged.
Suggested change: forward smash (startup 20, scores 4) to "rage quit", both controllers slammed down in front, startup 16.

Verbatim (user, 2027-01-01):
"Keep the forward tilt / Down tilt: spin on butt / Neutral air: 7/24 \"sex kick\" / Forward air: palm smack / Back air: back elbow thrust / Holding: keep yours / Up throw: kick flip up / Down throw: smash a chili dog on them while slamming them with your palm"
"Forward smash: thrust a chili dog into them. 10/47"
On the neutral air: "Foot looks broken. Why isn't he kicking out with the other leg? He's crossing his body and I don't want that", a Mario neutral air GIF "Like that", "His hands shouldnt copy exact. Just the feet"

## Built and pushed (2027-01-01, user: "push it and test to see if he scores higher")
Forward tilt = the proposed strap whip, 8/30 (user: "I meant keep the forward tilt as the one you proposed"). Unmentioned forward/back throws built as drafted (gut bounce, strap swing).
Down tilt 6/26, forward smash 10/47 (chili dog), neutral air 7/24 (front leg out, own hands), forward air 12/40 (palm), back air 8/34 (elbow), bonk, flip kick, chili slam.
`WHO=jake ... fight vaq` 10/10, nonsmash 0 below tier, play 133, hands 12 (with the whip: 11/11), smoke 0. Other fighters unchanged (`Jm.clips(x, false)`).

## Changes after the first push (2027-01-01; code not pushed)
- User: "Replace his smash special with a strap whip that beings them in towards you. Replace his forward tilt with a shark overhand chomp action", "Overhand not overhead", then a clip of the stadium chomp: "Like that but with a forward lean".
- Forward tilt = the chomp (8/30): one arm straight up, slammed down to meet the other out front, leaning in. The strap whip tilt is gone.
- Smash special = strap whip pull (13/44), ground and air, longer when powered up; replaces the pistols. Drags them to just in front of him at any percent (`level.gd _pull`). CPU uses it at 1.6-3.2 m.
- Move score 54 and CPU wins 33% were measured before these two changes.
- User: "Change Jake's weight to 90. Make all his moves minus his jab 10% faster", "Skip throws in the speed up", "Also don't touch his nair". Done (STATS weight 90, "haste" 1.1): grab and pummel are sped up; jab, nair and throws are not. Table frames above are before the speed-up (now: chomp 7/27, whip 12/40, dtilt 5/24, fsmash 9/43, fair 11/36, bair 7/31). Code not pushed.
- Fighter score (tools/fight_score) after these changes: 49 -> 49 (pistols gone, projectile judged 0; 52 if the whip counts). Range and quick kill up; quickness unchanged because jab and nair were not sped up. CPU matches not re-run.
- User: "Give him his pistols back and rescore". Smash special is the pistols again (10% faster with the rest); the pulling strap whip is removed (it is in 63eb441d). Fighter score 52 (4th of 9). Code not pushed.
