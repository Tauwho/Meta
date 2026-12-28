"""The pictures of the cartoons: ink lines, characters, faces, rooms and a camera. Pillow only; no footage, no stock.

The world is 1080 x 1920 with the floor at FLOOR; a camera looks at part of it (video.py decides which). Lines "boil"
(are redrawn slightly differently) like hand-drawn animation. Things people can hold or look at live in props.py.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, SS = 1080, 1920, 2     # drawn at 2x, then scaled down for smooth lines
FLOOR = 1520                 # feet
WALL = FLOOR - 110           # where wall meets floor
INK = (38, 32, 44)
BLEED = 320                  # backdrop drawn beyond the frame, for camera moves

ROLE_COLOURS = {
    "goy": (150, 146, 164), "vit": (250, 250, 246), "meo": (246, 170, 96), "me": (178, 122, 192), "ngoai": (120, 170, 150),
    "tam": (74, 134, 200), "sep": (245, 245, 248), "ban": (118, 206, 178), "pin": (122, 208, 128), "lap": (170, 184, 202),
    "phe": (196, 146, 104), "ghe": (92, 104, 140), "sac": (250, 250, 250), "nao": (246, 164, 178),
}
SKIN = (250, 214, 184)
MOUTH, TONGUE = (150, 48, 62), (236, 120, 124)
HEAD = {"pin": -290, "lap": -316, "phe": -264, "ghe": -372, "sac": -280, "nao": -230}   # face height; everyone else -378
TOP = {"goy": -624, "vit": -608, "meo": -568, "me": -560, "ngoai": -602, "ban": -602, "tam": -580, "sep": -542,
       "pin": -494, "lap": -444, "phe": -602, "ghe": -502, "sac": -502, "nao": -372}


@lru_cache(maxsize=64)
def font(size: int, black: bool = False) -> ImageFont.FreeTypeFont:
    home = Path.home() / ".local/share/fonts"
    names = ([str(home / "NotoSans-Black.ttf"), "/usr/share/fonts/truetype/noto/NotoSans-Black.ttf"] if black else []) + [
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", "C:/Windows/Fonts/segoeuib.ttf", "DejaVuSans-Bold.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    raise OSError("no usable font with Vietnamese glyphs")


def out_back(q: float) -> float:
    """0 -> 1 with a small overshoot: a move that lands."""
    q = max(0.0, min(1.0, q)) - 1
    return 1 + 2.7 * q ** 3 + 1.7 * q ** 2


def ease(q: float) -> float:
    q = max(0.0, min(1.0, q))
    return q * q * (3 - 2 * q)


class Pen:
    """Wobbly ink on a canvas. `m` maps drawing coordinates to frame pixels; push/pop nest a figure inside the camera."""

    def __init__(self, img, seed: int, m=(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)):
        self.img, self.d, self.rng = img, ImageDraw.Draw(img), random.Random(seed)
        self.m, self.stack, self.flat = m, [], None

    def push(self, x=0.0, y=0.0, sx=1.0, sy=1.0, rot=0.0):
        a, b, c, d, e, f = self.m
        self.stack.append(self.m)
        co, si = math.cos(rot), math.sin(rot)
        la, lb, lc, ld = co * sx, si * sx, -si * sy, co * sy
        self.m = (a * la + c * lb, b * la + d * lb, a * lc + c * ld, b * lc + d * ld, a * x + c * y + e, b * x + d * y + f)
        return self

    def pop(self):
        self.m = self.stack.pop()

    @property
    def scale(self):
        a, b, c, d, _, _ = self.m
        return math.sqrt(abs(a * d - b * c)) or 0.01

    def at(self, x, y):
        a, b, c, d, e, f = self.m
        return a * x + c * y + e, b * x + d * y + f

    def _smooth(self, pts, closed, wob):
        r, (a, b, c, d, e, f) = self.rng, self.m
        wob /= max(1.0, self.scale) ** 0.5
        pts = [(x + r.uniform(-wob, wob), y + r.uniform(-wob, wob)) for x, y in pts]
        pts = [((a * x + c * y + e) * SS, (b * x + d * y + f) * SS) for x, y in pts]
        n, out = len(pts), []
        if n == 2:
            return pts
        for i in range(n if closed else n - 1):
            p0, p1, p2, p3 = (pts[(i + k) % n] if closed else pts[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2))
            for j in range(8):
                t = j / 8
                t2, t3 = t * t, t * t * t
                k0, k1, k2, k3 = -t + 2 * t2 - t3, 2 - 5 * t2 + 3 * t3, t + 4 * t2 - 3 * t3, t3 - t2
                out.append((0.5 * (p0[0] * k0 + p1[0] * k1 + p2[0] * k2 + p3[0] * k3),
                            0.5 * (p0[1] * k0 + p1[1] * k1 + p2[1] * k2 + p3[1] * k3)))
        out.append(out[0] if closed else pts[-1])
        return out

    def shape(self, pts, fill=None, line=9, ink=INK, wob=2.2, closed=True):
        if self.flat:
            fill, ink = fill and self.flat, self.flat
        p = self._smooth(pts, closed, wob)
        if fill and closed:
            self.d.polygon(p, fill=fill)
        if line:
            w = max(1, round(line * SS * self.scale ** 0.9))
            self.d.line(p, fill=ink, width=w, joint="curve")
            for x, y in (p[0], p[-1]):
                self.d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=ink)

    def line(self, pts, line=9, ink=INK, wob=1.6):
        self.shape(pts, None, line, ink, wob, closed=False)

    def blob(self, cx, cy, rx, ry, fill, line=9, wob=2.2, n=12, ink=INK):
        self.shape([(cx + rx * math.cos(2 * math.pi * k / n), cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)],
                   fill, line, ink, wob)

    def poly(self, pts, fill, line=9, ink=INK, wob=1.6):
        """Straight edges."""
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            out += [(x0, y0), (x0 * 0.98 + x1 * 0.02, y0 * 0.98 + y1 * 0.02), ((x0 + x1) / 2, (y0 + y1) / 2),
                    (x0 * 0.02 + x1 * 0.98, y0 * 0.02 + y1 * 0.98)]
        self.shape(out, fill, line, ink, wob)

    def box(self, x0, y0, x1, y1, fill, line=9, r=26, wob=2.0, ink=INK):
        r = min(r, abs(x1 - x0) / 2.2, abs(y1 - y0) / 2.2)
        mx, my, k = (x0 + x1) / 2, (y0 + y1) / 2, r * 0.29
        self.shape([(x0 + r, y0), (mx, y0), (x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r), (x1, my), (x1, y1 - r), (x1 - k, y1 - k),
                    (x1 - r, y1), (mx, y1), (x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r), (x0, my), (x0, y0 + r), (x0 + k, y0 + k)],
                   fill, line, ink, wob)

    def limb(self, pts, fill, width=30):
        self.line(pts, width + 16, INK, 1.2)
        self.line(pts, width, fill, 0)

    def dot(self, x, y, r, fill=INK):
        self.blob(x, y, r, r, fill, 0, 0.6, 10)

    def text(self, x, y, s, size, fill=INK, black=False):
        """Lettering that belongs to a thing in the picture (a clock, a phone); it moves with the camera."""
        px, py = self.at(x, y)
        f = font(max(8, round(size * self.scale * SS)), black)
        self.d.text((px * SS, py * SS), s, font=f, fill=self.flat or fill, anchor="mm")


# ---------- faces ----------

def face(p: Pen, mood, mouth=(0, 0), look=(0, 0), blink=False, cx=0, cy=0, gap=58, k=1.0, patch=None, t=0.0):
    """Eyes, brows, mouth. `mouth` = (how open 0-1, how wide -1..1), from the sound of the voice; `look` = -1..1 each way.
    `patch`: the raccoon's dark eye mask, so the eyes are drawn light."""
    lx, ly = look
    cx, cy = cx + 20 * lx * k, cy + 10 * ly * k          # the whole face turns a little towards what it looks at
    lit = (255, 250, 240) if patch else INK
    for s in (-1, 1):
        x = cx + s * gap * k * (1 - 0.10 * abs(lx) * (1 if s * lx > 0 else -0.4))
        if blink and mood not in ("happy", "sleep", "cry", "shock", "panic"):
            p.line([(x - 20 * k, cy + 3 * k), (x, cy + 8 * k), (x + 20 * k, cy + 3 * k)], 9, lit)
        elif mood == "happy":
            p.line([(x - 22 * k, cy + 8 * k), (x, cy - 16 * k), (x + 22 * k, cy + 8 * k)], 10, lit)
        elif mood in ("sleep", "cry"):
            p.line([(x - 20 * k, cy - 2 * k), (x, cy + 10 * k), (x + 20 * k, cy - 2 * k)], 9, lit)
            if mood == "cry":
                for q in (0, 0.5):
                    u = (t * 1.6 + q) % 1
                    p.blob(x + s * 6 * k, cy + (26 + 96 * u) * k, 9 * k, 15 * k, (110, 190, 245), 0)
                p.line([(x, cy + 20 * k), (x + s * 5, cy + 58 * k), (x + s * 3, cy + 92 * k)], 13, (140, 206, 250))
        elif mood in ("shock", "panic"):
            r = 1.12 if mood == "shock" else 1.0 + 0.05 * math.sin(t * 40)
            p.blob(x, cy, 31 * k * r, 36 * k * r, (255, 255, 255), 7)
            p.dot(x + 9 * lx * k, cy + 9 * ly * k, (8 if mood == "shock" else 5) * k)
        elif mood == "plead":
            p.blob(x, cy + 2 * k, 35 * k, 39 * k, (255, 255, 255), 7)
            p.dot(x + 5 * lx * k, cy + 6 * k, 29 * k)
            p.dot(x - 10 * k + 5 * lx * k, cy - 7 * k, 11 * k, (255, 255, 255))
            p.dot(x + 10 * k + 5 * lx * k, cy + 15 * k, 6 * k, (255, 255, 255))
        elif mood in ("tired", "smug", "suspicious"):
            p.blob(x, cy + 2, 25 * k, 25 * k, (255, 255, 255), 6)
            side = 9 * lx if lx else (8 if mood == "smug" else 0)
            p.dot(x + side * k, cy + 10 * k, 10 * k)
            p.shape([(x - 29 * k, cy + 1 * k), (x - 26 * k, cy - 22 * k), (x, cy - 31 * k), (x + 26 * k, cy - 22 * k), (x + 29 * k, cy + 1 * k),
                     (x, cy - 3 * k)], patch or p.lid, 0, wob=0.5)
            p.line([(x - 29 * k, cy + 1 * k), (x, cy - 3 * k), (x + 29 * k, cy + 1 * k)], 11, lit)
            if mood == "tired":
                p.line([(x - 18 * k, cy + 38 * k), (x, cy + 45 * k), (x + 18 * k, cy + 38 * k)], 5, lit if patch else (120, 100, 130))
            if mood == "suspicious":
                p.line([(x - 22 * k, cy + 26 * k), (x, cy + 23 * k), (x + 22 * k, cy + 26 * k)], 7, lit)
        else:  # calm, sad, angry, evil: plain eyes
            if patch:
                p.dot(x + 4 * lx * k, cy + 3 * ly * k, 19 * k, (255, 250, 240))
            p.dot(x + 9 * lx * k, cy + 7 * ly * k, 12 * k)
            p.dot(x + 9 * lx * k + 4 * k, cy + 7 * ly * k - 4 * k, 3.4 * k, (255, 255, 255))
        if mood in ("angry", "evil"):
            p.line([(x - s * 30 * k, cy - 22 * k), (x + s * 28 * k, cy - 48 * k)][::-1] if s > 0 else
                   [(x - 28 * k, cy - 48 * k), (x + 30 * k, cy - 22 * k)], 12, INK)
        elif mood in ("sad", "cry", "plead", "panic"):
            up = 56 * k if mood == "plead" else 50 * k
            p.line([(x + s * 26 * k, cy - up + 20 * k), (x - s * 22 * k, cy - up)], 9, INK)
        elif mood == "suspicious" and s > 0:
            p.line([(x - 24 * k, cy - 52 * k), (x + 26 * k, cy - 62 * k)], 9, INK)
    _mouth(p, mood, mouth, cx + 8 * lx * k, cy + 60 * k, k, t)


