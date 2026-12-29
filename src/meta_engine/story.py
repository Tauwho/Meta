"""Narrated stories in 3D rooms: the storyboard's rules, its timing, and where everything stands. Pure Python: the cloud
publisher imports this. story_make.py records, draws, films and mixes; story_scene.py runs inside Blender.

One narrator per account tells a 30-60 second story; the flat ink characters act it out in rooms built in Blender.
  {"style": "story", "title": "for our records, never on screen",
   "shots": [{"say": "Mẹ tui nói", "place": "nha", "time": "day", "cam": "mid:goy", "cam_move": "push", "music": "happy",
              "actors": [{"who": "goy", "at": "center", "mood": "happy", "pose": "call"}]},
             {"say": "gửi lên cho tui chút xíu đồ ăn.", "cam": "prop:thung", "props": [{"what": "thung", "text": "chút xíu", "size": 0.5}]}]}
A sentence may run over several shots; it ends with . ? or ! and is recorded in one take. The cuts follow its words.
"""

from __future__ import annotations

import re

from . import props, sound, voice

FPS, STEP = 30, 2            # film speed; a new picture every STEP frames
PLACES = {
    "nha": "his room: lamp, window, kitchen counter", "bep": "mum's kitchen", "phongngu": "bedroom", "duong": "street with a food stall",
    "benxe": "coach station with a coach", "trenduong": "country road, the coach drives past (no actors, no props)", "vanphong": "office", "lop": "classroom with a blackboard",
    "quan": "small street eatery",
}
OUTSIDE = ("duong", "benxe", "trenduong")
HOST = {"A": "goy", "B": "tam"}
NAMES = {
    "A": {"goy": "the raccoon in the green hat: the narrator's own character", "me": "mum, permed hair", "ngoai": "grandma, grey bun and glasses",
          "vit": "a white duck in a nón lá, the gullible friend", "meo": "an orange cat, unbothered"},
    "B": {"tam": "the curly-haired boy in the blue sweater: the narrator's own character", "sep": "the boss, glasses and tie", "ban": "a colleague or classmate, hair bun",
          "pin": "his phone battery", "lap": "his laptop", "phe": "his iced coffee", "ghe": "his office chair", "sac": "his charger", "nao": "his own brain, on two legs"},
}
SLOTS = {"far_left": -1.4, "left": -0.78, "center": 0.0, "right": 0.78, "far_right": 1.4}
MOODS = ["calm", "happy", "sad", "cry", "shock", "angry", "tired", "smug", "sleep", "suspicious", "panic", "plead", "evil"]
POSES = ["down", "up", "wave", "shrug", "point", "hip", "hold", "chin", "hide", "reach", "flex", "pray", "back", "talk", "call", "palm", "eat"]
LOOKS = {"cam": (0, 0), "left": (-1, 0.1), "right": (1, 0.1), "up": (0, -1), "down": (0, 0.9)}
MOVES = {"idle": "breathes", "hop": "bounces with joy", "jump": "one start of surprise", "shake": "trembles", "walk_in": "walks into the picture", "nod": "nods", "lean": "leans over"}
CAMS = {"wide": "everything in the place", "mid": "one character", "close": "a face", "low": "a character from below, small in front of something huge", "high": "from above", "prop": "one thing fills the picture"}
CAM_MOVES = ["push", "pull", "left", "right", "still"]
ON = ["floor", "table", "wall"]
PROP_MOVES = {"none": "", "pop": "appears", "fly": "flies in, in an arc", "fall": "drops from above", "shake": "rattles", "rise": "comes up slowly"}
SOLID = {"thung": (0.95, 0.70), "noicom": (0.68, 0.55), "banhchung": (0.36, 0.15), "xebuyt": (4.6, 2.3)}   # built in 3D: width, height in metres
STATES = {"noicom": ["dong", "mo"]}
NOT_PROPS = ("giuong", "ban", "tulanh", "cua")      # furniture belongs to the rooms
SHOTS, SENTENCES, LONGEST_SHOT, LONGEST_SENTENCE = (9, 26), (7, 20), 5.2, 90
SYLLABLES = 3.8              # a second, as the narrators read
GAP, TAIL, LEAD, SILENT = 0.18, 1.7, 0.1, 1.0


