"""Short voiced doodle cartoons: a storyboard (JSON) in, a 1080x1920 MP4 out.

This file holds the storyboard's rules and its timing; draw.py, props.py and stage.py make the pictures, voice.py the
voices, sound.py music, effects and the mix, quality.py refuses a bad result. Rendering needs ffmpeg, numpy, Noto fonts
and .venv-voice (scripts/setup-linux.sh), so it runs on the local machine, never in the cloud publisher.

Storyboard: a title and 4-16 shots. A shot keeps the place, characters and things of the shot before it, except what it
names. The length of a shot is the length of its spoken line plus `pause` before and `hold` after.
  {"title": "...",
   "shots": [{"place": "nha", "cam": "two", "cam_move": "push", "music": "sneaky",
              "actors": [{"who": "goy", "at": "left", "mood": "calm", "pose": "hold", "holds": "banh", "move": "idle", "look": "meo"}],
              "props": [{"what": "dongho", "at": "right", "level": "back", "text": "17:29"}],
              "say": {"who": "meo", "text": "cho xin một miếng thôi"}, "pause": 0.2, "hold": 0.4,
              "sfx": ["ting"], "fx": ["focus"], "note": "3 phút sau"}]}
"""

from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

from . import props, sound, stage, story, voice

PLACES = {
    "nha": "living room", "bep": "kitchen", "phongngu": "bedroom at night", "duong": "street in daylight", "xe": "inside a coach",
    "vanphong": "office", "lop": "classroom", "hop": "dark desk at night under a lamp, where the objects meet",
    "trongtu": "seen from inside the fridge: put things on its shelf with level front",
    "trong": "plain rays of colour: only for a slam or a feeling",
}
CAST = {
    "A": {"goy": "the raccoon in the green hat (host)", "vit": "a white duck in a nón lá, the gullible friend", "meo": "an orange cat, unbothered",
          "me": "mum, permed hair", "ngoai": "grandma, grey bun and glasses"},
    "B": {"tam": "the curly-haired boy in the blue sweater (host)", "sep": "the boss, glasses and tie", "ban": "a colleague or classmate, hair bun",
          "pin": "his phone battery", "lap": "his laptop", "phe": "his iced coffee", "ghe": "his office chair", "sac": "his charger",
          "nao": "his own brain, on two legs"},
}
MOODS = ["calm", "happy", "sad", "cry", "shock", "angry", "tired", "smug", "sleep", "suspicious", "panic", "plead", "evil"]
POSES = ["down", "up", "wave", "shrug", "point", "hip", "hold", "chin", "hide", "reach", "flex", "pray", "back", "talk"]
LOOKS = ["cam", "left", "right", "up", "down"]
FX = {"focus": "speed lines around the picture", "dark": "night, one pool of light", "flash": "a white flash", "rain": "rain", "crumbs": "crumbs fly",
      "sparkle": "sparkles", "open": "only trongtu: the door opens", "close": "only trongtu: the door shuts at the end"}
STAY = ("lie", "full", "peek")           # moves that last until the storyboard changes them
GESTURES = ("up", "wave", "point", "reach", "shrug", "flex")  # poses that end with their shot
MAX_LINE, MAX_NOTE, MAX_SHOT, MAX_QUIET, MAX_ACT = 60, 34, 3.8, 3.4, 60
# The pace, in seconds. People who argue leave no air between two lines; the one long silence is the joke.
BREATH, LATE = 0.05, 0.5                 # before a line: normal, and the longest a storyboard may ask for
AFTER, AFTER_LAST_WORD, AIR = 0.2, 0.3, 0.45  # after a line when the next shot speaks, when it is silent, the longest allowed
SILENT, LONG_SILENT = 0.85, 1.6          # a shot without words: normal, longest
FPS = stage.FPS


# ---------- reading a storyboard ----------

