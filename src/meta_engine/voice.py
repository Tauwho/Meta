"""The voices: who sounds like what, recording a line, checking it, and timing its words and the mouth.

VoxCPM2 speaks on this machine (Apache-2.0). Every character's voice was invented from a written description: nobody is
cloned. The first clip of a voice is kept in model-cache/voices and read by the model before every line, so a character
sounds the same in every video. It samples, so one take can be slurred and the next one clean: a line gets several takes,
each heard by a speech recogniser, and the clearest one in the character's own pitch is kept. numpy is imported where it is
needed: the cloud publisher has none.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import math
import os
import random
import re
import subprocess
import unicodedata
import wave
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

from . import config

RATE = 48000
LEAST, TAKES = 3, 6  # takes of one line: at least, at most
CLEAR = 0.09      # letter error rate at which a take is good enough to stop: one letter in a short line
FASTEST = 1.25    # speeding a take up further than this sounds processed; nothing is ever slowed down
MAX_CER = 0.30    # above this the best take is still garbled: refuse the line
FPS = 24          # mouth shapes per second


class Voice(NamedTuple):
    look: str         # what the model was told to invent; ACCENT is added
    seed: int         # which of its inventions was chosen
    hz: int           # the pitch of that clip: a take that lands far from it is somebody else
    semis: float      # moved up or down afterwards, voice and body size together
    pace: float       # syllables a second; a slower take is sped up, at most FASTEST times
    feel: str


ACCENT = ", Southern Vietnamese accent from Saigon"
# Spoken by every new voice. Its only possible hiss is d/gi, which the South says like y and the North like z: that is how
# the accent of a candidate is measured.
FIRST_WORDS = "dạ, giờ dì dọn dẹp dùm con nha, bà ngoại dặn con dậy đi làm nè, mà con lười quá."

# Changing a description or a seed gives that character another voice in every new video (and needs a new clip: `clip`).
VOICES = {
    "A": {
        "goy": Voice("A young Vietnamese woman with a warm, cheeky, slightly whiny voice, comedy cartoon acting, talking fast", 3, 246, 0, 4.5, "the host: warm, cheeky, a bit put out"),
        "meo": Voice("A middle-aged man with a very low, gravelly, lazy, deadpan voice, sarcastic cartoon cat", 4, 124, -2, 3.6, "low, flat, in no hurry: a cat who has seen everything"),
        "vit": Voice("A small high-pitched nasal cartoon duck voice, naive and overexcited, talking fast", 4, 262, 3, 4.5, "a small, nasal, trusting duck"),
        "me": Voice("A Vietnamese mother in her late forties, brisk, bossy, a bit annoyed but loving, talking fast", 5, 250, -2, 4.5, "quick and brisk: mum with ten things to do"),
        "ngoai": Voice("An old Vietnamese grandmother, about eighty, thin shaky raspy voice, sweet and insistent", 7, 179, 0, 3.6, "thin, sweet, never gives up: grandma"),
        "vat": Voice("A grumpy old man with a thin, dry, nasal voice, a talking kitchen object that is tired of everything", 3, 143, 0, 3.7, "dry and tired of everything: any thing that talks"),
    },
    "B": {
        "tam": Voice("A young Vietnamese man in his twenties, soft, polite, tired and anxious, natural conversation", 4, 123, 0, 4.5, "the host: polite, tired, dying inside"),
        "sep": Voice("A man in his fifties with a deep, resonant, pompous boss voice, unhurried", 4, 123, -3, 3.8, "deep and in no hurry: the boss, the teacher"),
        "ban": Voice("A cheerful Vietnamese schoolgirl-like young woman, bright, clear, chatty, talking fast", 6, 264, 0, 4.5, "bright and quick: a colleague or classmate"),
        "nao": Voice("A tiny squeaky know-it-all cartoon character voice, smug and quick", 3, 222, 3, 4.5, "small and smug: his own brain"),
        "pin": Voice("A tiny, weak, exhausted high-pitched voice, out of breath, almost falling asleep", 2, 257, 3, 3.6, "tiny and out of breath: a battery at 2%"),
        "sac": Voice("A confident male salesman in his thirties, loud, clear, proud, a bit cheesy", 2, 199, -3, 4.5, "a salesman: clear, proud, a little too loud"),
        "lap": Voice("A calm, dry, sarcastic adult woman, flat and cool, like an office assistant", 4, 220, -1, 4.5, "cool and sarcastic, through a small loudspeaker"),
        "phe": Voice("A hyperactive young woman who drank too much coffee, excited, breathless, talking very fast", 1, 285, 0, 4.9, "the fastest talker: a coffee that believes in itself"),
        "ghe": Voice("A heavy old man with a deep, creaky, groaning voice, slow and suffering", 1, 122, -4, 3.5, "heavy, creaky, slow"),
        "vat": Voice("An old woman with a hoarse, bored, complaining voice, a talking household object", 5, 179, 0, 3.7, "hoarse and bored: any other thing that talks"),
    },
}
HOW = {  # per line: pace, level (dB), colour, and what the actor is told when the storyboard has no `act`
    "fast": (1.16, 0, "", "speaking fast"), "slow": (0.76, 0, "", "slow and deliberate"), "loud": (1.02, 3.0, "", "shouting"),
    "soft": (0.92, -3.5, "", "quiet, almost whispering"), "phone": (1.0, 0, "phone", ""),
}
COLOUR = {
    "phone": "highpass=f=420,lowpass=f=3200,equalizer=f=1800:t=q:w=1:g=5",
    "speaker": "highpass=f=320,lowpass=f=4800,equalizer=f=1500:t=q:w=1:g=4,chorus=0.8:0.9:11:0.25:0.3:1.6",
    "think": "aecho=0.85:0.55:38|61:0.22|0.13,lowpass=f=7500",
}
SPEAKER = {("B", "lap")}  # heard through a small loudspeaker


class Garbled(Exception):
    """No clear take of a line: the storyboard needs other words."""


def role(account: str, who: str) -> Voice:
    return VOICES[account].get(who) or VOICES[account]["vat"]


def acting(say: dict) -> str:
    """What the actor is told about this line."""
    return re.sub(r"[()\n]", " ", say.get("act") or HOW.get(say.get("how"), ("", 0, "", ""))[3]).strip()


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
    rate = 1.13 * role(account, say["who"]).pace * HOW.get(say.get("how"), (1,))[0]  # `pace` is the slowest allowed; 30 real lines were this much faster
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
        if not exe.exists() or not all((root / "model-cache" / f).exists() for f in ("whisper-small/model.bin", "voxcpm2/small.pt")):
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


def clip(account: str, who: str) -> Path:
    """The reference clip of a character's voice. Made once from its description: the same model, seed and machine give the
    same voice again, but keep the file, because another version of the model may not."""
    v = role(account, who)
    path = config.root() / "model-cache/voices" / f"{hashlib.sha1(json.dumps([v.look, v.seed]).encode()).hexdigest()[:12]}.wav"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".new.wav")
        worker()(say=FIRST_WORDS, style=v.look + ACCENT, seed=v.seed, steps=10, out=str(tmp))
        tmp.replace(path)
    return path


def saved(say: dict, account: str) -> Path:
    """Where the finished recording of a line lives; anything that changes its sound changes the name."""
    v, how = role(account, say["who"]), say.get("how")
    key = [6, spoken(say), say["text"], v.look, v.seed, v.semis, v.pace, HOW.get(how, ())[:3], acting(say), _colours(say, account)]
    return config.root() / "model-cache/lines" / f"{hashlib.sha1(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:20]}.wav"


def _colours(say, account):
    return [c for c in ("speaker" if (account, say["who"]) in SPEAKER else "", HOW.get(say.get("how"), ("", 0, ""))[2], "think" if say.get("think") else "") if c]


def _take(say: dict, account: str) -> dict:
    wav = saved(say, account)
    meta = wav.with_suffix(".json")
    if wav.exists() and meta.exists():
        return {**json.loads(meta.read_text(encoding="utf-8")), "wav": str(wav)}
    wav.parent.mkdir(parents=True, exist_ok=True)
    text, best = spoken(say), _best_take(say, account, wav)
    if best["cer"] > MAX_CER:
        raise Garbled(f"garbled voice: {say['who']} should say {text!r}, the clearest of {best['takes']} takes sounds like {best['heard']!r}. "
                      "Reword the line: at least three syllables, everyday words, no foreign words")
    y = best["samples"]
    store(wav, y)
    read = align(text.split(), best["words"], len(y) / RATE)
    shown = say["text"].split()  # when the screen says something else than the voice, spread the words over the same time
    words = read if len(shown) == len(read) else [(read[min(len(read) - 1, k * len(read) // len(shown))][0], read[min(len(read) - 1, k * len(read) // len(shown))][1])
                                                  for k in range(len(shown))]
    take = {"who": say["who"], "text": text, "heard": best["heard"], "cer": round(best["cer"], 3), "takes": best["takes"], "tempo": round(best["tempo"], 2),
            "rate": round(syllables(text) / (len(y) / RATE), 2), "dur": round(len(y) / RATE, 3), "words": [(round(s, 3), round(e, 3)) for s, e in words], "env": mouth(y)}
    meta.write_text(json.dumps(take, ensure_ascii=False), encoding="utf-8")
    return {**take, "wav": str(wav)}


def _best_take(say, account, wav) -> dict:
    """Every take is heard the way it will be used, pitch and colour included: a clear raw take can blur on the way."""
    import numpy as np
    v, text = role(account, say["who"]), spoken(say)
    pace, gain = HOW.get(say.get("how"), (1.0, 0.0))[:2]
    filters = [COLOUR[c] for c in _colours(say, account)] + ["highpass=f=70"]
    raw, done, heard_wav, best = wav.with_suffix(".say.wav"), wav.with_suffix(".fx.wav"), wav.with_suffix(".hear.wav"), None
    for n in range(1, TAKES + 1):
        worker()(say=text, voice=str(clip(account, say["who"])), style=acting(say), seed=random.randrange(2 ** 31), out=str(raw))
        x = load(raw)
        a, b = speech_span(x)
        natural = syllables(text) / max(0.05, b - a)
        tempo = max(1.0, min(FASTEST, v.pace * pace / natural))
        x = x[max(0, int((a - 0.03) * RATE)):int((b + 0.06) * RATE)]
        store(raw, x)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", ",".join(
            [f"rubberband=tempo={tempo:.4f}:pitch={2 ** (v.semis / 12):.5f}:pitchq=quality:transients=smooth"] + filters),
            "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(done)], check=True)
        y = _level(load(done), gain)
        store(heard_wav, np.concatenate([np.zeros(RATE // 2, np.float32), y, np.zeros(RATE // 2, np.float32)]))  # it mishears clips without air
        r = worker()(hear=str(heard_wav))
        cer_ = cer(text, r["text"]) + (0.5 if not 1.5 < natural < 8.5 else 0)  # far too fast or slow: words swallowed or babble added
        hz = pitch(x)
        away = abs(12 * math.log2(hz / v.hz)) if hz else 6.0
        score = cer_ + 0.02 * max(0.0, away - 2)
        clearest = min(cer_, best["clearest"]) if best else cer_
        if best is None or score < best["score"]:
            best = {"cer": cer_, "score": score, "heard": r["text"], "words": [[w, max(0.0, s - 0.5), max(0.0, e - 0.5)] for w, s, e in r["words"]], "samples": y, "tempo": tempo}
        best.update(takes=n, clearest=clearest)
        if n >= LEAST and clearest <= CLEAR:
            break
    for f in (raw, done, heard_wav):
        f.unlink(missing_ok=True)
    return best


def pitch(x) -> float:
    """The middle pitch of a clip in Hz, 0 when nothing in it has one."""
    import numpy as np
    y = x[::6] - x.mean()
    hz, n, found = RATE // 6, 400, []
    loud = np.sqrt((y ** 2).mean()) * 0.5
    for i in range(0, len(y) - n * 2, 160):
        s = y[i:i + n * 2]
        if np.sqrt((s ** 2).mean()) < loud:
            continue
        c = np.correlate(s, s, "full")[len(s) - 1:]
        lag = hz // 500 + int(c[hz // 500:hz // 65].argmax())
        if c[lag] > 0.5 * c[0]:
            found.append(hz / lag)
    return float(np.median(found)) if found else 0.0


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
