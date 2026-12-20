"""Generate the anthem level's two speech lines with the local XTTS-v2 voice model (CPU, tts_venv):
  - announcer: "Ladies and gentlemen! / I present to you... / Donald J. Trump! / singing the Star-Spangled Banner!"
    (built-in XTTS speaker "Damien Black", slow speed 0.82, four phrases with dramatic pauses)
  - Trump's "Make America great again and fuck the fake news!" cloned from temp/opencode/trump_ref/ref0.wav
Writes temp/opencode/anthem_voice/{a1..a4,thanks_0..2}.wav; tools/trump_anthem/prep_anthem_audio.py then
trims/echoes/normalises them and builds the mouth envelope + copies the song/gunshot into Godot's audio/anthem/.
Run: <temp>/opencode/tts_venv/Scripts/python.exe tools/trump_anthem/gen_voices.py
(needs COQUI_TOS_AGREED=1 and the ffmpeg shared bin on PATH for torchcodec's ref wav decode)."""
import os, time
os.environ.setdefault("COQUI_TOS_AGREED", "1")
T = os.path.join(os.environ["TEMP"], "opencode")
bin_ = os.path.join(T, "ffmpeg_shared", "ffmpeg-master-latest-win64-gpl-shared", "bin")
if os.path.isdir(bin_): os.environ["PATH"] = bin_ + os.pathsep + os.environ.get("PATH", "")
from TTS.api import TTS
import soundfile as sf, numpy as np

OUT = os.path.join(T, "anthem_voice"); os.makedirs(OUT, exist_ok=True)
t0 = time.time()
def log(*a): print("[%5.1fs]" % (time.time() - t0), *a, flush=True)
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
log("loaded")
SPK = "Damien Black"
PHRASES = [("a1", "Ladies and gentlemen!"), ("a2", "I present to you..."), ("a3", "Donald J. Trump!"), ("a4", "singing the Star-Spangled Banner!")]
for nm, tx in PHRASES:
    p = os.path.join(OUT, nm + ".wav")
    if os.path.exists(p): log("skip", p); continue
    tts.tts_to_file(text=tx, file_path=p, speaker=SPK, language="en", speed=0.82, enable_text_splitting=False)
    log("announcer", nm, tx, round(sf.info(p).duration, 2))
TX = "Make America great again and fuck the fake news!"
if all(os.path.exists(os.path.join(OUT, f"thanks_{i}.wav")) for i in range(3)):
    log("thanks wavs present, skipping clone"); log("DONE"); raise SystemExit
model = tts.synthesizer.tts_model
ref = os.path.join(T, "trump_ref", "ref0.wav")
gpt_cond, spk_cond = model.get_conditioning_latents(audio_path=[ref])
log("latents ok")
for i, spd in enumerate((0.85, 0.95, 1.05)):
    p = os.path.join(OUT, f"thanks_{i}.wav")
    if os.path.exists(p): continue
    res = model.inference(text=TX, language="en", gpt_cond_latent=gpt_cond, speaker_embedding=spk_cond,
                          temperature=0.72, speed=spd, enable_text_splitting=False)
    wav = res["wav"] if isinstance(res, dict) else res[0]
    if hasattr(wav, "detach"): wav = wav.detach().cpu().numpy()
    wav = np.asarray(wav, dtype=np.float32)
    if wav.ndim > 1: wav = wav.mean(axis=1)
    sf.write(p, wav, 24000)
    log("thanks", i, round(len(wav) / 24000, 2))
log("DONE")