def is_story(v) -> bool:
    return isinstance(v, dict) and v.get("style") == "story"


def words(v: dict) -> str:
    out = [v.get("title", ""), " ".join(s.get("say", "") for s in v.get("shots", []))]
    out += [x.get(k, "") for s in v.get("shots", []) for x in (s.get("props") or []) + (s.get("actors") or []) for k in ("text", "holds_text")]
    return "\n".join(x for x in out if x)


def sentences(v: dict) -> list[dict]:
    """What the narrator reads, one take each: {text, parts: [(shot, first word, quoted character)]}."""
    out, cur = [], None
    for i, s in enumerate(v["shots"]):
        text = " ".join(str(s.get("say") or "").split())
        if not text:
            continue
        cur = cur or {"words": [], "parts": []}
        cur["parts"].append((i, len(cur["words"]), s.get("quote") or ""))
        cur["words"] += text.split()
        if text[-1] in ".?!…":
            out.append(cur)
            cur = None
    if cur:
        out.append(cur)
    return [{"text": " ".join(c["words"]), "parts": c["parts"]} for c in out]


def estimate(text: str) -> dict:
    """A sentence before it is recorded."""
    ws = text.split()
    w = [max(1.0, voice.syllables(x)) + (0.7 if x[-1] in ",:" else 0) for x in ws]
    out, t = [], 0.04
    for x, d in zip(ws, w):
        out.append({"word": x, "start": t, "end": t + d / SYLLABLES})
        t += d / SYLLABLES
    return {"text": text, "words": out, "dur": t + 0.1, "cer": 0.0, "heard": text}


def timeline(v: dict, takes: list[dict] | None = None) -> dict:
    """{lines, shots: [(start, end)], seconds}. Cuts come a breath before the word they show."""
    said, k, clock = sentences(v), 0, LEAD
    takes = takes or [estimate(s["text"]) for s in said]
    starts, lines = {}, []
    for i, s in enumerate(v["shots"]):
        if not s.get("say"):
            starts[i] = clock - 0.02 if i else 0.0
            clock += float(s.get("hold") or SILENT)
            continue
        if k < len(said) and said[k]["parts"][0][0] == i:
            t = takes[k]
            ws = [{**w, "start": w["start"] + clock, "end": w["end"] + clock} for w in t["words"]]
            quotes = [(at, who) for _, at, who in said[k]["parts"]]
            for n, w in enumerate(ws):
                w["quote"] = next((who for at, who in reversed(quotes) if at <= n), "")
            for at, end in zip([a for a, _ in quotes], [a for a, _ in quotes[1:]] + [len(ws)]):
                says = next((n for n in range(at, end) if ws[n]["word"][-1] == ":"), None)
                for w in ws[at:says + 1] if says is not None else ():
                    w["quote"] = ""                    # "Sếp nói:" belongs to the narrator, what follows to the boss
            for shot, at, _ in said[k]["parts"]:
                starts[shot] = max(0.0, ws[at]["start"] - 0.08) if shot else 0.0
            lines.append({"text": t["text"], "start": clock, "end": clock + t["dur"], "words": ws, "cuts": [at for at, _ in quotes]})
            last = said[k]["parts"][-1][0]
            clock += t["dur"] + min(1.0, float(v["shots"][last].get("hold") or GAP))
            k += 1
    end = clock - GAP + TAIL if v["shots"][-1].get("say") else clock + 0.3
    order = [starts[i] for i in range(len(v["shots"]))] + [end]
    return {"lines": lines, "shots": list(zip(order, order[1:])), "seconds": end}


def seconds(v: dict) -> float:
    return timeline(v)["seconds"]


# ---------- where everything stands ----------

