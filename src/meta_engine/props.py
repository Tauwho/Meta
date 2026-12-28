"""Things, drawn in the same ink as the characters. Each stands on (0, 0) and grows upwards; about 200-300 units tall.

`PROPS[name] = (draw, width, height, "what it is; states")`. The first state is the default. `s` is what the storyboard
says about the thing: state, text (lettering on it), t (seconds into the shot).
"""

from __future__ import annotations

import math

from .draw import INK, Pen, mix

WHITE, PAPER, WOOD, STEEL = (252, 252, 250), (255, 250, 232), (214, 160, 108), (206, 212, 222)
RED, YELLOW, GREEN, BLUE = (228, 84, 72), (255, 206, 84), (112, 182, 112), (92, 156, 214)


def steam(p: Pen, t, y, xs=(-50, 0, 50)):
    for i, x in enumerate(xs):
        w = 12 * math.sin(t * 4 + i)
        p.line([(x + w, y), (x - w - 8, y - 34), (x + w + 6, y - 66), (x - w, y - 96)], 8, (255, 255, 255))


def cake(p, s):
    if s["state"] == "vun":
        for x, y in ((-70, -10), (-30, -18), (14, -8), (50, -16), (86, -8)):
            p.blob(x, y, 11, 8, (240, 196, 140), 5)
        return
    if s["state"] == "mieng":
        p.poly([(-80, -8), (80, -8), (80, -120), (-80, -150)], (250, 214, 160))
        p.poly([(-80, -76), (80, -58), (80, -78), (-80, -98)], (240, 120, 130), 6)
        p.shape([(-92, -140), (-40, -168), (90, -128), (84, -104), (40, -116), (-20, -122), (-84, -128)], WHITE)
        p.blob(-28, -178, 26, 26, RED)
        return
    p.box(-160, -150, 160, -6, (250, 214, 160), r=30)
    p.box(-156, -92, 156, -62, (240, 120, 130), 0, 10)
    p.shape([(-170, -158), (-90, -190), (0, -196), (90, -190), (170, -158), (164, -120), (128, -92), (100, -122), (60, -100), (20, -126),
             (-24, -98), (-64, -124), (-104, -96), (-140, -120), (-166, -122)], WHITE)
    for x in (-100, -34, 34, 100):
        p.blob(x, -206 - (6 if abs(x) < 50 else 0), 24, 24, RED, 8)
        p.line([(x, -230), (x + 8, -244)], 6, GREEN)


def plate(p, s):
    p.shape([(-150, -34), (150, -34), (80, -4), (-80, -4)], (236, 240, 246))
    p.blob(0, -34, 150, 20, WHITE)
    p.blob(0, -34, 100, 11, None, 5, ink=(180, 190, 204))
    if s["state"] == "day":
        for x, y, c in ((-62, -62, (206, 128, 76)), (0, -78, (240, 200, 110)), (60, -60, (206, 128, 76)), (24, -50, GREEN)):
            p.blob(x, y, 44, 28, c, 7)


def bowl(p, s):
    if s["state"] == "day":
        p.blob(0, -128, 96, 54, WHITE)
        for x, y in ((-40, -150), (0, -166), (36, -146), (-10, -138)):
            p.line([(x, y), (x + 12, y + 5)], 5, (210, 206, 196))
    p.shape([(-120, -120), (0, -108), (120, -120), (84, -30), (40, -8), (-40, -8), (-84, -30)], (110, 160, 214))
    p.line([(-96, -78), (0, -68), (96, -78)], 6, WHITE)
    p.line([(60, -124), (190, -230)], 12, (150, 92, 60))
    p.line([(84, -120), (208, -214)], 12, (150, 92, 60))


def noodles(p, s):
    steam(p, s["t"], -190)
    p.blob(0, -130, 128, 34, (236, 178, 100))
    for x in (-80, -40, 0, 40, 80):
        p.line([(x - 26, -132), (x, -150), (x + 26, -130)], 8, (255, 232, 160))
    p.blob(50, -152, 34, 20, WHITE, 7)
    p.dot(50, -152, 11, YELLOW)
    p.shape([(-140, -128), (0, -110), (140, -128), (96, -30), (44, -8), (-44, -8), (-96, -30)], (226, 92, 78))


