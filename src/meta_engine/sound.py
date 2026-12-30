"""Music, effects, the mix and the master. Every sound is made here from numbers, so there is nothing to license.

The voice is on top; music sinks under it, changes with the scene, and can stop dead for the punchline. Effects follow
what the storyboard shows (a jump, a fall, a bite) plus what it asks for. numpy is imported where it is needed.
"""

from __future__ import annotations

import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path

RATE = 48000
FILM_LOUDNESS = -18.0  # LUFS of a film review: it talks without a pause, so at -14 it feels louder than the rest (owner, 2026-12-30)
LOUDNESS, PEAK = -14.0, -1.5            # LUFS and dBTP of the finished file, as in the TikTok engine: common practice, not a platform rule
MUSIC_OPEN, MUSIC_UNDER = -27.0, -36.0  # dB RMS without and with somebody speaking (voices sit at -19)
FX = -46.0         # dB RMS of the loudest tenth of a second of any effect: a hint, far under the voice (owner, 2026-12-30: "very small"; -34 was still too loud)
CLEAR_OVER = 12.0  # dB every line keeps above music and effects

MUSIC = {
    "happy": "a light walking tune", "sneaky": "tiptoe plucks and finger snaps", "tense": "a low pulse and a ticking clock",
    "sad": "slow music box", "night": "soft pad and crickets", "boast": "a pompous little march", "chaos": "a fast gallop", "warm": "gentle fingerpicking",
}
SFX = {
    "pop": "small pop", "whoosh": "fast move", "boing": "spring", "thud": "something heavy lands", "ting": "bright bell: an idea, a win", "tick": "clock ticks",
    "knock": "knocking", "creak": "old door or chair", "door": "door shuts", "crunch": "a bite", "gulp": "swallowing", "melt": "sliding down",
    "rise": "sliding up", "buzz": "wrong!", "phone": "message arrives", "keys": "typing", "crash": "things fall and break", "crickets": "nobody says anything",
    "scratch": "record scratch: everything stops", "heart": "heartbeat", "drum": "drum roll", "hit": "dramatic hit", "sad": "wah-wah trombone",
    "sparkle": "magic", "click": "a switch", "rain": "rain", "snore": "snoring", "steps": "quick feet", "horn": "motorbike horn, twice", "bell": "school bell",
    "fridge": "fridge door opens", "button": "a last little chord: the end",
}


def np_():
    import numpy as np
    return np


# ---------- instruments: each returns mono samples ----------

def hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def _t(dur):
    return np_().arange(int(dur * RATE)) / RATE


def _noise(n, seed=1):
    return np_().random.default_rng(seed).standard_normal(n)


def _band(x, lo, hi):
    """Keep lo..hi Hz, with soft edges."""
    np = np_()
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    g = 1 / (1 + (f / hi) ** 8) * (1 - 1 / (1 + (f / max(lo, 1)) ** 8))
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


@lru_cache(maxsize=400)
def pluck(note, dur=0.7, soft=0.5, seed=3):
    """A plucked string (Karplus-Strong)."""
    np = np_()
    f = hz(note)
    n = int(RATE / f - soft)
    ring = _noise(n, seed)
    ring = np.convolve(np.tile(ring, 3), np.ones(3) / 3, "same")[n:2 * n]
    keep, out = 0.996 ** (220 / f + 0.4), []
    for _ in range(int(dur * f * 1.05) + 2):
        out.append(ring)
        ring = keep * ((1 - soft) * ring + soft * np.roll(ring, 1))
    x = np.concatenate(out)
    x = np.interp(np.arange(int(dur * RATE)) * f * (n + soft) / RATE, np.arange(len(x)), x)
    return x * np.minimum(1, (dur - _t(dur)[:len(x)]) / 0.05) * 0.5


@lru_cache(maxsize=400)
def mallet(note, dur=0.6):
    np, t, f = np_(), _t(dur), hz(note)
    return (np.sin(2 * np.pi * f * t) * np.exp(-6.5 * t) + 0.28 * np.sin(8 * np.pi * f * t) * np.exp(-20 * t)
            + 0.10 * np.sin(20 * np.pi * f * t) * np.exp(-45 * t)) * np.minimum(1, t / 0.002) * 0.6