def _mouth(p, mood, mouth, cx, my, k, t):
    op, wide = mouth
    if op > 1.5:  # the giant bite
        p.blob(cx, my + 16 * op * k, 46 * op * k, 38 * op * k, MOUTH, 9, n=16)
        p.blob(cx, my + 34 * op * k, 28 * op * k, 15 * op * k, TONGUE, 0)
        for q in (-0.55, -0.2, 0.2, 0.55):
            x = cx + 62 * q * op * k
            top = my + (16 - 38 * math.sqrt(max(0.0, 1 - (62 * q / 46) ** 2))) * op * k
            p.poly([(x - 8 * op * k, top - 1), (x + 8 * op * k, top - 1), (x, top + 14 * op * k)], (255, 255, 255), 5)
        return
    if op > 0.12:
        rx, ry = (21 + 15 * wide + 6 * op) * k, (7 + 27 * op) * k
        smile = 8 * k if mood in ("happy", "smug", "evil", "plead") else -5 * k if mood in ("sad", "cry", "angry", "tired") else 0
        p.shape([(cx - rx, my - smile), (cx, my - ry * (0.35 if smile > 0 else 0.8)), (cx + rx, my - smile),
                 (cx + rx * 0.72, my + ry * 0.75), (cx, my + ry), (cx - rx * 0.72, my + ry * 0.75)], MOUTH, 8)
        if op > 0.45:
            p.blob(cx, my + ry * 0.62, rx * 0.52, ry * 0.3, TONGUE, 0, 1)
    elif mood in ("happy", "evil"):
        w = 38 * k
        p.shape([(cx - w, my - 12 * k), (cx, my - 6 * k), (cx + w, my - 12 * k), (cx + 22 * k, my + 20 * k),
                 (cx, my + 29 * k), (cx - 22 * k, my + 20 * k)], (255, 255, 255) if mood == "evil" else MOUTH, 8)
        if mood == "evil":
            p.line([(cx - 28 * k, my + 7 * k), (cx + 28 * k, my + 7 * k)], 5)
    elif mood == "shock":
        p.blob(cx, my + 8 * k, 17 * k, 25 * k, MOUTH, 8)
    elif mood == "panic":
        p.line([(cx - 34 * k + 17 * j * k, my + (6 if j % 2 else -6) * k) for j in range(5)], 9)
    elif mood in ("sad", "cry", "angry"):
        p.line([(cx - 26 * k, my + 12 * k), (cx, my - 6 * k), (cx + 26 * k, my + 12 * k)], 9)
    elif mood == "plead":
        p.line([(cx - 16 * k, my + 4 * k), (cx - 8 * k, my + 9 * k), (cx, my + 3 * k), (cx + 8 * k, my + 9 * k), (cx + 16 * k, my + 4 * k)], 8)
    elif mood == "smug":
        p.line([(cx - 26 * k, my + 4 * k), (cx + 6 * k, my + 9 * k), (cx + 36 * k, my - 13 * k)], 9)
    elif mood == "suspicious":
        p.line([(cx - 22 * k, my + 5 * k), (cx + 4 * k, my - 1 * k), (cx + 24 * k, my + 2 * k)], 9)
    elif mood == "sleep":
        r = 1 + 0.35 * math.sin(t * 3)
        p.blob(cx, my, 11 * k * r, 9 * k * r, MOUTH, 6)
    else:  # calm, tired: the deadpan line
        p.line([(cx - 24 * k, my), (cx + 24 * k, my)], 9, wob=1)