def rice_cooker(p, s):
    p.box(-130, -170, 130, -8, WHITE, r=50)
    p.shape([(-134, -166), (-90, -214), (0, -226), (90, -214), (134, -166)], (222, 226, 234))
    p.box(-26, -246, 26, -218, (90, 96, 112), 7)
    p.box(-44, -84, 44, -36, (90, 96, 112), 7, 10)
    on = s["state"] == "bat"
    p.dot(-18, -60, 9, RED if on else (60, 64, 76))
    p.dot(18, -60, 9, (60, 64, 76) if on else (60, 64, 76))
    if on:
        steam(p, s["t"], -240, (0,))


def garlic(p, s):
    p.shape([(0, -210), (16, -168), (74, -130), (104, -70), (70, -16), (0, -6), (-70, -16), (-104, -70), (-74, -130), (-16, -168)], (250, 240, 238))
    for q in (((0, -196), (-26, -120), (-34, -20)), ((0, -196), (26, -120), (34, -20)), ((-12, -150), (-70, -96), (-74, -30)), ((12, -150), (70, -96), (74, -30))):
        p.line(q, 5, (206, 166, 190))
    for x in (-24, 0, 24):
        p.line([(x, -10), (x * 1.2, 4)], 5, (170, 140, 110))


def banhchung(p, s):
    p.box(-120, -150, 120, -8, (88, 148, 88), r=18)
    for a in (-44, 44):
        p.line([(a, -148), (a, -10)], 9, (240, 226, 180))
        p.line([(-118, -79 + a * 0.8), (118, -79 + a * 0.8)], 9, (240, 226, 180))


def ice(p, s):
    p.box(-90, -170, 90, -8, (196, 232, 250), r=26)
    p.line([(-56, -138), (-56, -80)], 12, WHITE)
    p.line([(-26, -140), (-14, -140)], 12, WHITE)


def bubble_tea(p, s):
    p.line([(20, -250), (46, -340)], 20, (240, 120, 130))
    p.shape([(-82, -240), (0, -246), (82, -240), (62, -10), (0, -4), (-62, -10)], (226, 184, 142))
    for x, y in ((-34, -40), (0, -28), (32, -42), (-18, -66), (18, -64)):
        p.dot(x, y, 14, (70, 44, 40))
    p.box(-94, -262, 94, -234, WHITE, r=12)


def banhmi(p, s):
    p.shape([(-170, -50), (-120, -104), (0, -122), (120, -104), (170, -50), (110, -12), (0, -4), (-110, -12)], (232, 168, 92))
    for x in (-80, -20, 40, 100):
        p.line([(x - 16, -98), (x + 14, -66)], 9, (250, 214, 150))
    p.line([(-140, -40), (-50, -24), (50, -30), (140, -42)], 14, GREEN)


def dishes(p, s):
    for i, (dx, w) in enumerate(((0, 150), (12, 130), (-14, 140), (8, 120), (-8, 128), (16, 100))):
        y = -10 - i * 40
        p.shape([(dx - w, y - 30), (dx, y - 24), (dx + w, y - 30), (dx + w * 0.55, y), (dx - w * 0.55, y)], (WHITE, (150, 196, 230), WHITE, (246, 196, 180))[i % 4])
    for x, y in ((-60, -60), (70, -120), (-30, -200)):
        p.blob(x, y, 20, 10, (170, 120, 80), 0)
    p.line([(40, -250), (110, -330)], 12, STEEL)


def fridge(p, s):
    is_open = s["state"] == "mo"
    p.box(-150, -640, 150, -8, WHITE if not is_open else (206, 236, 250), r=30)
    if is_open:
        for y in (-470, -330, -190):
            p.line([(-140, y), (140, y)], 8, (150, 186, 206))
        p.push(-10, -192, 0.42, 0.42)
        garlic(p, s)
        p.pop()
        p.box(150, -640, 270, -8, WHITE, r=20)
        for y in (-480, -300, -120):
            p.box(164, y - 40, 256, y, (214, 232, 242), 6, 8)
    else:
        p.line([(-148, -430), (148, -430)], 8)
        p.line([(110, -400), (110, -300)], 14, (150, 158, 172))
        p.line([(110, -540), (110, -470)], 14, (150, 158, 172))
        p.poly([(-90, -360), (-30, -356), (-32, -290), (-92, -296)], YELLOW, 6)


