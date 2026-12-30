"""Voices, sound and pictures, without the voice models: recorded lines are replaced by a hum."""
import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

from meta_engine import draw, props, quality, sound, stage, video, voice  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = {f.stem: json.loads(f.read_text(encoding="utf-8"))["video"] for f in (REPO / "prompts" / "examples").glob("*.json")}
OF = {"noithiet": "A", "votri": "A", "pov": "B", "hopkin": "B"}


def hum(tmp_path, v, account, **kw):
    """Takes as voice.record returns them: a modulated tone in place of speech."""
    out = []
    for i, say in enumerate(video.lines(v)):
        e = voice.estimate(account, say)
        t = np.arange(int(e["dur"] * voice.RATE)) / voice.RATE
        x = 0.15 * sum(np.sin(2 * np.pi * 180 * k * t) / k for k in range(1, 20)) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t))
        voice.store(tmp_path / f"{i}.wav", x.astype(np.float32))
        out.append({**e, "who": say["who"], "text": say["text"], "heard": say["text"], "cer": 0.0, "rate": 4.0, "env": voice.mouth(x), "wav": str(tmp_path / f"{i}.wav"), **kw})
    return out


def test_cloud_publisher_can_import_the_engine_without_numpy():
    code = "import sys; sys.modules['numpy'] = None; import meta_engine.cli"
    assert subprocess.run([sys.executable, "-c", code], cwd=REPO, env={"PYTHONPATH": str(REPO / "src"), "PATH": ""}).returncode == 0


def test_every_character_and_speaking_thing_has_one_voice():
    for account, cast in video.CAST.items():
        assert set(voice.VOICES[account]) == set(cast) | {"vat"}
        assert len({(v.look, v.seed) for v in voice.VOICES[account].values()}) == len(cast) + 1
        for v in voice.VOICES[account].values():
            assert not re.search(r"[()]", v.look) and 60 < v.hz < 450 and 3 < v.pace < 6
    assert not {(v.look, v.seed) for v in voice.VOICES["A"].values()} & {(v.look, v.seed) for v in voice.VOICES["B"].values()}


class FakeWorker:
    """Speaks a tone at the pitch asked for and hears what it is told to hear."""

    def __init__(self, hears, hz=246.0, seconds=1.0):
        self.hears, self.hz, self.seconds, self.said = list(hears), hz, seconds, []

    def __call__(self, **job):
        if "hear" in job:
            return {"text": self.hears.pop(0), "words": []}
        self.said.append(job)
        t = np.arange(int(self.seconds * voice.RATE)) / voice.RATE
        voice.store(job["out"], (0.3 * sum(np.sin(2 * np.pi * self.hz * k * t) / k for k in range(1, 8))).astype(np.float32))
        return {}


@pytest.fixture
def studio(tmp_path, monkeypatch):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is only needed on the machine that renders")
    monkeypatch.setenv("META_ROOT", str(tmp_path))

    def use(*hears, **kw):
        w = FakeWorker(hears, **kw)
        monkeypatch.setattr(voice, "worker", lambda: w)
        return w
    return use


LINE = {"who": "goy", "text": "cái bánh của tui đâu", "act": "outraged, fast"}


def test_a_line_is_acted_by_its_own_voice_and_recorded_once(studio):
    w = studio(*["cái bánh của tui đâu"] * 3)
    take = voice.record([LINE], "A")[0]
    invent, *lines = w.said
    assert "voice" not in invent and "Southern" in invent["style"] and invent["seed"] == voice.VOICES["A"]["goy"].seed
    assert len(lines) == voice.LEAST and {j["style"] for j in lines} == {"outraged, fast"} and len({j["seed"] for j in lines}) == 3
    assert all(Path(j["voice"]).parent.name == "voices" and Path(j["voice"]).exists() for j in lines)
    assert 1 <= take["tempo"] <= voice.FASTEST and take["cer"] == 0
    assert voice.record([LINE], "A")[0]["wav"] == take["wav"] and len(w.said) == 4  # from disk: nothing new was spoken
    assert voice.saved(LINE, "A") != voice.saved({**LINE, "act": "whispering"}, "A")


