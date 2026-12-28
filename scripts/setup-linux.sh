#!/usr/bin/env bash
# Linux setup, run after every `git pull` by the scheduled task (docs/SCHEDULED_RUN.md).
# Safe to repeat: a step runs only when its input files changed or its output is missing. No sudo.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p .setup

# step <name> <output that must exist> <input files...> -- <command...>
step() {
  local name=$1 out=$2; shift 2
  local inputs=(); while [ "$1" != "--" ]; do inputs+=("$1"); shift; done; shift
  local want; want=$(cat "${inputs[@]}" | sha256sum)
  if [ -e "$out" ] && [ "$(cat ".setup/$name" 2>/dev/null)" = "$want" ]; then echo "ok       $name"; return; fi
  echo "updating $name"; "$@"; echo "$want" > ".setup/$name"
}
need() { command -v "$1" >/dev/null || { echo "MISSING $1: the owner must run: sudo apt install $2" >&2; exit 1; }; }
py() { [ -x .venv/bin/python ] || python3 -m venv .venv; .venv/bin/pip -q install -e ".[dev]"; }
media() { [ -d media/.git ] || git clone -q https://github.com/Tauwho/meta-media.git media; }

need python3 python3-venv; need gh gh; need git git; need ffmpeg ffmpeg
step python .venv/bin/meta pyproject.toml -- py
media
git -C media pull -q --rebase --autostash
echo "setup done"
