"""Short doodle cartoons for Threads: a storyboard (JSON) in, a 1080x1920 MP4 out.

Everything is drawn here, line by line, with Pillow: no AI footage, no stock, no borrowed characters. The line "boils"
(is redrawn slightly differently) like hand-drawn animation. No voice: it must work with the sound off, and the
speakers babble in blips. Needs ffmpeg on PATH and Noto fonts, so it runs on the local machine, never in the cloud
publisher.

Storyboard:
  {"title": "line that stays on top",
   "scenes": [{"place": "nha", "secs": 2.4,
               "actors": [{"who": "goy", "at": "left", "mood": "calm", "pose": "down", "move": "idle"}],
               "props":  [{"icon": "🍜", "at": "center", "level": "floor", "move": "idle", "big": false}],
               "say": {"who": "goy", "text": "..."}, "note": "small caption"}]}
"""

from __future__ import annotations

import array
import math
import random
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, SS = 1080, 1920, 2     # drawn at 2x, then scaled down for smooth lines
DRAW_FPS, OUT_FPS = 12, 24   # "on twos", like hand animation
FLOOR = 1520                 # feet; everything important stays inside the middle 4:5 (y 285-1635)
INK = (38, 32, 44)
RATE = 22050

PLACES = {
    "nha": "living room", "bep": "kitchen", "phongngu": "bedroom at night", "duong": "street in daylight",
    "vanphong": "office", "lop": "classroom", "hop": "dark desk at night, where the objects meet", "trong": "plain background",
}
CAST = {
    "A": {"goy": "the raccoon in the green hat (host)", "vit": "a white duck in a nón lá, the gullible friend", "meo": "an orange cat, unbothered",
          "me": "mum, permed hair", "ngoai": "grandma, grey bun and glasses"},
    "B": {"tam": "the curly-haired boy in the blue sweater (host)", "sep": "the boss, glasses and tie", "ban": "a colleague or classmate, hair bun",
          "pin": "his phone battery", "lap": "his laptop", "phe": "his iced coffee", "ghe": "his office chair", "sac": "his charger"},
}
MOODS = ["calm", "happy", "sad", "cry", "shock", "angry", "tired", "smug", "sleep"]
POSES = ["down", "up", "wave", "shrug", "point", "hip"]
MOVES = ["idle", "hop", "shake", "enter", "leave", "spin", "grow", "shrink", "sink", "float", "fall", "lie"]
AT = {"left": 280, "center": 540, "right": 800}
LEVELS = {"floor": FLOOR - 90, "hand": FLOOR - 330, "air": FLOOR - 640}

ROLE_COLOURS = {
    "goy": (150, 146, 164), "vit": (250, 250, 246), "meo": (246, 170, 96), "me": (178, 122, 192), "ngoai": (120, 170, 150),
    "tam": (74, 134, 200), "sep": (245, 245, 248), "ban": (118, 206, 178), "pin": (122, 208, 128), "lap": (170, 184, 202),
    "phe": (196, 146, 104), "ghe": (92, 104, 140), "sac": (250, 250, 250),
}
PITCH = {"goy": 330, "vit": 620, "meo": 500, "me": 440, "ngoai": 380, "tam": 300, "sep": 190, "ban": 470,
         "pin": 700, "lap": 260, "phe": 540, "ghe": 150, "sac": 800}
SKIN = (250, 214, 184)


# ---------- validation ----------

def seconds(v: dict) -> float:
    return sum(float(s.get("secs", 2.2)) for s in v.get("scenes", []))


def words(v: dict) -> str:
    """Every word on screen, for the fact, topic and length checks."""
    out = [v.get("title", "")]
    for s in v.get("scenes", []):
        out += [(s.get("say") or {}).get("text", ""), s.get("note", "")]
    return "\n".join(x for x in out if x)


def check(v, account: str, where: str, min_secs: float = 5, max_secs: float = 20) -> dict:
    """Raise ValueError on anything the renderer cannot draw or a viewer cannot read in time."""
    try:
        return _check(v, account, where, min_secs, max_secs)
    except (AttributeError, TypeError, KeyError) as e:  # a list where an object belongs, and the like
        raise ValueError(f"{where}.video does not have the shape shown in the job: {e}") from None