def test_a_line_nobody_understands_is_refused(studio):
    w = studio(*["trời mưa rồi em ơi"] * voice.TAKES)
    with pytest.raises(voice.Garbled, match="Reword"):
        voice.record([LINE], "A")
    assert len(w.said) == 1 + voice.TAKES


def test_a_take_in_another_pitch_loses(studio):
    assert abs(voice.pitch(np.sin(2 * np.pi * 180 * np.arange(voice.RATE) / voice.RATE).astype(np.float32)) - 180) < 4


@pytest.mark.parametrize("said, heard, clear", [
    ("ổng lại quên bật tui rồi.", "Ông lại quên bật tôi rồi", True),     # the recogniser writes Southern words the Northern way
    ("còn hai phần trăm à.", "còn 2 phần trăm à", True),
    ("cho xin miếng bánh đi.", "chào sinh mừng", False),
    ("nghề của anh đó hả.", "", False),
])
def test_letter_error_rate_knows_a_slurred_take(said, heard, clear):
    assert (voice.cer(said, heard) <= voice.CLEAR) == clear


def test_words_are_timed_even_when_the_recogniser_misses_one():
    times = voice.align("có gì mới đâu".split(), [["có", 0.1, 0.3], ["mới", 0.6, 0.8], ["đâu", 0.8, 1.1]], 1.2)
    assert len(times) == 4 and times[1] == (0.3, 0.6) and all(a <= b for a, b in times)


def test_length_of_a_shot_follows_the_recorded_voice():
    v = EXAMPLES["noithiet"]
    slow = [{**voice.estimate("A", s), "dur": 2.0} for s in video.lines(v)]
    shots = video.resolve(v, "A", slow)
    assert shots[0]["dur"] >= shots[0]["say"]["start"] + 2.0 and shots[0]["say"]["end"] <= shots[0]["dur"]


def test_people_who_argue_leave_no_air():
    """The engine closes the gaps, whatever the storyboard asks for; only the last picture keeps its time."""
    v = copy.deepcopy(EXAMPLES["noithiet"])
    for s in v["shots"]:
        s.update(pause=1.4, hold=2.4)
    shots = video.resolve(v, "A")
    for s, after in zip(shots, shots[1:]):
        if s["say"]:
            assert s["say"]["start"] <= video.LATE
            assert s["dur"] - s["say"]["end"] <= video.AIR + 0.09 or s["dur"] <= s["say"]["start"] + 0.4 + len(s["say"]["text"].split()) / 5.5
        else:
            assert s["dur"] <= video.LONG_SILENT + 0.09
    assert shots[-1]["dur"] >= 2.4


@pytest.mark.parametrize("name", OF)
def test_examples_keep_every_word_in_the_safe_zone(name):
    assert quality.text_problems(video.plan(EXAMPLES[name], OF[name])) == []


def test_everything_in_the_kit_can_be_drawn():
    names = list(props.PROPS)
    for account, cast in video.CAST.items():
        for i, who in enumerate(cast):
            v = {"title": "thử", "shots": [{"place": "nha", "cam": "wide", "actors": [{"who": who, "mood": video.MOODS[i], "pose": video.POSES[i], "move": stage.MOVES[i]}],
                                            "props": [{"what": n, "at": a} for n, a in zip(names[3 * i:3 * i + 3], stage.AT)]}]}
            assert stage.frame(video.plan(v, account), 6).size == (1080, 1920)
    for place in video.PLACES:
        assert draw.backdrop("A", place, 0, False)