def legacy(v: dict) -> bool:
    """The voiceless format used on 28 December 2026: still in the records, never rendered again."""
    return "scenes" in (v or {})


def words(v: dict) -> str:
    """Every word on screen or spoken, for the fact, topic and length checks."""
    if story.is_story(v):
        return story.words(v)
    out = [v.get("title", "")]
    for s in v.get("shots") or v.get("scenes") or []:
        say = s.get("say") or {}
        out += [say.get("text", ""), say.get("read", ""), s.get("note", "")]
        out += [x.get(k, "") for x in (s.get("props") or []) + (s.get("actors") or []) for k in ("text", "holds_text")]
    return "\n".join(x for x in out if x)


def lines(v: dict) -> list[dict]:
    return [s["say"] for s in v.get("shots", []) if s.get("say")]


def seconds(v: dict) -> float:
    """Expected length; the real one follows the recorded voices."""
    if story.is_story(v):
        return story.seconds(v)
    if legacy(v):
        return sum(float(s.get("secs", 2.2)) for s in v["scenes"])
    return sum(s["dur"] for s in resolve(v, "A" if _is_a(v) else "B"))


def _is_a(v):
    return any(a.get("who") in CAST["A"] for s in v.get("shots", []) for a in s.get("actors") or [])


def resolve(v: dict, account: str, takes: list[dict] | None = None) -> list[dict]:
    """Every shot spelled out: who is there in which state, when it starts, when the voice speaks.
    `takes`: the recorded lines (voice.record); without them the length of each line is estimated."""
    out, prev, k, clock = [], None, 0, 0.0
    shots = v["shots"]
    for i, s in enumerate(shots):
        same = prev and s.get("place", prev["place"]) == prev["place"]
        shot = {"place": s.get("place") or (prev["place"] if prev else ""), "note": s.get("note") or "", "sfx": s.get("sfx") or [],
                "fx": s.get("fx") or [], "music": s.get("music") or "", "cam_move": s.get("cam_move") or "drift"}
        before = {a["who"]: a for a in prev["actors"]} if prev else {}
        if any(a["move"] == "chomp" for a in before.values()):  # what they held has been eaten
            before = {w: {k: v for k, v in a.items() if k != "holds"} for w, a in before.items()}
        given = s["actors"] if "actors" in s else [{"who": w} for w, a in before.items() if a["move"] not in ("leave", "lurk")]
        shot["actors"] = []
        for a in given:
            old = before.get(a.get("who"), {})
            keep = ("at", "mood", "bag", "full", *(("pose", "holds", "holds_state", "holds_text") if same else ()))  # a new place: empty hands
            new = {"at": "center", "mood": "calm", "pose": "down", "move": "idle", "look": "", **{x: old[x] for x in keep if x in old}}
            if new["pose"] in GESTURES:
                new["pose"] = "down"
            if same and old.get("move") in STAY:
                new["move"] = old["move"]
            new.update({x: y for x, y in a.items() if y is not None})
            new.update(fresh=not (same and old), was=old["pose"] if same and old else new["pose"], mood_changed=not old or old["mood"] != new["mood"])
            shot["actors"].append(new)
        if "props" in s:
            shot["props"] = [{"at": "center", "level": "floor", "move": "idle", "text": "", "size": 1, "face": "",
                              "state": props.states(x["what"])[0], **x} for x in s["props"]]
        else:
            shot["props"] = [{**x, "move": "idle"} for x in prev["props"] if x["move"] not in ("eaten", "leave")] if same else []
        shot["cam"] = s.get("cam") or _auto_cam(shot, prev, s.get("say"))
        last = i == len(shots) - 1
        say = s.get("say")
        if say:
            jumps = any(a["move"] == "jump" for a in shot["actors"])
            pause = min(LATE, float(s.get("pause", 0.08 if i == 0 else 0.3 if jumps else BREATH)))
            take = takes[k] if takes else voice.estimate(account, say)
            k += 1
            hold = float(s.get("hold", 1.1 if last else AFTER if shots[i + 1].get("say") else AFTER_LAST_WORD))
            hold = hold if last else min(AIR, hold)
            dur = max(pause + take["dur"] + hold, pause + 0.3 + len(say["text"].split()) / 5.5)  # a fast line still has to be read
            shot["say"] = {"who": say["who"], "text": say["text"], "think": bool(say.get("think")), "off": bool(say.get("off")), "start": pause,
                           "end": pause + take["dur"], "words": [(a + pause, b + pause) for a, b in take["words"]], "env": take.get("env", [])}
        else:
            hold = float(s.get("hold", 1.3 if last else SILENT))
            shot["say"], dur = None, hold if last else min(LONG_SILENT, hold)
        if shot["note"]:
            dur = max(dur, 0.5 + len(shot["note"].split()) / 4.2)
        if last:
            dur += 0.12  # the sound may ring out
        shot["dur"] = math.ceil(dur * 12 - 1e-6) / 12
        shot["start"] = clock
        shot["beat"] = (shot["say"]["end"] if shot["dur"] - shot["say"]["end"] > 0.45 else shot["say"]["start"] + 0.55 * take["dur"]) if say else 0.3 * shot["dur"]
        clock += shot["dur"]
        out.append(shot)
        prev = shot
    return out


