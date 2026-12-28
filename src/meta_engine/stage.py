"""From a timed plan (video.plan) to pictures: who moves how, where the camera looks, where the words go.

`layout(plan)` decides the place of every word once; `frame(plan, n)` draws picture number n. quality.py checks the same
layout, so what is checked is what is drawn.
"""

from __future__ import annotations

import math
import random
import zlib
from functools import lru_cache

from PIL import Image, ImageDraw

from . import draw, props
from .draw import BLEED, FLOOR, H, HEAD, INK, SS, TOP, W, WALL, Pen, ease, font, out_back

FPS, TWOS = 24, 12                    # the camera moves on every frame, the characters "on twos"
SAFE = (65, 272, 1015, 1246)          # strictest published Reels zone: 14% top, 35% bottom, 6% sides
AT = {"left": 300, "center": 540, "right": 780}
CROWD = {"left": 210, "center": 540, "right": 870}
LEVELS = {"floor": FLOOR + 6, "table": FLOOR - 224, "back": WALL + 6, "hand": FLOOR - 230, "air": FLOOR - 560, "front": FLOOR + 250}
ACCENT = {"A": (214, 66, 40), "B": (22, 92, 190)}


# ---------- movement ----------

def motion(move, t, dur, side):
    """Offsets from where the character stands. `side` -1/1: which edge of the frame is nearer."""
    m = {"x": 0.0, "y": 0.0, "sx": 1.0, "sy": 1.0, "rot": 0.0, "walking": 0, "tilt": 0.0, "hx": 0.0, "hy": 0.0, "hs": 0.0, "belly": 0.0,
         "bite": 0.0, "ground": True}
    q = min(1.0, t / max(dur * 0.6, 0.4))
    if move == "hop":
        j = abs(math.sin(t * 7))
        m.update(y=-70 * j, sy=0.94 + 0.09 * j, sx=1.05 - 0.07 * j)
    elif move == "jump":  # startled: down, up, down
        if t < 0.09:
            m.update(sy=0.86, sx=1.09)
        elif t < 0.46:
            u = (t - 0.09) / 0.37
            m.update(y=-150 * math.sin(math.pi * u), sy=1.10, sx=0.94)
        else:
            k = math.exp(-(t - 0.46) * 9) * math.cos((t - 0.46) * 26)
            m.update(sy=1 - 0.13 * k, sx=1 + 0.10 * k)
    elif move == "shake":
        m["x"] = 9 * math.sin(t * 46)
    elif move == "tremble":
        m.update(x=5 * math.sin(t * 60), hx=4 * math.sin(t * 73), sy=0.97)
    elif move == "enter":
        u = min(1.0, t / 0.55)
        m.update(x=side * 760 * (1 - u) ** 2, walking=int(u < 1), rot=side * 0.10 * (1 - u))
        if u >= 1:
            k = math.exp(-(t - 0.55) * 9) * math.cos((t - 0.55) * 22)
            m.update(sy=1 - 0.07 * k, sx=1 + 0.05 * k)
    elif move == "leave":
        if t < 0.22:
            m.update(x=-side * 40 * math.sin(math.pi * t / 0.44), sy=0.94, rot=-side * 0.08)
        else:
            m.update(x=side * 1900 * (t - 0.22) ** 1.6, walking=1, rot=side * 0.14)
    elif move == "sneak":
        m.update(x=side * -150 * (t / dur), walking=1, sy=0.93 + 0.03 * math.sin(t * 7), tilt=0.06 * math.sin(t * 3.5))
    elif move == "spin":
        m["sx"] = math.cos(min(t, 1.2) * 2 * math.pi / 0.6) or 0.01
    elif move == "grow":
        k = 0.55 + 0.65 * out_back(q)
        m.update(sx=k, sy=k)
    elif move == "shrink":
        k = 1 - 0.6 * ease(q)
        m.update(sx=k, sy=k)
    elif move == "sink":
        k = ease(q)
        m.update(sx=1 + 0.5 * k, sy=1 - 0.72 * k)
    elif move == "float":
        m.update(y=-150 * ease(q) - 18 * math.sin(t * 3), rot=0.05 * math.sin(t * 2), ground=False)
    elif move == "fall":
        k = min(1.0, (t / 0.42) ** 2)
        b = 0.10 * math.exp(-(t - 0.42) * 7) * abs(math.sin((t - 0.42) * 16)) if t > 0.42 else 0
        m.update(rot=side * (math.pi / 2) * (k - b), x=-side * 250 * k, y=-130 * k, ground=False)
    elif move == "lie":
        m.update(rot=-math.pi / 2, y=-245, x=250, sy=1 + 0.012 * math.sin(t * 2.4), ground=False)
    elif move == "nod":
        m.update(hy=16 * abs(math.sin(min(t, 1.0) * 7)), tilt=0.02)
    elif move == "no":
        m.update(hx=16 * math.sin(min(t, 1.1) * 14), tilt=0.05 * math.sin(min(t, 1.1) * 14))
    elif move == "lean":
        k = out_back(t / 0.3)
        m.update(rot=-side * 0.13 * k, x=-side * 46 * k, tilt=-side * 0.06 * k)
    elif move == "slump":
        k = ease(t / 0.5)
        m.update(sy=1 - 0.07 * k, sx=1 + 0.03 * k, tilt=0.12 * k, hy=14 * k)
    elif move == "peek":  # only the head rises into the picture
        m.update(y=430 * (1 - out_back(t / 0.35)) + 250, ground=False)
    elif move == "chomp":  # back, wide open, shut, chew, swallow
        if t < 0.26:
            m.update(rot=side * 0.12 * ease(t / 0.2), hs=-0.06, bite=0.8 * t / 0.26)
        elif t < 0.56:
            m.update(rot=-side * 0.24, x=-side * 150, hs=0.10, bite=3.3)
        elif t < 1.0:
            m.update(rot=-side * 0.05, x=-side * 24, hs=0.07 * math.sin((t - 0.56) * 24), belly=0.35)
        else:
            m.update(belly=0.35 + 0.65 * out_back((t - 1.0) / 0.2), hy=-8 * math.exp(-(t - 1.0) * 6))
    elif move == "full":
        m.update(belly=1.0 + 0.04 * math.sin(t * 5))
    elif move == "lurk":  # eyes in the dark, coming up slowly
        m.update(y=300 * (1 - ease(t / 0.9)), ground=False)
    return m