# ---------- bodies ----------

ARMS = {  # (left hand, right hand) from the shoulders at (-+78, -205)
    "down": ((-122, -92), (122, -92)), "up": ((-206, -396), (206, -396)), "wave": ((-122, -92), (214, -372)),
    "shrug": ((-190, -236), (190, -236)), "point": ((-122, -92), (226, -226)), "hip": ((-78, -118), (78, -118)),
    "hold": ((-62, -150), (62, -150)), "chin": ((-118, -96), (34, -262)), "hide": ((-62, -352), (62, -352)),
    "reach": ((150, -236), (232, -206)), "flex": ((-196, -330), (196, -330)), "pray": ((-16, -196), (16, -196)),
    "back": ((-70, -150), (70, -150)), "talk": ((-122, -92), (178, -226)),
}


def _arms(p: Pen, st, sleeve, hand, y=-205, x=78):
    now, was, q = ARMS[st["pose"]], ARMS[st.get("was", st["pose"])], out_back(st["t"] / 0.24)
    t, op = st["t"], st["mouth"][0]
    for i, s in enumerate((-1, 1)):
        hx, hy = (was[i][j] + (now[i][j] - was[i][j]) * q for j in (0, 1))
        if st["pose"] == "wave" and s == 1:
            hx += 26 * math.sin(t * 12)
        elif st["pose"] == "up":
            hy += 12 * math.sin(t * 13 + s)
        elif st["pose"] == "talk" and s == 1:
            hy -= 46 * min(op, 1.0)
            hx += 14 * math.sin(t * 7)
        elif st["pose"] == "flex":
            hy -= 14 * abs(math.sin(t * 6))
        if st["pose"] == "back":
            continue  # hands behind the back
        bend = 34 if st["pose"] in ("hip", "hide", "flex", "hold", "chin", "pray") else 26
        ex, ey = (s * x + hx) / 2 + s * bend, (y + hy) / 2 + (30 if st["pose"] in ("flex", "hide", "chin") else 12)
        p.limb([(s * x, y), (ex, ey), (hx, hy)], sleeve)
        p.blob(hx, hy, 21, 20, hand, 8)


