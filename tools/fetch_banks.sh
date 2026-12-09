#!/usr/bin/env bash
# fetch_banks.sh: download every voice bank the headless renderers use, verify, extract.
#
# Usage:  bash tools/fetch_banks.sh [lem] [chiaki] [hanami] [soulx]   (no args = all)
#
# Everything goes to the render cache (HULA_RENDER_CACHE, default ~/.cache/hula-render):
#   lem_v2_5/          Lem DS 2.5 bank + vocoder   (via scripts/setup-render.sh)
#   chiaki/Chiaki/     CHiAKi v1.7 DiffSinger bank (Hugging Face)
#   hanami/bank/       Hoshino Hanami ~AI<3dol~ v1.0 (MediaFire)
#   soulx/             SoulX-Singer: repo/ (GitHub, pinned commit), model/ (Hugging Face, pinned revision,
#                      2.8 GB), venv/ (Python 3.11, CPU torch 2.2.0, pinned), ref/m9_row_straight.wav (VocalSet)
# Safe to re-run: a bank whose folder exists is skipped. Archives are checked by SHA-256
# before extraction; a mismatch stops that bank and leaves nothing half-installed.
# Downloads are deleted after extraction (set HULA_KEEP_ARCHIVES=1 to keep them).
#
# Licences (check before publishing anything): Lem needs the name "Lem" credited;
# CHiAKi and Hanami are free for commercial use with credit. SoulX-Singer is Apache-2.0;
# VocalSet is CC BY 4.0 (credited in CREDITS.md). (Scylla's Band was removed
# 2026-12-09 at the user's request; its fetch code is in git history before that date.)
# None of these files may be committed to this repo.

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
CACHE="${HULA_RENDER_CACHE:-$HOME/.cache/hula-render}"
DL="$CACHE/downloads"
mkdir -p "$CACHE" "$DL"

log() { printf '[fetch-banks] %s\n' "$*"; }

# get URL DEST SHA256: download to DEST.part, verify, rename. Skips if DEST already verifies.
get() {
    local url="$1" dest="$2" sum="$3"
    if [ -f "$dest" ] && echo "$sum  $dest" | sha256sum -c --status 2>/dev/null; then
        log "present and verified: $(basename "$dest")"; return 0
    fi
    log "downloading $(basename "$dest")"
    curl -fL --retry 4 --retry-delay 5 -A "Mozilla/5.0" -o "$dest.part" "$url"
    if ! echo "$sum  $dest.part" | sha256sum -c --status; then
        log "CHECKSUM MISMATCH: $(basename "$dest") (source changed?); not installed"
        rm -f "$dest.part"; return 1
    fi
    mv "$dest.part" "$dest"
}

# unzip_to ZIP DEST_PARENT: extract with Python, refusing absolute or ../ member paths.
unzip_to() {
    python3 -I - "$1" "$2" <<'EOF'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
bad = [n for n in z.namelist() if n.startswith("/") or ".." in n.split("/")]
if bad:
    sys.exit(f"refusing unsafe paths in archive: {bad[:3]}")
z.extractall(sys.argv[2])
EOF
}

tidy() { [ "${HULA_KEEP_ARCHIVES:-0}" = 1 ] || rm -f "$@"; }

fetch_lem() {
    LEM_BANK_URL="${LEM_BANK_URL:-https://drive.usercontent.google.com/download?id=14DXvIV0QyHP8AnkbCB-6uEZHId1Zokb1&export=download&confirm=t}" \
    LEM_BANK_SHA256="${LEM_BANK_SHA256:-a584dd23bcbc58e0ab503c9d77715afb17a497c0d4c6694383410d614aee45df}" \
    HULA_RENDER_CACHE="$CACHE" bash "$REPO/scripts/setup-render.sh"
}

fetch_chiaki() {
    local dir="$CACHE/chiaki/Chiaki"
    if [ -d "$dir" ]; then log "chiaki: present ($dir)"; return 0; fi
    get "https://huggingface.co/chiakic/chiaki-diffsinger/resolve/main/Chiaki.zip" \
        "$DL/Chiaki.zip" c948c1faad088fad358a7227018a7d096d530cbf86840b53eb606278f9eb8cd9 || return 1
    mkdir -p "$CACHE/chiaki.tmp"
    unzip_to "$DL/Chiaki.zip" "$CACHE/chiaki.tmp" || return 1
    rm -rf "$CACHE/chiaki"; mv "$CACHE/chiaki.tmp" "$CACHE/chiaki"
    tidy "$DL/Chiaki.zip"
    log "chiaki: ready ($dir)"
}

