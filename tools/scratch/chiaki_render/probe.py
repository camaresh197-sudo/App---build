"""Scratch: neutral test phrase, Lem vs CHiAKi, prints transcripts (no lyrics involved)."""
import os, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np, wave
import render_chiaki as C
R = C.R
lem_render = R.render
text = "we are the champions of the summer games tonight"
n = sum(R.is_vowel(p) for p in R.line_to_phones(text))
mel = ([62, 64, 66, 67, 69, 67, 66, 64, 62, 64, 66, 67] * 2)[:n]
notes = [(m, 0.3) for m in mel]; notes[-1] = (notes[-1][0], 0.8)
asr = R._asr()
def tr(pcm):
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
    return asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False)["text"]
def save(p, pcm):
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(R.SR); w.writeframes(pcm.tobytes())
for t in range(3):
    pcm = lem_render(R.cache_dir(), text, [(m - 12, d) for m, d in notes], t)[0]; save(f"out/probe_lem{t}.wav", pcm)
    print("lem   ", tr(pcm), flush=True)
for t in range(3):
    pcm = C.render(None, text, notes, t)[0]; save(f"out/probe_chiaki{t}.wav", pcm)
    print("chiaki", tr(pcm), flush=True)