def _auto_cam(shot, prev, say):
    people = [a["who"] for a in shot["actors"]]
    if not people:
        return f"prop:{shot['props'][0]['what']}" if shot["props"] else "wide"
    who = say["who"] if say and say.get("who") in people else people[0]
    was = prev["cam"].split(":")[0] if prev else ""
    if len(people) > 1 and was not in ("two", "wide"):
        return "two"
    return f"close:{who}" if was != "close" else f"mid:{who}"


def plan(v: dict, account: str, takes: list[dict] | None = None) -> dict:
    shots = resolve(v, account, takes)
    p = {"account": account, "title": v["title"], "shots": shots, "seconds": sum(s["dur"] for s in shots)}
    for i, s in enumerate(shots):  # the title stays until it has been read, and leaves with a cut
        s["titled"] = i == 0 or s["start"] < stage.reading(v["title"])
    p["layout"] = stage.layout(p)
    return p


# ---------- rules ----------

def check(v, account: str, where: str, min_secs: float = 5, max_secs: float = 20) -> dict:
    """Raise ValueError on anything that cannot be drawn, or that would lose the viewer."""
    if story.is_story(v):
        return story.check(v, account, where, min_secs, max_secs)
    try:
        return _check(v, account, where, min_secs, max_secs)
    except (AttributeError, TypeError, KeyError, StopIteration) as e:  # a list where an object belongs, and the like
        raise ValueError(f"{where}.video does not have the shape shown in the job: {type(e).__name__} {e}") from None


def _check(v, account, where, min_secs, max_secs):
    def bad(msg):
        raise ValueError(f"{where}.video{msg}")
    if not isinstance(v, dict):
        bad(" must be an object with title and shots")
    if legacy(v):
        bad(" is in the old voiceless format (scenes); write it again as shots")
    if not isinstance(v.get("shots"), list):
        bad(" must be an object with title and shots")
    if not 1 <= len(str(v.get("title", ""))) <= 60:
        bad(".title must be 1-60 characters")
    if not 4 <= len(v["shots"]) <= 16:
        bad(".shots: 4-16 shots")
    for i, s in enumerate(v["shots"]):
        _check_shot(s, i, v["shots"], account, lambda msg, i=i: bad(f".shots[{i}]{msg}"))
    shots = resolve(v, account)
    for i, s in enumerate(shots):
        _check_picture(s, i, shots, account, lambda msg, i=i: bad(f".shots[{i}]{msg}"))
    _check_story(v, shots, bad)
    total = sum(s["dur"] for s in shots)
    if not min_secs <= total <= max_secs:
        bad(f" lasts about {total:.1f}s with the voices; allowed {min_secs}-{max_secs}")
    for i, items in enumerate(plan(v, account)["layout"]):
        for it in items:
            if it.get("hides_face", 0) > 0.45:
                bad(f".shots[{i}]: the speech bubble has no room and covers a face; shorten the line or use a wider cam")
            if it["kind"] == "title" and len(it["lines"]) > 3:
                bad(".title is too long to fit")
    return v


