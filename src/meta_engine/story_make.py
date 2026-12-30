"""Makes a story (story.py) into a 1080x1920 MP4 on this machine: narrator, characters, film, sound, captions, checks.

Everything lands in model-cache/stories/<hash of the storyboard>/, so a render that was cut off goes on where it stopped.
Blender is model-cache/blender/app/blender (scripts/setup-linux.sh); the voice belongs to the TikTok engine next door.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

from . import config, draw, props, quality, sound, story, voice

FPS, STEP = story.FPS, story.STEP
CW, CH, K = 720, 800, 1.7     # a character's canvas: 400 units a metre, K pixels a unit
UNDER = 60                    # units of canvas below the feet
HAND = (84, 78, 100)
ENGINE = 1                    # raise it when old pictures must not be used again
draw.ARMS.update(call=((-122, -92), (176, -312)), eat=((-70, -196), (96, -262)), palm=((-122, -92), (186, -250)), over=((-122, -92), (112, -300)))


class NoTime(Exception):
    """The run's time is up; what exists stays for the next run."""


def settings() -> dict:
    return {"minutes": 170, "samples": 16, "tiktok": "../TikTok", "blender": "model-cache/blender/app/blender", **(config.settings().get("stories") or {})}


def home(v: dict, account: str) -> Path:
    key = json.dumps([ENGINE, account, v], ensure_ascii=False, sort_keys=True)
    d = config.root() / "model-cache/stories" / hashlib.sha256(key.encode()).hexdigest()[:16]
    d.mkdir(parents=True, exist_ok=True)
    return d


def fits(v: dict, account: str, until: float) -> bool:
    """Is there time to finish this story, or at least to go on with one that is half filmed?"""
    left = (until - time.time()) / 60
    return left > cost(v) or left > 15 and any((home(v, account) / "frames").glob("0*.png"))


def cost(v: dict) -> float:
    """Minutes a story takes from nothing: about 55 seconds of film time for each second (measured 30 Dec 2026), plus the voice."""
    return 5 + story.seconds(v) * 55 / 60


# ---------- voice ----------

