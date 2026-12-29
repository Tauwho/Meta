"""Narrated 3D stories: rules, timing, staging, captions, sound and the nightly time budget. No Blender, no voice model."""
import copy
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from meta_engine import agent, cli, config, media, posts, quality, sound, story, story_make, trends, video

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = {a: json.loads((REPO / f"prompts/examples/{f}.json").read_text(encoding="utf-8")) for a, f in (("A", "chuyennha"), ("B", "chuyenlam"))}
AT = datetime(2027, 1, 5, 5, 0, tzinfo=timezone.utc)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "Meta"
    shutil.copytree(REPO / "config", root / "config")
    shutil.copytree(REPO / "prompts", root / "prompts")
    monkeypatch.setenv("META_ROOT", str(root))
    monkeypatch.setattr(config, "now", lambda: AT)
    monkeypatch.setattr(trends, "collect", lambda account: [])
    config.settings.cache_clear()
    yield root
    config.settings.cache_clear()


def board(account="A"):
    return copy.deepcopy(EXAMPLES[account]["video"])


@pytest.mark.parametrize("account", "AB")
def test_example_follows_the_rules_and_every_shot_is_staged(repo, account):
    p = EXAMPLES[account]
    assert list(posts.formats(account)) == [p["format"]]  # stories are what runs now
    posts.check_format(account, p, "example")
    plan = story.plan(p["video"], account)
    assert 28 <= plan["seconds"] <= 60 and len(plan["lines"]) == len(story.sentences(p["video"]))
    assert plan["shots"][0]["start"] == 0 and plan["shots"][-1]["end"] == plan["seconds"]
    for a, b in zip(plan["shots"], plan["shots"][1:]):
        assert a["end"] == b["start"] > a["start"]
    for s in plan["shots"]:
        assert len(s["a"]) == len(s["b"]) == 7 and s["focus"] > 0
        big = [x for x in s["props"] if x["what"] == "thung" and x["on"] == "floor" and x["w"] * x["h"] > 1]
        assert all(abs(a["x"] - x["x"]) >= x["w"] / 2 for a in s["actors"] for x in big), "a box hides somebody"


def shot(n, **kw):
    return lambda v: v["shots"][n].update(kw)


@pytest.mark.parametrize("change, message", [
    (shot(0, place="moon"), "place"),
    (shot(0, actors=[{"who": "tam"}], cam="mid:tam"), "who"),
    (shot(0, cam="wide"), "open on a face"),
    (shot(1, cam="close:me"), "not in this shot"),
    (shot(1, cam="prop:du"), "no such thing"),
    (shot(4, say="Cái thùng cao 2 mét."), "numbers"),
    (shot(4, say="Cái thùng " + "rất cao " * 12 + "."), "one breath"),
    (shot(4, say="Ủa."), "too short"),
    (shot(4, hold=4), "hold"),
    (shot(4, music="techno"), "music"),
    (shot(4, sfx=["bang"]), "sfx"),
    (shot(4, table=True), "table"),
    (shot(9, rain=True), "rain"),
    (shot(5, cam="low:goy"), "same picture"),
    (shot(4, props=[{"what": "noicom", "state": "chay"}]), "state"),
    (shot(4, props=[{"what": "thung", "size": 9}]), "size"),
    (lambda v: v.update(shots=v["shots"][:8]), "shots"),
    (lambda v: v.update(shots=v["shots"][:12]), "allowed 28"),
    (lambda v: [x.pop("music", None) for x in v["shots"][1:]], "music changes"),
    (lambda v: v.update(shots=["x"] * 12), "shape"),
    (lambda v: v.pop("style"), "must be a story"),
])
def test_story_that_cannot_be_filmed_or_told_is_refused(repo, change, message):
    p = copy.deepcopy(EXAMPLES["A"])
    change(p["video"])
    with pytest.raises(ValueError, match=message):
        posts.add_drafts("A", {"posts": [p]})


def test_words_of_a_story_count_for_facts_and_topics(repo):
    p = copy.deepcopy(EXAMPLES["A"])
    p["video"]["shots"][4]["props"][0]["text"] = "nghiên cứu nói vậy"
    with pytest.raises(ValueError, match="factual claim"):
        posts.add_drafts("A", {"posts": [p]})


def test_cuts_and_pauses_follow_the_recording():
    v = board()
    takes = [story.estimate(s["text"]) for s in story.sentences(v)]
    slow = [{**t, "dur": t["dur"] * 1.2, "words": [{**w, "start": w["start"] * 1.2, "end": w["end"] * 1.2} for w in t["words"]]} for t in takes]
    assert story.timeline(v, slow)["seconds"] > story.timeline(v, takes)["seconds"] + 4
    t = story.timeline(v, takes)
    assert t["shots"][1][0] == pytest.approx(t["lines"][0]["words"][7]["start"] - 0.08)  # cut on "chút"
    v["shots"][4]["hold"] = 1.2
    assert story.timeline(v, takes)["seconds"] == pytest.approx(t["seconds"] + 1.0 - story.GAP)


