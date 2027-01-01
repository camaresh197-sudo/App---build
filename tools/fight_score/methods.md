# Modelling Melee character strength from attributes and frame data
Notes of 2027-01-01. Labels: [S] read in the source; [SN] seen only in a search summary, full text blocked; [C] computed here; [R] recommendation; [U] from memory, unverified.

## 1. Statistical analyses of Smash characters
| Source | Data | Method | Result | Weakness |
|---|---|---|---|---|
| SNSG blog 2019 [S] | 64, Melee, Brawl, Smash 4 attributes | By eye; +1/-1 points, range -3..5 | Melee: lower air speed = lower tier. Smash 4: run speed. Brawl: weight | No coefficients, r, or p. Our Melee check gives air speed rho +0.02 |
| Towards Data Science "Science to Super Smash Success" [SN] | not seen | Tree, boosting, logistic | 73% each; heavy weight, medium tilt power, slow speed | 403, so n, base rate and CV unknown. Target seems to be smash POWER, not tier |
| Pancake Analytics 2019 [S] | Attributes, Wii U and Ultimate; n not given | k-means (5 groups) + "propensity" model | Change in air accel and run speed most influential | One player's tier list as target; no accuracy given |
| Smash World Tour combo report [S] | 2,028 (N in its figure), 53 Ultimate characters | Simple R2 | combo damage vs combos/stock R2 .226; vs opponent weight .012; kill% vs opponent weight .0022 | Does not model tiers; some characters have about 10 games |
| Ursu & Wiart, Erdos Inst. [S] | smashdata.gg: 1.8M Melee sets, 39k events, 96k players | Glicko-2 vs XGBoost with character-aware Elo | 77.56% -> 79.89% (+-0.16); top-8 matches 73.89 -> 75.03 (+-0.35) | Predicts players. Shows character information adds only about 1-2 points over skill |
| SaltyBet, Love 2019 (M.U.G.E.N, AI vs AI) [S] | 810,422 matches, 9,494 characters | Bayesian Bradley-Terry (BT) | 71.57% correct on 10k held out; adding a hitbox-size advantage term fell to 49.71% | Author suspects disconnected comparison graph, so this is not evidence that hitbox size is irrelevant |
| Codsi & Vetta, AIIDE 2021 [SN] | Melee character-choice data | Game-theoretic learning model | Explains character selection dynamics | Blocked; no payoff numbers seen |

**Gap:** no published regression of MELEE tier or win rate on attributes/frame data with coefficients, R2 and validation was found. No aggregated Slippi win-rate table by character and rank was found either.

Raw data that could fill it:
- HF erickfm/melee-ranked-replays: ~850k Platinum+ replays, 1.43 TB, no outcome field. Ranked matchmaking pulls win rates to 50%, so raw rates there would UNDERSTATE strength; a player+character model is needed.
- HF erickfm/slippi-public-dataset-v3.7: ~95k tournament replays, no outcome field documented.
- start.gg event stats pages have per-character win rates but would not load. Search summaries gave e.g. Fox 56% of 593 games (Phoenix Blue Online), 47% of 201 (East Coast Fridays 192). Small, skill-confounded, possibly misattributed: NOT put in the CSV.

### Numeric Melee data saved: melee_results.csv
- pgstats2021_mean_vote_rank: 64 top players, mean rank, 29 Mar 2021 (SmashWiki Tier_list). Lower is better.
- matchup2010_mean: mean of -3..+3 cells over 25 opponents, SmashWiki 2010 chart (wiki calls it outdated).
- hf_tournament_replay_files: usage, not win rate (Zelda and Sheik merged).
- Attributes: SmashWiki tables. Startup, shield advantage: FightCore frame-data. Columns starting neg_ are sign-flipped so higher = better.
- neg_best_kill_pct / survival_*: my crude simulation: fresh hit, stage centre, no DI, hitstun only, side 246 / top 188 [U], target Mario (kill) or Fox up smash / a generic 15% hit (survival). Use for ordering, not as true percents.
- FightCore lists Sheik's grab start as 3; the separate melee.csv in this folder has 7. The CSV now uses 7. The table below was run with 3: with 7, grab rho is .35 (not .39) and the 17-factor ridge result is unchanged (Q2 .30).
- There are NO win rates in the file.

## 2. Pilot on Melee, n = 26 [C]
Target: minus mean vote rank. Spearman rho, 95% bootstrap interval, permutation p:

| Factor | rho | 95% | p |
|---|---|---|---|
| initial dash | +.48 | .08,.74 | .018 |
| mean startup of fastest 3 aerials (faster better) | +.45 | .06,.73 | .022 |
| jab startup | +.43 | .03,.73 | .030 |
| grab startup | +.39 | .01,.65 | .054 |
| jump height / kill% of fast moves | +.28 / +.28 | cross 0 | .17 |
| run / air accel / jumpsquat | +.27 each | cross 0 | .18 |
| fall speed | +.24 | -.21,.63 | .22 |
| survival % upward / sideways | +.21 / -.09 | cross 0 | .31 / .64 |
| gravity / traction / air speed | +.11 / +.07 / +.02 | cross 0 | >.5 |
| best L-cancelled aerial on shield | -.04 | -.40,.33 | .86 |
| weight | -.09 | -.52,.35 | .65 |

17 tests: none survives Bonferroni (.05/17 = .003).

Overfitting, shown directly (Q2 = leave-one-out R2 against predicting the mean):

| Features | In-sample R2 | OLS Q2 | Ridge nested-LOO Q2 | perm p (200) |
|---|---|---|---|---|
| all 17 | .87 | -1.03 | .29 (rho .50) | .015 |
| 10 body attributes | .61 | -.65 | .25 | .015 |
| 7 frame/kill/survival | .43 | -.06 | -.03 | .49 |
| 5 picked in advance | .35 | -.01 | .12 | .050 |
| run speed only | .13 | .05 | -.03 | .59 |

- Six sets were tried, so p = .015 is roughly .09 after Bonferroni. Suggestive only.
- Ridge-17 mean error 5.5 ranks vs 6.8 for guessing the mean. Dropping Jigglypuff, Bowser, Fox or Falco gives Q2 .19-.26.
- Biggest misses. Rated too high: Pichu, Roy, Kirby, Ness, Bowser. Too low: Marth, Peach, Falco, Fox, Ice Climbers. Plausible missing factors: disjointed reach, shine/projectile, float, two bodies, recovery, self-damage.

Structure test, EQUAL weights on 8 factors (dash, fall, aerial/jab/grab startup, air accel, kill%, jumpsquat). The factors were chosen AFTER seeing the table above, so these values are optimistic:

| Form | rho | 95% |
|---|---|---|
| mean of top 3 factors | .72 | .42,.90 |
| sum of z | .64 | .27,.86 |
| sum of z capped at +-2 | .62 | .27,.84 |
| sum + 0.5 x worst | .61 | .24,.84 |
| tanh(z) | .60 | .25,.86 |
| geometric mean (product) | .50 | .12,.79 |
| worst factor only | .48 | .03,.81 |

Intervals overlap heavily: no form is proven better. But nothing favours the product, and the hint is that peaks matter more than a hole (Jigglypuff, Falco).

Ultimate replication, n = 89 rows, unitstatistics.com tier 1-7, 17 movement attributes, rank-transformed: best single run speed +.35, air accel +.32, weight -.19, air speed +.16; best ridge LOO Q2 only .15. So movement alone explains little in either game.

2010 matchup chart: 86% of its variance is transitive (one strength number per character); 14% is matchup-specific. Its means correlate .89 with the 2021 votes, 11 years later. Both are expert opinion, not independent results.

## 3. Formulas
### Melee knockback [S: SmashWiki, ssbm_utils code]
    KB = ( ((P/10 + P*d/20) * 200/(w+100) * 1.4) + 18 ) * (G/100) + B     then * r
P = percent AFTER the hit (floored old percent + staled damage); d = unstaled damage (projectiles: staled); w weight; G growth; B base.
r: crouch cancel .667, charging smash 1.2, V-cancel .95, ice .25. Cap 2500.
Set knockback s: ((s*10/20 + 1)*1.4*200/(w+100) + 18)*G/100 + B.
Inverted for a target KB [C]:
    P = ((KB-B)*100/G - 18) * (w+100)/280 / (0.1 + d/20);   percent before hit = P - d
The P needed for a given KB scales with (w+100): Bowser 217 vs Pichu 155 = 1.40x.

- Launch speed .03*KB per frame, decays .051 per frame along the launch angle; gravity and fall speed act on top. Tumble above 80 KB. Max DI 18 degrees.
- Sakurai angle 361: air 45 deg; ground 0 deg at KB <= 32, 44 deg from 32.1.
- Hitstun = floor(.4*KB).
- Hitlag = min(20, floor(floor(floor(d/3+3)*e)*c)), e = 1.5 electric, c = .667 crouch cancel.

### Kill and survival percent
No closed form with gravity found. Step x,y each frame with the rules above and find the lowest percent crossing a blast line. Upward kills: weight, gravity, fall speed. Sideways: mostly weight. In our simulation fall speed helps upward survival, yet fast fallers are comboed more, so score survival and combo weakness SEPARATELY.

### Shield [S]
    shieldstun = floor( 200/201 * ( floor(d)*(a+.3)*1.5 + 2 ) ),  a = .65*(1-(s-.3)/.7)