def _check(v, account, where, min_secs, max_secs):
    def bad(msg):
        raise ValueError(f"{where}.video{msg}")
    if not isinstance(v, dict) or not isinstance(v.get("scenes"), list):
        bad(" must be an object with title and scenes")
    if not 1 <= len(str(v.get("title", ""))) <= 70:
        bad(".title must be 1-70 characters")
    if not 2 <= len(v["scenes"]) <= 9:
        bad(".scenes: 2-9 scenes")
    cast, last = CAST[account], None
    for i, s in enumerate(v["scenes"]):
        at = f".scenes[{i}]"
        if s.get("place") not in PLACES:
            bad(f"{at}.place must be one of {', '.join(PLACES)}")
        secs = s.get("secs", 2.2)
        if not isinstance(secs, (int, float)) or not 0.8 <= secs <= 5:
            bad(f"{at}.secs must be 0.8-5")
        actors = s.get("actors") or []
        if len(actors) > 3 or len({a.get("at", "center") for a in actors}) < len(actors):
            bad(f"{at}.actors: at most 3, each in its own place")
        for a in actors:
            for key, allowed, default in (("who", cast, None), ("at", AT, "center"), ("mood", MOODS, "calm"),
                                          ("pose", POSES, "down"), ("move", MOVES, "idle")):
                if a.get(key, default) not in allowed:
                    bad(f"{at}.actors.{key} {a.get(key)!r} must be one of {', '.join(allowed)}")
        for p in s.get("props") or []:
            if _emoji(p.get("icon", "")) is None:
                bad(f"{at}.props.icon {p.get('icon')!r} must be one single emoji")
            if p.get("at", "center") not in AT or p.get("level", "floor") not in LEVELS or p.get("move", "idle") not in MOVES:
                bad(f"{at}.props: at {', '.join(AT)}; level {', '.join(LEVELS)}; move as for actors")
        say, note = s.get("say") or {}, s.get("note", "")
        if say and (say.get("who") not in {a.get("who") for a in actors} or not say.get("text")):
            bad(f"{at}.say needs text and a speaker who is in the scene")
        if len(say.get("text", "")) > 60 or len(note) > 50:
            bad(f"{at}: a line is at most 60 characters, a note 50")
        need = 0.5 + len((say.get("text", "") + " " + note).split()) / 4.5  # comfortable silent reading
        if secs + 0.05 < need:
            bad(f"{at}.secs {secs} is too short to read; needs {need:.1f}")
        if not actors and not s.get("props") and not note:
            bad(f"{at} is empty")
        if i == 0 and all(a.get("move") == "enter" for a in actors):
            bad(f"{at}: somebody must already be there; the first frame is the still people see before it plays")
        body = {k: s.get(k) for k in ("place", "actors", "props", "say", "note")}
        if body == last:
            bad(f"{at} repeats the scene before it")
        last = body
    total = seconds(v)
    if not min_secs <= total <= max_secs:
        bad(f" lasts {total:.1f}s; allowed {min_secs}-{max_secs}")
    return v


# ---------- drawing ----------

@lru_cache(maxsize=64)
def _font(size: int, black: bool = False) -> ImageFont.FreeTypeFont:
    home = Path.home() / ".local/share/fonts"
    names = ([str(home / "NotoSans-Black.ttf")] if black else []) + [
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf", "DejaVuSans-Bold.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    raise OSError("no usable font with Vietnamese glyphs")


@lru_cache(maxsize=128)
def _emoji(ch: str) -> Image.Image | None:
    """One emoji as a sticker with a white edge; None when it is not a single glyph we can draw."""
    if not ch or len(ch) > 8 or ch.isascii() or ch.isalpha():
        return None
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
        box = font.getbbox(ch)
        if not 60 < box[2] - box[0] < 160:
            return None
        img = Image.new("RGBA", (170, 170))
        ImageDraw.Draw(img).text((85, 85), ch, font=font, embedded_color=True, anchor="mm")
    except OSError:
        return None
    if not img.getbbox():
        return None
    edge = Image.new("RGBA", img.size)
    white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    mask = img.split()[3].point(lambda a: 255 if a > 40 else 0)
    for k in range(16):
        dx, dy = round(7 * math.cos(k * math.pi / 8)), round(7 * math.sin(k * math.pi / 8))
        edge.paste(white, (dx, dy), mask)
    return Image.alpha_composite(edge, img)


class Pen:
    """Wobbly ink on a canvas, inside a movable, scalable, rotatable frame."""

    def __init__(self, img, phase: int):
        self.img, self.d, self.rng = img, ImageDraw.Draw(img), random.Random(phase)
        self.x = self.y = 0.0
        self.sx = self.sy = 1.0
        self.rot = 0.0

    def frame(self, x=0.0, y=0.0, sx=1.0, sy=1.0, rot=0.0):
        self.x, self.y, self.sx, self.sy, self.rot = x, y, sx, sy, rot
        return self

    def pt(self, x, y):
        x, y = x * self.sx, y * self.sy
        c, s = math.cos(self.rot), math.sin(self.rot)
        return (self.x + x * c - y * s) * SS, (self.y + x * s + y * c) * SS

    def _smooth(self, pts, closed, wob):
        r = self.rng
        pts = [(x + r.uniform(-wob, wob), y + r.uniform(-wob, wob)) for x, y in pts]
        n, out = len(pts), []
        for i in range(n if closed else n - 1):
            p0, p1, p2, p3 = (pts[(i + k) % n] if closed else pts[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2))
            for j in range(8):
                t = j / 8
                out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                                 for a, b, c, d in zip(p0, p1, p2, p3)))
        out.append(out[0] if closed else pts[-1])
        return [self.pt(*p) for p in out]

    def shape(self, pts, fill=None, line=9, ink=INK, wob=2.2, closed=True):
        p = self._smooth(pts, closed, wob)
        if fill and closed:
            self.d.polygon(p, fill=fill)
        if line:
            self._stroke(p, line, ink)

    def _stroke(self, p, line, ink):
        w = max(1, round(line * SS * (abs(self.sx) + abs(self.sy)) / 2))
        self.d.line(p, fill=ink, width=w, joint="curve")
        for x, y in (p[0], p[-1]):
            self.d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=ink)

    def line(self, pts, line=9, ink=INK, wob=1.6):
        self.shape(pts, None, line, ink, wob, closed=False)

    def blob(self, cx, cy, rx, ry, fill, line=9, wob=2.2, n=12, ink=INK):
        self.shape([(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)],
                   fill, line, ink, wob)

    def box(self, x0, y0, x1, y1, fill, line=9, r=26, wob=2.0, ink=INK):
        r = min(r, abs(x1 - x0) / 2.2, abs(y1 - y0) / 2.2)
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        k = r * 0.29
        self.shape([(x0 + r, y0), (mx, y0), (x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r), (x1, my), (x1, y1 - r), (x1 - k, y1 - k),
                    (x1 - r, y1), (mx, y1), (x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r), (x0, my), (x0, y0 + r), (x0 + k, y0 + k)],
                   fill, line, ink, wob)

    def limb(self, pts, fill, width=30):
        self.line(pts, width + 16, INK, 1.2)
        self.line(pts, width, fill, 0)

    def dot(self, x, y, r, fill=INK):
        self.blob(x, y, r, r, fill, 0, 0.6, 10)


