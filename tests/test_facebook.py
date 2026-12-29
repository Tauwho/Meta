from datetime import timedelta
from pathlib import Path

import pytest

from meta_engine import cli, config, facebook, posts, threads
from test_instagram import NOW, saved, video_post
from test_pipeline import repo  # noqa: F401  (fixture)

PAGES = [{"id": "1", "name": "Goycoon", "access_token": "pageA", "tasks": ["CREATE_CONTENT"]},
         {"id": "2", "name": "Cơm Tùm B", "username": "comtumb", "access_token": "pageB", "tasks": ["CREATE_CONTENT"]}]


@pytest.fixture
def fb(repo, monkeypatch):  # noqa: F811
    class Api:
        pages, granted, calls = PAGES, facebook.NEEDS, []

        def __call__(self, url, data=None, api=""):
            assert data is None and url.startswith(facebook.GRAPH)  # reads only
            path = url.split("?")[0].removeprefix(facebook.GRAPH)
            if path == "/me/accounts":
                return {"data": self.pages}
            if path == "/me/permissions":
                if self.granted is None:
                    raise SystemExit("Facebook API error: no such edge")
                return {"data": [{"permission": n, "status": "granted"} for n in self.granted]}
            return next(p for p in PAGES if f"access_token={p['access_token']}" in url)
    monkeypatch.setattr(facebook, "getpass", lambda prompt: "secret-token")
    api = Api()
    monkeypatch.setattr(threads, "_call", api)
    return api


def refused(slot):
    with pytest.raises(SystemExit) as e:
        facebook.auth(slot)
    assert "Nothing saved" in str(e.value) and facebook.page(slot) is None
    return str(e.value)


def test_one_token_for_both_pages_gives_each_account_its_own(fb, capsys):
    cli.main(["fb-auth", "a"])
    cli.main(["fb-auth", "b"])
    assert facebook.page("A") == ("1", "pageA") and facebook.page("B") == ("2", "pageB")
    cli.main(["fb-check"])
    out = capsys.readouterr()
    assert out.out.count("OK, ") == 2
    assert not any(t in out.out + out.err for t in ("secret-token", "pageA", "pageB"))


def test_other_accounts_page_is_refused(fb):
    fb.pages = PAGES[1:]
    assert "Cơm Tùm B" in refused("A")


@pytest.mark.parametrize("pages", [
    [], [{**PAGES[0], "name": "Something else"}], [PAGES[0], {**PAGES[0], "id": "3"}],
    [{**PAGES[0], "name": "goycoon and comtumb"}], [{**PAGES[0], "tasks": ["ANALYZE"]}]])
def test_unclear_or_powerless_token_saves_nothing(fb, pages):
    fb.pages = pages
    refused("A")


def test_missing_permission_is_named(fb):
    fb.granted = ["pages_show_list", "pages_read_engagement"]
    assert "pages_manage_posts" in refused("A")


def test_unreadable_permissions_only_warn(fb, capsys):
    fb.granted = None
    facebook.auth("A")
    assert facebook.page("A") and "could not read" in capsys.readouterr().err


def test_check_finds_a_swapped_or_missing_token(fb, repo, capsys):  # noqa: F811
    (Path(repo) / ".env").write_text("FB_A_PAGE_ID=2\nFB_A_PAGE_TOKEN=pageB\n")
    with pytest.raises(SystemExit):
        facebook.check()
    out = capsys.readouterr().out
    assert "WRONG PAGE" in out and "B (@comtumb): not connected" in out


# ---------- posting ----------

@pytest.fixture
def reels(repo, monkeypatch):  # noqa: F811
    """A connected Page, the switch on, noon in Vietnam, and a fake Facebook."""
    (repo / ".env").write_text("FB_A_PAGE_ID=1\nFB_A_PAGE_TOKEN=pageA\n")
    monkeypatch.setattr(config, "now", lambda: NOW)
    monkeypatch.setattr(facebook.time, "sleep", lambda s: None)
    monkeypatch.setitem(config.settings(), "facebook", {"videos": "threads", "window_vn": [12, 14], "max_age_hours": 24})

    class Api:
        def __init__(self):
            self.calls, self.state, self.lost = [], {"video_status": "processing"}, False

        def __call__(self, url, data=None, api="", headers=None):
            kind = "upload" if headers else data["upload_phase"] if data else "status"
            self.calls.append((kind, data or headers or url))
            if kind == "start":
                return {"video_id": "v1"}
            if kind == "finish":
                self.state = {"video_status": "ready", "publishing_phase": {"status": "complete", "publish_status": "published"}}
                if self.lost:
                    raise SystemExit("Facebook API network error: timed out")
            return {"status": self.state}
    api = Api()
    monkeypatch.setattr(threads, "_call", api)
    return api


def kinds(api):
    return [k for k, _ in api.calls if k != "status"]


def test_nothing_goes_out_while_the_owner_has_not_chosen(reels, monkeypatch):
    monkeypatch.setitem(config.settings()["facebook"], "videos", "")
    assert facebook.crosspost([video_post()], "A") is True and reels.calls == []


def test_the_shipped_setting_is_off():
    import yaml
    assert yaml.safe_load((Path(__file__).parents[1] / "config/meta.yaml").read_text(encoding="utf-8"))["facebook"]["videos"] == ""


def test_one_reel_a_day_and_never_twice(reels):
    ps = [video_post(), video_post(id="x-A1")]
    assert facebook.crosspost(ps, "A") is True
    assert kinds(reels) == ["start", "upload", "finish"] and saved()["fb_done"] is True
    assert reels.calls[1][1]["file_url"] == "https://cdn/x.mp4"
    facebook.crosspost(ps, "A")
    assert kinds(reels) == ["start", "upload", "finish"]


def test_a_lost_answer_is_asked_about_not_sent_again(reels):
    ps, reels.lost = [video_post()], True
    assert facebook.crosspost(ps, "A") is True and not ps[0].get("fb_done")
    facebook.crosspost(ps, "A")
    assert ps[0]["fb_done"] and kinds(reels) == ["start", "upload", "finish"]


def test_only_checked_fresh_videos_inside_the_window(reels, monkeypatch):
    bad = [video_post(quality={}), video_post(video_url=""), video_post(state="approved"),
           video_post(published_at=posts.iso(NOW - timedelta(hours=30)))]
    assert facebook.due(bad, "A") is None and facebook.due([video_post()], "B") is None
    monkeypatch.setattr(config, "now", lambda: NOW + timedelta(hours=4))
    assert facebook.due([video_post()], "A") is None


def test_a_refused_video_is_left_alone_after_three_tries(reels):
    ps, reels.state = [video_post()], {"video_status": "error"}
    assert [facebook.crosspost(ps, "A") for _ in range(4)] == [True, True, False, True]
    assert "finish" not in kinds(reels)