def record(v: dict, account: str, d: Path) -> list[dict]:
    """Every sentence as {text, words, dur, cer, heard, wav}, cut to its first and last word."""
    import numpy as np
    s, tiktok = settings(), (config.root() / settings()["tiktok"]).resolve()
    who = config.settings()["accounts"][account]["narrator"]
    job = {"tiktok": str(tiktok), "voice": who["voice"], "tempo": who["tempo"], "lines": [x["text"] for x in story.sentences(v)], "folder": str(d / "lines")}
    (d / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
    py = tiktok / ".venv-studio/bin/python"
    if not py.exists():
        raise SystemExit(f"voice failed: the narrator belongs to the TikTok engine and {py} is missing")
    r = subprocess.run([str(py), str(Path(__file__).with_name("story_voice.py")), str(d / "job.json")], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(f"voice failed: {r.stderr[-600:]}")
    made = json.loads((d / "lines/takes.json").read_text(encoding="utf-8"))
    out = []
    for i, t in enumerate(made["takes"]):
        x, ws = voice.load(d / f"lines/{i:02d}.wav"), t["words"]
        a, b = max(0.0, ws[0]["start"] - 0.04), min(len(x) / voice.RATE, ws[-1]["end"] + 0.12)
        wav = d / f"lines/cut{i:02d}.wav"
        voice.store(wav, np.asarray(x[int(a * voice.RATE):int(b * voice.RATE)]))
        out.append({**t, "words": [{**w, "start": w["start"] - a, "end": w["end"] - a} for w in ws], "dur": b - a, "wav": str(wav)})
    return out


def _speech(p, takes):
    import numpy as np
    x = np.zeros(int(p["seconds"] * sound.RATE) + 1)
    for l, t in zip(p["lines"], takes):
        y = np.asarray(voice.load(t["wav"]), dtype=float)
        k = int(l["start"] * sound.RATE)
        x[k:k + len(y)] += y[:len(x) - k]
    return x


def _mouths(p, takes):
    """How far a speaking mouth is open, for every drawn picture."""
    import numpy as np
    n = math.ceil(p["seconds"] * FPS / STEP) + 1
    if not takes:
        return [0.6 if any(l["start"] < k * STEP / FPS < l["end"] for l in p["lines"]) else 0.0 for k in range(n)]
    x, h = _speech(p, takes), sound.RATE * STEP // FPS
    v = np.array([np.sqrt((x[i * h:(i + 1) * h] ** 2).mean()) if (i + 1) * h <= len(x) else 0 for i in range(n)])
    return np.clip(v / np.percentile(v[v > 0.005], 88), 0, 1.1).tolist()


# ---------- flat pictures ----------

def _speaker(p, t):
    """Whose words we hear at t: the quoted character, or the account's own."""
    for l in p["lines"]:
        if l["start"] - 0.05 <= t <= l["end"]:
            w = next((w for w in reversed(l["words"]) if w["start"] <= t + 0.05), l["words"][0])
            return w["quote"] or story.HOST[p["account"]]
    return ""


def _character(job):
    path, p, s, a, n, op = job
    if Path(path).exists():
        return
    from PIL import Image
    t, T = n / FPS - s["start"], n / FPS
    say = op if _speaker(p, T) == a["who"] and a["mood"] != "sleep" else 0.0
    say = 0.0 if say < 0.14 else say
    dy = rot = 0.0
    sx = sy = 1.0
    mv, tilt = a["move"], 0.04 * say * math.sin(T * 6)
    if mv == "hop":
        dy = 9 * abs(math.sin(t * 5.5))
    elif mv == "jump":
        k = 0.13 * math.exp(-7 * t) * math.cos(16 * t)
        dy, sx, sy = 46 * math.sin(math.pi * min(1, t / 0.3)), 1 - k, 1 + k
    elif mv == "shake":
        rot = 0.014 * math.sin(t * 45)
    elif mv == "nod":
        tilt += 0.07 * math.sin(t * 7)
    elif mv == "lean":
        rot = 0.07 * draw.ease(t / 0.8)
    if a["pose"] == "eat":
        q = (t % 0.62) / 0.62
        say, dy = 0.95 * max(0, math.sin(q * math.pi * 2)), 7 * math.sin(q * math.pi * 2)
    im = Image.new("RGBA", (int(CW * K) * 2, int(CH * K) * 2), (0, 0, 0, 0))
    pen = draw.Pen(im, seed=(n // 4) % 3 + 7, m=(K, 0, 0, K, CW / 2 * K, (CH - UNDER) * K))
    br = 0.008 * math.sin(T * 4)
    pen.push(0, -dy, sx * (1 - br), sy * (1 + br), rot)
    over = a["holds"] == "du" and a["holds_state"] == "mo"     # an open umbrella is held over the head
    draw.figure(pen, a["who"], {"mood": a["mood"], "pose": "over" if over else a["pose"], "t": t + 1, "mouth": (say, 0), "look": story.LOOKS[a["look"]], "blink": (T + 0.7) % 2.7 < 0.11,
                                "walking": mv == "walk_in" and t < 0.75, "pace": 14, "belly": 0, "bag": None, "tilt": tilt, "hx": 0, "hy": -8 * say, "hs": -0.02 * say})
    hand = HAND if a["who"] == "goy" else draw.SKIN if a["who"] not in ("vit", "meo") else draw.ROLE_COLOURS[a["who"]]
    held = {"state": a["holds_state"], "text": a["holds_text"], "t": t}
    if a["pose"] == "call":
        pen.push(176, -262, 0.40, 0.40, 0.16)
        props.draw(pen, "dienthoai", {"state": "", "text": "", "t": t})
        pen.pop()
        pen.blob(180, -306, 21, 20, hand, 8)
    elif a["pose"] == "eat":
        pen.push(0, -176, 0.72, 0.72)
        props.draw(pen, "chen", {"state": "day", "text": "", "t": t})
        pen.pop()
        for x, y in ((-72, -206), (100, -268)):
            pen.blob(x, y, 21, 20, hand, 8)
    elif over:
        pen.push(104, -262, 0.84, 0.84, -0.05)
        props.draw(pen, "du", {**held, "state": "mo"})
        pen.pop()
        pen.blob(112, -300, 21, 20, hand, 8)
    elif a["holds"]:
        x, y = draw.ARMS[a["pose"]][1] if a["pose"] in ("up", "wave", "point", "palm", "reach", "talk") else (0, -140)
        k = min(0.62, 190 / max(props.PROPS[a["holds"]][1:3]))
        pen.push(x, y + 10, k, k)
        props.draw(pen, a["holds"], {**held, "state": held["state"] or props.states(a["holds"])[0]})
        pen.pop()
        for hx in ((-58, 58) if x == 0 else (x,)):
            pen.blob(hx, y + 4, 21, 20, hand, 8)
    pen.pop()
    im = im.resize((int(CW * K), int(CH * K)), Image.Resampling.LANCZOS)
    tmp = Path(path).with_suffix(".part.png")
    im.save(tmp, compress_level=1)
    tmp.replace(path)


def _thing(p, path):
    """A thing's drawing with some room around it. Returns its size in metres and what lies below its foot."""
    from PIL import Image
    w, h = props.PROPS[p["what"]][1:3]
    cw, ch, k = w * 1.5, h * 1.45, 2.4
    im = Image.new("RGBA", (int(cw * k) * 2, int(ch * k) * 2), (0, 0, 0, 0))
    pen = draw.Pen(im, 5, m=(k, 0, 0, k, cw / 2 * k, h * 1.2 * k))
    props.draw(pen, p["what"], {"state": p["state"] or props.states(p["what"])[0], "text": p["text"], "t": 0.4})
    im.resize((int(cw * k), int(ch * k)), Image.Resampling.LANCZOS).save(path)
    m = p["size"] / 400
    return cw * m, ch * m, h * 0.25 * m


def _note(text, path):
    from PIL import Image
    im = Image.new("RGBA", (1600, 1600), (255, 248, 222, 255))
    pen = draw.Pen(im, 5, m=(1, 0, 0, 1, 400, 400))
    for y in range(-300, 400, 80):
        pen.line([(-380, y), (380, y)], 2, (190, 205, 225), 0)
    words, rows = text.split(), [""]
    for w in words:
        if len(rows[-1]) + len(w) > 10 and rows[-1]:
            rows.append("")
        rows[-1] = (rows[-1] + " " + w).strip()
    size_ = int(min(150, 1300 / max(5, max(map(len, rows))), 560 / len(rows)))
    for i, r in enumerate(rows):
        pen.text(0, (i - (len(rows) - 1) / 2) * size_ * 1.15 - 40, r, size_, (60, 60, 130))
    pen.shape([(0, 340), (-46, 296), (-34, 262), (0, 280), (34, 262), (46, 296)], (226, 72, 84), 4)
    im.resize((800, 800), Image.Resampling.LANCZOS).rotate(180).save(path)


def paint(p: dict, d: Path, takes=None, only=None) -> None:
    """Draw every character picture and thing into d/art, and write d/plan.json for Blender."""
    from multiprocessing import get_context
    art, mouth, jobs = d / "art", _mouths(p, takes), []
    shutil.rmtree(art, ignore_errors=True)
    art.mkdir()
    for s in p["shots"]:
        for a in s["actors"]:
            a["img"] = f"art/{a['who']}{s['id']:02d}_%05d.png"
            f0, f1 = round(s["start"] * FPS), round(s["end"] * FPS)
            pictures = [int(f0 + (f1 - f0) * only) // STEP * STEP, f0 // STEP * STEP] if only else range(f0 // STEP * STEP, f1 + 1, STEP)
            jobs += [(str(d / (a["img"] % n)), p, {"start": s["start"]}, a, n, mouth[min(len(mouth) - 1, n // STEP)]) for n in pictures]
        for i, x in enumerate(s["props"]):
            if x["what"] not in story.SOLID:
                x["img"] = f"art/thing{s['id']:02d}_{i}.png"
                x["iw"], x["ih"], x["base"] = _thing(x, d / x["img"])
            elif x["what"] == "noicom" and x["state"] == "mo" and x["text"]:
                x["img"] = f"art/note{s['id']:02d}_{i}.png"
                _note(x["text"], d / x["img"])
    with get_context("fork").Pool(max(1, (os.cpu_count() or 2) - 2)) as pool:
        pool.map(_character, jobs, 8)
    (d / "plan.json").write_text(json.dumps({**p, "fps": FPS, "step": STEP, "samples": settings()["samples"]}, ensure_ascii=False), encoding="utf-8")


def film(d: Path, out: Path, stills=False, until: float | None = None) -> None:
    app = config.root() / settings()["blender"]
    if not app.exists():
        raise SystemExit(f"Blender is missing at {app}; run scripts/setup-linux.sh")
    cmd = [str(app), "-b", "--factory-startup", "--python-exit-code", "3", "--python", str(Path(__file__).with_name("story_scene.py")), "--", str(d / "plan.json"), str(out), *(["stills"] if stills else [])]
    if shutil.which("systemd-inhibit") and not stills:
        cmd = ["systemd-inhibit", "--what=sleep:idle", "--why=rendering a cartoon", *cmd]
    with open(d / "blender.log", "ab") as log:
        run = subprocess.Popen(["nice", "-n", "5", *cmd], stdout=log, stderr=log, start_new_session=True)
        try:
            code = run.wait(timeout=max(1, until - time.time()) if until else None)
        except subprocess.TimeoutExpired:
            raise NoTime from None
        finally:  # Blender is a grandchild (systemd-inhibit): stop the whole group, or it goes on filming alone
            if run.poll() is None:
                os.killpg(run.pid, signal.SIGKILL)
                run.wait()
    if code:
        raise SystemExit(f"Blender failed ({code}); see {d / 'blender.log'}")


# ---------- sound ----------

MOVE_SFX = {"pop": ("pop", 0.02), "fly": ("pop", 0.0), "fall": ("thud", 0.45), "shake": ("creak", 0.05), "rise": ("rise", 0.05)}
ACTOR_SFX = {"jump": ("boing", 0.0), "walk_in": ("steps", 0.05)}


def effects(p: dict) -> list[tuple]:
    out = []
    for s in p["shots"]:
        out += [(s["start"] + 0.10 * n + MOVE_SFX[x["move"]][1], MOVE_SFX[x["move"]][0]) for n, x in enumerate(s["props"]) if x["move"] in MOVE_SFX]
        out += [(s["start"] + ACTOR_SFX[a["move"]][1], ACTOR_SFX[a["move"]][0]) for a in s["actors"] if a["move"] in ACTOR_SFX]
        out += [(s["start"] + 0.04 + 0.35 * n, name) for n, name in enumerate(s["sfx"])]
    return out + [(p["seconds"] - 1.5, "button")]


def music(p: dict) -> list[tuple]:
    parts, mood, since = [], "", 0.0
    for s in p["shots"]:
        if s["music"] and s["music"] != mood:
            if mood and mood != "stop":
                parts.append((since, s["start"], mood))
            mood, since = s["music"], s["start"]
    if mood and mood != "stop":
        parts.append((since, p["seconds"] - 1.2, mood))
    return parts


def mix(p: dict, takes: list[dict], d: Path, ceiling=0.0) -> dict:
    import numpy as np
    R, n = sound.RATE, int(p["seconds"] * sound.RATE)
    x = _speech(p, takes)[:n]
    x = x * 10 ** (-19 / 20) / np.sqrt((x[np.abs(x) > 0.02] ** 2).mean())
    talk = sound.reverb(np.stack([x, x], 1), 0.04)
    spans = [(l["start"], l["end"]) for l in p["lines"]]
    mu, fx = np.zeros((n, 2)), np.zeros((n, 2))
    for a, b, mood in music(p):
        i, j = int(a * R), min(n, int(b * R))
        if j - i < R // 5:
            continue
        q = sound.loop(mood, p["account"])
        q, f = np.tile(q, (j // len(q) + 2, 1))[:j - i].copy(), int(0.06 * R)
        q[:f] *= np.linspace(0, 1, f)[:, None]
        q[-f:] *= np.linspace(1, 0, f)[:, None]
        mu[i:j] += q
    mu *= sound._duck(n, spans)[:, None]
    for t, name in effects(p):
        sound._put(fx, max(0, t), sound.effect(name), sound.level(name))
    bed = mu + sound.reverb(fx, 0.1)[:n] * sound._duck(n, spans, 0, -7)[:, None]
    band = lambda y: sound._band(y.mean(1), 300, 4000) ** 2
    over = lambda: [10 * np.log10((v[int(s * R):int(e * R)].mean() + 1e-9) / (u[int(s * R):int(e * R)].mean() + 1e-9)) for s, e in spans]
    v = band(talk)
    for _ in range(2):
        u = band(bed)
        for (s, e), db in zip(spans, over()):
            if db < sound.CLEAR_OVER:
                bed *= sound._duck(n, [(s, e)], 0, db - sound.CLEAR_OVER)[:, None]
    u = band(bed)
    y = talk + bed
    y *= 0.7 / max(0.7, np.abs(y).max())
    import wave
    with wave.open(str(d / "raw.wav"), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(R)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    sound._master(d / "raw.wav", d / "mix.wav", ceiling)
    return {"speech_over_bed_db": [round(float(x), 1) for x in over()]}


# ---------- captions ----------

def captions(p: dict) -> list[list[dict]]:
    """Two to five words at a time; a quote starts a new one."""
    out = []
    for l in p["lines"]:
        cur = []
        for k, w in enumerate(l["words"]):
            cur.append(w)
            text, last = " ".join(x["word"] for x in cur), k + 1 == len(l["words"])
            turn = not last and l["words"][k + 1]["quote"] != w["quote"]
            before = out[-1] if out and out[-1][0]["start"] >= l["start"] and out[-1][0]["quote"] == cur[0]["quote"] else None
            joins = len(cur) == 1 and before and before[-1]["word"][-1] not in ".,:?!…" and len(" ".join(x["word"] for x in [*before, *cur])) < 22
            if last or turn or w["word"][-1] in ":?!" or w["word"][-1] in ".,…" and (len(cur) > 1 or joins) or len(cur) >= 5 or len(text) + 1 + len(l["words"][k + 1]["word"]) > 19:
                if joins:
                    before += cur
                elif len(cur) == 1 and before and len(before) > 2:
                    out.append([before.pop(), *cur])
                else:
                    out.append(cur)
                cur = []
    return out


def _caption(im, ws, T, host):
    from PIL import ImageDraw
    f, d = draw.font(84, True), ImageDraw.Draw(im)
    text = [w["word"].strip(".,:;“”\"") for w in ws]
    space, wide = d.textlength(" ", font=f), [d.textlength(x, font=f) for x in text]
    rows, at = [[]], 0
    for k, a in enumerate(wide):
        if at + a > 900 and rows[-1]:
            rows.append([])
            at = 0
        rows[-1].append(k)
        at += a + space
    y = 1395 + int(18 * max(0, 1 - (T - ws[0]["start"]) / 0.10))
    for r in rows:
        x = 540 - (sum(wide[k] for k in r) + space * (len(r) - 1)) / 2
        for k in r:
            on = ws[k]["start"] <= T + 0.02 and (k + 1 == len(ws) or T < ws[k + 1]["start"])
            lit = (255, 190, 226) if ws[k]["quote"] not in ("", host) else (255, 222, 80)
            d.text((x, y), text[k], font=f, fill=lit if on else (255, 255, 255), stroke_width=11, stroke_fill=(30, 24, 38))
            x += wide[k] + space
        y += 106


def encode(p: dict, d: Path, out: Path) -> None:
    from PIL import Image
    n, said = round(p["seconds"] * FPS), captions(p)
    tmp = out.with_name(out.stem + ".part.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-", "-i", str(d / "mix.wav"),
                           "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
                           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-g", str(FPS * 2), "-flags", "+cgop", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                           "-t", f"{n / FPS:.3f}", "-use_editlist", "0", "-movflags", "+faststart", str(tmp)], stdin=subprocess.PIPE)
    last = -1
    for k in range(n):
        if k // STEP != last:
            last = k // STEP
            still = Image.open(d / f"frames/{last * STEP:05d}.png").convert("RGB")
        im, T = still.copy(), k / FPS
        now = [c for c in said if c[0]["start"] - 0.03 <= T]
        if now and T < now[-1][-1]["end"] + 0.5:
            _caption(im, now[-1], T, story.HOST[p["account"]])
        ff.stdin.write(im.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed to encode the story")
    tmp.replace(out)


# ---------- the whole way ----------

def stills(v: dict, account: str, out: Path) -> Path:
    """One small picture of every shot on one sheet, for the reviewer, before anything is recorded."""
    from PIL import Image, ImageDraw
    p, d = story.plan(v, account), home(v, account)
    small = d / "stills"
    if len(list(small.glob("[0-9][0-9].png"))) < len(p["shots"]):
        paint(p, d, only=0.72)
        film(d, small, stills=True)
    w, h, cols = 324, 576, 7
    sheet = Image.new("RGB", (cols * (w + 6), -(-len(p["shots"]) // cols) * (h + 6)), "white")
    for i, s in enumerate(p["shots"]):
        im = Image.open(small / f"{i:02d}.png").convert("RGB").resize((w, h))
        text = ImageDraw.Draw(im)
        text.text((6, h - 48), s["say"][:34], font=draw.font(17), fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
        text.text((6, h - 26), f"{i}  {s['start']:.1f}s {s['cam']}", font=draw.font(17), fill=(255, 222, 80), stroke_width=3, stroke_fill=(0, 0, 0))
        sheet.paste(im, (i % cols * (w + 6), i // cols * (h + 6)))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def make(v: dict, account: str, out: Path, until: float | None = None) -> tuple[list[str], dict]:
    """Record, film, mix and check. `until`: stop filming at this time (NoTime); the next call goes on from there."""
    d = home(v, account)
    for old in d.parent.iterdir():  # pictures of a story that was refused or rewritten: up to 2 GB each
        if old != d and time.time() - old.stat().st_mtime > 5 * 86400:
            shutil.rmtree(old, ignore_errors=True)
    takes = record(v, account, d)
    unclear = [f"garbled voice: {t['heard']!r} instead of {t['text']!r}" for t in takes if t["cer"] > quality.NARRATOR_CER]
    if unclear:  # before two hours of pictures are made for it
        for t in takes:
            if t["cer"] > quality.NARRATOR_CER:
                Path(t["wav"].replace("cut", "")).with_suffix(".json").unlink(missing_ok=True)
        return unclear, {}
    p = story.plan(v, account, takes)
    paint(p, d, takes)
    film(d, d / "frames", until=until)
    out.parent.mkdir(parents=True, exist_ok=True)
    bad, report = [], {}
    for ceiling in (0.0, 1.5):
        report = mix(p, takes, d, ceiling)
        encode(p, d, out)
        bad, report = quality.check_story(out, p, takes, report)
        if not any(b.startswith("true peak") for b in bad):
            break
    if not bad:
        for x in ("frames", "art", "stills"):
            shutil.rmtree(d / x, ignore_errors=True)
    return bad, report