def resolve(v: dict) -> list[dict]:
    """Every shot spelled out. A shot keeps the place, light, table, characters and things of the shot before, except what it names."""
    out, prev = [], None
    for s in v["shots"]:
        place = s.get("place") or (prev["place"] if prev else "")
        same = prev and place == prev["place"]
        shot = {"place": place, "time": s.get("time") or (prev["time"] if prev else "day"), "table": bool(s.get("table", same and prev["table"])),
                "rain": bool(s.get("rain", same and prev["rain"])),
                "cam_move": s.get("cam_move") or "push", "say": s.get("say") or "", "quote": s.get("quote") or "", "music": s.get("music") or "", "sfx": s.get("sfx") or []}
        old = {a["who"]: a for a in prev["actors"]} if same else {}
        given = s["actors"] if "actors" in s else [{"who": w} for w in old]
        shot["actors"] = []
        for a in given:
            was = {k: x for k, x in old.get(a.get("who"), {}).items() if k != "move"}
            shot["actors"].append({"at": "center", "mood": "calm", "pose": "down", "look": "cam", "move": "idle", "holds": "", "holds_text": "", "holds_state": "", **was,
                                   **{k: x for k, x in a.items() if x is not None}})
        shot["props"] = [{"at": "center", "on": "floor", "size": 1.0, "text": "", "state": "", "move": "none", **{k: x for k, x in p.items() if x is not None}}
                         for p in s["props"]] if "props" in s else [{**p, "move": "none"} for p in prev["props"]] if same else []
        people = [a["who"] for a in shot["actors"]]
        shot["cam"] = s.get("cam") or (f"mid:{people[0]}" if people else "wide")
        out.append(shot)
        prev = shot
    return out


def size(p: dict) -> tuple[float, float]:
    """Width and height in metres. Characters are about 1.5 m tall; everything is drawn to the same scale."""
    w, h = SOLID.get(p["what"]) or (props.PROPS[p["what"]][1] / 400, props.PROPS[p["what"]][2] / 400)
    return w * float(p["size"]), h * float(p["size"])


def stage(shot: dict, i: int) -> dict:
    """Metres for every actor, thing and the camera. x to the right, y into the picture, z up; the wall is at y = 1.9."""
    lift = 0.0 if shot["place"] in (*OUTSIDE, "bep", "vanphong", "lop", "quan") else 0.04
    actors, things = [], []
    for a in shot["actors"]:
        actors.append({**a, "x": SLOTS[a["at"]], "y": 0.62 if shot["table"] else 0.25, "z": 0.20 if shot["table"] else lift, "w": 1.0, "h": 1.55})
    for p in shot["props"]:
        w, h = size(p)
        x, y, z = SLOTS[p["at"]], 0.0, 0.035 if lift else 0.012
        if p["on"] == "table":
            x, y, z = x * 0.86, -0.02, 0.66
        elif p["on"] == "wall":
            y, z = 1.74, 1.85 - h / 2
        elif w * h > 1.0:
            y = 0.45 + 0.26 * w if p["what"] == "thung" else 0.9   # big things stand behind the people, and beside them
            for a in sorted(actors, key=lambda a: abs(a["x"] - x)):
                if abs(a["x"] - x) < w / 2 + 0.5:
                    x = a["x"] + (w / 2 + 0.5) * (-1 if x < a["x"] or x == a["x"] and x <= 0 else 1)
        elif any(a["at"] == p["at"] for a in shot["actors"]):
            x, y = x + (0.42 if x <= 0 else -0.42), -0.35  # small ones at their feet
        things.append({**p, "x": x, "y": y, "z": z, "w": w, "h": h})
    out = {"actors": actors, "props": things}
    return {**out, **_camera(shot, out, i)}