MOVES = ["idle", "enter", "leave", "sneak", "jump", "hop", "shake", "tremble", "nod", "no", "lean", "slump", "peek", "lurk", "chomp", "full", "spin",
         "grow", "shrink", "sink", "float", "fall", "lie"]
PROP_MOVES = ["idle", "pop", "enter", "leave", "shake", "hop", "grow", "shrink", "float", "fall", "sink", "spin", "eaten"]


def spot(shot, who):
    """(x, floor y, size) of an actor, or (x, y, size) of a thing."""
    for a in shot["actors"]:
        if a["who"] == who:
            crowd = len(shot["actors"]) > 2
            apart = crowd or len(shot["actors"]) > 1 and any(b["move"] == "lie" for b in shot["actors"])  # a bed takes room
            return (CROWD if apart else AT)[a["at"]], FLOOR, 0.82 if crowd else 1.08
    for s in shot["props"]:
        if s["what"] == who:
            return _prop_place(shot, s)
    return None


def _prop_place(shot, s):
    y, k = float(LEVELS[s["level"]]), float(s.get("size") or 1)
    if s["level"] == "front":
        y, k = (1392.0, k * 1.1) if shot["place"] == "trongtu" else (y, k * 1.5)
    return AT[s["at"]], y, k


FACE = {"odien": (-76, -84, 0.68), "quat": (0, -272, 0.46)}  # where a thing's face sits, and its size, if not in its middle


def _face_of(what):
    _, w, h, _ = props.PROPS[what]
    return FACE.get(what, (0, -h * 0.42, w / 330))


def head(shot, who):
    """World position of the middle of the face, of the top of the head, and half the width of the face."""
    x, y, k = spot(shot, who)
    a = next((a for a in shot["actors"] if a["who"] == who), None)
    if a is None:
        _, w, h, _ = props.PROPS[who]
        fx, fy, fk = _face_of(who)
        return x + fx * k, y + fy * k, y - h * k, 100 * fk * k
    if a["move"] == "lie":
        return x + 250 - 378 * k, y - 245, y - 245 - 165 * k, 150
    m = motion(a["move"], 9, 9, -1 if x < 540 else 1) if a["move"] in ("float", "sink", "shrink", "grow", "peek", "lurk") else motion("idle", 0, 1, 1)
    f = HEAD.get(who, -378)
    return x, y + m["y"] + f * k * m["sy"], y + m["y"] + TOP[who] * k * m["sy"], 150 * k * m["sx"]


# ---------- camera ----------

FRAMINGS = ["wide", "two", "mid", "close", "eyes", "prop"]
CAM_MOVES = ["drift", "push", "pull", "punch", "whip", "shake", "glide", "still"]


def _framing(shot):
    """(world point, zoom, height in the frame at which that point sits)."""
    kind, _, who = shot["cam"].partition(":")
    if kind == "prop":
        x, y, k = _prop_place(shot, next(s for s in shot["props"] if s["what"] == who))
        _, w, h, _ = props.PROPS[who]
        return (x, y - h * k / 2), max(0.95, min(3.0, 850 / (max(w, h) * k))), 960
    if kind in ("mid", "close", "eyes"):
        x, y, _, half = head(shot, who)
        if kind == "mid":
            return (x, y + 90), 1.75, 1090
        if kind == "close":
            return (x, y), min(3.0, 2.45 * 160 / max(half, 60)), 1040
        return (x, y), min(5.0, 4.0 * 160 / max(half, 60)), 960
    people = [a["who"] for a in shot["actors"]] + [s["what"] for s in shot["props"] if s.get("face")]
    if kind == "two" and people:
        heads = [head(shot, w) for w in people]
        if len(people) == 1 and shot["props"]:  # one person and the thing it is about
            s = shot["props"][0]
            x, y, k = _prop_place(shot, s)
            _, w, h, _ = props.PROPS[s["what"]]
            heads.append((x, max(y - h * k / 2, heads[0][1] - 60), y - h * k, w * k / 2))
        lo, hi = min(h[0] - h[3] for h in heads), max(h[0] + h[3] for h in heads)
        for a in shot["actors"]:
            if a["move"] == "lie":  # the whole bed belongs in the picture
                x = spot(shot, a["who"])[0]
                lo, hi = min(lo, x - 400), max(hi, x + 330)
        z = min(1.5, 980 / max(hi - lo + 40, 1))
        return ((lo + hi) / 2, sum(h[1] for h in heads) / len(heads) + 40), z, 1060
    return (540, FLOOR - 330), 1.28, 1090