def bed(p, s):
    p.box(-430, -330, -380, -8, WOOD, r=16)
    p.box(-420, -190, 420, -70, (250, 246, 238), r=30)
    p.box(-420, -104, 420, -40, WOOD, r=14)
    p.box(380, -230, 424, -8, WOOD, r=14)
    p.box(-390, -246, -220, -176, WHITE, r=30)


def fan(p, s):
    p.box(-80, -34, 80, -6, (110, 180, 200))
    p.line([(0, -34), (0, -190)], 24, (110, 180, 200))
    p.blob(0, -270, 112, 112, (236, 248, 250))
    a = s["t"] * 20
    for k in range(3):
        c, q = a + k * 2.094, 0.5
        p.shape([(0, -270), (88 * math.cos(c - q), -270 + 88 * math.sin(c - q)), (96 * math.cos(c), -270 + 96 * math.sin(c)),
                 (80 * math.cos(c + q), -270 + 80 * math.sin(c + q))], (130, 196, 220), 5)
    p.blob(0, -270, *((74, 74) if s.get("face") else (20, 20)), WHITE)
    p.blob(0, -270, 112, 112, None, 9)


def clock(p, s):
    hh, mm = 10, 10
    if ":" in s["text"]:
        a, b = s["text"].split(":")[:2]
        hh, mm = int("".join(c for c in a if c.isdigit()) or 10), int("".join(c for c in b if c.isdigit())[:2] or 10)
    p.blob(0, -150, 142, 142, (226, 92, 78), 10, n=16)
    p.blob(0, -150, 118, 118, WHITE, 7, n=16)
    for k in range(12):
        a, r = k * math.pi / 6, 100 if k % 3 else 94
        p.line([(r * math.sin(a), -150 - r * math.cos(a)), (108 * math.sin(a), -150 - 108 * math.cos(a))], 9 if k % 3 == 0 else 5)
    for a, r, w in ((2 * math.pi * (hh % 12 + mm / 60) / 12, 54, 15), (2 * math.pi * mm / 60, 84, 11)):
        p.line([(0, -150), (r * math.sin(a), -150 - r * math.cos(a))], w)
    a = 2 * math.pi * (math.floor(s["t"] * 2) / 60 + 0.86)
    p.line([(-20 * math.sin(a), -150 + 20 * math.cos(a)), (92 * math.sin(a), -150 - 92 * math.cos(a))], 5, RED)
    p.dot(0, -150, 11, RED)


def door(p, s):
    p.box(-170, -640, 170, -4, (150, 100, 70), r=8)
    if s["state"] == "mo":
        p.box(-146, -616, 146, -6, (54, 44, 66), 7, 6)
        p.poly([(-146, -616), (-30, -570), (-30, -40), (-146, -6)], (206, 150, 104))
    else:
        p.box(-146, -616, 146, -6, (206, 150, 104), 7, 6)
        p.box(-100, -570, 100, -360, (222, 170, 124), 6, 8)
        p.box(-100, -310, 100, -70, (222, 170, 124), 6, 8)
        p.blob(108, -330, 16, 16, YELLOW, 7)


def table(p, s):
    for x in (-250, 250):
        p.line([(x, -190), (x * 1.04, -8)], 26, INK, 1)
        p.line([(x, -190), (x * 1.04, -8)], 14, WOOD, 0)
    p.box(-330, -230, 330, -186, (228, 174, 120), r=16)


def carton(p, s):
    p.box(-150, -210, 150, -8, (222, 176, 122), r=8)
    p.poly([(-150, -210), (-20, -210), (-50, -262), (-190, -250)], (236, 196, 146))
    p.poly([(150, -210), (20, -210), (50, -262), (190, -250)], (236, 196, 146))
    p.box(-24, -208, 24, -120, (246, 226, 180), 0, 4)


def broom(p, s):
    p.line([(30, -420), (0, -140)], 26, INK, 1)
    p.line([(30, -420), (0, -140)], 13, (210, 150, 90), 0)
    p.shape([(-26, -150), (26, -150), (78, -10), (10, -4), (-74, -14)], (240, 206, 120))
    for x in (-40, -10, 22, 50):
        p.line([(x * 0.4, -130), (x, -16)], 5, (190, 146, 70))


