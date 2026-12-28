"""Speaks and listens, on this machine. Runs in .venv-voice; voice.py starts it and keeps it open for a whole run.

One JSON job per input line, one JSON reply per job:
  {"say": "ở lại ăn cơm nha", "voice": "Kim Thanh", "out": "x.wav", "temperature": 0.8} -> {"ok": true}
  {"hear": "x.wav"}                                          -> {"ok": true, "text": "...", "words": [[word, start, end]]}
"""

import json
import os
import sys
from pathlib import Path

MODELS = Path(os.environ["META_MODELS"])
os.environ["HF_HOME"] = str(MODELS / "vieneu")
os.environ["HF_HUB_OFFLINE"] = "1"  # the models are on disk; never fetch during a run
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

replies, sys.stdout = sys.stdout, sys.stderr  # library prints must not mix with replies

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel
from vieneu import Vieneu

tts, asr = Vieneu(), None


def say(job):
    if tts.resolve_voice_name(job["voice"]) is None:
        raise ValueError(f"unknown voice {job['voice']!r}")
    audio = tts.infer(job["say"], voice=job["voice"], temperature=job.get("temperature", 0.8))
    sf.write(job["out"], np.asarray(audio), tts.sample_rate, subtype="PCM_16")
    return {}


def hear(job):
    global asr
    asr = asr or WhisperModel(str(MODELS / "whisper-small"), device="cpu", compute_type="int8",
                              cpu_threads=min(8, os.cpu_count() or 4), local_files_only=True)
    segments, _ = asr.transcribe(job["hear"], language="vi", beam_size=5, temperature=0,
                                 condition_on_previous_text=False, word_timestamps=True)
    segments = list(segments)
    return {"text": " ".join(s.text.strip() for s in segments),
            "words": [[w.word.strip(), float(w.start), float(w.end)] for s in segments for w in s.words or []]}


for row in sys.stdin:
    job = json.loads(row)
    try:
        reply = {"ok": True, **(say if "say" in job else hear)(job)}
    except Exception as e:  # the caller decides what a failed line means
        reply = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(reply, ensure_ascii=False), file=replies, flush=True)