def _check_shot(s, i, shots, account, bad):
    """The words the writer used must exist in the drawing kit."""
    if i == 0 and s.get("place") not in PLACES or s.get("place") and s["place"] not in PLACES:
        bad(f".place must be one of {', '.join(PLACES)}")
    if i == 0 and not s.get("actors") and not any(p.get("face") for p in s.get("props") or []):
        bad(": somebody must be in the first picture; it is the still people see before it plays")
    for key, allowed in (("cam_move", stage.CAM_MOVES), ("music", [*sound.MUSIC, "stop"])):
        if s.get(key) and s[key] not in allowed:
            bad(f".{key} must be one of {', '.join(allowed)}")
    for key, allowed in (("sfx", sound.SFX), ("fx", FX)):
        for x in s.get(key) or []:
            name = x["name"] if isinstance(x, dict) else x
            if name not in allowed:
                bad(f".{key} {name!r} must be one of {', '.join(allowed)}")
    if {"open", "close"} & set(s.get("fx") or []) and s.get("place", next((q["place"] for q in reversed(shots[:i]) if q.get("place")), "")) != "trongtu":
        bad(".fx open and close belong to place trongtu; use the prop `cua` or `tulanh` with a state instead")
    actors = s.get("actors") or []
    if len(actors) > 3:
        bad(".actors: at most 3")
    for a in actors:
        for key, allowed in (("who", CAST[account]), ("at", stage.AT), ("mood", MOODS), ("pose", POSES), ("move", stage.MOVES)):
            if (key == "who" or a.get(key)) and a.get(key) not in allowed:
                bad(f".actors.{key} {a.get(key)!r} must be one of {', '.join(allowed)}")
        if a.get("holds") and a["holds"] not in props.PROPS:
            bad(f".actors.holds {a['holds']!r} must be one of {', '.join(props.PROPS)}")
        if a.get("holds") and a.get("holds_state") and a["holds_state"] not in props.states(a["holds"]):
            bad(f".actors.holds_state must be one of {', '.join(props.states(a['holds']))}")
    for p in s.get("props") or []:
        if p.get("what") not in props.PROPS:
            bad(f".props.what {p.get('what')!r} must be one of {', '.join(props.PROPS)}; emoji are not drawn")
        for key, allowed in (("at", stage.AT), ("level", stage.LEVELS), ("move", stage.PROP_MOVES), ("state", props.states(p["what"])), ("face", MOODS)):
            if p.get(key) and p[key] not in allowed:
                bad(f".props.{key} {p[key]!r} must be one of {', '.join(x for x in allowed if x) or 'nothing (it has no states)'}")
        if len(str(p.get("text") or "")) > 24:
            bad(".props.text: at most 24 characters")
        if not 0.4 <= float(p.get("size") or 1) <= 2.5:
            bad(".props.size must be 0.4-2.5")
    for key, lo, hi in (("pause", 0, 1.5), ("hold", 0.2, 2.6)):
        if key in s and not (isinstance(s[key], (int, float)) and lo <= s[key] <= hi):
            bad(f".{key} must be {lo}-{hi} seconds")
    if len(s.get("note") or "") > MAX_NOTE:
        bad(f".note is at most {MAX_NOTE} characters")
    say = s.get("say")
    if say:
        if not str(say.get("text", "")).strip() or len(say["text"]) > MAX_LINE:
            bad(f".say.text must be 1-{MAX_LINE} characters")
        if say.get("how") and say["how"] not in voice.HOW:
            bad(f".say.how must be one of {', '.join(voice.HOW)}")
        act = str(say.get("act") or "")
        if act and not re.fullmatch(rf"[A-Za-z ,'-]{{2,{MAX_ACT}}}", act):
            bad(f".say.act tells the actor how to say it, in at most {MAX_ACT} plain English letters: \"begging, out of breath\"")