def clothes(p, s):
    for x, y, rx, ry, c in ((-90, -50, 110, 50, BLUE), (70, -46, 120, 46, (240, 150, 160)), (-20, -110, 120, 50, YELLOW), (30, -164, 84, 42, GREEN), (-30, -200, 52, 30, WHITE)):
        p.blob(x, y, rx, ry, c)
    p.line([(-60, -110), (-10, -96), (40, -112)], 6)


def phone(p, s):
    p.box(-92, -330, 92, -6, (52, 54, 70), r=30)
    p.box(-78, -306, 78, -30, (228, 242, 252), 0, 14)
    text = s["text"]
    if text.endswith("%"):
        n = int("".join(c for c in text if c.isdigit()) or 0)
        p.box(-46, -262, 46, -132, WHITE, 8, 14)
        p.box(-18, -282, 18, -262, WHITE, 7, 6)
        h = 118 * max(8, n) / 100
        p.box(-38, -138 - h, 38, -138, RED if n < 20 else GREEN, 0, 8)
        p.text(0, -84, text, 66, RED if n < 20 else (40, 130, 70), True)
    else:
        size = min(58, 300 / max(3, max(map(len, text.split() or ["x"]))))
        for i, w in enumerate(text.split()[:4]):
            p.text(0, -250 + i * size * 1.25, w, size, INK, True)


def power_strip(p, s):
    on = s["state"] == "bat"
    p.line([(-220, -40), (-300, -20), (-420, -34)], 20, INK)
    p.box(-230, -130, 230, -8, WHITE, r=30)
    for x in (-130, -20) if not s.get("face") else ():
        p.blob(x, -70, 38, 38, (230, 234, 240), 7)
        for q in (-13, 13):
            p.line([(x + q, -84), (x + q, -58)], 9)
    p.box(76, -112, 196, -28, RED if on else (120, 60, 60), 8, 14)
    p.box(80 if on else 138, -108, 134 if on else 192, -32, (255, 150, 130) if on else (196, 110, 104), 5, 10)
    p.box(64, -204, 208, -136, WHITE, 7, 14)
    p.text(136, -171, "BẬT" if on else "TẮT", 52, RED if not on else (40, 130, 70), True)


def backpack(p, s):
    p.box(-104, -250, 104, -8, (206, 92, 70), r=54)
    p.box(-70, -120, 70, -24, (226, 122, 96), 8, 20)
    p.line([(-36, -250), (0, -286), (36, -250)], 14)
    p.line([(-60, -170), (60, -170)], 7)


def suitcase(p, s):
    p.line([(-40, -240), (-40, -310), (40, -310), (40, -240)], 12)
    p.box(-120, -244, 120, -22, (92, 150, 200), r=24)
    for x in (-60, 0, 60):
        p.line([(x, -230), (x, -38)], 6, (62, 112, 160))
    for x in (-80, 80):
        p.blob(x, -12, 16, 14, (60, 60, 70), 6)


def umbrella(p, s):
    if s["state"] == "mo":
        p.line([(0, -330), (0, -30)], 14)
        p.line([(0, -30), (12, -6), (36, -10), (38, -30)], 14)
        p.shape([(-230, -290), (-170, -400), (-60, -462), (60, -462), (170, -400), (230, -290), (156, -318), (78, -290), (0, -318), (-78, -290), (-156, -318)], (72, 130, 200))
        for x in (-78, 78):
            p.line([(x, -292), (x * 0.5, -400), (0, -466)], 6)
        p.line([(0, -466), (0, -490)], 12)
    else:
        p.line([(0, -40), (0, -14), (-26, -4), (-40, -24)], 14)
        p.shape([(0, -330), (34, -250), (40, -110), (0, -40), (-40, -110), (-34, -250)], (72, 130, 200))
        p.line([(-36, -170), (0, -158), (38, -174)], 8, (40, 90, 150))


def lixi(p, s):
    p.box(-84, -230, 84, -8, (222, 58, 52), r=14)
    p.shape([(-84, -222), (0, -160), (84, -222)], (240, 84, 70))
    p.blob(0, -104, 40, 40, YELLOW, 7)
    p.text(0, -106, "Tết", 38, (200, 40, 40), True)