def _face(p: Pen, mood, talk, cx=0, cy=0, gap=58, k=1.0, patch=None):
    """Eyes, brows, mouth. `patch`: the raccoon's dark eye mask, so the eyes are drawn light."""
    e = [cx - gap * k, cx + gap * k]
    lit = (255, 250, 240) if patch else INK
    for i, x in enumerate(e):
        s = -1 if i == 0 else 1
        if mood == "happy":
            p.line([(x - 20 * k, cy + 6 * k), (x, cy - 14 * k), (x + 20 * k, cy + 6 * k)], 9, lit)
        elif mood in ("sleep", "cry"):
            p.line([(x - 20 * k, cy - 2 * k), (x, cy + 10 * k), (x + 20 * k, cy - 2 * k)], 9, lit)
            if mood == "cry":
                p.line([(x, cy + 22 * k), (x + s * 5, cy + 58 * k), (x + s * 2, cy + 96 * k)], 15, (110, 190, 245))
        elif mood == "shock":
            p.blob(x, cy, 29 * k, 33 * k, (255, 255, 255), 7)
            p.dot(x, cy, 7 * k)
        elif mood in ("tired", "smug"):
            p.blob(x, cy + 2, 21 * k, 21 * k, (255, 255, 255), 6)
            p.dot(x + (8 * k if mood == "smug" else 0), cy + 9 * k, 9 * k)
            p.line([(x - 26 * k, cy - 4 * k), (x, cy - 7 * k), (x + 26 * k, cy - 4 * k)], 12, lit if patch else INK)
            if mood == "tired":
                p.line([(x - 17 * k, cy + 34 * k), (x, cy + 40 * k), (x + 17 * k, cy + 34 * k)], 5, lit if patch else (120, 100, 130))
        else:
            if patch:
                p.dot(x, cy, 17 * k, (255, 250, 240))
            p.dot(x, cy, 11 * k)
        if mood == "angry":
            p.line([(x - s * 28 * k, cy - 22 * k), (x + s * 26 * k, cy - 46 * k)], 11, INK)
        if mood in ("sad", "cry"):
            p.line([(x - s * 24 * k, cy - 50 * k), (x + s * 24 * k, cy - 32 * k)], 9, INK)
    my = cy + 60 * k
    if talk:
        p.blob(cx, my, 24 * k, (10 + 16 * talk) * k, (150, 48, 62), 8)
    elif mood == "happy":
        p.shape([(cx - 34 * k, my - 10 * k), (cx, my - 6 * k), (cx + 34 * k, my - 10 * k), (cx + 20 * k, my + 20 * k),
                 (cx, my + 28 * k), (cx - 20 * k, my + 20 * k)], (150, 48, 62), 8)
    elif mood == "shock":
        p.blob(cx, my + 6 * k, 16 * k, 22 * k, (150, 48, 62), 8)
    elif mood in ("sad", "cry", "angry"):
        p.line([(cx - 26 * k, my + 12 * k), (cx, my - 6 * k), (cx + 26 * k, my + 12 * k)], 9)
    elif mood == "smug":
        p.line([(cx - 24 * k, my + 4 * k), (cx + 6 * k, my + 8 * k), (cx + 32 * k, my - 12 * k)], 9)
    elif mood == "sleep":
        p.blob(cx, my, 11 * k, 9 * k, (150, 48, 62), 6)
    else:  # calm, tired: the deadpan line
        p.line([(cx - 24 * k, my), (cx + 24 * k, my)], 9, wob=1)


ARMS = {  # (left hand, right hand) from the shoulders at (-+78, -205)
    "down": ((-122, -92), (122, -92)), "up": ((-206, -396), (206, -396)), "wave": ((-122, -92), (214, -372)),
    "shrug": ((-178, -232), (178, -232)), "point": ((-122, -92), (206, -226)), "hip": ((-78, -118), (78, -118)),
}


def _arms(p: Pen, pose, sleeve, hand, t, y=-205, x=78):
    for s, (hx, hy) in zip((-1, 1), ARMS[pose]):
        if pose == "wave" and s == 1:
            hx += 24 * math.sin(t * 11)
        if pose == "up":
            hy += 12 * math.sin(t * 13 + s)
        ex, ey = (s * x + hx) / 2 + s * 26, (y + hy) / 2 + 12
        p.limb([(s * x, y), (ex, ey), (hx, hy)], sleeve)
        p.blob(hx, hy, 21, 20, hand, 8)


