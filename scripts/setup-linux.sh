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
py() { [ -x .venv/bin/python ] || python3 -m venv .venv; .venv/bin/pip -q install -e ".[dev]" uv; }
# The voices (VieNeu-TTS) and the ear that checks them (Whisper) need Python 3.11 and about 1.3 GB of their own.
voice() {
  [ -x .venv-voice/bin/python ] || .venv/bin/uv venv -q --python 3.11 --seed .venv-voice
  .venv-voice/bin/pip -q install -r requirements-voice.txt
}
# About 1 GB of models. The TikTok engine next door has the same files: link them instead of downloading again.
models() {
  mkdir -p model-cache
  local there=../TikTok/model-cache
  for m in vieneu whisper-small; do
    [ -e "model-cache/$m" ] || { [ -d "$there/$m" ] && cp -al "$there/$m" "model-cache/$m"; } 2>/dev/null || true
  done
  HF_HOME="$PWD/model-cache/vieneu" .venv-voice/bin/python - <<'PY'
from pathlib import Path
from huggingface_hub import snapshot_download as get
def pinned(repo, sha, **only):  # the voices run offline and look for "main": point it at the version we tested
    ref = Path(get(repo, revision=sha, **only)).parents[1] / "refs/main"
    ref.parent.mkdir(exist_ok=True)
    if not ref.exists() or ref.read_text() != sha:
        ref.unlink(missing_ok=True)  # never write through a hard link into the TikTok folder
        ref.write_text(sha)
pinned("pnnbao-ump/VieNeu-TTS-v3-Turbo", "b5daee790bf7f94da74232259b4d8388dd2b80a7", allow_patterns=["config.json", "denoiser.onnx", "onnx_update/*"])
pinned("OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX", "ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae", allow_patterns=["*.onnx", "*.data", "*.json"])
get("Systran/faster-whisper-small", local_dir="model-cache/whisper-small")
PY
}
# One spoken and heard line: a broken voice must stop the setup, not the third video of the night.
speaks() {
  .venv/bin/python - <<'PY'
from meta_engine import voice
line = [{"who": "goy", "text": "để mai tính nha"}]
voice.forget(voice.record(line, "A")[0])  # really speak, not the recording of last time
print(voice.record(line, "A")[0]["heard"])
PY
}
media() { [ -d media/.git ] || git clone -q https://github.com/Tauwho/meta-media.git media; }

need python3 python3-venv; need gh gh; need git git; need ffmpeg ffmpeg
ffmpeg -hide_banner -filters 2>/dev/null | grep ' rubberband ' >/dev/null || { echo "MISSING the rubberband filter in ffmpeg: the owner must run: sudo apt install ffmpeg" >&2; exit 1; }
fc-list | grep 'NotoSans-Bold.ttf' >/dev/null || { echo "MISSING font Noto Sans: the owner must run: sudo apt install fonts-noto-core" >&2; exit 1; }
fc-list | grep 'NotoSans-Black' >/dev/null || { echo "MISSING font Noto Sans Black: the owner must run: sudo apt install fonts-noto-extra" >&2; exit 1; }
step python .venv/bin/meta pyproject.toml -- py
step voice .venv-voice/bin/python requirements-voice.txt -- voice
[ -e model-cache/whisper-small/model.bin ] && [ -e model-cache/vieneu/hub ] || rm -f .setup/models .setup/speaks
step models model-cache/whisper-small/model.bin requirements-voice.txt -- models
step speaks .setup/models src/meta_engine/voice.py src/meta_engine/voice_worker.py -- speaks
media
git -C media pull -q --rebase --autostash
echo "setup done"
