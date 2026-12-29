"""Records the narrator with the TikTok engine's voice (VieNeu-TTS, Apache-2.0). Run by that engine's own Python:
  <TikTok>/.venv-studio/bin/python story_voice.py <job.json>   job: {tiktok, voice, tempo, lines, folder}
Writes <folder>/takes.json; the audio of line n is <folder>/n.wav (two digits). Clear takes are kept and used again."""

import json
import sys
from pathlib import Path

job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
sys.path.insert(0, str(Path(job["tiktok"]) / "studio/scripts"))
import voice  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402

folder = Path(job["folder"])
folder.mkdir(parents=True, exist_ok=True)
asr = WhisperModel(str(voice.WHISPER), device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True)
script = {"voice": job["voice"], "tempo": job["tempo"], "asr_lang": "vi", "lines": [{"text": t} for t in job["lines"]]}
takes = voice.local_lines(script, asr, folder)
(folder / "takes.json").write_text(json.dumps({"rate": voice.RATE, "takes": [
    {"text": t, "cer": float(k["cer"]), "heard": k["heard"], "words": [{x: w[x] for x in ("word", "start", "end")} for w in k["words"]]}
    for t, k in zip(job["lines"], takes)]}, ensure_ascii=False, indent=1), encoding="utf-8")