def camera(plan, i, t):
    """The matrix from world to frame, and the zoom."""
    shot = plan["shots"][i]
    (fx, fy), z, ay = _framing(shot)
    if shot.get("titled") and shot["say"] and shot["cam"].split(":")[0] in ("mid", "close"):
        ay += 95  # room for the title and a bubble above the head
    move, dur = shot["cam_move"], shot["dur"]
    dx = dy = 0.0
    if move == "drift":
        z *= 1 + 0.035 * t / dur
    elif move == "push":
        crowded = shot["cam"] in ("two", "wide") or shot.get("titled") and shot["say"]  # words above the head: do not grow into them
        z *= 1 + (0.08 if crowded else 0.20) * ease(t / dur)
    elif move == "pull":
        z *= 1 + 0.75 * (1 - ease(t / min(0.7, dur * 0.6)))
    elif move == "punch":
        z *= 1 + 0.34 * out_back((t - shot["beat"]) / 0.16) if t >= shot["beat"] else 1 + 0.02 * t
    elif move == "whip":
        dx = 1250 * (1 - ease(t / 0.24)) * (1 if i % 2 else -1)
        dx = max(-BLEED * z + 20, min(BLEED * z - 20, dx))
    elif move == "shake":
        k = 26 * math.exp(-t * 4.5)
        dx, dy = k * math.sin(t * 75), k * math.cos(t * 61)
        z *= 1.04
    elif move == "glide" and i and t < 0.45 and plan["shots"][i - 1]["place"] == shot["place"]:
        (px, py), pz, pay = _framing(plan["shots"][i - 1])
        q = ease(t / 0.45)
        fx, fy, z, ay = px + (fx - px) * q, py + (fy - py) * q, pz * (z / pz) ** q, pay + (ay - pay) * q
    # stay inside the drawn room
    fx = min(max(fx, -BLEED + (540 + abs(dx)) / z), W + BLEED - (540 + abs(dx)) / z)
    fy = min(max(fy, -BLEED + (ay + abs(dy)) / z), H + BLEED - (H - ay + abs(dy)) / z)
    return (z, 0.0, 0.0, z, 540 - fx * z + dx, ay - fy * z + dy), z


def on_screen(m, x, y):
    return m[0] * x + m[4], m[3] * y + m[5]


# ---------- words ----------