def _legs(p: Pen, colour, t, walking, foot=(60, 52, 70)):
    for s in (-1, 1):
        lift = max(0, math.sin(t * 14 + (0 if s == 1 else math.pi))) * 34 if walking else 0
        p.limb([(s * 40, -60), (s * 42, -28 - lift)], colour, 30)
        p.blob(s * 48, -12 - lift, 34, 17, foot, 8)


def _person(p: Pen, who, mood, pose, talk, t, walking):
    top = ROLE_COLOURS[who]
    hair = {"tam": (104, 66, 44), "sep": (40, 38, 50), "ban": (90, 50, 40), "me": (62, 46, 52), "ngoai": (206, 208, 214)}[who]
    if who == "me":
        for a in range(9):
            p.blob(-168 + a * 42, -420 + abs(a - 4) * 20, 56, 56, hair, 9)
    if who in ("ban", "ngoai"):
        p.blob(0, -548, 58, 52, hair, 9)
    _legs(p, (70, 74, 100) if who != "tam" else (170, 122, 72), t, walking)
    _arms(p, pose, top, SKIN, t)
    p.shape([(-78, -238), (0, -250), (78, -238), (98, -130), (90, -52), (0, -44), (-90, -52), (-98, -130)], top)
    if who == "sep":
        p.shape([(-13, -236), (13, -236), (22, -130), (0, -104), (-22, -130)], (208, 66, 66), 7)
    if who == "tam":
        p.line([(-56, -70), (0, -62), (56, -70)], 6, (48, 96, 156))
    if who == "ngoai":
        for x, y in ((-44, -180), (30, -200), (50, -110), (-26, -100)):
            p.dot(x, y, 11, (246, 226, 130))
    for s in (-1, 1):
        p.blob(s * 158, -372, 24, 30, SKIN, 8)
    p.blob(0, -378, 162, 142, SKIN)
    if who == "tam":  # curls
        for x, y, r in ((-138, -440, 44), (-96, -494, 52), (-34, -522, 56), (36, -522, 56), (98, -492, 52), (138, -438, 44),
                        (-62, -466, 40), (6, -478, 44), (68, -466, 38)):
            p.blob(x, y, r, r, hair, 8)
        for x, y, r in ((-62, -468, 30), (6, -482, 34), (68, -470, 28), (-34, -505, 40), (40, -505, 40), (-96, -480, 34), (98, -480, 34)):
            p.blob(x, y, r, r, hair, 0)
    elif who == "me":
        for a in range(7):
            p.blob(-126 + a * 42, -490 + abs(a - 3) * 14, 44, 42, hair, 8)
    else:
        p.shape([(-160, -400), (-150, -486), (-80, -532), (0, -540), (80, -532), (150, -486), (160, -400),
                 (112, -452), (30, -470), (-40, -446), (-110, -454)], hair)
    _face(p, mood, talk, 0, -372)
    if who in ("sep", "ngoai"):
        for s in (-1, 1):
            p.blob(s * 58, -372, 43, 38, None, 7)
        p.line([(-15, -374), (15, -374)], 7)


def _animal(p: Pen, who, mood, pose, talk, t, walking):
    c = ROLE_COLOURS[who]
    if who == "goy":
        cream, dark = (255, 246, 233), (84, 78, 100)
        wag = 14 * math.sin(t * 5)
        p.limb([(70, -80), (160, -90), (206 + wag, -190), (180 + wag, -262)], c, 54)
        for q in ((172, -118), (206 + wag, -192)):
            p.blob(q[0], q[1], 32, 15, dark, 0)
        for s in (-1, 1):
            p.shape([(s * 70, -482), (s * 116, -560), (s * 168, -520), (s * 156, -430)], dark)
        _legs(p, dark, t, walking, dark)
        _arms(p, pose, c, dark, t)
        p.shape([(-78, -238), (0, -250), (78, -238), (104, -126), (88, -52), (0, -44), (-88, -52), (-104, -126)], c)
        p.blob(0, -128, 58, 66, cream, 0)
        p.shape([(-176, -376), (-150, -470), (-70, -516), (0, -522), (70, -516), (150, -470), (176, -376), (120, -290), (0, -256), (-120, -290)], c)
        p.shape([(-158, -372), (-110, -440), (-30, -420), (0, -468), (30, -420), (110, -440), (158, -372), (96, -296), (0, -268), (-96, -296)], cream, 0)
        for s in (-1, 1):
            p.shape([(s * 22, -396), (s * 60, -430), (s * 118, -396), (s * 134, -346), (s * 78, -340), (s * 30, -356)], dark, 0)
        p.blob(0, -342, 20, 14, INK, 0)
        _face(p, mood, talk, 0, -382, 66, 0.92, patch=dark)
        for s in (-1, 1):  # bow tie
            p.shape([(0, -244), (s * 56, -274), (s * 60, -214)], (243, 146, 55), 8)
        p.blob(0, -244, 15, 15, (243, 146, 55), 8)
        p.shape([(-84, -500), (-78, -612), (-30, -622), (0, -606), (30, -622), (78, -612), (84, -500)], (56, 128, 92))
        p.shape([(-146, -494), (0, -522), (146, -494), (120, -472), (0, -488), (-120, -472)], (56, 128, 92))
        p.shape([(-83, -520), (0, -536), (83, -520), (84, -498), (0, -514), (-84, -498)], (36, 88, 64), 0)
        return
    if who == "meo":
        for s in (-1, 1):
            p.shape([(s * 60, -480), (s * 142, -566), (s * 158, -410)], c)
        wag = 20 * math.sin(t * 4)
        p.limb([(76, -70), (170, -86), (190 + wag, -220)], c, 26)
    feet = (244, 142, 52) if who == "vit" else c
    _legs(p, feet, t, walking, feet)
    _arms(p, pose, c, c, t)
    p.shape([(-78, -238), (0, -250), (78, -238), (106, -126), (90, -52), (0, -44), (-90, -52), (-106, -126)], c)
    p.blob(0, -122, 56, 62, (255, 246, 226), 0)
    p.blob(0, -378, 164, 140, c)
    if who == "meo":
        for x in (-30, 0, 30):
            p.line([(x, -512), (x * 0.8, -474)], 9, (206, 118, 48))
        for s in (-1, 1):
            for dy in (-14, 14):
                p.line([(s * 112, -334 + dy / 2), (s * 196, -340 + dy * 1.6)], 6)
        _face(p, mood, talk, 0, -386)
        p.blob(0, -350, 13, 9, (226, 110, 122), 5)
    else:
        _face(p, mood, talk, 0, -404, 66, 0.9)
        p.shape([(-62, -352), (0, -372), (62, -352), (48, -326 + 16 * talk), (0, -314 + 26 * talk), (-48, -326 + 16 * talk)], (244, 142, 52))
        p.line([(-46, -342), (0, -336), (46, -342)], 6)
        p.shape([(-214, -448), (-110, -524), (0, -606), (110, -524), (214, -448), (100, -432), (0, -426), (-100, -432)], (238, 206, 140))
        for q in (0.34, 0.66):  # rings of the leaf hat
            p.line([(-214 * q, -606 + 158 * q), (0, -606 + 176 * q), (214 * q, -606 + 158 * q)], 5, (190, 150, 86))