def _legs(p: Pen, colour, st, foot=(60, 52, 70)):
    for s in (-1, 1):
        lift = max(0, math.sin(st["t"] * st.get("pace", 14) + (0 if s == 1 else math.pi))) * 36 if st["walking"] else 0
        fwd = st["walking"] * 16 * math.sin(st["t"] * st.get("pace", 14) + (0 if s == 1 else math.pi))
        p.limb([(s * 40, -60), (s * 42 + fwd, -28 - lift)], colour, 30)
        p.blob(s * 48 + fwd, -12 - lift, 34, 17, foot, 8)


def _head(p, st):
    """Start drawing in the head's own frame: it tilts and bobs around the neck."""
    p.push(0, -245, 1, 1, 0)
    p.push(st["hx"], st["hy"], 1 + st["hs"], 1 - st["hs"], st["tilt"])
    p.push(0, 245)


def _neck(p):
    for _ in range(3):
        p.pop()


def _person(p: Pen, who, st):
    top = ROLE_COLOURS[who]
    hair = {"tam": (104, 66, 44), "sep": (40, 38, 50), "ban": (90, 50, 40), "me": (62, 46, 52), "ngoai": (206, 208, 214)}[who]
    p.lid = (240, 200, 168)
    _legs(p, (70, 74, 100) if who != "tam" else (170, 122, 72), st)
    if st["pose"] == "back":
        _arms(p, st, top, SKIN)
    p.shape([(-78, -238), (0, -250), (78, -238), (98, -130), (90, -52), (0, -44), (-90, -52), (-98, -130)], top)
    if who == "sep":
        p.shape([(-13, -236), (13, -236), (22, -130), (0, -104), (-22, -130)], (208, 66, 66), 7)
    if who == "tam":
        p.line([(-56, -70), (0, -62), (56, -70)], 6, (48, 96, 156))
        if st.get("bag"):
            for s in (-1, 1):
                p.line([(s * 50, -240), (s * 56, -170), (s * 52, -90)], 20, (206, 92, 70))
    if who == "ngoai":
        for x, y in ((-44, -180), (30, -200), (50, -110), (-26, -100)):
            p.dot(x, y, 11, (246, 226, 130))
    _head(p, st)
    if who == "me":
        for a in range(9):
            p.blob(-168 + a * 42, -420 + abs(a - 4) * 20, 56, 56, hair, 9)
    if who in ("ban", "ngoai"):
        p.blob(0, -548, 58, 52, hair, 9)
    for s in (-1, 1):
        p.blob(s * 158, -372, 24, 30, SKIN, 8)
    p.blob(0, -378, 162, 142, SKIN)
    for s in (-1, 1):
        p.blob(s * 104 + 14 * st["look"][0], -326, 22, 13, (246, 184, 164), 0)
    if who == "tam":  # curls
        for x, y, r in ((-138, -440, 44), (-96, -494, 52), (-34, -522, 56), (36, -522, 56), (98, -492, 52), (138, -438, 44),
                        (-62, -466, 40), (6, -478, 44), (68, -466, 38)):
            p.blob(x, y, r, r, hair, 8)
        for x, y, r in ((-62, -468, 34), (6, -482, 38), (68, -470, 32), (-34, -505, 44), (40, -505, 44), (-96, -482, 38), (98, -480, 38), (-20, -476, 30), (30, -476, 30)):
            p.blob(x, y, r, r, hair, 0)
    elif who == "me":
        for a in range(7):
            p.blob(-126 + a * 42, -490 + abs(a - 3) * 14, 44, 42, hair, 8)
    else:
        p.shape([(-160, -400), (-150, -486), (-80, -532), (0, -540), (80, -532), (150, -486), (160, -400),
                 (112, -452), (30, -470), (-40, -446), (-110, -454)], hair)
    face(p, st["mood"], st["mouth"], st["look"], st["blink"], 0, -372, t=st["t"])
    if who in ("sep", "ngoai"):
        gx = 20 * st["look"][0]
        for s in (-1, 1):
            p.blob(gx + s * 58, -372 + 10 * st["look"][1], 45, 40, None, 7)
        p.line([(gx - 14, -374), (gx + 14, -374)], 7)
    _neck(p)
    if st["pose"] != "back":
        _arms(p, st, top, SKIN)


