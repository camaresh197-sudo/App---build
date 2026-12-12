# Scratch scripts (saved from the Wren v32 renderer session)

These scripts are not part of the game build. They are kept so the voice tests can be re-run or audited.

- `chiaki_render/`: renderer adapters for CHiAKi and Hoshino Hanami, step and best-of-N tests, timing and profiling.
- `scylla_run/`: Scylla's Band voice tests, the decoder comparison (BigVGAN vs Vocos), the blind-label key, and `glide.py` (pitch-line glide and vibrato). **The Scylla model was removed 2026-12-09 (user request):** these scripts no longer run unless the bank is re-added to `tools/fetch_banks.sh` from git history.
- `render_lem_helpers/`: the earlier Lem helpers (`verse.py` verse-1 score, Whisper scoring, sweeps). Several scripts above import `verse` from here.
- `sembridge/`: SemBridge (ASLP-lab, Apache-2.0) male singing tests: `make_requests.py` (score to SemBridge notes, reference = the game's pre-choir solo clips) and `run.py` (renders on the game clock). **SemBridge was deleted 2026-12-09 (user request):** to re-run, recreate its venv (torch 2.8 CPU) and download `ASLP-lab/SemBridge` (findings W221).
- `soulx/`: SoulX-Singer, the voice of the m9 victory lines (A0, A2, E2, E3, E3fin, D0, D4, D6, C4, C6; `CREDITS.md`). `make_meta.py` (reference + score metadata; `GRID=1 WORDNOTE=1` is the shipped layout), `cut_takes.py` (cut and assemble takes), `install_takes.py` (write game clips). Fetch with `bash tools/fetch_banks.sh soulx`; the reference is `~/.cache/hula-render/soulx/ref/m9_row_straight.wav` with `m9_row_straight_align.json`, SHIFT -17, REF_SECONDS 6.45 (findings W224-W228).
- `measure/`: vocal measuring scripts (mix over the backing, Whisper words per line, vibrato, note coverage, bends); see its README.

## Getting the voice banks (any fresh session)

```bash
bash tools/fetch_banks.sh                 # all banks
bash tools/fetch_banks.sh chiaki hanami   # or only some: lem, chiaki, hanami, soulx
```

The script downloads each bank from its original source and checks it against a pinned SHA-256. It then extracts everything into the render cache, `HULA_RENDER_CACHE`, which defaults to `~/.cache/hula-render`. A bank that is already there is skipped. The scripts here read the banks from that same cache, so nothing points at a session scratchpad any more.

| Bank | Source | Cache folder |
|---|---|---|
| Lem DS 2.5 and vocoder | Google Drive file (via `scripts/setup-render.sh`), openvpi GitHub release | `lem_v2_5/`, `voc/` |
| CHiAKi v1.7 | Hugging Face `chiakic/chiaki-diffsinger` | `chiaki/Chiaki/` |
| Hoshino Hanami v1.0 | MediaFire (the direct link is read from the file page each time) | `hanami/bank/` |

If a source changes its file, the checksum fails and that bank is not installed: find the new file, check it, and update the hash in `tools/fetch_banks.sh`.

Rendered output from the sweeps goes to `~/render_lem/`. `sweep2.py` compares against `~/render_lem/verse1/v3_default.wav`, a rendered clip that is not saved here.

Licences: Lem requires "Lem" credited; CHiAKi and Hanami are free for commercial use with credit; Never commit the bank files to this repo.
