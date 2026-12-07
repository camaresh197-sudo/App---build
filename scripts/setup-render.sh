#!/usr/bin/env bash
# setup-render.sh: fetch the Lem DiffSinger voicebank and vocoder for offline vocal renders.
#
# Safe to re-run: every step is skipped when its output is already present and
# its checksum matches. Nothing here is committed to the repo; files go to CACHE.
#
# Environment overrides (optional):
#   HULA_RENDER_CACHE   where downloads and extracts go     (default: $HOME/.cache/hula-render)
#   LEM_BANK_URL        direct download URL of the Lem DS archive (.7z)
#   LEM_BANK_SHA256     expected SHA-256 of that archive
#   VOCODER_URL         direct download URL of the DiffSinger community vocoder archive
#   VOCODER_SHA256      expected SHA-256 of that archive
#
# The bank's own terms (Lem TOS) require the name "Lem" in any published work.
# The vocoder weights are CC BY-NC-SA 4.0: do not redistribute them.

set -euo pipefail

CACHE="${HULA_RENDER_CACHE:-$HOME/.cache/hula-render}"
mkdir -p "$CACHE"

log() { printf '[setup-render] %s\n' "$*"; }

# Download $1 to $2 and check SHA-256 $3 (skipped if $2 already matches).
fetch() {
    local url="$1" dest="$2" sum="$3"
    if [ -f "$dest" ] && [ -n "$sum" ] && echo "$sum  $dest" | sha256sum -c --status 2>/dev/null; then
        log "present and verified: $(basename "$dest")"
        return 0
    fi
    log "downloading $(basename "$dest")"
    curl -fL --retry 4 --retry-delay 5 -o "$dest.part" "$url"
    if [ -n "$sum" ] && ! echo "$sum  $dest.part" | sha256sum -c --status; then
        rm -f "$dest.part"
        log "checksum mismatch for $(basename "$dest"); not installed"
        return 1
    fi
    mv "$dest.part" "$dest"
}

# 1. Lem DiffSinger bank (DS 2.5)
BANK_ARCHIVE="$CACHE/Lem-the-Shapeshifter-DS-2.5-dur26.7z"
BANK_DIR="$CACHE/lem_v2_5"
if [ -n "${LEM_BANK_URL:-}" ]; then
    fetch "$LEM_BANK_URL" "$BANK_ARCHIVE" "${LEM_BANK_SHA256:-}"
    if [ ! -d "$BANK_DIR" ]; then
        if command -v 7z >/dev/null 2>&1; then
            7z x -y -o"$CACHE" "$BANK_ARCHIVE" >/dev/null
        else
            python3 -m pip install -q --user py7zr
            python3 -c "import sys, py7zr; py7zr.SevenZipFile(sys.argv[1]).extractall(sys.argv[2])" \
                "$BANK_ARCHIVE" "$CACHE"
        fi
        mv "$CACHE/Lem-the-Shapeshifter-DS-2.5-dur26/lem_v2_5" "$BANK_DIR"
        rm -rf "$CACHE/Lem-the-Shapeshifter-DS-2.5-dur26"
    fi
    log "bank ready: $BANK_DIR"
else
    log "LEM_BANK_URL not set: skipping bank download"
fi

# 2. DiffSinger community vocoder (weights are not redistributable)
VOCODER_URL="${VOCODER_URL:-https://github.com/openvpi/vocoders/releases/download/pc-nsf-hifigan-44.1k-hop512-128bin-2025.02/pc_nsf_hifigan_44.1k_hop512_128bin_2025.02.oudep}"
VOCODER_SHA256="${VOCODER_SHA256:-ba7d43142d41f6900c8264b5662ca7125a50feb8760bb8b9615c61a8f5e6902e}"
if [ -n "${VOCODER_URL:-}" ]; then
    VOCODER_ARCHIVE="$CACHE/$(basename "$VOCODER_URL")"
    fetch "$VOCODER_URL" "$VOCODER_ARCHIVE" "${VOCODER_SHA256:-}"
    log "vocoder ready: $VOCODER_ARCHIVE"
else
    log "VOCODER_URL not set: skipping vocoder download"
fi

# 3. Renderer: tools/render_lem.py (headless ONNX pipeline, CPU only).
#    Python packages it needs; installed once, skipped when present.
if ! python3 -c "import onnxruntime, cmudict, numpy" >/dev/null 2>&1; then
    log "installing renderer packages (onnxruntime, cmudict, numpy)"
    python3 -m pip install -q --user onnxruntime cmudict numpy
fi
# Whisper scores each take so the renderer keeps the clearest one (--best-of). CPU-only
# PyTorch keeps the download small. Set HULA_RENDER_NO_ASR=1 to skip; renders then use one take.
if [ -z "${HULA_RENDER_NO_ASR:-}" ] && ! python3 -c "import whisper" >/dev/null 2>&1; then
    log "installing take scoring (CPU PyTorch, openai-whisper)"
    python3 -m pip install -q --user --index-url https://download.pytorch.org/whl/cpu torch
    python3 -m pip install -q --user openai-whisper
fi
RENDER="$(cd "$(dirname "$0")/.." && pwd)/tools/render_lem.py"
if [ -f "$RENDER" ] && [ -d "$CACHE/lem_v2_5" ] && [ -f "$CACHE/$(basename "${VOCODER_URL:-none}")" ]; then
    log "renderer ready: python3 $RENDER --cache $CACHE --out <dir> --text <words> --notes <midi:sec,...>"
else
    log "renderer not ready: need the bank in $CACHE/lem_v2_5 and the vocoder archive in $CACHE"
fi

log "done"