def test_every_mood_and_effect_makes_sound():
    for m in sound.MUSIC:
        x = sound.loop(m, "A")
        assert np.isfinite(x).all() and np.abs(x).max() > 1
    for e in sound.SFX:
        x = sound.effect(e)
        assert np.isfinite(x).all() and 0.99 < np.abs(x).max() <= 1.001 and e in sound.GAIN
        heard = np.convolve(sound._band(np.pad(x, sound.RATE // 10), 200, 12000) ** 2, np.ones(4800) / 4800, "valid").max() ** 0.5 * sound.level(e)
        assert 20 * np.log10(heard) <= -45.9, f"{e} is too loud"  # the voice sits at -19


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    """One short video, rendered for real."""
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is only needed on the machine that renders")
    d = tmp_path_factory.mktemp("v")
    v = {"title": "thử một cái", "shots": copy.deepcopy(EXAMPLES["noithiet"]["shots"][:2])}
    made = video.render(v, "A", d / "v.mp4", hum(d, v, "A"))
    return d / "v.mp4", made


def test_finished_video_is_what_threads_accepts_and_passes(finished):
    path, made = finished
    data = path.read_bytes()
    assert 0 < data.find(b"moov") < data.find(b"mdat") and b"elst" not in data
    bad, report = quality.check(path, made, listen=False)
    assert bad == [] and -15 < report["lufs"] < -13 and report["peak_db"] <= sound.PEAK


def test_gate_refuses_what_must_not_go_out(finished, tmp_path):
    path, made = finished

    def problems(af=None, vf=None, **change):
        p = path
        if af or vf:
            p = tmp_path / "bad.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), *(["-af", af] if af else []), *(["-vf", vf] if vf else []), str(p)], check=True)
        return " | ".join(quality.check(p, {**made, **change}, listen=False)[0])
    assert "loudness" in problems(af="volume=-14dB")
    assert "true peak" in problems(af="volume=8dB,alimiter=limit=1:level=false")
    assert "first picture is empty" in problems(vf="drawbox=t=fill:c=black:enable='lt(t,0.2)'")
    assert "nothing moves" in problems(vf="loop=loop=60:size=1:start=20")
    assert "garbled voice" in problems(takes=[{**k, "cer": 0.6} for k in made["takes"]])
    assert "rushed voice" in problems(takes=[{**k, "rate": 7.5} for k in made["takes"]])
    assert "2 spoken lines but 0" in problems(takes=[])
    assert "voice buried" in problems(mix={**made["mix"], "speech_over_bed_db": [2.0, 20.0]})
    low = copy.deepcopy(made["plan"])
    low["layout"][0][0]["box"] = (60, 1500, 900, 1640)  # under Instagram's caption
    assert "outside the safe zone" in problems(plan=low)


def test_missing_voices_stop_the_run_instead_of_going_silent(tmp_path, monkeypatch):
    monkeypatch.setenv("META_ROOT", str(tmp_path))
    monkeypatch.setattr(voice, "_worker", None)
    with pytest.raises(SystemExit, match="voices are not installed"):
        quality.make(EXAMPLES["votri"], "A", tmp_path / "x.mp4")
    assert not (tmp_path / "x.mp4").exists()


def test_an_encoder_click_gets_a_lower_ceiling(monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(video, "render", lambda v, account, out, ceiling: asked.append(ceiling) or {"takes": []})
    monkeypatch.setattr(quality, "check", lambda out, made: ([] if len(asked) > 1 else ["true peak 2.2 dBTP; at most -1.5"], {"heard": []}))
    assert quality.make({}, "A", tmp_path / "x.mp4")[0] == [] and asked == [0.0, 1.5]


def test_garbled_line_is_refused_with_the_reason(monkeypatch, tmp_path):
    def no(*a):
        raise voice.Garbled("garbled voice: goy")
    monkeypatch.setattr(voice, "record", no)
    assert quality.make(EXAMPLES["votri"], "A", tmp_path / "x.mp4") == (["garbled voice: goy"], {})