def _object(p: Pen, who, mood, pose, talk, t, walking):
    c = ROLE_COLOURS[who]
    dark = (76, 80, 96)
    _legs(p, dark, t, walking, dark)
    _arms(p, pose, dark, (250, 250, 250), t, -190, 112)
    if who == "pin":
        p.box(-44, -492, 44, -440, (200, 206, 216))
        p.box(-122, -450, 122, -54, (250, 250, 250), r=40)
        low = mood != "happy"  # his battery is only ever full when it smiles
        p.box(-102, -128 if low else -330, 102, -74, (236, 92, 84) if low else c, 0, 24)
        _face(p, mood, talk, 0, -290)
    elif who == "lap":
        p.box(-196, -440, 196, -138, (60, 66, 84))
        p.box(-172, -416, 172, -164, (206, 232, 244), 6, 14)
        p.shape([(-206, -140), (206, -140), (238, -70), (0, -62), (-238, -70)], c)
        _face(p, mood, talk, 0, -316)
    elif who == "phe":
        p.line([(30, -450), (52, -580), (108, -600)], 18, (236, 92, 84))
        p.shape([(-124, -426), (0, -434), (124, -426), (96, -60), (0, -52), (-96, -60)], (232, 240, 244))
        p.shape([(-112, -330), (0, -322), (112, -330), (92, -70), (0, -62), (-92, -70)], c, 0)
        p.box(-140, -462, 140, -418, (250, 250, 250), r=20)
        _face(p, mood, talk, 0, -264)
    elif who == "ghe":
        p.box(-142, -500, 142, -200, c, r=70)
        p.box(-172, -190, 172, -110, c, r=36)
        p.limb([(0, -108), (0, -60)], dark, 26)
        _face(p, mood, talk, 0, -372)
    else:  # sac: plug with two prongs and a cable
        for s in (-1, 1):
            p.box(s * 46 - 13, -500, s * 46 + 13, -400, (200, 206, 216), 7, 8)
        p.box(-120, -420, 120, -90, c, r=50)
        p.line([(0, -88), (90, -40), (170, -70), (250, -20)], 16, (90, 94, 110))
        _face(p, mood, talk, 0, -280)


def _spot(at, crowd):
    """Three in a scene stand further apart (and are drawn smaller)."""
    return {"left": 205, "center": 540, "right": 875}[at] if crowd else AT[at]