fetch_hanami() {
    local dir="$CACHE/hanami/bank"
    if [ -d "$dir" ]; then log "hanami: present ($dir)"; return 0; fi
    # MediaFire's direct link changes per visit: read it from the file page.
    local page="https://www.mediafire.com/file/ks3hpb5zldabo3s/Hoshino_Hanami_%257EAIdol%257E_for_DiffSinger_v1.0.zip/file"
    local url
    url="$(curl -fsSL -A "Mozilla/5.0" "$page" | grep -oE 'href="https://download[0-9]*\.mediafire\.com/[^"]+"' | head -1 | sed 's/^href="//; s/"$//')"
    if [ -z "$url" ]; then log "hanami: could not read the MediaFire download link from $page"; return 1; fi
    get "$url" "$DL/hanami.zip" 91d9302cb220ba2c790a01973b0cc6ab1d84df3581582a1a4b1fb9acc4f65277 || return 1
    rm -rf "$CACHE/hanami.tmp"; mkdir -p "$CACHE/hanami.tmp"
    unzip_to "$DL/hanami.zip" "$CACHE/hanami.tmp" || return 1
    mv "$CACHE/hanami.tmp/Hoshino Hanami ~AIdol~ for DiffSinger v1.0" "$CACHE/hanami.tmp/bank" || return 1
    rm -rf "$CACHE/hanami"; mv "$CACHE/hanami.tmp" "$CACHE/hanami"
    tidy "$DL/hanami.zip"
    log "hanami: ready ($dir)"
}
# SoulX-Singer (the m9 victory lines, CREDITS.md). Parts are checked one by one, so a re-run
# finishes a half-done install. The Whisper model its SVC variant loads is not needed for singing.
SOULX_COMMIT=81aeb3ae772c70093c3de74dc23c92d983801ae4
SOULX_REV=40493ad90286056c7a9095035164434a79daa8c9
fetch_soulx() {
    local d="$CACHE/soulx"; mkdir -p "$d/model" "$d/ref"
    if [ "$(git -C "$d/repo" rev-parse HEAD 2>/dev/null)" != "$SOULX_COMMIT" ]; then
        log "soulx: code at $SOULX_COMMIT"
        rm -rf "$d/repo.tmp"; git init -q "$d/repo.tmp"
        git -C "$d/repo.tmp" fetch -q --depth 1 https://github.com/Soul-AILab/SoulX-Singer "$SOULX_COMMIT" || return 1
        git -C "$d/repo.tmp" checkout -q FETCH_HEAD || return 1
        rm -rf "$d/repo"; mv "$d/repo.tmp" "$d/repo"
    fi
    local hf="https://huggingface.co/Soul-AILab/SoulX-Singer/resolve/$SOULX_REV"
    get "$hf/model.pt" "$d/model/model.pt" 447eaf41f91a6b6659d55e9ec3c9b809221724fb8592aebaec35a23751a5b500 || return 1
    get "$hf/config.yaml" "$d/model/config.yaml" d164c978dde6f57e1075bc21ef5f9b7b27895267f35b735cebe863418492be38 || return 1
    echo "rev $SOULX_REV" > "$d/model/REVISION"
    if ! "$d/venv/bin/python" -c "import torch, torchaudio, transformers, librosa; assert torch.__version__.startswith('2.2.0')" 2>/dev/null; then
        log "soulx: Python 3.11 venv from tools/scratch/soulx/requirements.lock (CPU torch 2.2.0)"
        rm -rf "$d/venv"
        if command -v python3.11 >/dev/null; then python3.11 -m venv "$d/venv" || return 1
        else uv venv -q --seed --python 3.11 "$d/venv" || return 1; fi
        "$d/venv/bin/pip" install -q --disable-pip-version-check --no-deps \
            --extra-index-url https://download.pytorch.org/whl/cpu \
            -r "$REPO/tools/scratch/soulx/requirements.lock" || { log "soulx: venv install FAILED"; return 1; }
    fi
    # the voice reference: one 1.2 MB member of the 2 GB VocalSet zip, read by HTTP range requests
    local clip="$d/ref/m9_row_straight.wav" sum=1403097ffae43ecce27c61d287a3828c2937166ca4826b2f11a73c3121f1baa2
    if ! { [ -f "$clip" ] && echo "$sum  $clip" | sha256sum -c --status; }; then
        log "soulx: VocalSet m9 reference"
        python3 -I "$REPO/tools/remotezip.py" "https://zenodo.org/records/1442513/files/VocalSet11.zip?download=1" \
            get FULL/male9/excerpts/straight/m9_row_straight.wav "$clip.part" >/dev/null || return 1
        echo "$sum  $clip.part" | sha256sum -c --status || { log "soulx: reference CHECKSUM MISMATCH"; rm -f "$clip.part"; return 1; }
        mv "$clip.part" "$clip"
    fi
    (cd "$d/repo" && PYTHONPATH=. "$d/venv/bin/python" -c "import cli.inference" 2>/dev/null) \
        || { log "soulx: the venv cannot import SoulX's CLI"; return 1; }
    log "soulx: ready ($d)"
}
want=("$@"); [ ${#want[@]} -eq 0 ] && want=(lem chiaki hanami soulx)
fail=0
for b in "${want[@]}"; do
    case "$b" in
        lem|chiaki|hanami|soulx) "fetch_$b" || { log "$b: FAILED"; fail=1; } ;;
        *) log "unknown bank: $b (use lem, chiaki, hanami, soulx)"; fail=1 ;;
    esac
done
du -sh "$CACHE" 2>/dev/null | sed 's/^/[fetch-banks] cache size: /'
exit $fail
