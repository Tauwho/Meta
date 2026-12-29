"""The last gate before a cartoon may be posted. It looks at the finished file, not at what was meant.

`check` returns what is wrong, in words the operator can act on; an empty list means the video may go out. It runs on the
machine that renders (ffmpeg, numpy, the voices). The cloud publisher only reads the stamp it leaves on the post.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from . import sound, stage, voice

VERSION = 1                  # raise it when old stamps must no longer count
LOUD = (-15.5, -12.5)        # LUFS around the -14 target
SPEECH_OVER = 9.0            # dB in the speech band between a line and everything under it
HEARD = 0.34                 # letter error rate of a line heard back from the finished mix
RATE = 6.0                   # syllables a second: above this nobody follows
STILL = 2.2                  # seconds without visible change
NARRATOR_CER = 0.12          # letter error rate of a story's sentence as recorded (the TikTok engine's limit)
SMALL = (90, 160)            # frames are compared at this size


def stamp(problems: list[str], report: dict) -> dict:
    """What is stored with the post."""
    return {"version": VERSION, "ok": not problems, "problems": problems, **report}


def passed(post: dict) -> bool:
    q = post.get("quality") or {}
    return bool(q.get("ok")) and q.get("version") == VERSION


def check(path: Path, made: dict, listen: bool = True) -> tuple[list[str], dict]:
    """`made` is what video.render returned. Returns (problems, measurements)."""
    import numpy as np
    plan, takes, bad = made["plan"], made["takes"], []
    say = [s for s in plan["shots"] if s["say"]]

    level = sound.loudness(path)
    if not LOUD[0] <= level["lufs"] <= LOUD[1]:
        bad.append(f"loudness {level['lufs']} LUFS; {LOUD[0]} to {LOUD[1]} is allowed")
    if level["peak_db"] > sound.PEAK:
        bad.append(f"true peak {level['peak_db']} dBTP; at most {sound.PEAK}")

    if not takes or len(takes) != len(say):
        bad.append(f"{len(say)} spoken lines but {len(takes)} recordings")
    for s, k, over in zip(say, takes, made["mix"]["speech_over_bed_db"]):
        line = f"{k['who']} at {s['start'] + s['say']['start']:.1f}s"
        if k["cer"] > voice.MAX_CER:
            bad.append(f"garbled voice: {line} sounds like {k['heard']!r} instead of {k['text']!r}")
        if k["rate"] > RATE:
            bad.append(f"rushed voice: {line} at {k['rate']} syllables a second")
        if s["say"]["end"] > s["dur"] - 0.04:
            bad.append(f"voice cut off: {line}")
        if over < SPEECH_OVER:
            bad.append(f"voice buried: {line} is only {over} dB above music and effects")
    heard = []
    if listen and takes:
        mix = _audio(path)
        for s, k in zip(say, takes):
            a, b = s["start"] + s["say"]["start"], s["start"] + s["say"]["end"]
            got = _hear(np, mix, a, b)
            err = voice.cer(k["text"], got)
            heard.append({"who": k["who"], "at": round(a, 1), "said": k["text"], "heard": got, "error": round(err, 2)})
            if err > HEARD:
                bad.append(f"not understood in the mix: {k['who']} at {a:.1f}s says {k['text']!r}, heard {got!r}")

    bad += text_problems(plan)

    frames = _frames(np, path)
    expected = round(plan["seconds"] * stage.FPS)
    if abs(len(frames) - expected) > 2:
        bad.append(f"{len(frames)} pictures instead of {expected}")
    first = frames[0].astype(float)
    if first.mean() < 25 or first.std() < 18:
        bad.append("the first picture is empty")
    still = longest_still(np, frames)
    if still["seconds"] > STILL:
        bad.append(f"nothing moves for {still['seconds']}s from {still['at']}s")
    return bad, {**level, "seconds": round(plan["seconds"], 2), "speech_over_bed_db": made["mix"]["speech_over_bed_db"], "still": still["seconds"], "heard": heard}


def check_story(path: Path, plan: dict, takes: list[dict], mixed: dict) -> tuple[list[str], dict]:
    """The same gate for a narrated story (story_make.py): sound, speech as heard in the finished film, and pictures."""
    import numpy as np
    bad, level, heard = [], sound.loudness(path), []
    if not LOUD[0] <= level["lufs"] <= LOUD[1]:
        bad.append(f"loudness {level['lufs']} LUFS; {LOUD[0]} to {LOUD[1]} is allowed")
    if level["peak_db"] > sound.PEAK:
        bad.append(f"true peak {level['peak_db']} dBTP; at most {sound.PEAK}")
    film = _audio(path)
    for l, t, over in zip(plan["lines"], takes, mixed["speech_over_bed_db"]):
        line = f"the sentence at {l['start']:.1f}s"
        if t["cer"] > NARRATOR_CER:
            bad.append(f"garbled voice: {line} sounds like {t['heard']!r} instead of {t['text']!r}")
        if voice.syllables(l["text"]) / (l["end"] - l["start"]) > RATE:
            bad.append(f"rushed voice: {line}")
        if over < SPEECH_OVER:
            bad.append(f"voice buried: {line} is only {over} dB above music and effects")
        got = _hear(np, film, l["start"], l["end"])
        err = voice.cer(l["text"], got)
        heard.append({"at": round(l["start"], 1), "said": l["text"], "heard": got, "error": round(err, 2)})
        if err > HEARD:
            bad.append(f"not understood in the mix: {line} says {l['text']!r}, heard {got!r}")
    frames, expected = _frames(np, path), round(plan["seconds"] * 30)
    if abs(len(frames) - expected) > 2:
        bad.append(f"{len(frames)} pictures instead of {expected}")
    light, spread = frames.reshape(len(frames), -1).mean(1), frames.reshape(len(frames), -1).std(1)
    dark = [k for k in range(len(frames)) if light[k] < 22 or spread[k] < 12]
    if dark:
        bad.append(f"empty or black picture at {dark[0] / 30:.1f}s")
    still = longest_still(np, frames)
    if still["seconds"] > STILL:
        bad.append(f"nothing moves for {still['seconds']}s from {still['at']}s")
    return bad, {**level, "seconds": round(plan["seconds"], 2), **mixed, "still": still["seconds"], "heard": heard}


def text_problems(plan: dict) -> list[str]:
    """Words outside the safe zone, on top of each other, over a face, or gone before they are read."""
    x0, y0, x1, y1 = stage.SAFE
    bad, first = [], True
    for i, (s, items) in enumerate(zip(plan["shots"], plan["layout"])):
        for it in items:
            bx0, by0, bx1, by1 = it["box"]
            if bx0 < x0 - 1 or by0 < y0 - 1 or bx1 > x1 + 1 or by1 > y1 + 1:
                bad.append(f"shot {i}: the {it['kind']} is outside the safe zone")
            if it.get("hides_face", 0) > 0.45:
                bad.append(f"shot {i}: the speech bubble covers a face")
            if it["kind"] == "say" and s["dur"] - max(0, it["t0"]) < 0.25 + len(" ".join(it["lines"]).split()) / 5.5:
                bad.append(f"shot {i}: the line is gone before it can be read")
            if it["kind"] == "note" and s["dur"] < 0.3 + len(" ".join(it["lines"]).split()) / 5:
                bad.append(f"shot {i}: the note is gone before it can be read")
        for a in range(len(items)):
            for b in range(a + 1, len(items)):
                if stage._overlap(items[a]["box"], items[b]["box"]) > 0:
                    bad.append(f"shot {i}: {items[a]['kind']} and {items[b]['kind']} overlap")
        first = False
    up = sum(s["dur"] for s in plan["shots"] if s["titled"])
    if up < 0.4 + len(plan["title"].split()) / 5:
        bad.append("the title is gone before it can be read")
    return bad


def make(video_json: dict, account: str, out: Path, until: float | None = None) -> tuple[list[str], dict]:
    """Render and check. A line that is not clear is recorded once more, and a peak that the audio encoder added gets a
    lower ceiling; any other fault is the storyboard's."""
    from . import story, story_make, video
    if story.is_story(video_json):
        return story_make.make(video_json, account, out, until)
    bad, report, ceiling = [], {}, 0.0
    for _ in range(3):
        try:
            made = video.render(video_json, account, out, ceiling=ceiling)
        except voice.Garbled as e:
            return [str(e)], {}
        bad, report = check(out, made)
        unclear = [k for k, h in zip(made["takes"], report["heard"]) if h["error"] > HEARD or k["rate"] > RATE]
        peak = any(b.startswith("true peak") for b in bad)
        if not unclear and not peak:
            break
        for k in unclear:
            voice.forget(k)
        ceiling += 1.5 if peak else 0.0
    return bad, report


def _audio(path):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(voice.RATE), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768


def _hear(np, mix, a, b):
    """What a speech recogniser makes of one line, taken from the finished soundtrack."""
    quiet = np.zeros(voice.RATE // 2, np.float32)
    clip = np.concatenate([quiet, mix[int(max(0, a - 0.05) * voice.RATE):int((b + 0.08) * voice.RATE)], quiet])
    from . import config
    tmp = config.root() / "model-cache/mix-check.wav"
    voice.store(tmp, clip)
    try:
        return voice.worker()(hear=str(tmp))["text"]
    finally:
        tmp.unlink(missing_ok=True)


def _frames(np, path):
    w, h = SMALL
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-an", "-vf", f"scale={w}:{h}:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, h, w)


def longest_still(np, frames) -> dict:
    """The longest stretch in which under 1 % of the picture changes from one quarter second to the next."""
    step = stage.FPS // 4
    few = frames[::step].astype(int)
    share = [(abs(b - a) > 12).mean() for a, b in zip(few, few[1:])]
    best = run = 0
    at = 0
    for i, x in enumerate(share):
        run = run + 1 if x < 0.01 else 0
        if run > best:
            best, at = run, i - run + 1
    return {"seconds": best / 4, "at": at / 4}