def _check_picture(s, i, shots, account, bad):
    """The shot as it will be drawn, with everything it keeps from the shot before."""
    who = [a["who"] for a in s["actors"]]
    if len(set(who)) < len(who) or len({a["at"] for a in s["actors"]}) < len(who):
        bad(f".actors: one place each ({', '.join(a['who'] + ' ' + a['at'] for a in s['actors'])})")
    for a in s["actors"]:
        if a["look"] and a["look"] not in [*LOOKS, *who, *(p["what"] for p in s["props"])]:
            bad(f".actors.look {a['look']!r} must be {', '.join(LOOKS)}, or somebody or something in the shot")
    speakers = who + [p["what"] for p in s["props"] if p["face"]]
    if not who and not s["props"]:
        bad(" is empty")
    say = s["say"]
    if say and say["who"] not in speakers:
        if say["who"] not in CAST[account] or not say["off"]:
            bad(f".say.who {say['who']!r} is not in the shot (a thing speaks only with a `face`; somebody out of the picture needs \"off\": true)")
    kind, _, target = s["cam"].partition(":")
    if kind not in stage.FRAMINGS:
        bad(f".cam must start with one of {', '.join(stage.FRAMINGS)}")
    if kind in ("mid", "close", "eyes") and target not in speakers:
        bad(f".cam {s['cam']!r}: {target or 'nobody'} has no face in this shot")
    if kind in ("mid", "close", "eyes") and any(a["who"] == target and a["move"] == "enter" for a in s["actors"]):
        bad(f".cam {s['cam']!r}: {target} is still walking in, so the picture is empty; use `two` or `wide`, or let them stand there already")
    if kind == "prop" and target not in [p["what"] for p in s["props"]]:
        bad(f".cam {s['cam']!r}: no such thing in this shot")
    if s["dur"] > MAX_SHOT:
        bad(f" lasts about {s['dur']:.1f}s; more than {MAX_SHOT}s without a cut loses people: split it")
    if i and s["cam"] == shots[i - 1]["cam"] and s["place"] == shots[i - 1]["place"]:
        bad(f".cam is the same picture as the shot before ({s['cam']}); change the framing or whom we look at")


def _check_story(v, shots, bad):
    first, last = shots[0], shots[-1]
    if all(a["move"] in ("enter", "leave", "peek", "lurk") for a in first["actors"]) and first["actors"]:
        bad(".shots[0]: somebody must already be there; the first frame is the still people see before it plays")
    if not first["say"] and not first["sfx"] and all(a["move"] == "idle" for a in first["actors"]):
        bad(".shots[0]: nothing moves, speaks or sounds in the first second")
    if first["cam"].split(":")[0] in ("wide", "two"):
        bad(".shots[0].cam must be mid, close, eyes or prop: small figures in a room stop nobody")
    if first["fx"] and "dark" in first["fx"]:
        bad(".shots[0]: do not open in the dark")
    if not lines(v):
        bad(" has no spoken line; every cartoon speaks at least once")
    if all(s["say"] for s in shots):
        bad(": at least one shot must be without words, for the face or the action to do the joke")
    kinds = {s["cam"].split(":")[0] for s in shots}
    if len(kinds) < 3 or not kinds & {"close", "eyes"}:
        bad(f": use at least 3 framings and one close-up (now: {', '.join(sorted(kinds))})")
    if not any(s["music"] for s in shots[1:]):
        bad(": the music never changes; stop it or change its mood for the turn or the punchline")
    quiet = 0.0
    for i, s in enumerate(shots):
        quiet = 0.0 if s["say"] else quiet + s["dur"]
        if quiet > MAX_QUIET and i < len(shots) - 1:
            bad(f".shots[{i}]: {quiet:.1f}s without a word; shorten the silent shots")
    talk = sum(s["say"]["end"] - s["say"]["start"] for s in shots if s["say"])
    if len(lines(v)) >= 5 and talk < 0.42 * sum(s["dur"] for s in shots):
        bad(f": people talk for only {talk:.1f}s of {sum(s['dur'] for s in shots):.1f}s; take out pauses, holds or silent shots")
    if last["say"] and len(last["say"]["text"].split()) > 9:
        bad(".shots[-1]: the last line is at most 9 words; the punchline needs air")
    if last["dur"] - (last["say"]["end"] if last["say"] else 0) < 0.85:
        bad(".shots[-1].hold must be at least 0.9: let the last picture land")


