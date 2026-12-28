"""The video formats: storyboard rules, the split between accounts and TikTok, publishing, and fair numbers."""
import argparse
import copy
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from meta_engine import agent, cli, config, media, metrics, posts, threads, trends, video

REPO = Path(__file__).resolve().parents[1]
SAMPLES = {a: json.loads((REPO / "samples" / f"{a}.json").read_text(encoding="utf-8"))["posts"] for a in "AB"}
AT = datetime(2027, 1, 5, 5, 0, tzinfo=timezone.utc)  # 12:00 in Vietnam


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


def sample(account="A", fmt="noithiet", **kw):
    return {**copy.deepcopy(next(p for p in SAMPLES[account] if p["format"] == fmt)), **kw}


def approve(account="A", **kw):
    (pid,) = posts.add_drafts(account, {"posts": [sample(account, "noithiet" if account == "A" else "pov", **kw)]})
    ps = posts.load()
    posts.find(ps, pid)["state"] = "approved"
    posts.save(ps)
    return pid


def test_samples_and_examples_follow_their_own_rules(repo):
    for account, items in SAMPLES.items():
        assert len(posts.add_drafts(account, {"posts": items})) == len(items)
        for name in posts.formats(account):
            assert sum(p["format"] == name for p in items) == 3
            example = json.loads((REPO / "prompts" / "examples" / f"{name}.json").read_text(encoding="utf-8"))
            assert example["format"] == name
            posts.check_format(account, example, name)
    assert {p["topic"] for p in SAMPLES["A"]}.isdisjoint(p["topic"] for p in SAMPLES["B"])


@pytest.mark.parametrize("change, message", [
    (lambda v: v["scenes"][0].update(place="moon"), "place"),
    (lambda v: v["scenes"][0]["actors"][0].update(who="tam"), "who"),  # the other account's host
    (lambda v: v["scenes"][0].update(secs=0.8), "too short to read"),
    (lambda v: v["scenes"][0].update(actors=[{"who": "goy", "move": "enter"}], say={}), "first frame"),
    (lambda v: v["scenes"].insert(1, copy.deepcopy(v["scenes"][0])), "repeats"),
    (lambda v: v["scenes"][2].update(props=[{"icon": "ab"}]), "emoji"),
    (lambda v: v.update(scenes=v["scenes"][:2]), "lasts"),
    (lambda v: v.update(title=""), "title"),
    (lambda v: v.update(scenes=["x", "y"]), "shape"),
])
def test_storyboard_that_cannot_be_drawn_or_read_is_refused(repo, change, message):
    p = sample()
    change(p["video"])
    with pytest.raises(ValueError, match=message):
        posts.add_drafts("A", {"posts": [p]})


def test_format_needs_a_video_and_claims_need_a_source(repo):
    with pytest.raises(ValueError, match="storyboard"):
        posts.add_drafts("A", {"posts": [sample(video=None)]})
    p = sample()
    p["video"]["title"] = "nghiên cứu nói ngủ trưa tốt"
    with pytest.raises(ValueError, match="factual claim"):
        posts.add_drafts("A", {"posts": [p]})


