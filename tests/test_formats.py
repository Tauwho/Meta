"""The video formats: storyboard rules, the split between accounts and TikTok, publishing, and fair numbers."""
import argparse
import copy
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from meta_engine import agent, cli, config, ideas, media, metrics, posts, quality, threads, trends, video

REPO = Path(__file__).resolve().parents[1]
SAMPLES = {a: json.loads((REPO / "samples" / f"{a}.json").read_text(encoding="utf-8"))["posts"] for a in "AB"}
AT = datetime(2027, 1, 5, 5, 0, tzinfo=timezone.utc)  # 12:00 in Vietnam


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "Meta"
    shutil.copytree(REPO / "config", root / "config")
    settings = root / "config" / "meta.yaml"  # the 2D cartoons are switched off, not removed: switch them on instead of the stories
    text = settings.read_text(encoding="utf-8")
    for name, share in (("chuyennha", 0), ("chuyenlam", 0), ("noithiet", 2), ("votri", 1), ("pov", 2), ("hopkin", 1)):
        text, n = re.subn(rf"(\n      {name}:[^\n]*\n        name: [^\n]*\n        share: )\d", rf"\g<1>{share}", text)
        assert n == 1
    settings.write_text(text, encoding="utf-8")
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
            assert sum(p["format"] == name for p in items) == 2
            example = json.loads((REPO / "prompts" / "examples" / f"{name}.json").read_text(encoding="utf-8"))
            assert example["format"] == name
            posts.check_format(account, example, name)
    assert {p["topic"] for p in SAMPLES["A"]}.isdisjoint(p["topic"] for p in SAMPLES["B"])


def shot(n, **kw):
    """Change one shot of a storyboard."""
    return lambda v: v["shots"][n].update(kw)


