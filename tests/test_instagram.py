import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from meta_engine import cli, config, instagram, metrics, posts, quality, threads
from test_pipeline import repo  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 29, 5, 0, tzinfo=timezone.utc)


def video_post(**kw):
    return {"id": "x-A0", "account": "A", "state": "published", "topic": "Mẹ về", "topic_tag": "Gia đình", "text": "chời ơi",
            "video_url": "https://cdn/x.mp4", "published_at": posts.iso(NOW - timedelta(minutes=5)),
            "created": posts.iso(NOW - timedelta(days=1)), "quality": quality.stamp([], {"seconds": 14.0}), **kw}


@pytest.fixture
def ig(repo, monkeypatch):  # noqa: F811
    """A connected account and a fake Instagram: `api.states` is what the container reports, in order."""
    (repo / ".env").write_text("IG_A_TOKEN=secret\nIG_A_USER_ID=42\n")
    monkeypatch.setattr(config, "now", lambda: NOW)
    monkeypatch.setattr(instagram.time, "sleep", lambda s: None)

    class Api:
        calls, states, publish_error = [], ["IN_PROGRESS", "FINISHED"], None

        def __call__(self, url, data=None, api=""):
            path = url.split("?")[0].removeprefix(instagram.GRAPH)
            self.calls.append((path, data))
            if path == "/42/media":
                return {"id": "c1"}
            if path == "/42/media_publish":
                if self.publish_error:
                    raise SystemExit(self.publish_error)
                return {"id": "m1"}
            return {"status_code": self.states.pop(0) if len(self.states) > 1 else self.states[0]}
    api = Api()
    api.calls = []
    monkeypatch.setattr(threads, "_call", api)
    return api


def saved():
    p = config.data_dir() / "events.jsonl"
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines() if p.exists() else []:
        out.update(json.loads(line))
    return out