def books(p, s):
    for i, (dx, c) in enumerate(((0, BLUE), (16, RED), (-12, GREEN), (8, YELLOW))):
        p.box(dx - 130, -56 - i * 52, dx + 130, -8 - i * 52, c, 8, 10)
        p.line([(dx + 60, -50 - i * 52), (dx + 60, -14 - i * 52)], 6, WHITE)


def paper(p, s):
    p.poly([(-104, -290), (104, -290), (104, -8), (-104, -8)], PAPER)
    _lettering(p, s["text"], 0, -160, 180, 190)


def files(p, s):
    for i in range(7):
        dx = 14 * math.sin(i * 2.4)
        p.box(dx - 130, -44 - i * 44, dx + 130, -4 - i * 44, (PAPER, (240, 196, 110), WHITE, (180, 206, 230))[i % 4], 7, 6)
        p.line([(dx - 90, -24 - i * 44), (dx + 60, -24 - i * 44)], 4, (160, 150, 150))


def calendar(p, s):
    p.box(-120, -290, 120, -8, WHITE, r=14)
    p.box(-120, -290, 120, -224, RED, 9, 14)
    for x in (-60, 60):
        p.line([(x, -312), (x, -270)], 12)
    _lettering(p, s["text"] or "28", 0, -122, 200, 170)


def sign(p, s):
    p.line([(0, -170), (0, -4)], 26, INK, 1)
    p.line([(0, -170), (0, -4)], 13, WOOD, 0)
    p.box(-190, -350, 190, -160, (244, 208, 146), r=18)
    _lettering(p, s["text"], 0, -256, 340, 160)


def screen(p, s):
    p.box(-60, -40, 60, -8, STEEL, 8, 8)
    p.line([(0, -90), (0, -36)], 30, STEEL)
    p.box(-230, -360, 230, -84, (60, 66, 84), r=20)
    p.box(-210, -340, 210, -104, (214, 236, 248), 0, 10)
    _lettering(p, s["text"], 0, -222, 390, 210)


def _lettering(p, text, x, y, w, h):
    """Text on a thing: as large as fits, on up to four lines."""
    words = text.split()
    if not words:
        for k in range(4):
            p.line([(x - w * 0.36, y - h * 0.3 + k * h * 0.2), (x + w * (0.36 if k % 2 else 0.2), y - h * 0.3 + k * h * 0.2)], 6, (170, 164, 160))
        return
    best = None
    for n in range(1, min(4, len(words)) + 1):
        lines, per = [], math.ceil(len(words) / n)
        for i in range(0, len(words), per):
            lines.append(" ".join(words[i:i + per]))
        size = min(h / len(lines) / 1.2, w / (0.62 * max(map(len, lines))))
        if best is None or size > best[0]:
            best = (size, lines)
    size, lines = min(best[0], 110), best[1]
    for i, ln in enumerate(lines):
        p.text(x, y + (i - (len(lines) - 1) / 2) * size * 1.2, ln, size, INK, True)


def motorbike(p, s):
    for x in (-150, 150):
        p.blob(x, -62, 62, 62, (70, 70, 84))
        p.blob(x, -62, 30, 30, STEEL, 7)
    p.shape([(-190, -140), (-120, -190), (0, -180), (40, -120), (110, -130), (150, -250), (178, -250), (176, -110), (90, -60), (-60, -56), (-120, -100)], (226, 74, 66))
    p.box(-170, -214, 10, -178, (60, 56, 70), r=18)
    p.line([(130, -262), (190, -290)], 16)
    p.blob(190, -196, 24, 24, (255, 244, 190), 7)


def bus(p, s):
    p.box(-300, -290, 300, -40, (246, 176, 70), r=40)
    for x in (-250, -140, -30, 80):
        p.box(x, -250, x + 90, -160, (190, 226, 246), 7, 12)
    p.box(200, -250, 292, -150, (190, 226, 246), 7, 12)
    p.line([(-296, -110), (296, -110)], 14, RED)
    for x in (-180, 180):
        p.blob(x, -40, 44, 44, (60, 60, 74))
        p.blob(x, -40, 18, 18, STEEL, 6)


