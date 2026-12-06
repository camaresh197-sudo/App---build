# gd: Wren's Godot CLI (Wren v25, 2026-12-03)

One line per common Godot job; prints only the result and real errors. Measured: a views render printed about
2,300 characters of Godot output, mostly sound-driver and shutdown noise; through `gd.py` it prints one line.
Check pictures are 300 px wide (four views about 500 tokens); `--big` keeps full size for pictures sent to the user.

    G="python3 tools/gd/gd.py"
    $G setup                        # Godot 4.6.3 into ~/godot (once per sandbox; GODOT=/path overrides)
    $G import                       # "import ok" or the errors
    $G smoke                        # "smoke OK" or the SCRIPT ERROR lines (the pre-push check)
    $G views power 0.0833           # front, side, back, three-quarter of a gesture at a time
    $G portrait grin                # the HUD face close-up
    $G face neutral,grin 0,1.57     # expressions held 1 s, at the given yaws
    $G poses /tmp/poses.json        # dance poses for `wb.py sweep` (tools/wb/posedump.gd)
    $G gameface /tmp/gameface.glb   # the code-drawn face for `tools/wb/gameface_merge.py`
    $G run -- OUT 0 arms            # any shotter mode, filtered (--headless, --show REGEX)
    $G listen victory 30 /tmp/v.ogg  # a song as .ogg, frame-locked (movie mode): send THIS to the user, never a
                                    # real-time `mix` wav (headless its clock drifts: 16ths at 111-158 ms, W190)
    $G --log ...                    # everything Godot printed, when a run fails oddly