def test_dormant_without_a_token(repo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(threads, "_call", lambda *a, **k: pytest.fail("must not call Instagram"))
    assert instagram.crosspost([video_post()], "A") is True


def test_sends_the_same_video_once(ig):
    ps = [video_post()]
    assert instagram.crosspost(ps, "A") is True
    sent = ig.calls[0][1]
    assert sent["media_type"] == "REELS" and sent["video_url"] == "https://cdn/x.mp4"
    assert sent["caption"].startswith("chời ơi\n\n#giadinh ") and "is_ai_generated" not in sent
    assert saved()["ig_media_id"] == "m1"
    n = len(ig.calls)
    instagram.crosspost(ps, "A")
    assert len(ig.calls) == n


def test_lost_publish_answer_never_posts_twice(ig):
    ps = [video_post()]
    ig.publish_error = "Instagram API network error: timed out"
    assert instagram.crosspost(ps, "A") is True
    assert saved()["ig_container"] == "c1" and not ps[0].get("ig_done")
    ig.publish_error, ig.states = None, ["PUBLISHED"]
    instagram.crosspost(ps, "A")
    assert ps[0]["ig_done"] and [c for c, _ in ig.calls].count("/42/media") == 1
    assert [c for c, _ in ig.calls].count("/42/media_publish") == 1


def test_dead_container_is_replaced_and_three_refusals_stop(ig):
    ps = [video_post()]
    ig.states = ["ERROR"]
    results = [instagram.crosspost(ps, "A") for _ in range(4)]
    assert results == [True, True, False, True]
    assert [c for c, _ in ig.calls].count("/42/media") == 3


def test_bad_token_is_reported(ig):
    ig.publish_error = "Instagram API error: Error validating access token"
    assert instagram.crosspost([video_post()], "A") is False


def test_only_fresh_published_videos_wait(ig):
    old = video_post(published_at=posts.iso(NOW - timedelta(hours=30)))
    unchecked = video_post(quality={})
    assert instagram.due([old, unchecked, video_post(video_url=""), video_post(state="approved")], "A") is None


def test_auth_refuses_the_other_accounts_token(repo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(instagram, "getpass", lambda prompt: "IGtok")
    monkeypatch.setattr(threads, "_call", lambda *a, **k: {"data": [{"user_id": "9", "username": "comtumb"}]})
    with pytest.raises(SystemExit) as e:
        instagram.auth("A")
    assert "@comtumb" in str(e.value) and "Nothing saved" in str(e.value) and not (Path(repo) / ".env").exists()


def test_idea_bank_reaches_the_writer(repo):  # noqa: F811
    from meta_engine import agent
    assert "giữ" in agent._ideas("A") or "Tết" in agent._ideas("A")
    assert agent.plan()["prompt"].count("$ideas") == 0


def fb_token(monkeypatch, names):
    calls = []

    def call(url, data=None, api=""):
        calls.append(url.split("?")[0])
        if "assigned_instagram_accounts" in url:
            return {"data": [{"id": f"17{i}", "username": n} for i, n in enumerate(names)]}
        return {"id": "c1", "status_code": "FINISHED"}
    monkeypatch.setattr(instagram, "getpass", lambda prompt: "EAAtok")
    monkeypatch.setattr(threads, "_call", call)
    return calls


def test_business_token_for_both_accounts_picks_the_right_one(repo, monkeypatch):  # noqa: F811
    calls = fb_token(monkeypatch, ["goycoon", "comtumb"])
    instagram.auth("A")
    instagram.auth("B")
    assert instagram.account("A") == ("fb:170", "EAAtok") and instagram.account("B")[0] == "fb:171"
    assert not instagram.renewable("A")
    instagram.publish("B", instagram.create("B", "https://cdn/x.mp4", "hi"))
    assert calls[-1] == "https://graph.facebook.com/v27.0/171/media_publish"
    assert all(c.startswith(instagram.FB_GRAPH) for c in calls)


def test_business_token_without_our_account_saves_nothing(repo, monkeypatch):  # noqa: F811
    for names in ([], ["comtumb"], ["x", "y"]):
        fb_token(monkeypatch, names)
        with pytest.raises(SystemExit):
            instagram.auth("A")
    assert not (Path(repo) / ".env").exists()


def test_watch_time_and_skip_rate_are_stored_and_frozen(repo, monkeypatch):  # noqa: F811
    (repo / ".env").write_text("IG_A_TOKEN=secret\nIG_A_USER_ID=fb:42\n")
    monkeypatch.setattr(config, "now", lambda: NOW)
    asked = []

    def call(url, data=None, api=""):
        asked.append(url)
        return {"data": [{"name": "ig_reels_avg_watch_time", "values": [{"value": 6200}]}, {"name": "reels_skip_rate", "values": [{"value": 38.5}]},
                         {"name": "views", "total_value": {"value": 120}}]}
    monkeypatch.setattr(threads, "_call", call)
    p = video_post(ig_media_id="m1", format="votri", published_at=posts.iso(NOW - timedelta(hours=50)), at48={"views": 9, "age_h": 49})
    metrics.record_reel(p, instagram.insights("A", "m1"))
    assert asked[0].startswith(instagram.FB_GRAPH + "/m1/insights?") and "ig_reels_avg_watch_time" in asked[0] and "reels_skip_rate" in asked[0]
    assert p["ig48"]["reels_skip_rate"] == 38.5 and p["ig_insights"]["views"] == 120
    metrics.record_reel(p, {"ig_reels_avg_watch_time": 9000})
    assert p["ig48"]["ig_reels_avg_watch_time"] == 6200  # the first reading stays
    assert "median 6.2s watched of 14s, 38% left within 3 seconds" in metrics.summary([p], "A")


def test_missing_insights_permission_is_named_and_never_fails_the_run(repo, monkeypatch, capsys):  # noqa: F811
    (repo / ".env").write_text("IG_A_TOKEN=secret\nIG_A_USER_ID=fb:42\nTHREADS_A_TOKEN=t\nTHREADS_A_USER_ID=1\n")
    monkeypatch.setattr(config, "now", lambda: NOW)
    monkeypatch.setattr(config, "active_accounts", lambda: {"A": {}})
    monkeypatch.setattr(threads, "insights", lambda *a: {"views": 5})
    monkeypatch.setattr(threads, "followers", lambda slot: 3)

    def refuse(*a, **k):
        raise SystemExit("Instagram API error: (#10) Application does not have permission for this action")
    monkeypatch.setattr(threads, "_call", refuse)
    posts.save([video_post(id=i, media_id=i, ig_media_id="m" + i) for i in "12"])
    cli.cmd_track(None)
    err = capsys.readouterr().err
    assert err.count("instagram_manage_insights") == 1 and posts.load()[0]["insights"]["views"] == 5