def _animal(p: Pen, who, st):
    c, t = ROLE_COLOURS[who], st["t"]
    if who == "goy":
        cream, dark = (255, 246, 233), (84, 78, 100)
        wag = 14 * math.sin(t * 5)
        p.limb([(70, -80), (160, -90), (206 + wag, -190), (180 + wag, -262)], c, 54)
        for q in ((172, -118), (206 + wag, -192)):
            p.blob(q[0], q[1], 32, 15, dark, 0)
        _legs(p, dark, st, dark)
        if st["pose"] == "back":
            _arms(p, st, c, dark)
        p.shape([(-78, -238), (0, -250), (78, -238), (104, -126), (88, -52), (0, -44), (-88, -52), (-104, -126)], c)
        p.blob(0, -128, 58 + 34 * st["belly"], 66 + 12 * st["belly"], cream, 0)
        _head(p, st)
        for s in (-1, 1):
            p.shape([(s * 70, -482), (s * 116, -560), (s * 168, -520), (s * 156, -430)], dark)
        p.shape([(-176, -376), (-150, -470), (-70, -516), (0, -522), (70, -516), (150, -470), (176, -376), (120, -290), (0, -256), (-120, -290)], c)
        lx, ly = 12 * st["look"][0], 8 * st["look"][1]
        p.shape([(-158 + lx, -372), (-110 + lx, -440), (-30 + lx, -420), (lx, -468), (30 + lx, -420), (110 + lx, -440), (158 + lx, -372),
                 (96 + lx, -296), (lx, -268), (-96 + lx, -296)], cream, 0)
        lx, ly = 20 * st["look"][0], 10 * st["look"][1]
        for s in (-1, 1):
            p.shape([(s * 22 + lx, -396 + ly), (s * 60 + lx, -430 + ly), (s * 118 + lx, -396 + ly), (s * 134 + lx, -346 + ly),
                     (s * 78 + lx, -340 + ly), (s * 30 + lx, -356 + ly)], dark, 0)
        p.lid = dark
        face(p, st["mood"], st["mouth"], st["look"], st["blink"], 0, -382, 66, 0.92, patch=dark, t=t)
        p.blob(1.3 * lx, -342 + ly, 20, 14, INK, 0)
        p.shape([(-84, -500), (-78, -612), (-30, -622), (0, -606), (30, -622), (78, -612), (84, -500)], (56, 128, 92))
        p.shape([(-146, -494), (0, -522), (146, -494), (120, -472), (0, -488), (-120, -472)], (56, 128, 92))
        p.shape([(-83, -520), (0, -536), (83, -520), (84, -498), (0, -514), (-84, -498)], (36, 88, 64), 0)
        _neck(p)
        for s in (-1, 1):  # bow tie
            p.shape([(0, -244), (s * 56, -274), (s * 60, -214)], (243, 146, 55), 8)
        p.blob(0, -244, 15, 15, (243, 146, 55), 8)
        if st["pose"] != "back":
            _arms(p, st, c, dark)
        return
    if who == "meo":
        wag = 20 * math.sin(t * 4)
        p.limb([(76, -70), (170, -86), (190 + wag, -220)], c, 26)
    feet = (244, 142, 52) if who == "vit" else c
    _legs(p, feet, st, feet)
    b = st["belly"]
    p.shape([(-78, -238), (0, -250), (78, -238), (106 + 60 * b, -126), (90 + 30 * b, -52), (0, -40), (-90 - 30 * b, -52), (-106 - 60 * b, -126)], c)
    p.blob(0, -122, 56 + 52 * b, 62 + 16 * b, (255, 246, 226), 0)
    p.lid = (238, 158, 82) if who == "meo" else (232, 232, 226)
    _head(p, st)
    if who == "meo":
        for s in (-1, 1):
            p.shape([(s * 60, -480), (s * 142, -566), (s * 158, -410)], c)
            p.shape([(s * 92, -482), (s * 132, -530), (s * 142, -448)], (250, 206, 170), 0)
    p.blob(0, -378, 164, 140, c)
    if who == "meo":
        for x in (-30, 0, 30):
            p.line([(x, -512), (x * 0.8, -474)], 9, (206, 118, 48))
        gx = 20 * st["look"][0]
        p.blob(gx, -330, 70, 44, (255, 238, 214), 0)
        for s in (-1, 1):
            for dy in (-14, 14):
                p.line([(s * 112 + gx * 0.5, -334 + dy / 2), (s * 198, -340 + dy * 1.6)], 6)
        face(p, st["mood"], st["mouth"], st["look"], st["blink"], 0, -386, t=t)
        p.blob(1.3 * gx, -350 + 8 * st["look"][1], 13, 9, (226, 110, 122), 5)
    else:
        face(p, st["mood"], (0, 0), st["look"], st["blink"], 0, -404, 66, 0.9, t=t)
        op, gx = min(st["mouth"][0], 3.0), 26 * st["look"][0]
        if op > 0.12:
            p.shape([(gx - 50, -346), (gx, -340), (gx + 50, -346), (gx + 34, -326 + 34 * op), (gx, -318 + 44 * op), (gx - 34, -326 + 34 * op)], MOUTH, 8)
        p.shape([(gx - 64, -350), (gx, -376), (gx + 64, -350), (gx + 46, -334), (gx, -326), (gx - 46, -334)], (244, 142, 52))
        if op > 0.12:
            p.shape([(gx - 44, -330 + 30 * op), (gx, -322 + 34 * op), (gx + 44, -330 + 30 * op), (gx, -304 + 40 * op)], (232, 126, 44), 8)
        p.shape([(-214, -448), (-110, -524), (0, -606), (110, -524), (214, -448), (100, -432), (0, -426), (-100, -432)], (238, 206, 140))
        for q in (0.34, 0.66):  # rings of the leaf hat
            p.line([(-214 * q, -606 + 158 * q), (0, -606 + 176 * q), (214 * q, -606 + 158 * q)], 5, (190, 150, 86))
    _neck(p)
    _arms(p, st, c, c)


