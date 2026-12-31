# STATE_open — task ledger (newest last)

Source of truth: `python E:\opencode_work\hist_read.py` reads the actual session user messages.

| Date | Request (verbatim) | Status | Proof |
|---|---|---|---|
| 2026-12-31 | "Jake should have a rapid jab   Jab 1 startup: frame 2 Flurry loop interval: every 3 frames, finisher startup: frame 3, finisher total frames: 35, finisher on shield: - 22" (session msg @49214) | DONE | jakejab 11/11 PASS (jab1 hit f2, flurry every 3 f, finisher f3/35 f, -22 shield), play 133/133, nonsmash 255/0, import+smoke rc0; video E:\autori_work\qa_jakejab\jake_rapid_jab_halfspeed.mp4 + sheet_string.png |
| 2026-12-31 | "You missed on the Jake work. You have been getting lost after compacting a lot. Fix that" (@50058) | DONE | completed and verified in this worktree (STATE_jake_jab.md); not pushed |
| 2026-12-31 | "I'm confused. I just wanted you to rework jakes jab NOT work on Cam" (@51583) | DONE | only jake jab paths changed (moves_jake.gd, attacks/jake/jab2_1/2_2/jab3, attack.gd, attack_data.gd, fighter.gd, level.gd, frames_jake.tres, qa.gd, moves_patrick/mama clips(false)); Cam files untouched; the Cam video QA commit e0110351 was reverted (git reset --hard dfa93846) |
| 2026-12-31 | "Yes do the walk/run and make, the moveset using these as inspiration" (Cam, earlier) | DONE, pushed 4fe6fd4b — NOT the active task (user clarification @51583) | |
