"""Render SoulX-Singer targets (one WAV per target) with the local model, one model load.
Adapted from temp soulx_local_run.py (same DataProcessor/infer call); adds per-target outputs.

Usage (soulx_venv python): python soulx_run.py --prompt_wav P.wav --prompt_meta prompt.json \
    --targets targets/index.json --target_dir targets --out_dir OUT [--n_steps 16] [--cfg 3.0] [--seed 12306] [--only a,b]
"""
import os, sys, json, time, argparse, warnings
warnings.filterwarnings("ignore")
# Linux/cache layout (tools/fetch_banks.sh soulx): ~/.cache/hula-render/soulx/{repo,model}; override with SOULX_REPO / SOULX_MODEL.
_C = os.path.join(os.path.expanduser("~"), ".cache", "hula-render", "soulx")
REPO = os.environ.get("SOULX_REPO", os.path.join(_C, "repo"))
MODEL_PT = os.environ.get("SOULX_MODEL", os.path.join(_C, "model", "model.pt"))
sys.path.insert(0, REPO)
import numpy as np, torch, soundfile as sf
import soulxsinger.utils.audio_utils as _au


def _load_wav(wav_path, sample_rate):
    x, sr = sf.read(wav_path, always_2d=True)
    x = x.mean(axis=1).astype(np.float32)
    if sr != sample_rate:
        import torchaudio.functional as _AF
        x = _AF.resample(torch.from_numpy(x), sr, sample_rate).numpy()
    return torch.from_numpy(np.ascontiguousarray(x))[None, :]


_au.load_wav = _load_wav
from soulxsinger.utils.file_utils import load_config
from soulxsinger.models.soulxsinger import SoulXSinger
from soulxsinger.utils.data_processor import DataProcessor

ap = argparse.ArgumentParser()
ap.add_argument("--prompt_wav", required=True)
ap.add_argument("--prompt_meta", required=True)
ap.add_argument("--targets", required=True)
ap.add_argument("--target_dir", required=True)
ap.add_argument("--out_dir", required=True)
ap.add_argument("--n_steps", type=int, default=16)
ap.add_argument("--cfg", type=float, default=3.0)
ap.add_argument("--seed", type=int, default=12306)
ap.add_argument("--only", default="")
ap.add_argument("--control", default="score")
ap.add_argument("--auto_shift", action="store_true")
ap.add_argument("--pitch_shift", type=int, default=0)
ap.add_argument("--threads", type=int, default=0)
args = ap.parse_args()
os.makedirs(args.out_dir, exist_ok=True)
torch.set_num_threads(args.threads if args.threads > 0 else max(1, os.cpu_count() or 4))
torch.manual_seed(args.seed); np.random.seed(args.seed)
t0 = time.time()
config = load_config(os.path.join(REPO, "soulxsinger", "config", "soulxsinger.yaml"))
model = SoulXSinger(config)
ckpt = torch.load(MODEL_PT, map_location="cpu", weights_only=False)
model.load_state_dict(ckpt["state_dict"], strict=True)
model.eval()
print("loaded ckpt", round(time.time() - t0, 1), flush=True)
dp = DataProcessor(hop_size=config.audio.hop_size, sample_rate=config.audio.sample_rate,
                   phoneset_path=os.path.join(REPO, "soulxsinger", "utils", "phoneme", "phone_set.json"), device="cpu")
pm = json.load(open(args.prompt_meta, encoding="utf-8"))
if isinstance(pm, list): pm = pm[0]
prompt_item = dp.process(pm, args.prompt_wav)
sr = config.audio.sample_rate
idx = json.load(open(args.targets, encoding="utf-8"))
only = [x for x in args.only.split(",") if x]
for name in idx:
    if only and name not in only:
        continue
    outw = os.path.join(args.out_dir, name + ".wav")
    if os.path.exists(outw) and not only:
        print("skip existing", name, flush=True); continue
    tgt = json.load(open(os.path.join(args.target_dir, name + ".json"), encoding="utf-8"))
    t1 = time.time()
    tgt_item = dp.process(tgt[0], None)
    with torch.no_grad():
        y = model.infer({"prompt": prompt_item, "target": tgt_item}, auto_shift=args.auto_shift,
                        pitch_shift=args.pitch_shift, n_steps=args.n_steps, cfg=args.cfg, control=args.control)
    y = y.squeeze().cpu().numpy().astype(np.float32)
    sf.write(outw, y, sr)
    print("RENDERED", name, "dur", round(len(y) / sr, 2), "peak", round(float(np.abs(y).max()), 3),
          "sec", round(time.time() - t1, 1), flush=True)
print("DONE", round(time.time() - t0, 1), flush=True)