@lru_cache(maxsize=400)
def epiano(note, dur=0.9):
    np, t, f = np_(), _t(dur), hz(note)
    m = 1.5 * np.exp(-5 * t) * np.sin(2 * np.pi * f * t) + 0.35 * np.exp(-22 * t) * np.sin(28 * np.pi * f * t)
    return np.sin(2 * np.pi * f * t + m) * np.exp(-3.2 * t) * np.minimum(1, t / 0.003) * np.minimum(1, (dur - t) / 0.04) * 0.5


@lru_cache(maxsize=200)
def bass(note, dur=0.4):
    np, t, f = np_(), _t(dur), hz(note)
    return (np.sin(2 * np.pi * f * t) + 0.45 * np.sin(4 * np.pi * f * t) * np.exp(-9 * t) + 0.2 * np.sin(6 * np.pi * f * t) * np.exp(-16 * t)) \
        * np.exp(-3.5 * t) * np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.03) * 0.7


@lru_cache(maxsize=200)
def brass(note, dur=0.3):
    np, t, f = np_(), _t(dur), hz(note)
    e = np.minimum(1, t / 0.03) * np.minimum(1, (dur - t) / 0.05)
    return sum(np.sin(2 * np.pi * f * k * t * (1 + 0.0015 * np.sin(34 * t))) / k * np.minimum(1, e * 7 / k) for k in range(1, 8)) * e * 0.33


@lru_cache(maxsize=200)
def strings(note, dur=2.0, trem=0.0):
    np, t, f = np_(), _t(dur), hz(note)
    x = sum(np.sin(2 * np.pi * f * k * t * d + k) / k ** 1.5 for k in range(1, 6) for d in (0.997, 1.0, 1.003)) / 5
    e = np.minimum(1, t / 0.25) * np.minimum(1, (dur - t) / 0.25)
    return x * e * (1 - trem * 0.5 * (1 + np.sin(2 * np.pi * 9 * t)))


@lru_cache(maxsize=40)
def drum(kind):
    np = np_()
    if kind == "kick":
        t = _t(0.25)
        return np.sin(2 * np.pi * (48 * t + 26 * (1 - np.exp(-28 * t)) / 9)) * np.exp(-14 * t)
    if kind == "timpani":
        t = _t(0.7)
        return (np.sin(2 * np.pi * 98 * t) + 0.5 * np.sin(2 * np.pi * 147 * t)) * np.exp(-6 * t) * np.minimum(1, t / 0.002)
    if kind == "snap":
        t = _t(0.12)
        return _band(_noise(len(t), 5), 1500, 4200) * np.exp(-55 * t) * 1.6
    if kind == "snare":
        t = _t(0.16)
        return _band(_noise(len(t), 6), 900, 7000) * np.exp(-26 * t) * 0.7 + 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-30 * t)
    if kind == "tock":
        t = _t(0.06)
        return np.sin(2 * np.pi * 1150 * t) * np.exp(-90 * t) + 0.5 * np.sin(2 * np.pi * 2700 * t) * np.exp(-130 * t)
    if kind == "tick":
        t = _t(0.05)
        return np.sin(2 * np.pi * 1700 * t) * np.exp(-110 * t) + 0.5 * np.sin(2 * np.pi * 3900 * t) * np.exp(-160 * t)
    t = _t(0.07)  # shaker
    return _band(_noise(len(t), 7), 5000, 12000) * np.sin(np.pi * t / 0.07) ** 2 * 0.5


@lru_cache(maxsize=4)
def _hall(length=0.7):
    np = np_()
    t = _t(length)
    ir = np.stack([_band(_noise(len(t), s), 200, 6000) for s in (11, 12)], 1) * np.exp(-7.5 * t)[:, None]
    ir[:int(0.008 * RATE)] = 0
    return ir / np.sqrt((ir ** 2).sum(axis=0))


def reverb(x, wet):
    """Stereo in, stereo out, same length."""
    np = np_()
    ir, n = _hall(), len(x)
    size = 1 << (n + len(ir)).bit_length()
    y = np.stack([np.fft.irfft(np.fft.rfft(x[:, c], size) * np.fft.rfft(ir[:, c], size), size)[:n] for c in (0, 1)], 1)
    return x + wet * y


def _put(buf, at, x, gain=1.0, pan=0.0):
    i = int(at * RATE)
    if i >= len(buf) or i < 0:
        return
    x = x[:len(buf) - i]
    buf[i:i + len(x), 0] += x * gain * math.sqrt((1 - pan) / 2) * 1.414
    buf[i:i + len(x), 1] += x * gain * math.sqrt((1 + pan) / 2) * 1.414