def _actor(p: Pen, a, t, secs, talk, crowd=False):
    who, mood, move = a["who"], a.get("mood", "calm"), a.get("move", "idle")
    q = min(1.0, t / max(secs * 0.55, 0.5))
    ease = 1 - (1 - q) ** 3
    x, y, sx, sy, rot = _spot(a.get("at", "center"), crowd), FLOOR, 1.0, 1.0, 0.0
    breathe = 0.012 * math.sin(t * 5 + x)
    sx, sy = 1 - breathe, 1 + breathe
    side = -1 if x < 540 else 1
    walking = False
    if move == "hop":
        j = abs(math.sin(t * 7))
        y -= 70 * j
        sy *= 0.94 + 0.08 * j
    elif move == "shake":
        x += 9 * math.sin(t * 46)
    elif move == "enter":
        x += side * 620 * (1 - ease)
        walking = q < 0.8
    elif move == "leave":
        x += side * 820 * (t / secs) ** 2
        walking = True
    elif move == "spin":
        sx *= math.cos(min(t, 1.2) * 2 * math.pi / 0.6) or 0.01
    elif move == "grow":
        sx, sy = sx * (0.55 + 0.6 * ease), sy * (0.55 + 0.6 * ease)
    elif move == "shrink":
        sx, sy = sx * (1 - 0.6 * ease), sy * (1 - 0.6 * ease)
    elif move == "sink":  # melting into the floor
        sx, sy = sx * (1 + 0.5 * ease), sy * (1 - 0.72 * ease)
    elif move == "float":
        y -= 130 * ease + 18 * math.sin(t * 3)
    elif move == "fall":
        k = min(1.0, (t / 0.45) ** 2)
        rot, x, y = side * (math.pi / 2) * k, x - side * 270 * k, y - 130 * k
    elif move == "lie":
        rot, y = -math.pi / 2, y - 150
        x += 260
    pop = min(1.0, t / 0.16)  # each cut lands with a small squash
    sy *= 0.93 + 0.07 * pop
    size = 0.8 if crowd else 1.08
    p.frame(x, y, size * (sx if abs(sx) > 0.04 else 0.04), size * sy, rot)
    if move not in ("float", "lie", "fall"):
        p.d.ellipse([v * SS for v in (x - 140 * abs(sx), FLOOR - 12, x + 140 * abs(sx), FLOOR + 22)], fill=_SHADE)
    draw = _object if who in CAST["B"] and who not in ("tam", "sep", "ban") else _animal if who in ("goy", "vit", "meo") else _person
    draw(p, who, mood, a.get("pose", "down"), talk, t, walking)
    if mood == "sleep":
        f = _font(64 * SS)
        for k in range(2):
            u = (t * 0.7 + k * 0.5) % 1
            p.d.text(((x + 150 + 60 * u) * SS, (y - 600 - 90 * u) * SS), "z", font=f, fill=INK, anchor="mm")
    p.frame()


_SHADE = (206, 190, 178)
WALLS = {"A": {"nha": (255, 236, 206), "bep": (222, 240, 222), "phongngu": (112, 108, 158), "duong": (196, 230, 246), "vanphong": (240, 232, 220),
               "lop": (238, 236, 206), "hop": (74, 66, 96), "trong": (255, 224, 214)},
         "B": {"nha": (214, 236, 232), "bep": (240, 236, 206), "phongngu": (66, 92, 118), "duong": (190, 228, 236), "vanphong": (206, 232, 232),
               "lop": (232, 238, 214), "hop": (36, 62, 76), "trong": (255, 226, 120)}}
FLOORS = {"nha": (228, 186, 142), "bep": (236, 224, 200), "phongngu": (92, 84, 122), "duong": (176, 178, 186), "vanphong": (196, 200, 206),
          "lop": (214, 178, 138), "hop": (54, 46, 62), "trong": None}


def _backdrop(account, place, phase) -> Image.Image:
    wall = WALLS[account][place]
    img = Image.new("RGB", (W * SS, H * SS), wall)
    p = Pen(img, phase)
    soft = tuple(round(c * 0.86) for c in wall)
    fl = FLOORS[place]
    if fl:
        y = FLOOR - 110
        p.d.rectangle((0, y * SS, W * SS, H * SS), fill=fl)
        p.line([(-20, y), (360, y), (720, y), (1100, y)], 8, wob=2)
    kw = {"ink": tuple(round(c * 0.62) for c in wall), "line": 7}
    if place == "nha":
        p.box(90, 880, 330, 1180, (255, 252, 240), **kw)
        p.line([(210, 882), (210, 1178)], 6, kw["ink"])
        p.box(800, 900, 990, 1050, (250, 206, 160), **kw)
        p.box(-60, 1250, 300, 1410, soft, **kw)
    elif place == "bep":
        p.box(790, 820, 1040, 1410, (250, 252, 252), **kw)
        p.line([(792, 1010), (1038, 1010)], 6, kw["ink"])
        p.box(-40, 1200, 380, 1410, soft, **kw)
        p.box(60, 900, 340, 1040, soft, **kw)
    elif place == "phongngu":
        p.blob(900, 900, 62, 62, (255, 240, 190), 0)
        p.blob(872, 886, 54, 54, wall, 0)
        p.box(80, 860, 330, 1110, tuple(round(c * 0.8) for c in wall), **kw)
        p.box(560, 1300, 1130, 1420, (190, 170, 214), **kw)
    elif place == "duong":
        for x0, x1, y0 in ((-30, 200, 960), (220, 420, 1070), (690, 900, 1010), (910, 1110, 900)):
            p.box(x0, y0, x1, 1410, soft, r=8, **kw)
            for wy in range(int(y0) + 50, 1340, 90):
                p.box(x0 + 55, wy, x0 + 100, wy + 42, (255, 250, 220), r=6, line=4, ink=kw["ink"])
        p.blob(300, 900, 90, 34, (255, 255, 255), 0)
        p.blob(660, 860, 110, 38, (255, 255, 255), 0)
    elif place == "vanphong":
        p.box(700, 860, 1000, 1130, (246, 252, 255), **kw)
        for yy in range(900, 1120, 44):
            p.line([(706, yy), (994, yy)], 4, kw["ink"])
        p.blob(210, 940, 74, 74, (255, 255, 255), 7, ink=kw["ink"])
        p.line([(210, 940), (210, 894)], 7, kw["ink"])
        p.line([(210, 940), (244, 956)], 7, kw["ink"])
        p.box(-40, 1260, 260, 1410, soft, **kw)
    elif place == "lop":
        p.box(170, 860, 910, 1190, (70, 118, 98), line=12, ink=(150, 110, 74))
        p.line([(230, 930), (420, 926), (560, 934)], 6, (220, 236, 226))
        p.line([(230, 990), (380, 986)], 6, (220, 236, 226))
    elif place == "hop":
        for r in range(8, 0, -1):
            m = 1 + 0.07 * (8 - r)
            p.d.ellipse([v * SS for v in (540 - r * 78, 1180 - r * 52, 540 + r * 78, 1180 + r * 52)], fill=tuple(min(255, round(c * m)) for c in wall))
        p.line([(540, 820), (540, 868)], 8, (20, 24, 30))
        p.shape([(470, 930), (500, 868), (580, 868), (610, 930)], (255, 209, 64), 8)
    return img


