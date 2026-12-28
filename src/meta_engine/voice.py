"""The voices: who sounds like what, recording a line, checking it, and timing its words and the mouth.

VieNeu-TTS v3 Turbo speaks on this machine (Apache-2.0; its model card allows the preset voices in monetised content).
It samples, so one take can be slurred and the next one clean: a line gets up to TAKES takes, each heard by a speech
recogniser, and the clearest is kept. Characters share eight Southern presets, so pitch, pace and colour are part of the
casting. Nobody is cloned. numpy is imported where it is needed: the cloud publisher has none.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import subprocess
import unicodedata
import wave
from difflib import SequenceMatcher
from pathlib import Path

from . import config

RATE = 48000
TAKES = 8         # most takes of one line
CLEAR = 0.09      # letter error rate at which a take is good enough to stop: one letter in a short line
SLOWEST = 0.80    # stretching a take further than this blurs the words
MAX_CER = 0.30    # above this the best take is still garbled: refuse the line
FPS = 24          # mouth shapes per second

# preset, semitones (voice and body size move together), spoken syllables a second, colour, and what it should feel like.
# The hosts keep their TikTok voices, unshifted. Changing a line here changes that character in every new video.
VOICES = {
    "A": {
        "goy": ("Kim Thanh", 0, 3.6, "", "the host's TikTok voice: warm, cheeky, a bit put out"),
        "meo": ("Adam", -1, 3.4, "", "very low, creaky and flat: a cat who has seen everything"),
        "vit": ("Đức Trí", 6, 4.0, "", "a small, nasal, trusting duck"),
        "me": ("Thùy Dung", 0, 4.6, "", "quick and brisk: mum with ten things to do"),
        "ngoai": ("Mỹ Duyên", -3, 2.8, "old", "low, slow, slightly shaky: grandma"),
        "vat": ("Mỹ Duyên", 5, 3.8, "", "any thing that talks: small and thin"),
    },
    "B": {
        "tam": ("Đức Trí", 0, 3.6, "", "the host's TikTok voice: calm, polite, dying inside"),
        "sep": ("Adam", -2, 3.2, "", "the deepest voice, creaky and in no hurry: the boss"),
        "ban": ("Thục Đoan", 0, 3.9, "", "bright and quick: a colleague or classmate"),
        "pin": ("Kim Thanh", 5, 3.3, "", "tiny, thin and tired: a battery at 2%"),
        "sac": ("Thái Sơn", 1, 3.8, "", "a salesman: clear, proud, a little too loud"),
        "lap": ("Mỹ Duyên", -2, 3.6, "speaker", "through a laptop speaker"),
        "phe": ("Thùy Dung", 0, 4.6, "", "the fastest talker: a coffee that believes in itself"),
        "ghe": ("Thái Sơn", -4, 3.2, "", "heavy, creaky, slow"),
        "nao": ("Đức Trí", 6, 4.0, "", "the boy's own voice, small"),
        "vat": ("Mỹ Duyên", -4, 2.9, "old", "any other thing that talks: an old, tired household object"),
    },
}
HOW = {  # per line: pace, level (dB), colour
    "fast": (1.18, 0, ""), "slow": (0.80, 0, ""), "loud": (1.05, 3.0, ""), "soft": (0.92, -3.5, ""), "phone": (1.0, 0, "phone"),
}
COLOUR = {
    "old": "vibrato=f=5.2:d=0.10,equalizer=f=3200:t=q:w=1:g=-3",
    "speaker": "highpass=f=320,lowpass=f=4800,equalizer=f=1500:t=q:w=1:g=4,chorus=0.8:0.9:11:0.25:0.3:1.6",
    "phone": "highpass=f=420,lowpass=f=3200,equalizer=f=1800:t=q:w=1:g=5",
    "think": "aecho=0.85:0.55:38|61:0.22|0.13,lowpass=f=7500",
}


class Garbled(Exception):
    """No clear take of a line: the storyboard needs other words."""


def role(account: str, who: str) -> tuple:
    return VOICES[account].get(who) or VOICES[account]["vat"]


# ---------- the text ----------

def syllables(text: str) -> float:
    n = 0.0
    for w in re.findall(r"\d+|%|[^\W\d_]+", text):
        n += {1: 1, 2: 2.5, 3: 4}.get(len(w), 5) if w.isdigit() else 2 if w == "%" else 1
    return max(n, 1)


def spoken(say: dict) -> str:
    """What the voice reads: `read` when the screen shows something a voice cannot say, without quotes, with an ending."""
    text = re.sub(r"[“”\"'()]", "", say.get("read") or say["text"]).replace("…", "...").strip()
    return text if re.search(r"[.!?]$", text) else text + "."


def estimate(account: str, say: dict) -> dict:
    rate = role(account, say["who"])[2] * HOW.get(say.get("how"), (1,))[0]
    text = say.get("read") or say["text"]
    dur = syllables(text) / rate + 0.16 * len(re.findall(r"[,.!?…:]\s", text)) + 0.12
    n = len(say["text"].split())
    return {"dur": dur, "words": [(dur * k / n, dur * (k + 1) / n) for k in range(n)],
            "env": [((0.75, 0.2) if k % 5 in (1, 2) else (0.35, -0.2) if k % 5 != 4 else (0.0, 0.0)) for k in range(int(dur * FPS))]}


# ---------- hearing it back ----------

NUMBERS = set("không một hai ba bốn năm sáu bảy tám chín mười mươi mốt tư lăm linh lẻ trăm nghìn ngàn triệu".split())


def _fold(text: str) -> str:
    """Letters without tone marks, with the consonants Southern speech merges."""
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d")) if not unicodedata.combining(c))
    for a, b in (("kh", "h"), ("gi", "d"), ("v", "d"), ("tr", "ch"), ("s", "x"), ("r", "d"), ("ngh", "ng"), ("gh", "g"), ("qu", "w"), ("hw", "w")):
        text = text.replace(a, b)
    return re.sub(r"(n|ng|nh|m)\b", "n", re.sub(r"(t|c|ch|p)\b", "t", text))


SAME = {"tui": "tôi", "ổng": "ông", "bả": "bà", "thiệt": "thật", "hông": "không", "hổng": "không", "nhiêu": "bao nhiêu", "ảnh": "anh", "chỉ": "chị",
        "hả": "à", "ha": "à", "á": "à", "ừa": "ừ", "bịnh": "bệnh", "vầy": "vậy", "dìa": "về", "mầy": "mày"}  # the recogniser writes Southern words the Northern way


def _letters(text: str, fold: bool) -> str:
    text = unicodedata.normalize("NFC", text.lower().replace("%", " phần trăm "))
    text = re.sub(r"phần ch[âấ]m", "phần trăm", text)  # Southern "trăm", as the recogniser often spells it
    text = re.sub(r"\w+", lambda m: SAME.get(m[0], m[0]), text)
    text = " ".join(w for w in re.findall(r"\w+", text) if not w.isdigit() and w not in NUMBERS - {"không"})
    return (_fold(text) if fold else text).replace(" ", "")


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(row[j] + 1, nxt[j - 1] + 1, row[j - 1] + (x != y)))
        row = nxt
    return row[-1]


def cer(expected: str, heard: str) -> float:
    """Letter error rate. The small recogniser mishears tones in lines of a few words, so short lines are compared
    without tone marks; slurred, missing or invented words still show."""
    short = len(expected.split()) <= 5
    a, b = _letters(expected, short), _letters(heard, short)
    return _distance(a, b) / max(1, len(a))


def align(script: list[str], heard: list, seconds: float) -> list[tuple]:
    """Time every script word from the recogniser's words: matching words take the heard times, words between two matches
    share the time between them."""
    a, b = [_fold(w) for w in script], [_fold(w[0]) for w in heard]
    a, b = [re.sub(r"\W", "", w) for w in a], [re.sub(r"\W", "", w) for w in b]
    pairs = {i: i for i in range(len(a))} if len(a) == len(b) else {
        m.a + k: m.b + k for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks() for k in range(m.size)}
    times = [(heard[pairs[i]][1], heard[pairs[i]][2]) if i in pairs else None for i in range(len(a))]
    i = 0
    while i < len(times):
        if times[i]:
            i += 1
            continue
        j = i
        while j < len(times) and not times[j]:
            j += 1
        lo, hi = times[i - 1][1] if i else 0.0, times[j][0] if j < len(times) else seconds
        step = max(0.0, hi - lo) / (j - i)
        times[i:j] = [(lo + k * step, lo + (k + 1) * step) for k in range(j - i)]
        i = j
    out, last = [], 0.0
    for start, end in times:  # never backwards, never past the clip
        start = min(max(start, last), seconds)
        out.append((start, min(max(end, start), seconds)))
        last = start
    return out


# ---------- the worker ----------

class Worker:
    """voice_worker.py, kept open so the models load once per run."""

    def __init__(self):
        root = config.root()
        exe = root / ".venv-voice" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not exe.exists() or not (root / "model-cache/whisper-small/model.bin").exists():
            raise SystemExit("the voices are not installed: run scripts/setup-linux.sh")
        self.log = open(root / "model-cache/voice.log", "w")
        self.proc = subprocess.Popen([str(exe), str(Path(__file__).with_name("voice_worker.py"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self.log, text=True, encoding="utf-8", env={**os.environ, "META_MODELS": str(root / "model-cache")})
        atexit.register(self.close)

    def __call__(self, **job) -> dict:
        try:
            self.proc.stdin.write(json.dumps(job, ensure_ascii=False) + "\n")
            self.proc.stdin.flush()
            reply = json.loads(self.proc.stdout.readline())
        except (OSError, ValueError):
            raise SystemExit("the voice worker stopped; model-cache/voice.log says why") from None
        if not reply["ok"]:
            raise SystemExit(f"voice failed: {reply['error']}")
        return reply

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()


_worker = None


def worker() -> Worker:
    global _worker
    if _worker is None or _worker.proc.poll() is not None:
        _worker = Worker()
    return _worker


# ---------- samples ----------

def load(path) -> "np.ndarray":
    import numpy as np
    with wave.open(str(path), "rb") as f:
        x = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768
        return x.reshape(-1, f.getnchannels()).mean(axis=1) if f.getnchannels() > 1 else x


def store(path, x) -> None:
    """Mono (n,) or stereo (n, 2) floats to 16-bit WAV."""
    import numpy as np
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1 if x.ndim == 1 else 2)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def speech_span(x) -> tuple[float, float]:
    """First and last moment of sound, in seconds."""
    import numpy as np
    step = RATE // 100
    level = np.sqrt(np.mean(x[:len(x) // step * step].reshape(-1, step) ** 2, axis=1) + 1e-12)
    loud = np.flatnonzero(level > level.max() * 0.035)
    return (loud[0] / 100, (loud[-1] + 1) / 100) if len(loud) else (0.0, len(x) / RATE)


def mouth(x) -> list[tuple]:
    """How open (from loudness) and how wide (from brightness: "i, ê" wide, "u, ô" round) the mouth is, per picture."""
    import numpy as np
    step = RATE // FPS
    n = max(1, -(-len(x) // step))
    f = np.pad(x, (0, n * step - len(x))).reshape(n, step)
    level = np.sqrt(np.mean(f ** 2, axis=1))
    level = level / max(1e-6, np.percentile(level, 92))
    spec = np.abs(np.fft.rfft(f * np.hanning(step), axis=1))
    hz = np.fft.rfftfreq(step, 1 / RATE)
    band = (hz > 200) & (hz < 4000)
    bright = (spec[:, band] * hz[band]).sum(axis=1) / (spec[:, band].sum(axis=1) + 1e-9)
    mid = np.median(bright[level > 0.2]) if (level > 0.2).any() else 1000.0
    return [(round(float(min(1.0, a ** 0.8)), 2) if a > 0.14 else 0.0, round(float(max(-1.0, min(1.0, (b - mid) / 450))), 2)) for a, b in zip(level, bright)]


# ---------- recording ----------

def record(says: list[dict], account: str) -> list[dict]:
    """One finished recording per line, cached on disk, so a new render records only the lines that changed."""
    return [_take(s, account) for s in says]


def forget(take: dict) -> None:
    """Throw a recording away: the next render records the line again."""
    Path(take["wav"]).unlink(missing_ok=True)
    Path(take["wav"]).with_suffix(".json").unlink(missing_ok=True)


def _take(say: dict, account: str) -> dict:
    preset, semis, rate, colour, _ = role(account, say["who"])
    pace, gain, tint = HOW.get(say.get("how"), (1.0, 0.0, ""))
    text = spoken(say)
    chain = [c for c in (colour, tint, "think" if say.get("think") else "") if c]
    key = hashlib.sha1(json.dumps([5, text, say["text"], preset, semis, rate, pace, gain, chain], ensure_ascii=False).encode()).hexdigest()[:20]
    folder = config.root() / "model-cache/lines"
    folder.mkdir(parents=True, exist_ok=True)
    wav, meta = folder / f"{key}.wav", folder / f"{key}.json"
    if wav.exists() and meta.exists():
        return {**json.loads(meta.read_text(encoding="utf-8")), "wav": str(wav)}
    def finish(x, a, b):
        """The raw take at this character's pitch, pace and colour."""
        tempo = max(SLOWEST, min(1.45, rate * pace * max(0.2, b - a) / syllables(text)))
        raw, done = folder / f"{key}.raw.wav", folder / f"{key}.fx.wav"
        store(raw, x[max(0, int((a - 0.03) * RATE)):int((b + 0.06) * RATE)])
        af = [f"rubberband=tempo={tempo:.4f}:pitch={2 ** (semis / 12):.5f}:pitchq=quality:transients=smooth"] + [COLOUR[c] for c in chain] + ["highpass=f=70"]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", ",".join(af), "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(done)], check=True)
        y = _level(load(done), gain)
        raw.unlink()
        done.unlink()
        return y, tempo
    best = _best_take(text, preset, folder / key, finish)
    if best["cer"] > MAX_CER:
        raise Garbled(f"garbled voice: {say['who']} should say {text!r}, the clearest of {best['takes']} takes sounds like {best['heard']!r}. "
                         "Reword the line: at least three syllables, everyday words, no foreign words")
    y, tempo = best["samples"], best["tempo"]
    store(wav, y)
    read = align(text.split(), best["words"], len(y) / RATE)
    shown = say["text"].split()  # when the screen says something else than the voice, spread the words over the same time
    words = read if len(shown) == len(read) else [(read[min(len(read) - 1, k * len(read) // len(shown))][0], read[min(len(read) - 1, k * len(read) // len(shown))][1])
                                                  for k in range(len(shown))]
    take = {"who": say["who"], "text": text, "heard": best["heard"], "cer": round(best["cer"], 3), "takes": best["takes"], "tempo": round(tempo, 2),
            "rate": round(syllables(text) / (len(y) / RATE), 2), "dur": round(len(y) / RATE, 3), "words": [(round(s, 3), round(e, 3)) for s, e in words], "env": mouth(y)}
    meta.write_text(json.dumps(take, ensure_ascii=False), encoding="utf-8")
    return {**take, "wav": str(wav)}


def _best_take(text, preset, stem, finish) -> dict:
    """Every take is heard the way it will be used, pitch and colour included: a clear raw take can blur on the way."""
    import numpy as np
    raw, heard_wav, best = stem.with_suffix(".say.wav"), stem.with_suffix(".hear.wav"), None
    for n in range(1, TAKES + 1):
        worker()(say=text, voice=preset, out=str(raw))
        x = load(raw)
        a, b = speech_span(x)
        y, tempo = finish(x, a, b)
        store(heard_wav, np.concatenate([np.zeros(RATE // 2, np.float32), y, np.zeros(RATE // 2, np.float32)]))  # it mishears clips without air
        r = worker()(hear=str(heard_wav))
        pace = syllables(text) / max(0.05, b - a)
        score = cer(text, r["text"]) + (0.5 if not 1.1 < pace < 8 else 0)  # far too fast or slow: words swallowed or babble added
        if best is None or score < best["cer"]:
            best = {"cer": score, "heard": r["text"], "words": [[w, max(0.0, s - 0.5), max(0.0, e - 0.5)] for w, s, e in r["words"]], "samples": y, "tempo": tempo}
        best["takes"] = n
        if best["cer"] <= CLEAR:
            break
    raw.unlink(missing_ok=True)
    heard_wav.unlink(missing_ok=True)
    return best


def _level(x, gain_db):
    """Every line at the same loudness, then as loud or soft as directed; soft peaks, no clicks at the ends."""
    import numpy as np
    step = RATE // 50
    blocks = np.sqrt(np.mean(x[:len(x) // step * step].reshape(-1, step) ** 2, axis=1) + 1e-12)
    voiced = blocks[blocks > blocks.max() * 0.15]
    x = x * (10 ** ((-19 + gain_db) / 20) / np.sqrt(np.mean(voiced ** 2)))
    x = np.tanh(x * 1.15) / 1.15
    n = RATE // 200
    x[:n] *= np.linspace(0, 1, n)
    x[-n * 4:] *= np.linspace(1, 0, n * 4)
    return x
