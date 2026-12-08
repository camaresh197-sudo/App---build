"""Scratch: verse 1 with CHiAKi. Usage: python3 -I verse_chiaki.py OUT.wav [shift|auto] [handpitch]"""
import os, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import render_chiaki as C  # noqa: E402
import verse  # noqa: E402
C.install()
if "handpitch" in sys.argv:
    C.PITCH_MODEL = False
verse.main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "auto")