def _wrap(font, text, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and font.getlength(trial) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def _balanced(font, text, width):
    """Wrap to the fewest lines, then narrow so no line is left with one lonely word."""
    lines = _wrap(font, text, width)
    n = len(lines)
    for w in range(int(width), int(width * 0.45), -20):
        trial = _wrap(font, text, w)
        if len(trial) > n:
            break
        lines = trial
    return lines


def _text(p: Pen, account, scene, v, t):
    dark = scene["place"] in ("phongngu", "hop")
    for size in (78, 70, 62, 54):  # the title: always there, always readable
        f = _font(size * SS, True)
        lines = _balanced(f, v["title"], 900 * SS)
        if len(lines) <= 3:
            break
    lh, y = int(size * 1.34), 300
    for ln in lines:
        p.d.text((W / 2 * SS, y * SS), ln, font=f, fill=(255, 252, 244) if dark else INK, anchor="ma",
                 stroke_width=9 * SS // 2, stroke_fill=(30, 28, 40) if dark else (255, 255, 255))
        y += lh
    say, note = scene.get("say") or {}, scene.get("note", "")
    if say:
        actor = next(a for a in scene["actors"] if a["who"] == say["who"])
        crowd = len(scene["actors"]) > 2
        ax = _spot(actor.get("at", "center"), crowd)
        f = _font(54 * SS)
        lines = _balanced(f, say["text"], 700 * SS)
        w = max(f.getlength(x) for x in lines) / SS + 84
        h = len(lines) * 72 + 52
        cx = min(max(ax, 60 + w / 2), W - 60 - w / 2)
        bottom = 990 if crowd else 846
        g = min(1.0, 0.7 + t * 2.4)
        p.frame(cx, bottom, g, g)
        p.box(-w / 2, -h, w / 2, 0, (255, 255, 255), 8, 44)
        tx = max(-w / 2 + 60, min(w / 2 - 60, ax - cx))
        p.shape([(tx - 26, -7), (tx + 26, -7), (tx + 6, 44)], (255, 255, 255), 0, wob=0)
        p.line([(tx - 26, -2), (tx + 6, 44), (tx + 26, -2)], 8, wob=1)
        p.frame()
        if g >= 1:
            for i, ln in enumerate(lines):
                p.d.text((cx * SS, (bottom - h + 24 + i * 72) * SS), ln, font=f, fill=INK, anchor="ma")
    if note:
        f = _font(46 * SS)
        w = f.getlength(note) / SS + 56
        p.box(540 - w / 2, 1556, 540 + w / 2, 1632, (255, 214, 70), 7, 20)
        p.d.text((540 * SS, 1593 * SS), note, font=f, fill=INK, anchor="mm")


def _prop(p: Pen, spec, t, secs):
    img = _emoji(spec["icon"])
    size, x, y, rot = 460.0 if spec.get("big") else 230.0, float(AT[spec.get("at", "center")]), float(LEVELS[spec.get("level", "floor")]), 0.0
    move, q = spec.get("move", "idle"), min(1.0, t / max(secs * 0.7, 0.5))
    side = -1 if x < 540 else 1
    if spec.get("big") and spec.get("level", "floor") == "floor":
        y -= 110  # clear of the note
    if move == "hop":
        y -= 60 * abs(math.sin(t * 7))
    elif move == "shake":
        rot = 9 * math.sin(t * 40)
    elif move == "enter":
        x += side * 600 * (1 - q) ** 2
    elif move == "leave":
        x += side * 820 * (t / secs) ** 2
    elif move == "spin":
        rot = -t * 260
    elif move == "grow":
        size *= 0.5 + 1.7 * q
        y -= 80 * q
    elif move == "shrink":
        size *= 1.3 - 1.0 * q
    elif move == "float":
        y -= 160 * q
        rot = 8 * math.sin(t * 3)
    elif move == "fall":
        y = min(LEVELS["floor"], LEVELS["air"] - 200 + 1700 * t * t)
    elif move == "sink":
        y += 90 * q
    else:
        rot = 3 * math.sin(t * 4 + x)
    im = img.resize((int(size * SS), int(size * SS)), Image.Resampling.LANCZOS)
    if rot:
        im = im.rotate(rot, Image.Resampling.BICUBIC, expand=True)
    p.img.paste(im, (int(x * SS - im.width / 2), int(y * SS - im.height / 2)), im)


def frame(v: dict, account: str, i: int, t: float, n: int) -> Image.Image:
    """Drawing number `n`, `t` seconds into scene `i`."""
    global _SHADE
    s = v["scenes"][i]
    secs, phase = float(s.get("secs", 2.2)), (n // 2) % 3
    img = _cached_backdrop(account, s["place"], phase).copy()
    fl = FLOORS[s["place"]] or WALLS[account][s["place"]]
    _SHADE = tuple(round(c * 0.84) for c in fl)
    p = Pen(img, phase * 97 + i)
    say = s.get("say") or {}
    speaking = say and t < 0.15 + 0.16 * len(say["text"].split()) + 0.3
    for spec in s.get("props") or []:
        if spec.get("level", "floor") != "hand":
            _prop(p, spec, t, secs)
    crowd = len(s.get("actors") or []) > 2
    for a in s.get("actors") or []:
        talk = abs(math.sin(t * 15)) if speaking and say["who"] == a["who"] else 0
        _actor(p, a, t, secs, talk if talk > 0.25 else 0, crowd)
    for spec in s.get("props") or []:  # things in hand sit in front
        if spec.get("level") == "hand":
            _prop(p, spec, t, secs)
    _text(p, account, s, v, t if i else t + 1)  # frame 1 is the still people see before it plays: no empty bubble
    return img.resize((W, H), Image.Resampling.BOX)


@lru_cache(maxsize=12)
def _cached_backdrop(account, place, phase):
    return _backdrop(account, place, phase)


# ---------- sound: made here too, so nothing to license ----------

def _soundtrack(v: dict, account: str, out: Path) -> None:
    total = int((seconds(v) + 0.05) * RATE)
    buf = array.array("f", bytes(4 * total))

    def note(at, freq, dur, vol, decay=6.0, wave_="sine", slide=0.0):
        a, n = int(at * RATE), int(dur * RATE)
        ph = 0.0
        for k in range(max(0, a), min(total, a + n)):
            u = (k - a) / RATE
            ph += (freq + slide * u) / RATE
            x = math.sin(2 * math.pi * ph)
            if wave_ == "soft":
                x += 0.35 * math.sin(4 * math.pi * ph) + 0.15 * math.sin(6 * math.pi * ph)
            env = min(1.0, u / 0.006) * math.exp(-decay * u) * min(1.0, (dur - u) / 0.01)
            buf[k] += vol * env * x

    step, scale = (0.3, [0, 4, 7, 9, 7, 4]) if account == "A" else (0.25, [0, 7, 3, 7, 10, 7])
    base, k = (262, 0) if account == "A" else (220, 0)
    while k * step < total / RATE:  # a plain plucked loop, quiet
        note(k * step, base * 2 ** (scale[k % 6] / 12), 0.28, 0.07, 9, "soft")
        if k % 4 == 0:
            note(k * step, base / 2, 0.3, 0.09, 8, "soft")
        k += 1
    at = 0.0
    for i, s in enumerate(v["scenes"]):
        if i:
            note(at, 520, 0.09, 0.2, 18, slide=2600)  # pop on the cut
        say = s.get("say") or {}
        if say:
            r = random.Random(say["text"])
            for w_ in range(len(say["text"].split())):  # one blip per syllable
                note(at + 0.15 + 0.16 * w_, PITCH[say["who"]] * r.uniform(0.86, 1.2), 0.12, 0.26, 12, "soft", r.uniform(-300, 300))
        moves = {a.get("move") for a in (s.get("actors") or []) + (s.get("props") or [])}
        if "fall" in moves:
            note(at + 0.42, 95, 0.3, 0.5, 12)
        if "shake" in moves:
            for q in range(6):
                note(at + q * 0.09, 150, 0.06, 0.2, 20)
        if "grow" in moves:
            note(at, 260, 0.6, 0.14, 2, slide=700)
        if moves & {"sink", "shrink"}:
            note(at, 620, 0.7, 0.14, 2, slide=-560)
        at += float(s.get("secs", 2.2))
    pcm = array.array("h", (int(max(-1.0, min(1.0, x)) * 30000) for x in buf))
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(pcm.tobytes())


def render(v: dict, account: str, out: Path) -> Path:
    """Draw the storyboard to `out` (MP4: H.264, AAC, moov at the front, as the Threads API asks)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + ".part.mp4")
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "s.wav"
        _soundtrack(v, account, wav)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(DRAW_FPS), "-i", "-",
               "-i", str(wav), "-r", str(OUT_FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "25", "-pix_fmt", "yuv420p",
               "-g", str(OUT_FPS * 2), "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest",
               "-use_editlist", "0", "-movflags", "+faststart", str(tmp)]
        try:
            ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        except FileNotFoundError:
            raise SystemExit("ffmpeg not found; videos are rendered on the local machine only")
        n, start = 0, 0.0
        for i, s in enumerate(v["scenes"]):
            end = start + float(s.get("secs", 2.2))
            while n / DRAW_FPS < end - 1e-6:
                ff.stdin.write(frame(v, account, i, n / DRAW_FPS - start, n).tobytes())
                n += 1
            start = end
        ff.stdin.close()
        if ff.wait():
            raise SystemExit("ffmpeg failed to encode the video")
    tmp.replace(out)
    return out


def cover(v: dict, account: str, out: Path) -> Path:
    """The first frame as a PNG, for a quick look."""
    out.parent.mkdir(parents=True, exist_ok=True)
    frame(v, account, 0, 0.0, 0).save(out)
    return out
