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
# The voices (VoxCPM2) and the ear that checks them (Whisper) need Python 3.11 and about 2.5 GB of their own.
voice() {
  [ -x .venv-voice/bin/python ] || .venv/bin/uv venv -q --python 3.11 --seed .venv-voice
  .venv-voice/bin/pip -q install -r requirements-voice.txt
  .venv-voice/bin/pip -q install --no-deps voxcpm==2.0.3  # requirements-voice.txt says why without its dependencies
}
# 5 GB of models, by the version we tested. The TikTok engine next door has the same Whisper: link it instead of downloading.
models() {
  mkdir -p model-cache
  local there=../TikTok/model-cache/whisper-small
  [ -e model-cache/whisper-small ] || { [ -d "$there" ] && cp -al "$there" model-cache/whisper-small; } 2>/dev/null || true
  .venv-voice/bin/python - <<'PY'
from huggingface_hub import snapshot_download as get
get("openbmb/VoxCPM2", revision="7936080b41163874f38610f46f438e2c0757f9fd", local_dir="model-cache/voxcpm2/model")
get("Systran/faster-whisper-small", local_dir="model-cache/whisper-small")
PY
}
# Once: the small version of the voice model that a run loads. Takes a minute and 11 GB of memory.
small() { .venv-voice/bin/python src/meta_engine/voice_model.py model-cache; }
# One spoken and heard line: a broken voice must stop the setup, not the third video of the night.
speaks() {
  .venv/bin/python - <<'PY'
from meta_engine import voice
line = [{"who": "goy", "text": "để mai tính nha"}]
voice.forget(voice.record(line, "A")[0])  # really speak, not the recording of last time
print(voice.record(line, "A")[0]["heard"])
PY
}
# Blender films the stories (docs/STORIES.md): the official build, 1.3 GB unpacked, checked against blender.org's own list.
blender() {
  local v=5.3.1 name dir; name=blender-$v-linux-x64.tar.xz; dir=model-cache/blender
  local from=https://download.blender.org/release/Blender5.3
  mkdir -p $dir/new && curl -fsSL -o $dir/$name $from/$name
  curl -fsSL $from/blender-$v.sha256 | grep " $name\$" | (cd $dir && sha256sum -c -)
  tar -xf $dir/$name -C $dir/new --strip-components 1 && rm -rf $dir/app && mv $dir/new $dir/app && rm $dir/$name
}
media() { [ -d media/.git ] || git clone -q https://github.com/Tauwho/meta-media.git media; }

need python3 python3-venv; need gh gh; need git git; need ffmpeg ffmpeg
ffmpeg -hide_banner -filters 2>/dev/null | grep ' rubberband ' >/dev/null || { echo "MISSING the rubberband filter in ffmpeg: the owner must run: sudo apt install ffmpeg" >&2; exit 1; }
fc-list | grep 'NotoSans-Bold.ttf' >/dev/null || { echo "MISSING font Noto Sans: the owner must run: sudo apt install fonts-noto-core" >&2; exit 1; }
fc-list | grep 'NotoSans-Black' >/dev/null || { echo "MISSING font Noto Sans Black: the owner must run: sudo apt install fonts-noto-extra" >&2; exit 1; }
step python .venv/bin/meta pyproject.toml -- py
step voice .venv-voice/bin/python requirements-voice.txt -- voice
[ -e model-cache/whisper-small/model.bin ] || rm -f .setup/models
step models model-cache/voxcpm2/model/model.safetensors requirements-voice.txt -- models
step small model-cache/voxcpm2/small.pt .setup/models src/meta_engine/voice_model.py -- small
[ -x model-cache/blender/app/blender ] || blender
step speaks .setup/small src/meta_engine/voice.py src/meta_engine/voice_worker.py -- speaks
media
git -C media pull -q --rebase --autostash
echo "setup done"
