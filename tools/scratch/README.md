# Scratch scripts (saved from the Wren v32 renderer session)

Not part of the game build. Kept so the voice tests can be re-run or audited.

- `chiaki_render/`: renderer adapters for CHiAKi and Hoshino Hanami, step and best-of-N tests, timing and profiling.
- `scylla_run/`: Scylla's Band voice tests, decoder (BigVGAN vs Vocos) comparison, blind-label key.

Caveats:
- Paths are hard-coded to the session scratchpad (`/tmp/claude-0/s/.../scratchpad`) and to downloaded voice banks that are not in the repo. Re-point them before running.
- Voice banks and the Scylla ONNX bundle (about 1 GB) are not saved here.
- Scripts import `tools/render_lem.py` from the repo.