def _camera(shot, on, i):
    kind, _, who = shot["cam"].partition(":")
    side = 0.32 if i % 2 else -0.32
    who_ = next((a for a in on["actors"] if a["who"] == who), on["actors"][0] if on["actors"] else None)
    if shot["place"] == "trenduong":
        return {"a": (-1.5, -8.4, 1.5, 0.2, 0, 1.75, 32), "b": (1.2, -8.0, 1.8, 0, 0, 1.75, 32), "focus": 8.4}
    if kind in ("mid", "close") and who_:
        lens, d, tz = (36, 3.1, 1.02) if kind == "mid" else (42, 2.35, 1.06)
        x, y, z, tz = who_["x"], who_["y"], 1.25, tz + who_["z"]
        near = [p["x"] - x for p in on["props"] if p["on"] == "table"]
        if near:                                       # look past what stands on the table, not through it
            side = 0.55 if sum(near) < 0 else -0.55
            z, tz = 1.5, tz + 0.05
    elif kind == "low" and who_:
        lens, y, z = 29, who_["y"], 0.42
        ends = [who_["x"] - 0.5, who_["x"] + 0.5] + [p["x"] + k * p["w"] / 2 for p in on["props"] if p["on"] == "floor" for k in (-0.8, 0.8)]
        x, d = (min(ends) + max(ends)) / 2, min(6.0, max(4.0, (max(ends) - min(ends)) * lens / 20.25))
        tz = 0.55 * max([1.55] + [p["z"] + p["h"] for p in on["props"] if p["on"] != "wall"])
    elif kind == "prop":
        p = next(p for p in on["props"] if p["what"] == who)
        lens, x, y = 38, p["x"], p["y"]
        tz = p["z"] + p["h"] / 2 + (0.10 if p["on"] == "table" else 0)
        d, z = min(6.0, max(1.6, 1.95 * max(p["w"] * lens / 20.25, p["h"] * lens / 36))), tz + 0.28
    else:
        things = [(a["x"], a["w"], a["z"] + a["h"]) for a in on["actors"]] + [(p["x"], p["w"], p["z"] + p["h"]) for p in on["props"]]
        things = things or [(0, 3.0, 1.6)]
        lo, hi, top = min(x - w / 2 for x, w, _ in things), max(x + w / 2 for x, w, _ in things), max(t for *_, t in things)
        lens, x, y = 30, (lo + hi) / 2, 0.25
        d = min(6.2, max(3.7, 1.12 * (hi - lo) * lens / 20.25, 1.35 * top * lens / 36))
        z, tz = (1.35, max(0.95, 0.5 * top + 0.12)) if kind == "wide" else (2.75, 0.75)
    pos = lambda k, dx: (x + side + dx, y - d * k, z, x, y, tz, lens)
    a, b = {"push": (pos(1.13, 0), pos(0.94, 0)), "pull": (pos(0.84, 0), pos(1.12, 0)), "left": (pos(1, 0.4), pos(1, -0.4 - side)),
            "right": (pos(1, -0.4 - side), pos(1, 0.4)), "still": (pos(1, 0), pos(0.975, 0))}[shot["cam_move"]]
    return {"a": a, "b": b, "focus": d}


def plan(v: dict, account: str, takes: list[dict] | None = None) -> dict:
    t = timeline(v, takes)
    shots = [{**s, **stage(s, i), "id": i, "start": a, "end": b} for i, (s, (a, b)) in enumerate(zip(resolve(v), t["shots"]))]
    return {"account": account, "title": v["title"], "seconds": t["seconds"], "lines": t["lines"], "shots": shots}


# ---------- rules ----------

def check(v, account: str, where: str, min_secs: float = 28, max_secs: float = 62) -> dict:
    try:
        return _check(v, account, where, min_secs, max_secs)
    except (AttributeError, TypeError, KeyError, StopIteration, IndexError) as e:
        raise ValueError(f"{where}.video does not have the shape shown in the job: {type(e).__name__} {e}") from None


def _one_of(value, allowed, bad, name):
    if value not in allowed:
        bad(f".{name} {value!r} must be one of {', '.join(x for x in allowed if x) or 'nothing (it has no states)'}")


