#!/usr/bin/env bash
# fetch_banks.sh: download every voice bank the headless renderers use, verify, extract.
#
# Usage:  bash tools/fetch_banks.sh [lem] [chiaki] [hanami]   (no args = all)
#
# Everything goes to the render cache (HULA_RENDER_CACHE, default ~/.cache/hula-render):
#   lem_v2_5/          Lem DS 2.5 bank + vocoder   (via scripts/setup-render.sh)
#   chiaki/Chiaki/     CHiAKi v1.7 DiffSinger bank (Hugging Face)
#   hanami/bank/       Hoshino Hanami ~AI<3dol~ v1.0 (MediaFire)
# Safe to re-run: a bank whose folder exists is skipped. Archives are checked by SHA-256
# before extraction; a mismatch stops that bank and leaves nothing half-installed.
# Downloads are deleted after extraction (set HULA_KEEP_ARCHIVES=1 to keep them).
#
# Licences (check before publishing anything): Lem needs the name "Lem" credited;
# CHiAKi and Hanami are free for commercial use with credit. (Scylla's Band was removed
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
        "$DL/Chiaki.zip" c948c1faad088fad358a7227018a7d096d530cbf86840b53eb606278f9eb8cd9
    mkdir -p "$CACHE/chiaki.tmp"
    unzip_to "$DL/Chiaki.zip" "$CACHE/chiaki.tmp"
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
    get "$url" "$DL/hanami.zip" 91d9302cb220ba2c790a01973b0cc6ab1d84df3581582a1a4b1fb9acc4f65277
    rm -rf "$CACHE/hanami.tmp"; mkdir -p "$CACHE/hanami.tmp"
    unzip_to "$DL/hanami.zip" "$CACHE/hanami.tmp"
    mv "$CACHE/hanami.tmp/Hoshino Hanami ~AIdol~ for DiffSinger v1.0" "$CACHE/hanami.tmp/bank"
    rm -rf "$CACHE/hanami"; mv "$CACHE/hanami.tmp" "$CACHE/hanami"
    tidy "$DL/hanami.zip"
    log "hanami: ready ($dir)"
}
want=("$@"); [ ${#want[@]} -eq 0 ] && want=(lem chiaki hanami)
fail=0
for b in "${want[@]}"; do
    case "$b" in
        lem|chiaki|hanami) "fetch_$b" || { log "$b: FAILED"; fail=1; } ;;
        *) log "unknown bank: $b (use lem, chiaki, hanami)"; fail=1 ;;
    esac
done
du -sh "$CACHE" 2>/dev/null | sed 's/^/[fetch-banks] cache size: /'
exit $fail