# ---------- music ----------

@lru_cache(maxsize=16)
def loop(mood: str, account: str):
    """Four bars that repeat without a seam (what rings over the end is folded onto the start)."""
    np = np_()
    key = 0 if account == "A" else -2
    lead = mallet if account == "A" else epiano        # the raccoon has a marimba, the boy an electric piano
    bpm = {"happy": 116, "sneaky": 100, "tense": 126, "sad": 72, "night": 66, "boast": 108, "chaos": 168, "warm": 86}[mood]
    s = 60 / bpm / 4                                   # one sixteenth
    n = int(64 * s * RATE)
    buf = np.zeros((n * 2, 2))

    def play(step, x, g=1.0, pan=0.0):
        _put(buf, step * s, x, g, pan)

    def melody(notes, inst, g, up=0, pan=0.15, length=0.6):
        for step, note in notes:
            play(step, inst(note + key + up, length), g, pan)

    if mood in ("happy", "warm"):
        chords = ((48, (60, 64, 67)), (45, (57, 60, 64)), (41, (57, 60, 65)), (43, (55, 59, 62)))
        for b, (root, ch) in enumerate(chords):
            o = b * 16
            if mood == "happy":
                play(o, bass(root + key - 12 if root > 44 else root + key), 0.9)
                play(o + 8, bass(root + key - 5), 0.75)
                for k in (4, 12):
                    for j, c in enumerate(ch):
                        play(o + k + 0.12 * j, pluck(c + key + 12, 0.32, 0.45), 0.42, -0.3)
                    play(o + k, drum("snap"), 0.22, 0.3)
                for k in range(0, 16, 2):
                    play(o + k, drum("shaker"), 0.30 if k % 4 else 0.16, 0.45)
            else:
                play(o, bass(root + key, 1.2), 0.55)
                for k, j in enumerate((0, 1, 2, 1, 0, 1, 2, 1)):
                    play(o + 2 * k, pluck(ch[j] + key + 12, 0.9, 0.5), 0.5, -0.25 + 0.1 * j)
                play(o, strings(ch[1] + key, 16 * s + 0.2), 0.10)
        tune = ([(0, 76), (3, 79), (6, 81), (8, 79), (14, 76), (16, 72), (19, 76), (22, 74), (24, 72), (32, 77), (35, 81), (38, 84), (40, 81), (46, 79),
                 (48, 79), (51, 74), (54, 76), (56, 74), (59, 71)] if mood == "happy" else [(0, 76), (8, 79), (16, 72), (28, 74), (32, 77), (40, 76), (48, 74), (56, 71)])
        melody(tune, lead, 0.42 if mood == "happy" else 0.30, length=0.5 if mood == "happy" else 1.2)
    elif mood == "sneaky":
        for k, note in enumerate((45, 44, 43, 42, 41, 42, 43, 44, 45, 44, 43, 42, 41, 40, 40, 44)):
            play(k * 4, pluck(note + key, 0.32, 0.6), 1.25)
            play(k * 4, bass(note + key, 0.22), 0.5)
            if k % 2:
                play(k * 4, drum("snap"), 0.40, 0.35)
        melody([(6, 69), (7, 72), (10, 71), (22, 69), (23, 72), (26, 75), (38, 69), (39, 72), (42, 71), (54, 68), (55, 71), (58, 64)], pluck, 0.55, length=0.18, pan=-0.3)
    elif mood == "tense":
        for k in range(32):
            play(k * 2, bass(33 + key + (1 if 16 <= k < 24 else 0), 0.16), 0.95 if k % 4 == 0 else 0.55)
        for k in range(16):
            play(k * 4, drum("tick" if k % 2 == 0 else "tock"), 0.12, 0.4)
        for b, note in enumerate((57, 58, 59, 60)):
            play(b * 16, strings(note + key, 16 * s + 0.2, 0.8), 0.22, -0.2)
            play(b * 16, strings(note + key + 6, 16 * s + 0.2, 0.8), 0.14, 0.3)
    elif mood == "sad":
        for b, ch in enumerate(((57, 60, 64), (53, 57, 60), (48, 55, 64), (52, 56, 59))):
            for k, j in enumerate((0, 1, 2, 1)):
                play(b * 16 + 4 * k, mallet(ch[j] + key + 12, 1.0), 0.5, 0.2 * (j - 1))
            play(b * 16, strings(ch[0] + key, 16 * s + 0.2), 0.16)
        melody([(0, 76), (12, 74), (16, 72), (32, 71), (40, 72), (48, 71)], lead, 0.34, length=1.4)
    elif mood == "night":
        for b, ch in enumerate(((48, 55, 64), (45, 52, 60), (41, 57, 64), (43, 55, 62))):
            for c in ch:
                play(b * 16, strings(c + key, 16 * s + 0.4), 0.22, 0.1 * (c % 3 - 1))
        melody([(2, 79), (18, 76), (26, 83), (38, 81), (52, 74)], mallet, 0.26, length=1.4)
        for k in range(0, 64, 8):
            for q in range(3):
                t = _t(0.035)
                play(k + 3 + q * 0.42, np.sin(2 * np.pi * 4300 * t) * np.sin(np.pi * t / 0.035) ** 2, 0.012, 0.6 if k % 16 else -0.6)
    elif mood == "boast":
        for b, root in enumerate((48, 48, 53, 55)):
            o = b * 16
            for k, g in ((0, 1.0), (6, 0.5), (8, 0.9), (14, 0.5)):
                for c in (0, 4, 7):
                    play(o + k, brass(root + c + key, 0.20 if k % 8 else 0.32), 0.42 * g, -0.2)
            play(o, drum("timpani"), 0.8)
            play(o + 8, drum("timpani"), 0.55)
            for k in (4, 7, 10, 11, 12, 15):
                play(o + k, drum("snare"), 0.30 if k in (4, 12) else 0.15, 0.3)
        melody([(0, 72), (3, 72), (4, 72), (8, 76), (12, 79), (16, 79), (22, 76), (24, 79), (32, 81), (35, 81), (36, 81), (40, 77), (48, 79), (52, 74), (56, 71)], brass, 0.42, length=0.26)
    else:  # chaos
        for k in range(16):
            root = (45, 45, 43, 40)[k // 4]
            play(k * 4, bass(root + key, 0.14), 1.0)
            play(k * 4 + 2, pluck(root + 12 + key, 0.12, 0.4), 0.6, -0.3)
            play(k * 4 + 2, drum("snare"), 0.22, 0.25)
            play(k * 4, drum("kick"), 0.5)
        run = (69, 71, 72, 74, 76, 74, 72, 71)
        melody([(k, run[k % 8] + (0, -2, 0, -5)[k // 16]) for k in range(0, 64, 1) if k % 4 != 3], pluck, 0.36, length=0.12)
    out = buf[:n] + buf[n:]
    out = reverb(np.concatenate([out, out]), 0.10)[n:]
    return out / np.sqrt(np.mean(out ** 2))            # RMS 1


# ---------- effects ----------

def _slide(f0, f1, dur, decay=2.0, wave=1):
    np, t = np_(), _t(dur)
    ph = 2 * np.pi * np.cumsum(f0 * (f1 / f0) ** (t / dur)) / RATE
    return sum(np.sin(k * ph) / k ** 2 for k in range(1, wave + 1)) * np.exp(-decay * t) * np.minimum(1, t / 0.004) * np.minimum(1, (dur - t) / 0.03)


def _many(dur, items):
    np = np_()
    buf = np.zeros(int(dur * RATE))
    for at, x, g in items:
        i = int(at * RATE)
        x = x[:max(0, len(buf) - i)]
        buf[i:i + len(x)] += x * g
    return buf


@lru_cache(maxsize=64)
def effect(name: str):
    """One effect, peak near 1."""
    np = np_()
    t = _t(1.0)

    def burst(dur, lo, hi, decay, seed=1):
        u = _t(dur)
        return _band(_noise(len(u), seed), lo, hi) * np.exp(-decay * u) * np.minimum(1, u / 0.002)
    if name == "pop":
        x = _slide(420, 1150, 0.075, 8)
    elif name == "whoosh":
        u = _t(0.30)
        x = _band(_noise(len(u), 2), 500, 3200) * np.sin(np.pi * u / 0.30) ** 2 + 0.5 * _band(_noise(len(u), 3), 2500, 8000) * np.sin(np.pi * np.minimum(1, u / 0.2)) ** 2
    elif name == "boing":
        u = _t(0.55)
        ph = 2 * np.pi * np.cumsum(190 + 210 * np.exp(-5 * u) + 46 * np.exp(-4 * u) * np.sin(2 * np.pi * 17 * u)) / RATE
        x = (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * np.exp(-6 * u)
    elif name == "thud":
        u = _t(0.4)
        x = np.sin(2 * np.pi * (52 * u + 60 * (1 - np.exp(-30 * u)) / 30)) * np.exp(-11 * u) + 0.5 * burst(0.4, 80, 900, 30)
    elif name == "ting":
        x = sum(np.sin(2 * np.pi * f * t) * np.exp(-d * t) * g for f, d, g in ((2093, 5, 1), (4186 * 1.01, 8, 0.45), (6279 * 1.02, 14, 0.25)))
    elif name == "tick":
        x = _many(1.0, [(k * 0.5, drum("tick" if k % 2 == 0 else "tock"), 1) for k in range(2)])
    elif name == "knock":
        k = _slide(260, 150, 0.09, 26) + 0.5 * burst(0.09, 300, 1800, 50)
        x = _many(0.7, [(0, k, 1), (0.17, k, 0.8), (0.34, k, 1)])
    elif name == "creak":
        u = _t(0.6)
        ph = 2 * np.pi * np.cumsum(70 + 60 * u + 25 * np.sin(2 * np.pi * 3 * u)) / RATE
        x = _band(np.sign(np.sin(ph)) * (0.6 + 0.4 * _noise(len(u), 4) / 3), 500, 2600) * np.sin(np.pi * u / 0.6)
    elif name == "door":
        x = _many(0.45, [(0, burst(0.05, 700, 3000, 60), 0.5), (0.05, _slide(120, 55, 0.3, 14), 1.2), (0.05, burst(0.2, 100, 1600, 24), 0.8)])
    elif name == "crunch":
        rng = np.random.default_rng(8)
        x = _many(0.6, [(0, _slide(180, 90, 0.08, 20), 0.8)] + [(float(a), burst(0.04, 900, 6500, 80, k), float(g)) for k, (a, g) in
                                                                  enumerate(zip(np.sort(rng.uniform(0, 0.42, 26)), rng.uniform(0.3, 1, 26)))])
    elif name == "gulp":
        x = _many(0.4, [(0, _slide(210, 520, 0.07, 6, 2), 0.7), (0.10, _slide(330, 95, 0.20, 5, 2), 1)])
    elif name == "melt":
        x = _slide(760, 130, 0.95, 1.4, 3) + _many(0.95, [(0.12 * k + 0.1, _slide(300 + 40 * (k % 3), 620, 0.05, 6), 0.35) for k in range(7)])
    elif name == "rise":
        x = _slide(240, 980, 0.75, 1.0, 3)
    elif name == "buzz":
        u = _t(0.42)
        x = _band(np.sign(np.sin(2 * np.pi * 98 * u)) + np.sign(np.sin(2 * np.pi * 104 * u)), 90, 2600) * np.minimum(1, (0.42 - u) / 0.03) * 0.5
    elif name == "phone":
        x = _many(0.6, [(0, mallet(88, 0.3), 1), (0.13, mallet(93, 0.4), 1)])
    elif name == "keys":
        rng = np.random.default_rng(3)
        x = _many(0.9, [(0.09 * k + float(rng.uniform(0, 0.03)), burst(0.03, 1200, 6000, 130, k), float(rng.uniform(0.5, 1))) for k in range(9)])
    elif name == "crash":
        rng = np.random.default_rng(5)
        x = _many(1.1, [(0, burst(0.8, 300, 9000, 7), 0.8)] + [(float(a), sum(np.sin(2 * np.pi * f * _t(0.25)) for f in (float(q), float(q) * 1.51)) * np.exp(-16 * _t(0.25)), 0.3)
                                                               for a, q in zip(rng.uniform(0, 0.6, 9), rng.uniform(1800, 5200, 9))])
    elif name == "crickets":
        u = _t(0.045)
        c = np.sin(2 * np.pi * 4350 * u) * np.sin(np.pi * u / 0.045) ** 2
        x = _many(1.3, [(a + q * 0.062, c, 1) for a in (0.05, 0.50, 0.95) for q in range(4)])
    elif name == "scratch":
        u = _t(0.42)
        ph = np.cumsum(900 * np.abs(np.sin(2 * np.pi * 3.4 * u)) + 90) / RATE
        x = _band(_noise(len(u), 6) * (0.5 + 0.5 * np.sin(2 * np.pi * ph)) + np.sin(2 * np.pi * ph * 2), 350, 5200) * np.minimum(1, (0.42 - u) / 0.05)
    elif name == "heart":
        b = _slide(78, 44, 0.16, 14)
        x = _many(1.3, [(0, b, 1), (0.20, b, 0.75), (0.70, b, 1), (0.90, b, 0.75)])
    elif name == "drum":
        x = _many(1.2, [(0.045 * k, drum("snare"), 0.25 + 0.6 * k / 24) for k in range(24)])
    elif name == "hit":
        x = _many(1.0, [(0, sum(brass(q, 0.5) for q in (36, 43, 48, 51, 54)), 0.5), (0, drum("timpani"), 1.0), (0, burst(0.5, 200, 5000, 12), 0.35)])
    elif name == "sad":
        def wah(note, dur):
            u = _t(dur)
            f = hz(note) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * u) * (dur > 0.4)) * (1 - 0.03 * (u / dur) * (dur > 0.4))
            ph = 2 * np.pi * np.cumsum(f) / RATE
            o = 0.25 + 0.75 * np.sin(np.pi * np.minimum(1, u / min(dur, 0.35))) ** 2
            return sum(np.sin(k * ph) / k * o ** (k * 0.45) for k in range(1, 9)) * np.minimum(1, u / 0.02) * np.minimum(1, (dur - u) / 0.05)
        x = _many(1.7, [(0, wah(58, 0.27), 1), (0.30, wah(57, 0.27), 1), (0.60, wah(56, 0.27), 1), (0.90, wah(55, 0.75), 1)])
    elif name == "sparkle":
        x = _many(0.8, [(0.055 * k, mallet(84 + (0, 4, 7, 12, 16, 19, 24)[k], 0.4), 0.8) for k in range(7)])
    elif name == "click":
        x = _many(0.12, [(0, burst(0.02, 1500, 7000, 200), 1), (0.035, burst(0.03, 700, 4000, 140, 4), 0.8)])
    elif name == "rain":
        u = _t(2.0)
        x = _band(_noise(len(u), 9), 900, 9000) * np.minimum(1, u / 0.2) * np.minimum(1, (2.0 - u) / 0.3)
    elif name == "snore":
        u = _t(1.2)
        x = _band((np.sin(2 * np.pi * 62 * u) > 0.2) * 1.0 + 0.25 * _noise(len(u), 3), 90, 900) * np.sin(np.pi * np.minimum(1, u / 0.7)) ** 2
    elif name == "steps":
        s = _slide(320, 160, 0.05, 40) + 0.6 * burst(0.05, 500, 3000, 90)
        x = _many(0.55, [(0.11 * k, s, 1 - 0.1 * k) for k in range(5)])
    elif name == "horn":
        u = _t(0.17)
        h = _band(np.sign(np.sin(2 * np.pi * 415 * u)) + np.sign(np.sin(2 * np.pi * 523 * u)), 300, 4500) * np.minimum(1, u / 0.01) * np.minimum(1, (0.17 - u) / 0.02)
        x = _many(0.5, [(0, h, 1), (0.24, h, 1)])
    elif name == "bell":
        u = _t(1.2)
        x = sum(np.sin(2 * np.pi * f * u) for f in (1480, 2220, 3170)) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * u))) * np.minimum(1, (1.2 - u) / 0.3)
    elif name == "fridge":
        x = _many(0.9, [(0, burst(0.12, 200, 1500, 26), 1), (0.10, sum(np.sin(2 * np.pi * f * t[:int(0.7 * RATE)]) for f in (1318, 1976)) * np.exp(-6 * t[:int(0.7 * RATE)]), 0.35)])
    else:  # button
        x = _many(1.0, [(0, pluck(48, 0.8, 0.5), 1), (0, bass(36, 0.6), 0.9)] + [(0.02 * j, pluck(c, 0.8, 0.45), 0.7) for j, c in enumerate((60, 64, 67, 72))])
    x = _band(x, 20, 7000)  # without the sharp top
    return x / max(1e-9, np.max(np.abs(x)))


GAIN = {"pop": 0.10, "whoosh": 0.20, "boing": 0.24, "thud": 0.42, "ting": 0.17, "tick": 0.22, "knock": 0.32, "creak": 0.17, "door": 0.38, "crunch": 0.36, "gulp": 0.30,
        "melt": 0.17, "rise": 0.15, "buzz": 0.20, "phone": 0.22, "keys": 0.16, "crash": 0.26, "crickets": 0.09, "scratch": 0.26, "heart": 0.50, "drum": 0.22,
        "hit": 0.32, "sad": 0.24, "sparkle": 0.15, "click": 0.30, "rain": 0.05, "snore": 0.16, "steps": 0.16, "horn": 0.16, "bell": 0.14, "fridge": 0.26, "button": 0.30}


@lru_cache(maxsize=64)
def level(name: str) -> float:
    """How loud an effect goes into the mix: an eighth of its old gain, and never above FX."""
    np = np_()
    x, w = _band(effect(name), 200, 12000), RATE // 10  # what a phone speaker and the ear notice
    c = np.cumsum(np.concatenate([[0], np.concatenate([x, np.zeros(w)]) ** 2]))
    return min(GAIN[name] / 8, 10 ** (FX / 20) / math.sqrt(((c[w:] - c[:-w]) / w).max() + 1e-12))


BY_MOVE = {  # what a move sounds like, and when in the shot
    "jump": [("boing", 0.09)], "enter": [("steps", 0.0)], "leave": [("whoosh", 0.20)], "fall": [("thud", 0.42)], "chomp": [("whoosh", 0.14), ("crunch", 0.52), ("gulp", 1.0)],
    "sink": [("melt", 0.0)], "float": [("rise", 0.0)], "grow": [("rise", 0.0)], "shrink": [("melt", 0.0)], "sneak": [("steps", 0.1)], "spin": [("whoosh", 0.0)],
    "peek": [("pop", 0.05)], "pop": [("pop", 0.0)],
}


def events(plan: dict) -> list[tuple]:
    """(second, effect, gain) for the whole video."""
    out = []
    for s in plan["shots"]:
        at = s["start"]
        for a in s["actors"]:
            out += [(at + dt, name, 0.6 if a["move"] == "sneak" else 1.0) for name, dt in BY_MOVE.get(a["move"], [])]
        for p in s["props"]:
            out += [(at + (0.56 if p["move"] == "fall" else dt), name, 0.9) for name, dt in BY_MOVE.get(p["move"], []) if p["move"] != "leave"]
        if s["cam_move"] == "whip":
            out.append((at, "whoosh", 0.8))
        if s["cam_move"] == "punch":
            out.append((at + s["beat"], "thud", 0.45))
        if "focus" in s["fx"]:
            out.append((at, "hit", 0.8))
        if "open" in s["fx"]:
            out.append((at + 0.04, "fridge", 1.0))
        if "close" in s["fx"]:
            out.append((at + s["dur"] - 0.46, "door", 0.9))
        if "rain" in s["fx"]:
            out += [(at + k * 1.7, "rain", 1.0) for k in range(math.ceil(s["dur"] / 1.7))]
        if s["note"]:
            out.append((at + 0.04, "pop", 0.7))
        for x in s["sfx"]:
            name, when = (x["name"], x.get("at", 0)) if isinstance(x, dict) else (x, 0)
            when = (s["say"]["end"] + 0.04 if s["say"] else 0.3) if when == "after" else float(when)
            out.append((at + when, name, 1.0))
    seen, keep = set(), []
    for e in sorted(out):  # the same effect asked for twice at the same moment sounds once
        if (e[1], round(e[0], 1)) not in seen:
            seen.add((e[1], round(e[0], 1)))
            keep.append(e)
    return keep


# ---------- mix and master ----------

def music_parts(plan: dict) -> list[tuple]:
    """(start, end, mood) of every stretch of music. "stop" is silence until another mood is named."""
    parts, mood = [], "happy" if plan["account"] == "A" else "sneaky"
    for s in plan["shots"]:
        mood = s["music"] or mood
        if parts and parts[-1][2] == mood:
            parts[-1] = (parts[-1][0], s["start"] + s["dur"], mood)
        else:
            parts.append((s["start"], s["start"] + s["dur"], mood))
    return [p for p in parts if p[2] != "stop"]


def mix(plan: dict, takes: list[dict], out: Path, ceiling: float = 0.0) -> dict:
    """Write the finished soundtrack to `out` and say how it measures."""
    np = np_()
    from . import voice
    n = int(round(plan["seconds"] * RATE))
    speech, music, fx = (np.zeros((n, 2)) for _ in range(3))
    k, spans = 0, []
    for s in plan["shots"]:
        if not s["say"]:
            continue
        x, at = voice.load(takes[k]["wav"]), s["start"] + s["say"]["start"]
        where = next((a["at"] for a in s["actors"] if a["who"] == s["say"]["who"]), "center")
        pan = {"left": -0.16, "right": 0.16}.get(where, 0.0) + (0.35 if s["say"]["off"] else 0)
        _put(speech, at, x, 0.85 if s["say"]["off"] else 1.0, pan)
        spans.append((at, at + len(x) / RATE))
        k += 1
    speech = reverb(speech, 0.05)
    for a, b, mood in music_parts(plan):
        i, j = int(a * RATE), min(n, int(b * RATE))
        x = loop(mood, plan["account"])
        x = np.resize(x, (j - i, 2)) if j - i <= len(x) else np.tile(x, (math.ceil((j - i) / len(x)), 1))[:j - i]
        x = x.copy()
        f = int(0.03 * RATE)  # a cut in the music is meant to be heard; only the click is taken off
        x[:f] *= np.linspace(0, 1, f)[:, None]
        x[-f:] *= np.linspace(1, 0, f)[:, None]
        music[i:j] += x
    music *= _duck(n, spans)[:, None]
    for at, name, g in events(plan):
        _put(fx, at, effect(name), g * level(name))
    fx = reverb(fx, 0.10) * (_duck(n, spans, 0.0, -7.0))[:, None]
    room = _band(_noise(n, 21), 60, 900)[:, None] * 10 ** (-60 / 20) * 3
    bed = music + fx + room

    def over():
        """How far each line stands above everything under it, in the band where words live."""
        a, b = (_band(x.mean(axis=1), 300, 4000) ** 2 for x in (speech, bed))
        return [round(10 * math.log10((a[int(s * RATE):int(e * RATE)].mean() + 1e-9) / (b[int(s * RATE):int(e * RATE)].mean() + 1e-9)), 1) for s, e in spans]
    for (s, e), db in zip(spans, over()):  # a loud effect on top of a line: the line wins
        if db < CLEAR_OVER:
            bed *= _duck(n, [(s, e)], 0.0, db - CLEAR_OVER)[:, None]
    full = speech + bed
    raw = Path(out).with_suffix(".raw.wav")
    voice.store(raw, full * (0.7 / max(0.7, np.max(np.abs(full)))))
    _master(raw, out, ceiling)
    raw.unlink()
    return {"speech_over_bed_db": over(), "events": [(round(a, 2), b) for a, b, _ in events(plan)], "music": [(round(a, 2), round(b, 2), m) for a, b, m in music_parts(plan)],
            **loudness(out)}


def _duck(n, spans, open_db=MUSIC_OPEN, under_db=MUSIC_UNDER):
    """A gain that is low while somebody speaks, sinking just before, back up after."""
    np = np_()
    g = np.full(n, open_db)
    for a, b in spans:
        g[max(0, int((a - 0.06) * RATE)):int((b + 0.10) * RATE)] = under_db
    w = int(0.12 * RATE)
    c = np.cumsum(np.concatenate([np.full(w, g[0]), g, np.full(w, g[-1])]))
    smooth = (c[w:] - c[:-w])[w // 2:w // 2 + n] / w
    return 10 ** (smooth / 20)


def loudness(path) -> dict:
    """Integrated loudness and true peak, by EBU R128."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    try:
        j = json.JSONDecoder().raw_decode(r[r.rindex("{"):])[0]
        return {"lufs": float(j["input_i"]), "peak_db": float(j["input_tp"])}
    except ValueError:
        return {"lufs": -99.0, "peak_db": -99.0}  # no sound at all


def _master(src, out, ceiling=0.0, target=LOUDNESS):
    """One gain for the whole video, then a limiter for the few peaks. Dynamics stay: a silence stays silent."""
    gain = target - loudness(src)["lufs"]
    for _ in range(4):
        af = (f"volume={gain:.2f}dB,acompressor=threshold=-14dB:ratio=2:attack=8:release=120:makeup=1,aresample=192000,"
              f"alimiter=limit={10 ** ((PEAK - 1.6 - ceiling) / 20):.4f}:attack=2:release=60:level=false,aresample={RATE}")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", af, "-ac", "2", "-c:a", "pcm_s16le", str(out)], check=True)
        off = target - loudness(out)["lufs"]
        if abs(off) < 0.25:
            break
        gain += off