@pytest.mark.parametrize("change, message", [
    (shot(0, place="moon"), "place"),
    (shot(0, actors=[{"who": "tam"}]), "who"),  # the other account's host
    (shot(0, actors=[{"who": "goy", "move": "enter"}], cam="wide", say={}), "already be there"),
    (shot(0, actors=[]), "first picture"),
    (shot(0, cam="two"), "small figures"),
    (shot(3, cam="two"), "same picture"),
    (shot(1, cam="close:vit"), "no face"),
    (shot(1, props=[{"icon": "🍰"}]), "emoji"),
    (shot(1, say={"who": "vit", "text": "ủa gì vậy ta"}), "not in the shot"),
    (shot(1, say={"who": "goy", "text": "nè " * 30}), "characters"),
    (shot(1, music="techno"), "music"),
    (shot(1, say={"who": "goy", "text": "ủa gì vậy ta", "act": "giận dữ"}), "plain English"),
    (shot(4, actors=[{"who": "goy", "move": "enter"}, {"who": "vit"}], cam="close:goy"), "walking in"),
    (shot(1, sfx=["bang"]), "sfx"),
    (shot(3, hold=2.6, say={"who": "goy", "text": "trời ơi cái bánh kem của tui đi đâu mất tiêu hết rồi vậy ta", "how": "slow"}), "split it"),
    (shot(-1, hold=0.3), "last picture"),
    (shot(-1, pause=0, hold=0.9, say={"who": "vit", "text": "tui nói năm phút nữa là năm phút nữa thôi", "how": "fast"}), "9 words"),
    (lambda v: [x.pop("music", None) for x in v["shots"][1:]], "music never changes"),
    (lambda v: [x.pop("say", None) for x in v["shots"]], "no spoken line|words"),
    (lambda v: v.update(shots=v["shots"][:3]), "4-16 shots"),
    (lambda v: v.update(title=""), "title"),
    (lambda v: v.update(shots=["x", "y", "z", "t"]), "shape"),
    (lambda v: v.update(scenes=v.pop("shots")), "old voiceless format"),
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
    p["video"]["shots"][1]["note"] = "crush nhắn nè"  # the words on screen count too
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
    assert job["stage"] == "review" and "shots" in job["prompt"]
    assert (repo / "jobs" / "stills" / f"{pid}.png").exists() and f"{pid}.png" in job["prompt"]  # the reviewer sees pictures
    broken = sample()["video"]
    broken["shots"][0]["place"] = "moon"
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
    monkeypatch.setattr(quality, "make", lambda v, account, out, until=None: ([], {"lufs": -14.1}))
    monkeypatch.setattr(media, "repo", lambda: repo / "media")
    monkeypatch.setattr(media, "prune", lambda: 0)
    monkeypatch.setattr(media, "host", lambda path: "https://cdn/" + path.name)
    cli.cmd_cards(None)
    assert posts.due(posts.load(), "A", AT)["id"] == pid
    cli.cmd_clear(argparse.Namespace(id=pid, fields=["video_url"]))
    assert posts.due(posts.load(), "A", AT) is None
    cli.cmd_cards(None)  # a cleared link is replaced, and the new one counts
    assert posts.due(posts.load(), "A", AT)["id"] == pid
    unchecked = [{**p, "quality": {}} for p in posts.load()]
    assert posts.due(unchecked, "A", AT) is None  # hosted, but nobody checked it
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


def test_an_earlier_queue_goes_out_at_its_own_pace_first(repo):
    cad = config.settings()["cadence"]
    cad.update(slots_vn=[[5, 8], [11, 13]], min_gap_minutes=120, post_hours_vn=[0, 24],
               finish_first={"created_before": posts.iso(AT - timedelta(hours=1)), "gap_minutes": 270})
    old = {"id": "old", "account": "A", "state": "approved", "created": posts.iso(AT - timedelta(hours=2))}
    new = {"id": "new", "account": "A", "state": "approved", "created": posts.iso(AT)}
    last = {"id": "0", "account": "A", "state": "published", "created": posts.iso(AT), "published_at": posts.iso(AT)}
    ps = [new, old, last]
    assert posts.due(ps, "A", AT + timedelta(hours=4)) is None  # 4.5 hours between the old ones
    assert posts.due(ps, "A", AT + timedelta(hours=5))["id"] == "old"  # 17:00: no window needed
    old.update(state="published", published_at=posts.iso(AT + timedelta(hours=5)))
    assert posts.due(ps, "A", AT + timedelta(hours=10)) is None  # 22:00: the new pace has windows
    assert posts.due(ps, "A", AT + timedelta(hours=18))["id"] == "new"  # 06:00 the next morning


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


def test_refused_video_goes_back_once_then_is_dropped(repo, monkeypatch):
    pid = approve()
    monkeypatch.setattr(quality, "make", lambda v, account, out, until=None: (["loudness -29 LUFS"], {"lufs": -29}))
    monkeypatch.setattr(media, "repo", lambda: repo / "media")
    monkeypatch.setattr(media, "prune", lambda: 0)
    monkeypatch.setattr(media, "host", lambda path: pytest.fail("a refused video was hosted"))
    with pytest.raises(SystemExit, match="loudness"):
        cli.cmd_cards(None)
    assert posts.load()[0]["state"] == "draft" and "loudness -29" in agent.plan()["prompt"]
    ps = posts.load()
    ps[0]["state"] = "approved"
    posts.save(ps)
    with pytest.raises(SystemExit, match="rejected"):
        cli.cmd_cards(None)
    assert posts.find(posts.load(), pid)["state"] == "rejected"


def test_old_voiceless_videos_never_go_out(repo, monkeypatch):
    old = {"id": "o", "account": "A", "state": "approved", "created": posts.iso(AT), "kind": "take", "video_url": "https://cdn/o.mp4",
           "text": "x", "format": "votri", "category": "", "reply": "", "sources": [], "topic": "cũ",
           "video": {"title": "cũ", "scenes": [{"place": "bep", "secs": 2, "note": "3 phút sau"}]}}
    assert posts.due([old], "A", AT) is None
    posts.save([old])
    monkeypatch.setattr(media, "repo", lambda: repo / "media")
    monkeypatch.setattr(media, "prune", lambda: 0)
    assert agent.plan()["stage"] == "write"  # and they do not fill the queue either
    cli.cmd_queue(None)
    with pytest.raises(SystemExit, match="voiceless"):
        cli.cmd_cards(None)
    assert posts.load()[0]["state"] == "rejected"


BOARD = ("Fill in the yellow columns,,,,,,,,,,,,\n"
         "ID,Engine,Account,Format,Season,Idea,Send it to,\"Source to open, or note\",Who decides,Decision,Better title or first line,Used in video,Status\n"
         "TH-A01,Threads,@goycoon,votri,,vô phòng rồi quên,PRIVATE NAME,PRIVATE NOTE,PRIVATE PERSON,Yes,\"Ủa, vô đây chi?\",,Approved\n"
         "TH-A02,Threads,@goycoon,noithiet,Tết,ăn miếng thôi,,,x,Yes,,,Approved\n"
         "TH-A03,Threads,@goycoon,votri,,không ai chọn,,,x,No,,,Dropped\n"
         "TH-A04,Threads,@goycoon,pov,,sai định dạng,,,x,Yes,,,Approved\n"
         "TT-A01,TikTok,@goycoon,list,,của TikTok,,,x,Yes,,,Approved\n")


def test_approved_ideas_reach_the_writer_and_are_used_once(repo):
    (repo / "board.csv").write_text(BOARD, encoding="utf-8")
    kept, problems = ideas.import_csv(repo / "board.csv")
    assert kept == 2 and len(problems) == 1 and "TH-A04" in problems[0]
    assert "PRIVATE" not in (repo / "data" / "ideas.jsonl").read_text(encoding="utf-8")  # the repo is public
    both = ["votri", "noithiet"]
    text = ideas.for_prompt([], "A", both, "- Tết Đinh Mùi")
    assert "[TH-A01] `votri` vô phòng rồi quên | first line a person wrote: Ủa, vô đây chi?" in text and "TH-A02" in text
    assert "TH-A02" not in ideas.for_prompt([], "A", both, "(nothing special)")  # Tết ideas only in the Tết season
    assert ideas.for_prompt([], "B", ["pov"], "").startswith("(none")
    job = agent.plan()
    assert job["stage"] == "write" and "[TH-A01]" in job["prompt"] and "$approved" not in job["prompt"]
    one, two = posts.add_drafts("A", {"posts": [sample(topic="một", idea_id="TH-A01"), sample(topic="hai", idea_id="TH-A01")]})
    got = {p["id"]: p for p in posts.load()}
    assert (got[one]["idea_by"], got[one]["idea_id"]) == ("person", "TH-A01")
    assert got[two]["idea_by"] == "ai" and "idea_id" not in got[two]  # one idea, one post
    assert [x["id"] for x in ideas.waiting(posts.load(), "A")] == ["TH-A02"]
    lost = [{**got[one], "state": "rejected"}]
    assert ideas.used(lost) == {} and ideas.used(lost * 2) == {"TH-A01": "rejected twice"}


def test_scorecard_is_recorded_and_decides_nothing(repo):
    shutil.copytree(REPO / "docs", repo / "docs")
    a, b, c = posts.add_drafts("A", {"posts": [sample(topic=t) for t in ("một", "hai", "ba")]})
    prompt = agent.plan()["prompt"]
    assert "Reason to share" in prompt and "$scorecard" not in prompt
    bad, good = dict.fromkeys(posts.CARD, 1), {**dict.fromkeys(posts.CARD, 2), "share": 3, "accuracy": 3}
    posts.apply_reviews({"reviews": [{"id": a, "verdict": "pass", "score": 8, "card_scores": bad, "rank": 3},
                                     {"id": b, "verdict": "pass", "score": 5, "card_scores": good, "rank": 1},
                                     {"id": c, "verdict": "pass", "score": 8, "card_scores": {"hook": 9}}]})
    got = {p["id"]: p for p in posts.load()}
    assert (got[a]["state"], got[a]["review"]["card_ok"], got[a]["review"]["rank"]) == ("approved", False, 3)
    assert (got[b]["state"], got[b]["review"]["card_ok"], got[b]["review"]["card_total"]) == ("rejected", True, 16)
    assert got[c]["state"] == "approved" and "card" not in got[c]["review"]
