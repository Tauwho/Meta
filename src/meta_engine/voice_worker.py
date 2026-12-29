"""Speaks and listens, on this machine. Runs in .venv-voice; voice.py starts it and keeps it open for a whole run.

One JSON job per input line, one JSON reply per job:
  {"say": "ở lại ăn cơm nha", "voice": "x/goy.wav", "style": "sweet, insisting", "seed": 7, "out": "x.wav"} -> {"ok": true}
      without "voice", "style" describes a new voice instead: that is how a character's reference clip is made
  {"hear": "x.wav"}                                          -> {"ok": true, "text": "...", "words": [[word, start, end]]}
"""

import json
import os
import sys
from pathlib import Path

MODELS = Path(os.environ["META_MODELS"])
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")  # the models are on disk; never fetch during a run

replies, sys.stdout = sys.stdout, sys.stderr  # library prints must not mix with replies
sys.path.insert(0, str(Path(__file__).parent))

import soundfile as sf
import torch

import voice_model

tts = asr = None
voices = {}


def say(job):
    global tts
    tts = tts or voice_model.load(MODELS / "voxcpm2")
    ref = job.get("voice")
    if ref and ref not in voices:
        voices[ref] = tts.build_prompt_cache(reference_wav_path=ref)
    torch.manual_seed(int(job["seed"]))
    text = " ".join(job["say"].split())
    audio, _, _ = tts.generate_with_prompt_cache(
        target_text=f"({job['style']}){text}" if job.get("style") else text, prompt_cache=dict(voices[ref]) if ref else None,
        inference_timesteps=job.get("steps", 6), cfg_value=2.0, max_len=int(12 + 3.2 * len(text.split())))
    sf.write(job["out"], audio.squeeze(0).numpy(), tts.sample_rate, subtype="PCM_16")
    return {}


def hear(job):
    global asr
    if asr is None:
        from faster_whisper import WhisperModel
        asr = WhisperModel(str(MODELS / "whisper-small"), device="cpu", compute_type="int8",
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
