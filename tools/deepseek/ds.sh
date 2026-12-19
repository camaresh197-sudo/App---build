#!/usr/bin/env bash
# ds.sh: run a DeepSeek agent through the opencode CLI.
#
#   tools/deepseek/ds.sh [opts] "prompt"
#     -m flash|pro    model (default flash = deepseek/deepseek-flash; pro = deepseek-v4-pro)
#     -w              write mode: opencode "build" agent with --auto (edits files, runs shell).
#                     Default is the read-only "plan" agent.
#     -f FILE         attach a file (repeatable)
#     -o OUT          write the final answer to OUT (stdout otherwise)
#     -d DIR          working directory (default: repo root)
#     -j              raw JSON event stream instead of formatted text
#
# Several runs in parallel: background each with -o, e.g.
#   tools/deepseek/ds.sh -o /tmp/a.md "question A" & tools/deepseek/ds.sh -o /tmp/b.md "question B" & wait
#
# Key: the cloud proxy injects the real DeepSeek key for api.deepseek.com, so a dummy
# DEEPSEEK_API_KEY is enough here. Elsewhere, export DEEPSEEK_API_KEY yourself.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
model=deepseek/deepseek-flash agent=plan auto=() files=() out= dir=$ROOT fmt=default
while getopts "m:wf:o:d:j" o; do
  case $o in
    m) case $OPTARG in flash) model=deepseek/deepseek-flash;; pro) model=deepseek/deepseek-v4-pro;; *) model=$OPTARG;; esac;;
    w) agent=build; auto=(--auto);;
    f) files+=(-f "$OPTARG");;
    o) out=$OPTARG;;
    d) dir=$OPTARG;;
    j) fmt=json;;
    *) sed -n 2,18p "$0"; exit 2;;
  esac
done
shift $((OPTIND-1))
[ $# -gt 0 ] || { sed -n 2,18p "$0"; exit 2; }
command -v opencode >/dev/null || npm i -g opencode-ai@latest >/dev/null 2>&1 \
  || { echo "opencode install failed" >&2; exit 1; }
export DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY:-sk-proxy-injected}
cmd=(opencode run --pure -m "$model" --agent "$agent" --format "$fmt" --dir "$dir" "${auto[@]}" "${files[@]}" -- "$*")
if [ -n "$out" ]; then "${cmd[@]}" > "$out" 2>"$out.log"; else "${cmd[@]}"; fi
