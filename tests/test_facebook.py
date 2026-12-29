from pathlib import Path

import pytest

from meta_engine import cli, facebook, threads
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