def _object(p: Pen, who, st):
    c, dark, t = ROLE_COLOURS[who], (76, 80, 96), st["t"]
    _legs(p, dark, st, dark)
    p.lid = {"pin": (238, 202, 104), "lap": (176, 208, 224), "phe": (176, 126, 86), "ghe": (76, 88, 122), "sac": (228, 228, 230),
             "nao": (232, 140, 158)}[who]
    f = (st["mood"], st["mouth"], st["look"], st["blink"])
    p.push(st["hx"], 0, 1 + st["hs"], 1 - st["hs"], st["tilt"] * 0.6)
    if who == "pin":
        p.box(-44, -492, 44, -440, (200, 206, 216))
        p.box(-122, -450, 122, -54, (255, 226, 136), r=40)
        low = st["mood"] not in ("happy", "smug")  # his battery is only ever full when he smiles
        p.box(-102, -128 if low else -330, 102, -74, (236, 92, 84) if low else c, 0, 24)
        if low:
            p.text(0, -100, "2%", 44, (255, 255, 255), True)
        face(p, *f, 0, -290, t=t)
    elif who == "lap":
        p.box(-196, -440, 196, -138, (60, 66, 84))
        p.box(-172, -416, 172, -164, (206, 232, 244), 6, 14)
        p.shape([(-206, -140), (206, -140), (238, -70), (0, -62), (-238, -70)], c)
        face(p, *f, 0, -316, t=t)
    elif who == "phe":
        p.line([(30, -450), (52, -580), (108, -600)], 18, (236, 92, 84))
        p.shape([(-124, -426), (0, -434), (124, -426), (96, -60), (0, -52), (-96, -60)], (232, 240, 244))
        p.shape([(-112, -330), (0, -322 + 6 * math.sin(t * 5)), (112, -330), (92, -70), (0, -62), (-92, -70)], c, 0)
        for x, y in ((-60, -360), (30, -350), (70, -376)):
            p.box(x - 24, y - 22, x + 24, y + 22, (246, 252, 255), 5, 8)
        p.box(-140, -462, 140, -418, (250, 250, 250), r=20)
        face(p, *f, 0, -264, t=t)
    elif who == "ghe":
        p.box(-142, -500, 142, -200, c, r=70)
        p.box(-172, -190, 172, -110, c, r=36)
        p.limb([(0, -108), (0, -60)], dark, 26)
        face(p, *f, 0, -372, t=t)
    elif who == "nao":
        p.shape([(-140, -190), (-150, -270), (-96, -340), (-30, -366), (40, -364), (104, -336), (150, -266), (138, -180), (80, -136), (0, -126), (-84, -138)], c)
        for q in (((-90, -326), (-60, -290), (-96, -268)), ((-10, -360), (6, -318), (-16, -296)), ((74, -340), (56, -304), (92, -284)),
                  ((-140, -226), (-108, -216)), ((142, -222), (108, -210))):
            p.line(q, 7, (206, 104, 128))
        face(p, *f, 0, -230, 50, 0.9, t=t)
    else:  # sac: plug with two prongs and a cable
        for s in (-1, 1):
            p.box(s * 46 - 13, -500, s * 46 + 13, -400, (200, 206, 216), 7, 8)
        p.box(-120, -420, 120, -90, c, r=50)
        p.line([(0, -88), (90, -40), (170, -70), (250, -20)], 16, (90, 94, 110))
        face(p, *f, 0, -280, t=t)
    p.pop()
    _arms(p, st, dark, (250, 250, 250), -190, 112)


def figure(p: Pen, who, st):
    (_object if who in HEAD else _animal if who in ("goy", "vit", "meo") else _person)(p, who, st)


# ---------- rooms ----------

_A = {"nha": (255, 226, 178), "bep": (196, 232, 208), "phongngu": (104, 98, 156), "duong": (170, 218, 246), "vanphong": (240, 232, 220),
      "lop": (238, 236, 206), "hop": (74, 66, 96), "trong": (255, 206, 120), "xe": (210, 224, 232), "trongtu": (196, 232, 208)}
WALLS = {"A": _A, "B": {**_A, "nha": (206, 232, 226), "bep": (240, 232, 190), "phongngu": (62, 86, 118), "duong": (176, 220, 238),
                        "vanphong": (186, 224, 226), "lop": (232, 236, 206), "hop": (34, 58, 74), "trong": (255, 218, 92)}}
FLOORS = {"nha": (222, 170, 122), "bep": (238, 222, 192), "phongngu": (84, 76, 118), "duong": (164, 166, 176), "vanphong": (178, 184, 194),
          "lop": (208, 168, 124), "hop": (52, 44, 60), "xe": (120, 124, 140), "trongtu": (238, 222, 192)}
DARK = ("phongngu", "hop")


def mix(a, b, q):
    return tuple(round(x + (y - x) * q) for x, y in zip(a, b))