def test_accounts_never_cross_each_other_or_tiktok(repo):
    p = sample()
    p["video"]["scenes"][1]["note"] = "crush nhắn nè"  # the words on screen count too
    with pytest.raises(ValueError, match="crush"):
        posts.add_drafts("A", {"posts": [p]})
    with pytest.raises(ValueError, match="OTP|otp"):
        posts.add_drafts("B", {"posts": [sample("B", "pov", text="ai xin mã OTP vậy")]})
    posts.add_drafts("A", {"posts": [sample(topic="Dọn nhà ngày Tết")]})
    with pytest.raises(ValueError, match="never shared"):
        posts.add_drafts("B", {"posts": [sample("B", "pov", topic="dọn nhà  ngày tết")]})
    tiktok = repo.parent / "TikTok" / "data" / "videos.jsonl"
    tiktok.parent.mkdir(parents=True)
    tiktok.write_text(json.dumps({"topic": "Chủ đề TikTok"}, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="TikTok"):
        posts.add_drafts("A", {"posts": [sample(topic="chủ đề tiktok")]})
    for p in posts.load():
        posts.record(p["id"], state="approved")
    assert "Chủ đề TikTok" in agent.plan()["prompt"]


def test_review_cannot_wave_a_broken_storyboard_through(repo):
    (pid,) = posts.add_drafts("A", {"posts": [sample()]})
    job = agent.plan()
    assert job["stage"] == "review" and "scenes" in job["prompt"]
    broken = sample()["video"]
    broken["scenes"][0]["place"] = "moon"
    fix = {"id": pid, "verdict": "fix", "score": 8, "text": "tui nói rồi mà"}
    with pytest.raises(ValueError, match="place"):
        posts.apply_reviews({"reviews": [{**fix, "video": broken}]})
    assert posts.load()[0]["state"] == "draft"
    good = sample()["video"]
    good["title"] = "ngoại nói thiệt đó"
    posts.apply_reviews({"reviews": [{**fix, "video": good}]})
    assert posts.load()[0]["video"]["title"] == "ngoại nói thiệt đó"


def test_write_job_shows_formats_kit_and_follows_shares(repo):
    prompt = agent.plan()["prompt"]
    assert "`noithiet`" in prompt and "`phongngu`" in prompt and "Tết" in prompt and "$" not in prompt
    assert agent._assign([], "A", 6).count("noithiet") == 4  # shares 2:1


def test_video_waits_until_hosted_then_publishes_as_video(repo, monkeypatch):
    pid = approve()
    assert posts.due(posts.load(), "A", AT) is None  # the cloud cannot render it
    monkeypatch.setattr(video, "render", lambda v, account, out: out)
    monkeypatch.setattr(media, "repo", lambda: repo / "media")
    monkeypatch.setattr(media, "prune", lambda: 0)
    monkeypatch.setattr(media, "host", lambda path: "https://cdn/" + path.name)
    cli.cmd_cards(None)
    assert posts.due(posts.load(), "A", AT)["id"] == pid
    sent = {}
    monkeypatch.setattr(config, "active_accounts", lambda: {"A": {}})
    monkeypatch.setattr(cli, "_already_live", lambda acc, text: None)
    monkeypatch.setattr(cli, "_location", lambda acc: "")
    monkeypatch.setattr(threads, "publish_text", lambda slot, text, **kw: sent.update(kw) or "m1")
    monkeypatch.setattr(threads, "permalink", lambda *a: "https://t/x", raising=False)
    cli.cmd_publish(argparse.Namespace(now=False, dry_run=False, min_gap=None))
    assert posts.find(posts.load(), pid)["state"] == "published"


def test_video_container_has_video_fields_only(monkeypatch):
    sent = []
    monkeypatch.setattr(threads, "_call", lambda url, data=None: sent.append(data) or {"id": "c1", "status": "FINISHED"})
    monkeypatch.setattr(threads, "_token", lambda slot: "tok")
    monkeypatch.setattr(threads, "_user", lambda slot: "uid")
    threads.publish_text("A", "hi", video_url="https://v.mp4", poll=["a", "b"], ai_label=True)
    assert sent[0]["media_type"] == "VIDEO" and sent[0]["video_url"] == "https://v.mp4"
    assert sent[0]["is_made_with_ai"] == "true" and "poll_attachment" not in sent[0]


def test_slots_allow_one_post_per_window(repo):
    config.settings()["cadence"].update(slots_vn=[[5, 8], [11, 13]], min_gap_minutes=30, post_hours_vn=[0, 24])
    ps = [{"id": "1", "account": "A", "state": "approved", "created": posts.iso(AT)}]
    assert posts.due(ps, "A", AT)["id"] == "1"
    assert posts.due(ps, "A", AT + timedelta(hours=3)) is None  # 15:00 is outside both windows
    ps.append({"id": "0", "account": "A", "state": "published", "created": posts.iso(AT),
               "published_at": posts.iso(AT - timedelta(minutes=45))})
    assert posts.due(ps, "A", AT) is None  # this window already had its post


def test_numbers_are_frozen_at_48h_without_our_own_reply(repo, monkeypatch):
    p = {"account": "A", "state": "published", "format": "votri", "text": "x", "reply_id": "r",
         "published_at": posts.iso(AT - timedelta(hours=20))}
    metrics.record(p, {"views": 10, "replies": 1})
    assert "at48" not in p
    monkeypatch.setattr(config, "now", lambda: AT + timedelta(hours=30))
    metrics.record(p, {"views": 50, "replies": 1})
    monkeypatch.setattr(config, "now", lambda: AT + timedelta(days=9))
    metrics.record(p, {"views": 900, "replies": 3})
    assert p["at48"]["views"] == 50 and p["insights"]["views"] == 900
    out = metrics.summary([p], "A")
    assert "votri: 1 posts, median 50 views, 0 got a reply" in out and "too few to judge" in out


def test_short_video_renders_to_what_threads_accepts(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is only needed on the machine that renders")
    v = {"title": "thử", "scenes": [{"place": "nha", "secs": 0.8, "actors": [{"who": "goy"}]},
                                    {"place": "bep", "secs": 0.8, "actors": [{"who": "meo"}]}]}
    data = video.render(v, "A", tmp_path / "v.mp4").read_bytes()
    assert 0 < data.find(b"moov") < data.find(b"mdat") and b"elst" not in data
