"""Scratch: properties of verse words by position (no text printed): capitalised in source, whisper BPE tokens, cmudict prons."""
import json, os, re, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "render_lem_helpers"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import verse
from whisper.tokenizer import get_tokenizer
R = verse.R
tok = get_tokenizer(multilingual=False)
lyr = json.load(open(verse.D + "data_lyrics.json"))["victory_vocals"]
cmu = R.cmu_dict()
for clip, bar in verse.LINES:
    raw = re.sub(r"[^A-Za-z' ]+", " ", lyr[clip]).split()
    for i, w in enumerate(raw):
        lw = w.lower()
        print(clip, i, "Cap" if w[0].isupper() and i > 0 else "   ", "bpe", len(tok.encode(" " + lw)), "prons", len(cmu.get(lw, [])), "apostrophe" if "'" in w else "", "len", len(lw))