def _wrap(f, text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and f.getlength(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def balanced(f, text, width):
    """The fewest lines, then as narrow as possible, so no line is left with one lonely word."""
    lines = _wrap(f, text, width)
    n = len(lines)
    for w in range(int(width), int(width * 0.4), -20):
        trial = _wrap(f, text, w)
        if len(trial) > n:
            break
        lines = trial
    return lines


def _overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def faces(plan, i, t):
    """Eyes-to-mouth boxes of everyone in the shot, in frame pixels."""
    shot = plan["shots"][i]
    m, z = camera(plan, i, t)
    out = {}
    for who in [a["who"] for a in shot["actors"]] + [s["what"] for s in shot["props"] if s.get("face")]:
        x, y, top, half = head(shot, who)
        cx, cy = on_screen(m, x, y)
        out[who] = {"box": (cx - 0.72 * half * z, cy - 0.36 * half * z, cx + 0.72 * half * z, cy + 0.66 * half * z), "x": cx, "y": cy,
                    "top": on_screen(m, x, top)[1]}
    return out


def reading(text) -> float:
    """Seconds a phone reader needs, a glance included."""
    return 0.8 + len(text.split()) / 4.2


def layout(plan) -> list[list[dict]]:
    """For every shot, its texts: kind, box (x0, y0, x1, y1), lines, size, and from when to when they are up."""
    x0, y0, x1, y1 = SAFE
    out = []
    for i, shot in enumerate(plan["shots"]):
        items, top = [], y0
        if shot["titled"]:
            for size in (96, 88, 80, 72, 64):
                f = font(size, True)
                lines = balanced(f, plan["title"], 890)
                if len(lines) <= (2 if size > 72 else 3):
                    break
            w, h = max(f.getlength(x) for x in lines), len(lines) * round(size * 1.24)
            items.append({"kind": "title", "lines": lines, "size": size, "box": (540 - w / 2 - 8, y0, 540 + w / 2 + 8, y0 + h + 8), "t0": 0, "t1": shot["dur"]})
            top = y0 + h + 22
        if shot["note"]:
            f = font(58)
            lines = balanced(f, shot["note"], 780)
            w, h = max(f.getlength(x) for x in lines) + 56, len(lines) * 72 + 26
            items.append({"kind": "note", "lines": lines, "size": 58, "box": (x0 + 10, top + 6, x0 + 10 + w, top + 6 + h), "t0": 0, "t1": shot["dur"]})
        say = shot["say"]
        if say:
            items.append(_bubble(plan, i, say, items, top))
        out.append(items)
    return out


def _bubble(plan, i, say, others, top):
    shot = plan["shots"][i]
    x0, y0, x1, y1 = SAFE
    top += 26 if say["think"] else 0  # the puffs of a thought cloud stick out of its box
    for size in (68, 62, 56):
        f = font(size)
        lines = balanced(f, say["text"], 740)
        if len(lines) <= 2:
            break
    lh = round(size * 1.28)
    w, h = max(f.getlength(x) for x in lines) + 88, len(lines) * lh + 48
    at = min(shot["dur"] * 0.6, say["start"] + 0.4)
    seen = faces(plan, i, at)
    me = seen.get(say["who"]) if not say["off"] else None
    want_x = me["x"] if me else (x1 if i % 2 else x0)
    want_b = max(top + h, min(y1, (me["top"] - 34) if me else top + h + 30))
    best = None
    for b in range(int(top + h), y1 + 1, 14):
        for cx in {min(max(want_x, x0 + w / 2), x1 - w / 2), 540, x0 + w / 2, x1 - w / 2}:
            box = (cx - w / 2, b - h, cx + w / 2, b)
            if any(_overlap(box, o["box"]) for o in others):
                continue
            hide = sum(_overlap(box, s["box"]) / max(1, (s["box"][2] - s["box"][0]) * (s["box"][3] - s["box"][1])) for s in seen.values())
            cost = 40 * hide + abs(b - want_b) / 130 + abs(cx - min(max(want_x, x0 + w / 2), x1 - w / 2)) / 260
            if best is None or cost < best[0]:
                best = (cost, box, hide)
    if best is None:
        best = (0, (540 - w / 2, y1 - h, 540 + w / 2, y1), 1.0)
    return {"kind": "say", "lines": lines, "size": size, "lh": lh, "box": best[1], "hides_face": round(best[2], 2), "t0": max(0, say["start"] - 0.08),
            "t1": shot["dur"], "to": (me["x"], me["y"]) if me else (W + 60 if i % 2 else -60, best[1][3] + 150), "off": say["off"], "think": say["think"]}


def _draw_words(p: Pen, plan, shot, items, t):
    dark = shot["place"] in draw.DARK or "dark" in shot["fx"]
    d = p.d
    for it in items:
        bx0, by0, bx1, by1 = it["box"]
        if not it["t0"] <= t <= it["t1"] + 1:
            continue
        if it["kind"] == "title":
            f, lh, quoted = font(it["size"] * SS, True), round(it["size"] * 1.24), False
            base, edge = ((255, 253, 246), (28, 24, 40)) if dark else (INK, (255, 255, 255))
            hot = (255, 214, 70) if dark else ACCENT[plan["account"]]
            for i, ln in enumerate(it["lines"]):
                x, y = (540 * SS - f.getlength(ln) / 2), (by0 + i * lh) * SS
                for word in ln.split(" "):
                    quoted = quoted or word.startswith("“")
                    d.text((x, y), word, font=f, fill=hot if quoted else base, stroke_width=8 * SS, stroke_fill=edge)
                    x += f.getlength(word + " ")
                    if "”" in word:
                        quoted = False
        elif it["kind"] == "note":
            f = font(it["size"] * SS)
            g = 0.8 + 0.2 * out_back(t / 0.16) if shot["start"] else 1
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
            p.push(cx, cy, g, g, -0.012)
            p.box(bx0 - cx, by0 - cy, bx1 - cx, by1 - cy, (255, 214, 70), 7, 14)
            p.pop()
            for i, ln in enumerate(it["lines"]):
                d.text((cx * SS, (by0 + 13 + 36 + i * 72) * SS), ln, font=f, fill=INK, anchor="mm")
        else:
            _draw_bubble(p, shot, it, t)


def _draw_bubble(p, shot, it, t):
    bx0, by0, bx1, by1 = it["box"]
    cx, cy, u = (bx0 + bx1) / 2, (by0 + by1) / 2, t - it["t0"]
    g = 0.86 + 0.14 * out_back(u / 0.14) if shot["start"] or it["t0"] > 0.05 else 1.0
    p.push(cx, cy, g, g)
    w, h = bx1 - cx, by1 - cy
    tx, ty = it["to"][0] - cx, it["to"][1] - cy
    down = ty > 0
    edge = h if down else -h
    ax = max(-w + 60, min(w - 60, tx * 0.75))
    reach = max(34, min(110, abs(ty) - h - 90))
    tip = (ax + max(-70, min(70, (tx - ax) * 0.4)), edge + (reach if down else -reach))
    if it["think"]:
        a, b = w - 34, h - 26
        nx, ny = max(2, round(2 * a / 92)), max(1, round(2 * b / 70))
        ring = [(-a + 2 * a * k / nx, y) for k in range(nx + 1) for y in (-b, b)] + [(x, -b + 2 * b * k / ny) for k in range(1, ny) for x in (-a, a)]
        for grow, colour in ((9, INK), (0, (255, 255, 255))):  # a cloud: dark puffs, then white ones on top
            for k, (x, y) in enumerate(ring):
                r = 50 + 5 * math.sin(k * 2.4)
                p.blob(x, y, r + grow, r * 0.84 + grow, colour, 0, 1, 12)
        p.box(-a, -b - 20, a, b + 20, (255, 255, 255), 0, 20)
        for q, r in ((0.35, 17), (0.95, 10)):
            p.blob(ax + (tip[0] - ax) * q, edge + (tip[1] - edge) * q + (26 if down else -26), r * 1.2, r, (255, 255, 255), 7, 1)
    else:
        p.box(-w, -h, w, h, (255, 255, 255), 9, 44)
        p.shape([(ax - 30, edge - (9 if down else -9)), (ax + 30, edge - (9 if down else -9)), tip], (255, 255, 255), 0, wob=0)
        p.line([(ax - 30, edge), tip], 9, wob=0)
        p.line([(tip[0], tip[1]), (ax + 30, edge)], 9, wob=0)
    p.pop()
    f, k = font(round(it["size"] * SS * min(g, 1.0))), 0
    starts = shot["say"]["words"]
    for i, ln in enumerate(it["lines"]):
        words = ln.split()
        n = sum(1 for j in range(len(words)) if starts[min(k + j, len(starts) - 1)][0] <= t + 0.07)
        k += len(words)
        at = (cx * SS - f.getlength(ln) / 2, (cy + (by0 + 24 + i * it["lh"] - cy) * min(g, 1.0)) * SS)
        p.d.text(at, ln, font=f, fill=(158, 158, 172))  # readable at once; turns dark with the voice
        if n:
            p.d.text(at, " ".join(words[:n]), font=f, fill=INK, stroke_width=1, stroke_fill=INK)


# ---------- one picture ----------

def _look(shot, a):
    """Where the eyes go: the storyboard's word, else whoever speaks, else whoever is there."""
    me = spot(shot, a["who"])
    want = a.get("look") or ""
    fixed = {"cam": (0, 0), "left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
    if want in fixed:
        return fixed[want]
    if not want:
        say = shot["say"]
        others = [b["who"] for b in shot["actors"] if b["who"] != a["who"]] + [s["what"] for s in shot["props"] if s.get("face")]
        want = say["who"] if say and say["who"] in others else others[0] if others else ""
        if not want or a["move"] in ("lie", "leave"):
            return (0, 0)
    you = spot(shot, want)
    if you is None or me is None:
        return (0, 0)
    dx = you[0] - me[0]
    low = next((1 for s in shot["props"] if s["what"] == want and s["level"] in ("floor", "table", "front")), 0)
    return ((dx > 40) - (dx < -40), 0.7 * low)


def _blink(who, t):
    r = zlib.crc32(who.encode()) % 97 / 97
    return (t + r * 2.6) % 2.6 < 0.11


def _mouth(shot, who, t):
    say = shot["say"]
    if not say or say["who"] != who or say["think"] or say["off"]:
        return (0.0, 0.0)
    k = int((t - say["start"]) * FPS)
    return say["env"][k] if 0 <= k < len(say["env"]) else (0.0, 0.0)


def _actor(p: Pen, plan, shot, a, t):
    who, (x, y, k) = a["who"], spot(shot, a["who"])
    side = -1 if x < 540 else 1 if x > 540 else (1 if a.get("from") != "left" else -1)
    m = motion(a["move"], t, shot["dur"], side)
    if a["move"] == "chomp" and 0.26 <= t < 0.56:
        meal = next((spot(shot, b["who"])[0] for b in shot["actors"] if b["who"] != who and b.get("holds")),
                    next((_prop_place(shot, s)[0] for s in shot["props"] if s["move"] == "eaten"), x - side * 300))
        m.update(x=(meal - x) * 0.60, rot=(-1 if meal < x else 1) * 0.30, hs=0.42)
    mouth = _mouth(shot, who, t)
    if m["bite"] > 0.12:
        mouth = (m["bite"], 0.0)
    op = min(mouth[0], 1.0)
    breathe = 0.010 * math.sin(plan_time(shot, t) * 4 + x)
    pop = 0.95 + 0.05 * min(1.0, t / 0.12) if a.get("fresh") else 1.0
    robbed = a.get("holds") and t > 0.52 and any(b["move"] == "chomp" for b in shot["actors"] if b["who"] != who)
    st = {"mood": "calm" if robbed else a["mood"], "pose": a["pose"], "was": a.get("was") or a["pose"], "t": t, "mouth": mouth, "look": _look(shot, a),
          "blink": _blink(who, plan_time(shot, t)), "walking": m["walking"], "pace": 20 if a["move"] == "leave" else 9 if a["move"] == "sneak" else 14,
          "belly": m["belly"] or (1.0 if a.get("full") else 0.0), "bag": a.get("bag"),
          "tilt": m["tilt"] + 0.045 * op * math.sin(t * 6) + (0.10 if a["mood"] == "plead" else 0), "hx": m["hx"], "hy": m["hy"] - 9 * op,
          "hs": m["hs"] - 0.02 * op}
    if m["ground"]:
        sx, sy = p.at(x + m["x"], FLOOR + 4)
        r = 150 * k * abs(m["sx"]) * p.scale
        p.d.ellipse([v * SS for v in (sx - r, sy - r * 0.13, sx + r, sy + r * 0.13)], fill=draw.shade(plan["account"], shot["place"]))
    if a["move"] == "lie":
        p.push(x, FLOOR + 4)
        props.draw(p, "giuong", {"state": "", "text": "", "t": t})
        p.pop()
    sx = m["sx"] * (1 - breathe)
    p.push(x + m["x"], y + m["y"], k * (sx if abs(sx) > 0.04 else 0.04), k * m["sy"] * (1 + breathe) * pop, m["rot"])
    if a["move"] == "lurk":
        p.flat = (16, 14, 26)
    if a.get("holds"):
        behind = a["holds"] == "du" and a.get("holds_state") == "mo"
        if not behind:
            draw.figure(p, who, st)
        eaten = robbed
        if not eaten:
            _held(p, a, t)
        if behind:
            draw.figure(p, who, st)
    else:
        draw.figure(p, who, st)
    if a["move"] == "lurk":
        p.flat = None
        f = HEAD.get(who, -378)
        for s in (-1, 1):
            shut = 0.15 if (t % 1.7) < 0.1 else 1
            p.blob(s * 60, f - 6, 30, 26 * shut, (255, 236, 120), 0)
            p.blob(s * 60, f - 6, 8, 22 * shut, (20, 16, 24), 0)
    p.pop()
    if a["move"] == "lie":  # a blanket over the body
        c = (240, 150, 130) if plan["account"] == "A" else (120, 170, 220)
        p.push(x, FLOOR + 4)
        up = 4 * math.sin(t * 2.4)
        p.shape([(-60, -300), (40, -340 - up), (200, -330 - up), (330, -270), (380, -180), (384, -90), (150, -76), (-70, -86), (-96, -190)], c)
        for q in (40, 170, 290):
            p.dot(q, -200 + 30 * math.sin(q), 13, draw.mix(c, (255, 255, 255), 0.5))
        p.pop()
    _marks(p, shot, a, t, x + m["x"], y + m["y"], k)


def _held(p, a, t):
    """A thing in the hands moves with the body."""
    name = a["holds"]
    k = {"banh": 0.86, "dienthoai": 0.6, "chendia": 0.8}.get(name, 0.62)
    fn, w, h, _ = props.PROPS[name]
    s = {"state": a.get("holds_state") or props.states(name)[0], "text": a.get("holds_text") or "", "t": t}
    where = {"hold": (0, -140 + max(0, h * k - 120)), "flex": (0, -140), "reach": (240, -190), "point": (226, -210), "wave": (214, -340), "up": (214, -340)}.get(a["pose"], (122, -84))
    if name == "du" and s["state"] == "mo":
        where, k = (34, -112), 1.4
    elif name == "du":  # folded, across the chest
        p.push(150, -52, 0.76, 0.76, -1.02)
        fn(p, s)
        p.pop()
        return _hands(p, a, 70, -140)
    if a["move"] == "chomp" and t > 0.52:
        return
    p.push(*where, k, k)
    fn(p, s)
    p.pop()
    if a["pose"] == "hold" and name != "du":
        _hands(p, a, min(104, w * k * 0.44), where[1] - 10)


def _hands(p, a, x, y):
    if a["pose"] == "hold":
        for q in (-1, 1):
            p.blob(q * x, y, 23, 21, {"goy": (84, 78, 100), "meo": draw.ROLE_COLOURS["meo"], "vit": draw.ROLE_COLOURS["vit"]}.get(a["who"], draw.SKIN), 8)


def _marks(p, shot, a, t, x, y, k):
    """Comic marks around a head: they say the feeling even with the face half hidden."""
    if a["move"] in ("lie", "lurk", "peek", "sink", "fall") and a["mood"] != "sleep":
        return
    who, mood = a["who"], a["mood"]
    f, new = HEAD.get(who, -378) * k, a.get("mood_changed")
    p.push(x, y + f, k, k)
    if mood == "sleep":
        p.pop()
        p.push(x + (-250 if a["move"] == "lie" else 0), y + f + (130 if a["move"] == "lie" else 0), k, k)
        for q in range(2):
            u = (t * 0.6 + q * 0.5) % 1
            p.text(150 + 60 * u, -170 - 110 * u, "z", 54 + 40 * u, (255, 255, 255) if shot["place"] in draw.DARK else INK, True)
    elif mood == "shock" and new and t < 0.75:
        for ang in (-2.35, -1.95, -1.2, -0.8):
            r0, r1 = 238 + 30 * out_back(t / 0.15), 300 + 40 * out_back(t / 0.15)
            p.line([(r0 * math.cos(ang), r0 * math.sin(ang)), (r1 * math.cos(ang), r1 * math.sin(ang))], 14, RED if shot["place"] not in draw.DARK else (255, 214, 70), 1)
    elif mood == "panic":
        for q, s in ((0.0, -1), (0.5, 1), (0.25, 1)):
            u = (t * 1.3 + q) % 1
            p.shape([(s * (176 + 26 * u), -90 + 120 * u), (s * (190 + 26 * u), -50 + 120 * u), (s * (176 + 26 * u), -36 + 120 * u), (s * (162 + 26 * u), -50 + 120 * u)], (120, 200, 250), 6, wob=1)
    elif mood == "angry":
        r = 1 + 0.12 * math.sin(t * 14)
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            p.line([(150 + sx * 34 * r, -130 + sy * 9 * r), (150 + sx * 11 * r, -130 + sy * 11 * r), (150 + sx * 9 * r, -130 + sy * 34 * r)], 11, RED, 0.5)
    elif mood in ("plead", "smug", "happy") and new and t < 1.0:
        for q, (sx, sy) in enumerate(((-196, -90), (200, -120), (176, 60))):
            _star(p, sx, sy, 30 * math.sin(math.pi * min(1, max(0, t - 0.08 * q) / 0.7)), (255, 214, 70))
    p.pop()


RED = (226, 60, 50)


def _star(p, x, y, r, c):
    if r > 3:
        p.shape([(x, y - r), (x + r * 0.26, y - r * 0.26), (x + r, y), (x + r * 0.26, y + r * 0.26), (x, y + r), (x - r * 0.26, y + r * 0.26),
                 (x - r, y), (x - r * 0.26, y - r * 0.26)], c, 6, wob=0.5)


def _prop(p: Pen, plan, shot, s, t):
    x, y, k = _prop_place(shot, s)
    side, move, rot = -1 if x < 540 else 1, s["move"], 0.0
    sx = sy = 1.0
    if s["level"] == "table" and s["what"] != "ban":
        p.push(x, FLOOR + 6)
        props.draw(p, "ban", {"state": "", "text": "", "t": t})
        p.pop()
    if move == "eaten" and t > 0.52:
        return
    if move == "pop":
        sx = sy = max(0.05, out_back(t / 0.22))
    elif move == "enter":
        x += side * 800 * (1 - ease(t / 0.4))
    elif move == "leave":
        x += side * 1500 * max(0, t - 0.15) ** 1.7
    elif move == "shake":
        rot = 0.09 * math.sin(t * 44)
    elif move == "hop":
        y -= 60 * abs(math.sin(t * 7))
    elif move == "grow":
        sx = sy = 0.6 + 1.0 * out_back(t / max(0.4, shot["dur"] * 0.5))
    elif move == "shrink":
        sx = sy = 1.2 - 0.9 * ease(t / max(0.4, shot["dur"] * 0.7))
    elif move == "float":
        y -= 190 * ease(t / shot["dur"])
        rot = 0.12 * math.sin(t * 3)
    elif move == "fall":
        y = min(y, y - 1300 + 4200 * t * t)
        if t > 0.56:
            b = math.exp(-(t - 0.56) * 9)
            sy, sx = 1 - 0.22 * b, 1 + 0.14 * b
    elif move == "sink":
        y += 120 * ease(t / shot["dur"])
    elif move == "spin":
        rot = t * 7
    mouth = _mouth(shot, s["what"], t)
    if s.get("face"):
        sy *= 1 + 0.03 * mouth[0] + 0.012 * math.sin(t * 5)
    p.push(x, y, k * sx, k * sy, rot)
    props.draw(p, s["what"], {"state": s["state"], "text": s["text"], "t": t, "face": s.get("face")})
    if s.get("face"):
        _, w, h, _ = props.PROPS[s["what"]]
        fx, fy, fk = _face_of(s["what"])
        p.lid = (226, 212, 214)
        other = next((a["who"] for a in shot["actors"]), None)
        look = (0, -0.6) if shot["place"] == "trongtu" or s["level"] == "front" else (0, 0)
        if other and not look[1]:
            look = ((spot(shot, other)[0] > x) - (spot(shot, other)[0] < x), 0)
        draw.face(p, s["face"], mouth, look, _blink(s["what"] + s["at"], plan_time(shot, t)), fx, fy, 50, fk, t=t)
    p.pop()


def plan_time(shot, t):
    return shot["start"] + t


@lru_cache(maxsize=4)
def _vignette(cx, cy, r):
    """Mask for the dark: bright around one point."""
    small = Image.new("L", (W // 8, H // 8), 0)
    d = ImageDraw.Draw(small)
    for k in range(24, 0, -1):
        rr = r * (0.55 + 0.6 * k / 24)
        d.ellipse([v / 8 for v in (cx - rr, cy - rr, cx + rr, cy + rr)], fill=round(255 * (1 - k / 24) ** 0.8))
    return small.resize((W * SS, H * SS), Image.Resampling.BILINEAR)


def _effects(p: Pen, plan, i, shot, t, n):
    """In frame coordinates, over the picture and under the words."""
    img, fx = p.img, shot["fx"]
    rng = random.Random(n // 2)
    dark = shot["place"] in draw.DARK or "dark" in fx
    if "dark" in fx:
        seen = faces(plan, i, 0)
        lit = [f for w, f in seen.items() if not any(a["who"] == w and a["move"] == "lurk" for a in shot["actors"])]
        cx, cy = (round(lit[0]["x"] / 20) * 20, round(lit[0]["y"] / 20) * 20 + 120) if lit else (540, 1000)
        night = Image.blend(img, Image.new("RGB", img.size, (14, 12, 34)), 0.80)
        img.paste(Image.composite(img, night, _vignette(cx, cy, 560)))
        for a in shot["actors"]:  # the eyes stay lit
            if a["move"] == "lurk":
                m, _ = camera(plan, i, t)
                x, y, k = spot(shot, a["who"])
                mo = motion("lurk", t, shot["dur"], 1)
                q = Pen(img, n, m)
                q.push(x, y + mo["y"], k, k)
                for s in (-1, 1):
                    shut = 0.12 if 1.0 < (t % 1.9) < 1.1 else 1
                    q.blob(s * 60, HEAD.get(a["who"], -378) - 6, 32, 28 * shut, (255, 236, 120), 0)
                    q.blob(s * 60, HEAD.get(a["who"], -378) - 6, 9, 23 * shut, (20, 16, 24), 0)
    d = p.d
    if "focus" in fx:
        c = (255, 246, 220) if dark else INK
        for k in range(46):
            a = 2 * math.pi * (k + rng.random()) / 46
            r0, r1, w = 560 + 130 * rng.random(), 1500, 0.006 + 0.014 * rng.random()
            x, y = 540, 1010
            pts = [(x + r0 * math.cos(a), y + 1.5 * r0 * math.sin(a))] + [(x + r1 * math.cos(a + q), y + 1.5 * r1 * math.sin(a + q)) for q in (-w, w)]
            d.polygon([(u * SS, v * SS) for u, v in pts], fill=c)
    if "rain" in fx:
        r2 = random.Random(5)
        m, z = camera(plan, i, t)
        dry = []  # nobody gets wet under an open umbrella
        for a in shot["actors"]:
            if a.get("holds") == "du" and a.get("holds_state") == "mo":
                ax, ay, ak = spot(shot, a["who"])
                cx, cy = on_screen(m, ax + 34 * ak, ay - (112 + 1.4 * 330) * ak)
                dry.append((cx - 300 * ak * z, cx + 300 * ak * z, cy))
        for k in range(90):
            x, u = r2.uniform(-60, 1200), (r2.random() + t * r2.uniform(1.7, 2.3)) % 1
            y = -160 + 2200 * u
            if any(x0 < x - 40 * u < x1 and y + 90 > top for x0, x1, top in dry):
                continue
            d.line([(x - 40 * u) * SS, y * SS, (x - 40 * u - 12) * SS, (y + 90) * SS], fill=(222, 238, 252) if k % 2 else (120, 160, 205), width=6 * SS)
    if "crumbs" in fx and t > 0.54:
        r2, u = random.Random(9), t - 0.54
        for k in range(26):
            vx, vy, r = r2.uniform(-900, 900), r2.uniform(-1500, -300), r2.uniform(7, 17)
            x, y = 540 + vx * u, 1080 + vy * u + 2600 * u * u
            if y < H:
                p2 = Pen(img, k)
                p2.blob(x, y, r, r * 0.8, ((250, 214, 160), (255, 255, 255), (240, 120, 130))[k % 3], 5, 1, 7)
    if "sparkle" in fx:
        p3, r2 = Pen(img, n // 2), random.Random(3)
        for k in range(9):
            x, y, q = 540 + (-1 if k % 2 else 1) * r2.uniform(330, 470), r2.uniform(560, 1500), (t * 1.4 + r2.random()) % 1  # beside the face
            _star(p3, x, y, 44 * math.sin(math.pi * q), (255, 226, 110))
    if "flash" in fx and t < 0.16:
        img.paste(Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), 0.85 * (1 - t / 0.16)))


def _fridge_door(p: Pen, shot, t):
    """0 = open, 1 = shut. The light goes off when it is shut."""
    q = 0.0
    if "open" in shot["fx"]:
        q = 1 - ease((t - 0.05) / 0.26)
    if "close" in shot["fx"]:
        q = max(q, ease((t - (shot["dur"] - 0.62)) / 0.2))
    if q <= 0.01:
        return
    img = p.img
    if q > 0.97:
        img.paste((20, 24, 34), (0, 0, img.width, img.height))
        return
    x = round(img.width * (1 - q))
    p.d.rectangle((x, 0, img.width, img.height), fill=(222, 230, 238))
    p.d.rectangle((x, 0, x + 26 * SS, img.height), fill=(170, 184, 198))
    p.d.line((x, 0, x, img.height), fill=INK, width=9 * SS)


def frame(plan: dict, n: int, final: bool = True) -> Image.Image:
    """Picture number `n`."""
    time = n / FPS
    i = next((k for k, s in enumerate(plan["shots"]) if time < s["start"] + s["dur"] - 1e-6), len(plan["shots"]) - 1)
    shot = plan["shots"][i]
    t = time - shot["start"]
    td = math.floor(t * TWOS + 1e-6) / TWOS       # drawings change 12 times a second
    m, z = camera(plan, i, t)
    boil = (n // 4) % 3
    room = draw.backdrop(plan["account"], shot["place"], boil if z < 1.7 else 0, z >= 1.7)
    vx0, vy0 = (0 - m[4]) / z, (0 - m[5]) / z
    box = [(v + BLEED) * SS for v in (vx0, vy0, vx0 + W / z, vy0 + H / z)]
    box = [max(0, box[0]), max(0, box[1]), min(room.width, box[2]), min(room.height, box[3])]
    img = room.resize((W * SS, H * SS), Image.Resampling.BILINEAR, box=box)
    p = Pen(img, boil * 97 + i, m)
    inside = shot["place"] == "trongtu"
    for s in shot["props"]:
        if s["level"] != "front":
            _prop(p, plan, shot, s, td)
    order = sorted(shot["actors"], key=lambda a: a["move"] in ("chomp", "lean"))
    for a in order:
        if a["move"] == "lurk":
            _actor(p, plan, shot, a, td)
    for a in order:
        if a["move"] != "lurk":
            _actor(p, plan, shot, a, td)
    if inside:
        draw.fridge_front(p)
    for s in shot["props"]:
        if s["level"] == "front":
            _prop(p, plan, shot, s, td)
    flat = Pen(img, boil + 5)
    _effects(flat, plan, i, shot, t, n)
    if inside:
        _fridge_door(flat, shot, t)
    _draw_words(flat, plan, shot, plan["layout"][i], t)
    return img.resize((W, H), Image.Resampling.BOX) if final else img