s = analog press; s=1 gives a=0, about .45d+1.99. Example: 13% = 7 frames full, 20 lightest. Yoshi differs.
Shield damage = floor(d)*(.2*(1-(s-.3)/.7)+.7).
Advantage (hitlag is shared, so it cancels):
    ground move: shieldstun - (last frame - hit frame)
    aerial:      shieldstun - L-cancelled landing lag - frames from hit to landing
    on hit:      hitstun - same recovery term
The FightCore-based CSV column assumes contact on the landing frame (best case).

### Value from frame data
- No published standard formula for "threat bubble" / "burst range" was found; glossaries describe it in words only. [R] constructions:
    threat(t) = max over moves [ dist(t - startup) + reach ],  dist from dash, run or air motion; use t = 18-20 frames (about human reaction, [U])
    damage rate = damage / total frames
    move value = pH*(D + k*max(0, hitstun-recovery)) - pW*punish(recovery) - pS*punish(-shield adv)
  pH, pW, pS = hit, whiff, shield shares measured from OUR sims. Take the best 3-4 moves; averaging all moves rewards filler.

## 4. Automated balance testing
| Work | Point | Games |
|---|---|---|
| Jaffe et al. 2012 + 2013 thesis [S thesis] | Restricted play: value of X = win rate lost when an agent may not use X | card game |
| Hernandez et al. 2020, Metagame Autobalancing [S] | Win-rate matrix + Bayesian optimisation, MCTS bots | 50 per matchup; 260 iterations, 96 h; total error 9% (cyclic target), 16% (even target; worst cell 64 vs 50) |
| Hearthstone evolution 2019 [S] | Fitness 4/3*sum(w_ij-.5)^2 | 100 per matchup in search, 10,000 games for the pairwise table |
| BBExplorer 2026 [S] | Screen cheaply, confirm with many | 20/200 or 200/2,000 per configuration |
| Regret-matching self-play, 13-character fighter 2024 [S] | Undertrained matchups look like weak characters; variance of cells .0964 -> .0554 after reweighting; mirrors as far off as 30% | not stated |
| Shields et al. 2022, 2D brawlers [S] | Evolved with decision-tree AI; 24 humans. Only ease of control differed by group (p<.017) | Bot fitness did not reliably carry over to human experience |
| Balduzzi et al. 2018 [S] | Elo = uniform average in logit space, fails on cycles; mElo adds cyclic term; Nash averaging ignores duplicates | 8 Go agents |
| alpha-Rank 2019 [SN] | Evolutionary ranking, handles cycles; scalability claim disputed (1909.11628) | - |

FightingICE: only a Japanese strategy-strength study (ZEN, GARNET, LUD) [SN]; no win-rate-driven tuning paper found.

**Strength vs bot behaviour:** no source proves a clean split. More games with ONE bot never fixes it: they only measure "this fighter played by this bot" more precisely. Best available [R]:
1. Cross several bot types and skill levels with every fighter; fit logit P = s_i - s_j + c_ij + b_(bot,fighter). Strength = s averaged over bots; spread across bots = behaviour error.
2. Restricted play: switch off a move or habit for one fighter, rerun. If recovery, shield or combos change win rate a lot, check whether the bot uses them properly.
3. Mirrors: exactly uninformative on strength, but reveal slot bias. Swap sides and use paired seeds.
4. Prefer BT with a ridge penalty for ranking. Nash averaging / alpha-Rank are too jumpy at 12 games per cell; use only to look at cycles later.

### How much 432 games tell us [C]
Assumes 9 fighters, 36 pairs, 12 per pair, no mirrors (not checked against the harness). 96 games per fighter: SE 5.1 points, 95% about +-10. One pairing (12): about +-28.

| True spread (logit SD) | Games/pair (total) | median rho with truth (5th pct) | best fighter identified |
|---|---|---|---|
| .3 | 12 (432) | .80 (.38) | 57% |
| .6 | 12 (432) | .92 (.72) | 71% |
| .6 | 24 (864) | .95 (.85) | 84% |
| .6 | 50 (1,800) | .97 (.88) | 85% |
| .6 | 100 (3,600) | .98 (.92) | 92% |

[R] 50 per pair (1,800; 400 per fighter; +-5 points) for the ranking; about 400 in any pairing quoted on its own (+-5). Seeds must be independent: repeated deterministic fights do not count.

## 5. Recommended formula [R]
Raw score (rescale to 0-100 for display only):
    S_i = sum_k w_k * g(z_ik) - lambda * H_i

