"""Boss intro announcer lines with the anthem level's XTTS-v2 announcer (built-in speaker "Damien Black", speed 0.82,
same voice and settings as tools/trump_anthem/gen_voices.py).

Writes <temp>/opencode/boss_intro_voice/{a1,a2}.wav; tools/boss_intro/make_intro_audio.py --announcer then applies the
anthem's PA chain (trim, level, slap echo, band filter, presence, soft knee, fade) and encodes
godot/hula/audio/boss_intro/announcer.ogg.
Run: <temp>/opencode/tts_venv/Scripts/python.exe tools/boss_intro/gen_announcer_xtts.py
(needs COQUI_TOS_AGREED=1 and torchcodec; XTTS-v2 weights are cached in %LOCALAPPDATA%/tts)."""
import os, time
os.environ.setdefault("COQUI_TOS_AGREED", "1")
T = os.path.join(os.environ["TEMP"], "opencode")
from TTS.api import TTS
import soundfile as sf

OUT = os.path.join(T, "boss_intro_voice"); os.makedirs(OUT, exist_ok=True)
t0 = time.time()
def log(*a): print("[%5.1fs]" % (time.time() - t0), *a, flush=True)
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
log("loaded")
SPK = "Damien Black"
PHRASES = [("a1", "Ladies and gentlemen!"), ("a2", "It's time to give it up for Jeff and Patrick!")]
for nm, tx in PHRASES:
    p = os.path.join(OUT, nm + ".wav")
    if os.path.exists(p):
        log("skip", p); continue
    tts.tts_to_file(text=tx, file_path=p, speaker=SPK, language="en", speed=0.82, enable_text_splitting=False)
    log("announcer", nm, tx, round(sf.info(p).duration, 2))
log("DONE")