def test_captions_say_every_word_once_and_never_mix_two_speakers():
    for account in "AB":
        p = story.plan(board(account), account)
        said = story_make.captions(p)
        assert [w["word"] for c in said for w in c] == [w["word"] for l in p["lines"] for w in l["words"]]
        assert all(len({w["quote"] for w in c}) == 1 and len(c) <= 6 for c in said)
        assert sum(len(c) == 1 for c in said) <= 1


def test_mouths_belong_to_whoever_speaks():
    p = story.plan(board(), "A")
    mum = next(s for s in p["shots"] if s["quote"] == "me")
    assert story_make._speaker(p, (mum["start"] + mum["end"]) / 2 - 0.3) == "me"
    b = story.plan(board("B"), "B")
    boss = next(s for s in b["shots"] if s["say"].startswith("Sếp nói: cho anh"))
    assert story_make._speaker(b, boss["start"] + 0.2) == "tam" and story_make._speaker(b, boss["end"] - 0.6) == "sep"
    assert story_make._speaker(p, 0.5) == "goy" and story_make._speaker(p, p["seconds"] - 0.2) == ""


def test_the_mix_keeps_the_voice_on_top(repo, tmp_path):
    np = pytest.importorskip("numpy")
    from meta_engine import voice
    v = board()
    v["shots"] = v["shots"][:4]
    takes = []
    for i, s in enumerate(story.sentences(v)):
        t = story.estimate(s["text"])
        n = int(t["dur"] * voice.RATE)
        tone = np.sin(np.arange(n) * 2 * np.pi * 500 / voice.RATE) * 0.3 * (np.sin(np.arange(n) / voice.RATE * 25) > -0.5)
        voice.store(tmp_path / f"{i}.wav", tone.astype("float32"))
        takes.append({**t, "wav": str(tmp_path / f"{i}.wav")})
    p = story.plan(v, "A", takes)
    over = story_make.mix(p, takes, tmp_path)["speech_over_bed_db"]
    assert len(over) == len(takes) and min(over) >= quality.SPEECH_OVER
    level = sound.loudness(tmp_path / "mix.wav")
    assert quality.LOUD[0] <= level["lufs"] <= quality.LOUD[1]


def queue(n):
    items = [{**copy.deepcopy(EXAMPLES[a]), "topic": f"chuyện {a} {i}"} for a in "AB" for i in range(n)]
    for a in "AB":
        posts.add_drafts(a, {"posts": [x for x in items if x["format"] == EXAMPLES[a]["format"]]})
    ps = posts.load()
    for p in ps:
        p["state"] = "approved"
    posts.save(ps)


def test_a_run_films_in_turns_and_leaves_what_does_not_fit(repo, monkeypatch, capsys):
    queue(2)
    clock, made = [time.time()], []

    def make(v, account, out, until):
        if clock[0] + 40 * 60 > until:
            raise story_make.NoTime
        clock[0] += 40 * 60
        made.append(account)
        return [], {}
    monkeypatch.setattr(time, "time", lambda: clock[0])
    monkeypatch.setattr(quality, "make", make)
    monkeypatch.setattr(media, "repo", lambda: repo / "media")
    monkeypatch.setattr(media, "prune", lambda: 0)
    monkeypatch.setattr(media, "host", lambda path: "https://cdn/" + path.name)
    config.settings()["stories"]["minutes"] = 120
    cli.cmd_cards(None)
    assert made == ["A", "B"] and "left for the next run" in capsys.readouterr().out  # 40 minutes left are not enough for a third
    assert sum(posts.can_go_out(p) for p in posts.load()) == 2


def test_filming_stops_blender_and_its_children_when_time_is_up(repo, tmp_path):
    app = tmp_path / "blender"
    app.write_text(f"#!/bin/sh\nsleep 60 & echo $! > {tmp_path}/pid; wait\n")
    app.chmod(0o755)
    config.settings()["stories"]["blender"] = str(app)
    with pytest.raises(story_make.NoTime):
        story_make.film(tmp_path, tmp_path / "frames", stills=True, until=time.time() + 1)
    time.sleep(0.2)
    pid = int((tmp_path / "pid").read_text())
    state = Path(f"/proc/{pid}/stat")
    assert not state.exists() or state.read_text().split(")")[1].split()[0] == "Z"


def test_writer_and_reviewer_get_the_story_kit(repo, monkeypatch):
    job = agent.plan()
    assert job["stage"] == "write" and '"style": "story"' in job["prompt"] and "`benxe`" in job["prompt"] and "$" not in job["prompt"]
    monkeypatch.setattr(video, "sheet", lambda *a, **k: None)
    posts.add_drafts("A", {"posts": [EXAMPLES["A"]]})
    job = agent.plan()
    assert job["stage"] == "review" and "Mẹ tui nói gửi lên" in job["prompt"] and "$" not in job["prompt"]


def test_the_cloud_publisher_needs_no_numpy():
    code = "import sys; sys.modules['numpy'] = None; sys.modules['bpy'] = None; from meta_engine import cli, story_make, quality"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(REPO / "src")})
    assert r.returncode == 0, r.stderr