def tree(p, s):
    p.shape([(-70, -110), (70, -110), (52, -6), (-52, -6)], (206, 110, 80))
    if s["state"] == "mai":
        p.line([(0, -110), (10, -240), (-20, -380)], 18, (120, 84, 70))
        for a, b in (((0, -200), (110, -320)), ((4, -240), (-110, -340)), ((-10, -300), (70, -420))):
            p.line([a, b], 12, (120, 84, 70))
        for x, y in ((110, -320), (70, -280), (-110, -340), (-60, -300), (70, -420), (-20, -390), (30, -350), (-70, -400), (120, -380)):
            p.blob(x, y, 24, 22, YELLOW, 6)
            p.dot(x, y, 6, (220, 120, 60))
        return
    p.shape([(0, -470), (100, -380), (140, -250), (120, -130), (0, -110), (-120, -130), (-140, -250), (-100, -380)], (96, 160, 92))
    for x, y in ((-60, -200), (20, -170), (76, -230), (-20, -280), (-84, -300), (50, -330), (0, -390), (-46, -140), (90, -160)):
        p.blob(x, y, 20, 20, (250, 150, 50), 6)


def gift(p, s):
    p.box(-120, -170, 120, -8, (240, 130, 150), r=12)
    p.box(-134, -210, 134, -160, (250, 160, 176), r=12)
    p.box(-18, -210, 18, -8, YELLOW, 6, 4)
    for q in (-1, 1):
        p.blob(q * 40, -236, 42, 24, YELLOW, 8)


def medal(p, s):
    p.poly([(-50, -300), (-8, -300), (24, -180), (-16, -170)], RED)
    p.poly([(50, -300), (8, -300), (-24, -180), (16, -170)], BLUE)
    p.blob(0, -100, 84, 84, YELLOW, 10, n=16)
    p.text(0, -102, s["text"] or "1", 90, (200, 110, 30), True)


def sun(p, s):
    for k in range(12):
        a = k * math.pi / 6 + s["t"] * 0.5
        p.line([(118 * math.cos(a), -170 + 118 * math.sin(a)), (166 * math.cos(a), -170 + 166 * math.sin(a))], 18, (250, 170, 50))
    p.blob(0, -170, 96, 96, YELLOW, 10, n=16)


def cloud(p, s):
    if s["state"] == "mua":
        for k in range(6):
            u = (s["t"] * 2.4 + k * 0.37) % 1
            x = -110 + k * 44
            p.line([(x, -90 + 90 * u), (x - 8, -56 + 90 * u)], 9, BLUE)
    p.shape([(-150, -110), (-160, -170), (-104, -204), (-70, -262), (10, -280), (74, -240), (130, -220), (160, -160), (140, -108), (0, -100)],
            (170, 180, 200) if s["state"] == "mua" else WHITE)


def soul(p, s):
    w = 10 * math.sin(s["t"] * 5)
    p.shape([(0, -260), (70, -220), (84, -120), (70, -40), (40 + w, -60), (12 + w, -14), (-20 + w, -56), (-52 + w, -20), (-76, -70), (-84, -130), (-66, -220)], (240, 248, 255), 8, (120, 140, 180))


def mic(p, s):
    p.line([(0, -160), (0, -30)], 20)
    p.box(-60, -34, 60, -8, (90, 96, 112), 8, 10)
    p.blob(0, -220, 56, 70, (120, 126, 142))
    for y in (-250, -222, -194):
        p.line([(-48, y), (48, y)], 5, (70, 74, 90))
    if s["state"] == "tat":
        p.line([(-90, -310), (90, -130)], 22, RED)
    else:
        p.dot(92, -290, 18, RED if math.sin(s["t"] * 8) > -0.3 else (120, 60, 60))


def glasses(p, s):
    for x in (-66, 66):
        p.blob(x, -60, 56, 50, (226, 240, 250), 12)
    p.line([(-12, -64), (12, -64)], 11)


def slippers(p, s):
    for x, r in ((-60, -0.1), (62, 0.12)):
        p.push(x, 0, 1, 1, r)
        p.blob(0, -52, 40, 50, BLUE)
        p.line([(-32, -40), (0, -78), (32, -40)], 14, YELLOW)
        p.pop()