def _check(v, account, where, min_secs, max_secs):
    def bad(msg):
        raise ValueError(f"{where}.video{msg}")
    if not is_story(v) or not isinstance(v.get("shots"), list):
        bad(' must be {"style": "story", "title", "shots": [...]}')
    if not 1 <= len(str(v.get("title", ""))) <= 60:
        bad(".title must be 1-60 characters")
    if not SHOTS[0] <= len(v["shots"]) <= SHOTS[1]:
        bad(f".shots: {SHOTS[0]}-{SHOTS[1]} shots (now {len(v['shots'])})")
    shots = resolve(v)
    for i, s in enumerate(shots):
        _check_shot(s, v["shots"][i], shots[i - 1] if i else None, account, lambda msg, i=i: bad(f".shots[{i}]{msg}"))
    said = sentences(v)
    if not SENTENCES[0] <= len(said) <= SENTENCES[1]:
        bad(f": {SENTENCES[0]}-{SENTENCES[1]} sentences (now {len(said)}); a sentence ends with . ? or !")
    for s in said:
        if len(s["text"]) > LONGEST_SENTENCE:
            bad(f": this sentence is too long to say in one breath ({len(s['text'])} letters, at most {LONGEST_SENTENCE}): {s['text']!r}")
        if voice.syllables(s["text"]) < 3:
            bad(f": {s['text']!r} is too short to be spoken clearly; at least three syllables")
        if re.search(r"[\d%()\[\]/&+=#@]", s["text"]):
            bad(f": write numbers and signs as words, the narrator reads {s['text']!r}")
        first, last = s["parts"][0][0], s["parts"][-1][0]
        if any(not v["shots"][k].get("say") for k in range(first, last)):
            bad(f".shots[{first}]: a silent shot cannot interrupt a sentence")
    first = shots[0]
    if first["cam"].split(":")[0] in ("wide", "high") or not first["say"]:
        bad(".shots[0]: open on a face or a thing, with the narrator already talking")
    if len({s["cam"].split(":")[0] for s in shots}) < 4:
        bad(": use at least 4 framings (wide, mid, close, low, high, prop)")
    if len({(s["place"], s["time"]) for s in shots}) < 2:
        bad(": a story goes somewhere: at least two places, or day and night")
    if sum(bool(s["music"]) for s in shots) < 3:
        bad(": music changes with the story: at least 3 moods (or stop)")
    if not any(s["props"] for s in shots):
        bad(": show the things the story is about")
    t = timeline(v)
    for i, (a, b) in enumerate(t["shots"]):
        if b - a > LONGEST_SHOT + (1.2 if i == len(shots) - 1 else 0):
            bad(f".shots[{i}] lasts about {b - a:.1f}s; more than {LONGEST_SHOT}s without a cut loses people: split it")
        if b - a < 0.55:
            bad(f".shots[{i}] lasts about {b - a:.1f}s; nobody can see that: join it with the next one")
    if not min_secs <= t["seconds"] <= max_secs:
        bad(f" lasts about {t['seconds']:.0f}s; allowed {min_secs}-{max_secs}")
    return v