# ---------- making the file ----------

_plan = None


def _start(p):
    global _plan
    _plan = p


def _picture(n):
    return stage.frame(_plan, n).tobytes()


def render(v: dict, account: str, out: Path, takes: list[dict] | None = None, ceiling: float = 0.0) -> dict:
    """Record the voices, draw, mix, and write `out` (MP4: H.264, AAC, moov at the front, as the Threads API asks).
    `ceiling` lowers the loudest peaks by so many dB. Returns the plan and what was recorded, for quality.check."""
    import multiprocessing as mp
    out.parent.mkdir(parents=True, exist_ok=True)
    takes = takes or voice.record(lines(v), account)
    p = plan(v, account, takes)
    n = round(p["seconds"] * FPS)
    tmp = out.with_name(out.stem + ".part.mp4")
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "mix.wav"
        report = sound.mix(p, takes, wav, ceiling)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{stage.W}x{stage.H}", "-r", str(FPS), "-i", "-",
               "-i", str(wav), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-g", str(FPS * 2), "-flags", "+cgop",
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{n / FPS:.3f}",
               "-use_editlist", "0", "-movflags", "+faststart", str(tmp)]
        try:
            ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        except FileNotFoundError:
            raise SystemExit("ffmpeg not found; videos are rendered on the local machine only")
        with mp.get_context("fork" if os.name != "nt" else "spawn").Pool(max(1, (os.cpu_count() or 2) - 1), _start, (p,)) as pool:
            for picture in pool.imap(_picture, range(n), chunksize=6):
                ff.stdin.write(picture)
        ff.stdin.close()
        if ff.wait():
            raise SystemExit("ffmpeg failed to encode the video")
    tmp.replace(out)
    return {"plan": p, "takes": takes, "mix": report}


def sheet(v: dict, account: str, out: Path, per_shot: int = 2, takes: list[dict] | None = None):
    """Stills of every shot side by side, with their times: the quick look for the reviewer, before any voice is recorded."""
    if story.is_story(v):
        from . import story_make
        return story_make.stills(v, account, out)
    from PIL import Image, ImageDraw
    p = plan(v, account, takes)
    ims = []
    for s in p["shots"]:
        spots = [0.0 if not s["start"] else 0.17, max(0.2, s["dur"] - 0.1)] if per_shot == 2 else [s["dur"] * (k + 0.5) / per_shot for k in range(per_shot)]
        for t in spots:
            im = stage.frame(p, int((s["start"] + t) * FPS)).resize((324, 576), Image.Resampling.BOX)
            ImageDraw.Draw(im).text((6, 552), f"{s['start'] + t:.1f}s {s['cam']}", font=stage.font(17), fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
            ims.append(im)
    cols = 8
    img = Image.new("RGB", (cols * 330, -(-len(ims) // cols) * 582), "white")
    for i, im in enumerate(ims):
        img.paste(im, (i % cols * 330, i // cols * 582))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out