def fish(p, s):
    p.poly([(96, -70), (170, -124), (164, -16)], (120, 170, 210))
    p.blob(0, -70, 118, 58, (140, 190, 226))
    p.dot(-64, -84, 10)
    p.line([(-24, -106), (-10, -70), (-24, -34)], 7)


def crumbs_cup(p, s):
    p.shape([(-60, -140), (60, -140), (48, -8), (-48, -8)], (206, 234, 248))
    p.shape([(-54, -96), (54, -96), (46, -14), (-46, -14)], (140, 200, 240), 0)


PROPS = {
    "banh": (cake, 340, 250, "birthday cake: nguyen (whole) | mieng (one slice) | vun (crumbs)"),
    "dia": (plate, 300, 60, "plate: trong (empty) | day (full of food)"),
    "chen": (bowl, 260, 230, "rice bowl and chopsticks: day (full) | trong (empty)"),
    "mi": (noodles, 290, 290, "steaming noodle bowl"),
    "noicom": (rice_cooker, 270, 250, "rice cooker: tat (off) | bat (on)"),
    "toi": (garlic, 210, 215, "bulb of garlic"),
    "banhchung": (banhchung, 240, 150, "bánh chưng"),
    "nuocda": (ice, 180, 170, "ice cube"),
    "trasua": (bubble_tea, 190, 340, "bubble tea"),
    "banhmi": (banhmi, 340, 125, "bánh mì"),
    "nuoc": (crumbs_cup, 120, 140, "glass of water"),
    "ca": (fish, 290, 130, "fish"),
    "chendia": (dishes, 300, 330, "tower of dirty dishes"),
    "tulanh": (fridge, 420, 640, "fridge: dong (closed) | mo (open)"),
    "giuong": (bed, 860, 330, "bed (drawn by itself under whoever lies down)"),
    "quat": (fan, 230, 385, "electric fan, spinning"),
    "dongho": (clock, 290, 292, "wall clock; text sets the time, \"17:29\""),
    "cua": (door, 340, 640, "door: dong | mo"),
    "ban": (table, 660, 230, "table"),
    "thung": (carton, 380, 262, "cardboard box"),
    "choi": (broom, 150, 420, "broom"),
    "quanao": (clothes, 380, 230, "pile of clothes"),
    "dienthoai": (phone, 185, 330, "phone; text is on the screen (\"2%\" draws a battery)"),
    "odien": (power_strip, 460, 210, "power strip with a switch: tat (off) | bat (on)"),
    "balo": (backpack, 210, 286, "backpack"),
    "vali": (suitcase, 240, 310, "suitcase"),
    "du": (umbrella, 460, 490, "umbrella: dong (folded) | mo (open)"),
    "lixi": (lixi, 170, 230, "red Tết envelope"),
    "sach": (books, 290, 215, "pile of books"),
    "giay": (paper, 210, 290, "sheet of paper; text is written on it"),
    "hoso": (files, 290, 310, "stack of files"),
    "lich": (calendar, 240, 312, "calendar page; text is written on it"),
    "bang": (sign, 380, 350, "wooden sign; text is written on it"),
    "manhinh": (screen, 460, 360, "computer screen; text is on it"),
    "micro": (mic, 200, 310, "microphone: bat (on) | tat (muted)"),
    "xemay": (motorbike, 430, 290, "motorbike"),
    "xebuyt": (bus, 600, 290, "coach"),
    "cay": (tree, 290, 470, "Tết plant: tac (kumquat) | mai (yellow blossom)"),
    "hopqua": (gift, 270, 260, "gift box"),
    "huychuong": (medal, 170, 300, "medal; text on it"),
    "mattroi": (sun, 340, 340, "sun"),
    "may": (cloud, 320, 280, "cloud: tanh (dry) | mua (raining)"),
    "hon": (soul, 170, 260, "a soul leaving the body"),
    "kinh": (glasses, 250, 110, "glasses"),
    "dep": (slippers, 200, 105, "slippers"),
}


def states(name: str) -> list[str]:
    """The states named in the description, first one the default."""
    about = PROPS[name][3]
    if " | " not in about:
        return [""]
    return [part.split("(")[0].strip().split()[-1] for part in about.split(": ", 1)[1].split(" | ")]


def draw(p: Pen, name: str, s: dict) -> None:
    PROPS[name][0](p, s)


__all__ = ["PROPS", "draw", "states", "mix"]