def _check_shot(s, given, prev, account, bad):
    _one_of(s["place"], PLACES, bad, "place")
    _one_of(s["time"], ("day", "night"), bad, "time")
    _one_of(s["cam_move"], CAM_MOVES, bad, "cam_move")
    if s["music"]:
        _one_of(s["music"], [*sound.MUSIC, "stop"], bad, "music")
    for x in s["sfx"]:
        _one_of(x, sound.SFX, bad, "sfx")
    if s["quote"]:
        _one_of(s["quote"], NAMES[account], bad, "quote")
    if "hold" in given and not 0.1 <= float(given["hold"]) <= 1.6:
        bad(".hold must be 0.1-1.6 seconds")
    if s["place"] == "trenduong" and (s["actors"] or s["props"]):
        bad(": trenduong shows only the coach; give it \"actors\": [] and \"props\": []")
    if s["rain"] and s["place"] not in OUTSIDE:
        bad(".rain: it rains only outside")
    if s["table"] and s["place"] in OUTSIDE:
        bad(".table: only inside a room")
    if len(s["actors"]) > 3 or len(s["props"]) > 5:
        bad(": at most 3 actors and 5 things")
    for a in s["actors"]:
        for key, allowed in (("who", NAMES[account]), ("at", SLOTS), ("mood", MOODS), ("pose", POSES), ("look", LOOKS), ("move", MOVES)):
            _one_of(a.get(key), allowed, bad, f"actors.{key}")
        if a["holds"]:
            _one_of(a["holds"], [k for k in props.PROPS if k not in (*NOT_PROPS, *SOLID)], bad, "actors.holds")
            if a["holds_state"]:
                _one_of(a["holds_state"], props.states(a["holds"]), bad, "actors.holds_state")
    for p in s["props"]:
        _one_of(p.get("what"), [k for k in props.PROPS if k not in NOT_PROPS], bad, "props.what")
        for key, allowed in (("at", SLOTS), ("on", ON), ("move", PROP_MOVES), ("state", ["", *(STATES.get(p["what"]) or props.states(p["what"]))])):
            _one_of(p[key], allowed, bad, f"props.{key}")
        if len(str(p["text"])) > 34:
            bad(".props.text: at most 34 characters")
        if not 0.3 <= float(p["size"]) <= 3:
            bad(".props.size must be 0.3-3")
        if p["on"] == "table" and not s["table"]:
            bad('.props.on table: this shot has no table; set "table": true')
        if p["on"] == "wall" and s["place"] in OUTSIDE:
            bad(".props.on wall: there is no wall outside")
        if p["what"] == "xebuyt":
            bad(".props.what xebuyt: use place benxe or trenduong, the coach is already there")
    for name, taken in (("actors", [a["at"] for a in s["actors"]]), ("props", [(p["at"], p["on"]) for p in s["props"]])):
        if len(set(taken)) < len(taken):
            bad(f".{name}: one place each")
    if len({a["who"] for a in s["actors"]}) < len(s["actors"]):
        bad(".actors: everybody only once")
    kind, _, target = s["cam"].partition(":")
    _one_of(kind, CAMS, bad, "cam")
    if kind in ("mid", "close", "low") and target not in [a["who"] for a in s["actors"]]:
        bad(f".cam {s['cam']!r}: {target or 'nobody'} is not in this shot")
    if kind == "prop" and target not in [p["what"] for p in s["props"]]:
        bad(f".cam {s['cam']!r}: no such thing in this shot")
    if kind in ("close", "prop") and any(a["who"] == target and a["move"] == "walk_in" for a in s["actors"]):
        bad(".cam: somebody who walks in needs mid or wide")
    if prev and s["cam"] == prev["cam"] and s["place"] == prev["place"]:
        bad(f".cam is the same picture as the shot before ({s['cam']})")


def kit(account: str) -> str:
    """What can be built, drawn and played, straight from the engine, so prompt and code never disagree."""
    def names(d):
        return "; ".join(f"`{k}` {v}".rstrip() for k, v in d.items())
    solid = {"noicom": "rice cooker, 3D: dong (closed) | mo (lid open, full of rice; `text` is a note stuck inside the lid)",
             "thung": "cardboard box, 3D; `text` is written on it; size 2-2.6 is taller than a person", "banhchung": "bánh chưng, 3D"}
    things = {k: solid.get(k, v[3]) for k, v in props.PROPS.items() if k not in (*NOT_PROPS, "xebuyt")}
    return "\n".join([
        f"- place: {names(PLACES)}. time: day | night. `\"table\": true` puts a table in front of the people; `\"rain\": true` outside",
        f"- actors.who and quote (only these): {names(NAMES[account])}", f"- at: {', '.join(SLOTS)} (one person per place)",
        f"- mood: {', '.join(MOODS)}. pose: {', '.join(POSES)} (`call` a phone at the ear, `eat` chews from a bowl, `palm` shows the flat hand)",
        f"- look: {', '.join(LOOKS)}. actors.move: {names(MOVES)}", "- holds: a small thing from the list below, with holds_text and holds_state; best with pose `hold`",
        f"- props.what: {names(things)}", f"- props.on: {', '.join(ON)}. props.move: {names(PROP_MOVES)}. size 0.3-3 (1 = next to a person as drawn)",
        f"- cam: {names(CAMS)}; write mid:<who>, close:<who>, low:<who>, prop:<what>. cam_move: {', '.join(CAM_MOVES)}",
        f"- music: {names(sound.MUSIC)}; `stop` silence", f"- sfx: {names(sound.SFX)}"])
