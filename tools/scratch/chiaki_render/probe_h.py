import os, sys
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "chiaki_render"))
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.13/site-packages"))
import numpy as np
import render_hanami as H
R = H.R
text = "we are the champions of the summer games tonight"
n = sum(R.is_vowel(p) for p in R.line_to_phones(text))
mel = ([62, 64, 66, 67, 69, 67, 66, 64, 62, 64, 66, 67] * 2)[:n]
notes = [(m, 0.3) for m in mel]; notes[-1] = (notes[-1][0], 0.8)
asr = R._asr()
for spk in ("Root", "Fragrance", "Nectar"):
    H.SPEAKER = spk
    pcm = H.render(None, text, notes, 0)[0]
    x = pcm.astype(np.float32) / 32768
    x16 = np.interp(np.arange(0, len(x), R.SR / 16000), np.arange(len(x)), x).astype(np.float32)
    print(spk, asr.transcribe(x16, language="en", fp16=False, temperature=0.0, condition_on_previous_text=False)["text"], flush=True)