- **Factors, 5-7 groups, not 17:** (1) ground mobility/threat range, (2) fast-option startup, (3) kill power, (4) reach/disjoint/projectile, (5) combo + shield pressure, (6) survival (weight, fall, recovery), (7) combo weakness.
- **z:** against MELEE's 26 (mean, SD) for factors in Melee units, so nine similar fighters are not stretched into fake gaps. Average inside a group first.
- **Diminishing returns:** g(z) = 2*tanh(z/2).
- **Hard weaknesses:** sum, not product. H_i = max(0, -1.5 - worst critical z), only for recovery and neutral/approach. lambda = .5 from judgement. Keep it only if it helps out of sample; the Melee pilot did not need it.
- **Interactions:** at most one, mobility x fast startup (that is threat range already).

### Fitting
1. Write down factor list and signs before looking at results.
2. Start from equal weights (Dawes 1979: unit weights are robust). On Melee they did as well as fitted ones or better (.64 optimistic vs .50).
3. Ridge toward equal weights: minimise ||y-Xw||^2 + a||w-w0||^2, a by nested leave-one-out on Melee's 26; signs constrained.
4. Accept fitted weights only if nested Q2 beats equal weights AND permutation p < .05, running the whole pipeline per shuffle.
5. Freeze. Score our nine. Do NOT fit on the nine: 9 points cannot support 5+ weights.
6. Check against BT strengths. With n=9, |rho| must reach about .67 for p = .05, so .5 is inconclusive, not failure.
7. Read misses as diagnoses: formula high, sims low = bot cannot use the kit, or a missing factor. Settle by restricted play before changing stats.

### Reporting uncertainty
- Formula: rerun with characters resampled, weights drawn around w0 (+-30%) and factors dropped one at a time; report median rank and 80% rank range.
- Sims: BT strength with 95% bootstrap over games; separately the range across bots.
- Publish tiers, not ranks: split only where P(A > B) > .9. Show formula and sim scores side by side, never blended into one number.

## 6. Nothing solid found
Published Melee regression; Slippi win rate by character and rank; a standard threat-range formula; a validated split of character strength from bot behaviour in fighters; evidence that bot win rates predict human tiers in a platform fighter.

## Sources
- Tier votes: https://www.ssbwiki.com/Tier_list
- 2010 chart: https://www.ssbwiki.com/Character_matchup_(SSBM)
- Knockback: https://www.ssbwiki.com/Knockback ; Hitstun: https://www.ssbwiki.com/Hitstun ; Shieldstun: https://www.ssbwiki.com/Shieldstun
- Formula code: https://docs.rs/crate/ssbm_utils/latest/source/src/calc/knockback.rs and .../on_hit.rs
- Attributes: https://www.ssbwiki.com/Weight , /Falling_speed , /Gravity , /Dash , /Air_speed , /Air_acceleration , /Traction , /Jump
- Frame data: https://github.com/fightcore/frame-data
- SNSG: https://snsg-official.blogspot.com/2019/01/using-previous-smash-games-to-predict.html
- TDS: https://towardsdatascience.com/the-science-to-super-smash-success-272cad62b03d
- Pancake: https://pancakebreakfaststats.com/2019/03/04/recipe-014-smash-brothers-main-selection/
- Ultimate table: https://unitstatistics.com/ssbu/
- SWT report: https://docs.google.com/document/d/1C43gIED5IZk5P9droW_hSZPhdejJp_nKTJfDSVfDbzI
- Ursu & Wiart: https://erdosinstitute.org/_files/ugd/0bb489_821ae4ff2a954fbaa7b72bc76003bb2b.pdf
- SaltyBet: https://www.math.montana.edu/grad_students/writing-projects/2019/Love2019.pdf
- Codsi & Vetta: https://doi.org/10.1609/aiide.v17i1.18884
- Jaffe thesis: https://digital.lib.washington.edu/researchworks/handle/1773/22797
- Autobalancing: https://arxiv.org/abs/2006.04419 ; Hearthstone: https://arxiv.org/abs/1907.01623 ; BBExplorer: https://arxiv.org/abs/2608.28364
- Regret matching: https://arxiv.org/abs/2401.12557 ; Brawlers: https://ojs.aaai.org/index.php/AIIDE/article/view/21963
- Nash averaging: https://arxiv.org/abs/1806.02643 ; alpha-Rank: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6617105/ ; critique https://arxiv.org/abs/1909.11628
- Dawes: https://www.cmu.edu/dietrich/sds/docs/dawes/the-robust-beauty-of-improper-linear-models-in-decision-making.pdf
- Replays: https://huggingface.co/datasets/erickfm/melee-ranked-replays , https://huggingface.co/datasets/erickfm/slippi-public-dataset-v3.7

Files: melee_results.csv stands alone; check.py reruns the model from it. pilot.py, ult.py and ext.py need downloads that were deleted to save disk.