@lru_cache(maxsize=12)
def backdrop(account, place, boil, blur) -> Image.Image:
    """The room, larger than the frame. `blur` for close-ups: the background steps back."""
    if blur:
        img = backdrop(account, place, 0, False)
        small = img.resize((img.width // 4, img.height // 4), Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(5))
        return small.resize(img.size, Image.Resampling.BILINEAR)
    wall, fl = WALLS[account][place], FLOORS.get(place)
    bw, bh = (W + 2 * BLEED) * SS, (H + 2 * BLEED) * SS
    img = Image.new("RGB", (bw, bh), wall)
    d = ImageDraw.Draw(img)
    for i in range(24):  # light falls from above
        y0 = round((BLEED + WALL) * SS * i / 24)
        d.rectangle((0, y0, bw, y0 + bh // 20), fill=mix(mix(wall, (255, 255, 255), 0.18), mix(wall, (60, 40, 70), 0.10), i / 23))
    p = Pen(img, 7 + boil, (1, 0, 0, 1, BLEED, BLEED))
    soft, ink = mix(wall, (70, 50, 80), 0.13), mix(wall, (30, 20, 50), 0.48)
    kw = {"ink": ink, "line": 7}
    if fl:
        d.rectangle((0, (BLEED + WALL) * SS, bw, bh), fill=fl)
        seam = mix(fl, (40, 30, 50), 0.14)
        if place in ("nha", "bep", "lop", "vanphong"):  # tiles in perspective
            for k in range(-14, 15):
                p.line([(540 + k * 110, WALL + 4), (540 + k * 290, 2400)], 5, seam, 1)
            for k, y in enumerate((1450, 1510, 1590, 1700, 1850, 2060)):
                p.line([(-400, y), (540, y), (1500, y)], 5, seam, 1)
        p.line([(-330, WALL), (360, WALL), (720, WALL), (1410, WALL)], 9, ink, 2)
        if place not in ("duong", "hop", "xe"):
            p.line([(-330, WALL - 34), (540, WALL - 34), (1410, WALL - 34)], 6, soft, 1)
    {"nha": _room_home, "bep": _room_kitchen, "phongngu": _room_bed, "duong": _room_street, "vanphong": _room_office,
     "lop": _room_class, "hop": _room_desk, "xe": _room_bus, "trongtu": _room_kitchen}.get(place, _room_plain)(p, wall, soft, kw)
    return img


def _room_home(p, wall, soft, kw):
    p.box(60, 760, 330, 1130, (214, 238, 250), **kw)                       # window with a tree
    p.blob(230, 1030, 90, 80, (150, 204, 140), 0)
    p.box(60, 760, 330, 1130, None, **kw)
    p.line([(195, 762), (195, 1128)], 7, kw["ink"])
    p.line([(62, 930), (328, 930)], 7, kw["ink"])
    p.shape([(30, 740), (110, 742), (96, 900), (60, 1040), (28, 1140)], (240, 130, 104), 6, kw["ink"])
    p.box(800, 800, 970, 1010, (255, 252, 240), **kw)                      # block calendar
    p.box(800, 800, 970, 856, (226, 84, 74), 0, 10)
    p.text(885, 935, "28", 84, (226, 84, 74), True)
    p.box(-300, 1180, 330, 1400, (206, 120, 100), r=50, **kw)              # sofa
    p.box(-300, 1270, 350, 1412, (222, 138, 114), r=36, **kw)
    p.box(860, 1200, 1300, 1410, (184, 132, 92), **kw)                     # cabinet with a television
    p.box(900, 1040, 1260, 1206, (70, 72, 88), **kw)
    p.line([(1080, 1290), (1100, 1290)], 9, kw["ink"])


def _room_kitchen(p, wall, soft, kw):
    p.box(-300, 1170, 420, 1412, (232, 176, 124), **kw)                    # counter, stove, pans
    p.box(-310, 1140, 440, 1180, (250, 246, 236), **kw)
    for x in (-60, 130, 310):
        p.line([(x, 1240), (x + 40, 1240)], 8, kw["ink"])
    p.box(20, 1092, 240, 1142, (92, 96, 112), **kw)
    p.blob(130, 1060, 92, 40, (206, 84, 72), **kw)
    p.box(44, 990, 216, 1062, (222, 98, 84), r=20, **kw)
    p.box(-60, 740, 400, 930, (246, 206, 150), **kw)                       # cupboard
    p.line([(170, 742), (170, 928)], 7, kw["ink"])
    for x in (470, 540, 612):
        p.line([(x, 800), (x, 860)], 7, kw["ink"])
        p.blob(x, 890, 32, 34, (214, 150, 96), **kw)
    p.line([(440, 800), (650, 800)], 9, kw["ink"])
    p.box(860, 760, 1140, 1080, (214, 238, 250), **kw)
    p.line([(1000, 762), (1000, 1078)], 7, kw["ink"])


def _room_bed(p, wall, soft, kw):
    p.box(620, 740, 960, 1100, mix(wall, (20, 20, 60), 0.45), **kw)        # night window
    p.blob(850, 850, 54, 54, (255, 240, 190), 0)
    p.blob(826, 838, 46, 46, mix(wall, (20, 20, 60), 0.45), 0)
    for x, y in ((680, 800), (730, 980), (900, 1010), (790, 1050)):
        p.dot(x, y, 5, (255, 246, 210))
    p.line([(790, 742), (790, 1098)], 7, kw["ink"])
    p.box(110, 860, 330, 1030, soft, **kw)
    p.blob(220, 960, 56, 40, mix(soft, (255, 255, 255), 0.25), 0)
    p.box(-120, 1230, 130, 1412, mix(wall, (190, 130, 90), 0.5), **kw)
    p.shape([(-50, 1170), (60, 1170), (30, 1090), (-20, 1090)], (255, 214, 120), 7, kw["ink"])
    p.line([(5, 1170), (5, 1230)], 9, kw["ink"])


def _room_street(p, wall, soft, kw):
    for x, y, r in ((130, 760, 80), (240, 780, 60), (820, 700, 90), (930, 730, 66)):
        p.blob(x, y, r * 1.4, r * 0.55, (255, 255, 255), 0)
    cols = ((250, 214, 150), (238, 170, 140), (176, 214, 190), (246, 226, 180), (196, 190, 226))
    for i, (x0, x1, y0) in enumerate(((-300, -60, 900), (-60, 190, 990), (190, 420, 880), (680, 920, 940), (920, 1160, 860), (1160, 1390, 980))):
        p.box(x0, y0, x1, 1412, cols[i % 5], r=8, **kw)                    # tube houses
        for wy in range(int(y0) + 50, 1200, 120):
            p.box(x0 + 60, wy, x1 - 60, wy + 66, (214, 238, 250), r=6, line=5, ink=kw["ink"])
        p.shape([(x0 - 6, 1250), (x1 + 6, 1250), (x1 + 20, 1300), (x0 - 20, 1300)], ((226, 92, 80), (84, 150, 200), (246, 190, 80))[i % 3], 6, kw["ink"])
    p.line([(560, 620), (560, 1412)], 20, (120, 110, 116))                 # the pole and its cables
    for y in (700, 730, 764):
        p.line([(-320, y - 40), (180, y + 26), (560, y), (980, y + 30), (1400, y - 30)], 6, (90, 84, 96))
    p.line([(-330, 1660), (540, 1660), (1410, 1660)], 14, (232, 232, 236))


def _room_office(p, wall, soft, kw):
    p.box(640, 740, 1010, 1080, (236, 248, 255), **kw)
    for yy in range(780, 1070, 44):
        p.line([(646, yy), (1004, yy)], 5, mix(kw["ink"], (255, 255, 255), 0.35))
    p.box(100, 700, 420, 800, (250, 252, 252), **kw)                       # air conditioner
    p.line([(130, 772), (390, 772)], 6, kw["ink"])
    for x, c in ((-160, (250, 206, 120)), (930, (160, 200, 236))):         # desks with screens
        p.box(x - 140, 1250, x + 330, 1290, (214, 170, 124), **kw)
        p.line([(x - 90, 1290), (x - 90, 1410)], 14, kw["ink"])
        p.line([(x + 280, 1290), (x + 280, 1410)], 14, kw["ink"])
        p.box(x, 1100, x + 210, 1226, (72, 78, 94), **kw)
        p.box(x + 14, 1114, x + 196, 1212, c, 0, 8)
        p.line([(x + 104, 1226), (x + 104, 1250)], 14, kw["ink"])
    p.box(130, 900, 350, 1040, (255, 252, 240), **kw)
    for y in (940, 970, 1000):
        p.line([(160, y), (300, y)], 6, soft)


def _room_class(p, wall, soft, kw):
    p.box(120, 700, 960, 1140, (62, 112, 92), line=14, ink=(150, 104, 66))
    p.line([(200, 800), (420, 796), (600, 806)], 7, (220, 236, 226))
    p.line([(200, 880), (360, 876)], 7, (220, 236, 226))
    p.shape([(700, 960), (800, 800), (880, 960)], None, 6, (220, 236, 226))
    for x in (-180, 720):
        p.box(x, 1270, x + 420, 1310, (226, 176, 116), **kw)
        p.line([(x + 40, 1310), (x + 30, 1412)], 14, kw["ink"])
        p.line([(x + 380, 1310), (x + 390, 1412)], 14, kw["ink"])


def _room_desk(p, wall, soft, kw):
    for r in range(9, 0, -1):
        m = 1 + 0.10 * (9 - r)
        c = tuple(min(255, round(v * m)) for v in wall)
        x, y = 540 + BLEED, 1150 + BLEED
        p.d.ellipse([v * SS for v in (x - r * 86, y - r * 62, x + r * 86, y + r * 62)], fill=c)
    p.box(-330, WALL, 1410, 2300, (66, 52, 62), 0, 4)
    p.d.ellipse([v * SS for v in (100 + BLEED, WALL + 20 + BLEED, 980 + BLEED, WALL + 260 + BLEED)], fill=(92, 72, 78))
    p.line([(-330, WALL), (540, WALL), (1410, WALL)], 9, (24, 20, 30))
    p.line([(540, 200), (540, 700)], 9, (20, 24, 30))
    p.blob(540, 790, 36, 24, (255, 222, 130), 7)
    p.shape([(440, 790), (490, 700), (590, 700), (640, 790)], (62, 84, 104), 9)  # dark: the yellow title passes in front of it
    p.box(-120, 1150, 60, 1410, mix(wall, (255, 255, 255), 0.12), **kw)    # a mug of pens and books far behind
    for x, c in ((-60, (206, 92, 80)), (-20, (90, 150, 200)), (20, (240, 190, 90))):
        p.line([(x, 1150), (x + 8, 1060)], 14, c)
    for i, c in enumerate(((160, 80, 80), (80, 120, 150), (150, 130, 80))):
        p.box(880, 1360 - i * 54, 1260, 1412 - i * 54, mix(c, wall, 0.35), **kw)


def _room_bus(p, wall, soft, kw):
    p.box(-300, 640, 1380, 1080, (150, 206, 236), r=60, **kw)
    p.blob(200, 1080, 330, 120, (120, 180, 120), 0)
    p.blob(900, 1090, 380, 150, (136, 192, 130), 0)
    p.box(-320, 1060, 1400, 1412, wall, 0, 4)
    for x in (-40, 520, 1080):
        p.line([(x, 640), (x, 1080)], 26, mix(wall, (255, 255, 255), 0.3))
    p.line([(-320, 600), (540, 604), (1400, 600)], 16, (240, 190, 90))
    for x in (180, 540, 900):
        p.line([(x, 606), (x, 690)], 8, kw["ink"])
        p.blob(x, 720, 30, 32, None, 10, ink=kw["ink"])
    for x in (60, 580):
        p.box(x, 1060, x + 440, 1500, (90, 120, 176), r=60, **kw)
    p.box(-330, 1412, 1410, 1430, soft, 0, 4)


def _room_plain(p, wall, soft, kw):
    """Rays from behind the character: for the slam, not for the story."""
    light = mix(wall, (255, 255, 255), 0.34)
    for k in range(18):
        a = 2 * math.pi * k / 18
        x, y = 540 + BLEED, 1120 + BLEED
        p.d.polygon([(x * SS, y * SS), *(((x + 2200 * math.cos(a + s)) * SS, (y + 2200 * math.sin(a + s)) * SS) for s in (-0.09, 0.09))], fill=light)


def shade(account, place):
    c = FLOORS.get(place) or WALLS[account][place]
    return mix(c, (30, 20, 40), 0.22)


def fridge_front(p: Pen):
    """The inside of the fridge around the picture: we look out at whoever opened it."""
    ice, ink = (226, 242, 250), (120, 150, 172)
    for x0, x1 in ((-400, 96), (984, 1500)):
        p.box(x0, 100, x1, 2300, ice, 9, 10, ink=ink)
    p.box(-400, 100, 1500, 560, ice, 9, 10, ink=ink)
    for y in (700, 960):
        for x in (60, 1020):
            p.box(x - 40, y, x + 40, y + 22, (200, 224, 238), 6, 8, ink=ink)
    p.box(-400, 1390, 1500, 1436, (206, 232, 246), 9, 10, ink=ink)
    p.box(-400, 1430, 1500, 2300, (188, 214, 230), 9, 10, ink=ink)
    p.box(110, 1490, 520, 1800, (214, 236, 246), 8, 24, ink=ink)
    p.box(560, 1490, 970, 1800, (214, 236, 246), 8, 24, ink=ink)
