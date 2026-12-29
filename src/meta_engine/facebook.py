"""Connection to each account's own Facebook Page, through the official Graph API. Setup only: nothing here can post.

`meta fb-auth A` takes a token from the owner's Meta app (a system user's, or a person's), finds account A's Page among
the Pages it covers, and stores that Page's own token as FB_A_PAGE_ID and FB_A_PAGE_TOKEN in .env. `meta fb-check` asks
Facebook which Page each stored token belongs to. Both only read, and neither prints a token.
"""

from __future__ import annotations

import sys
import unicodedata
import urllib.parse
from getpass import getpass

from dotenv import set_key

from . import config, threads

GRAPH = "https://graph.facebook.com/v27.0"
NEEDS = ("pages_show_list", "pages_read_engagement", "pages_manage_posts")


def _get(path, **params):
    return threads._call(f"{GRAPH}/{path}?" + urllib.parse.urlencode(params), api="Facebook")


def page(slot) -> tuple[str, str] | None:
    """(Page id, Page token), or None while the account is not set up."""
    env = threads._env()
    pid, tok = env.get(f"FB_{slot}_PAGE_ID"), env.get(f"FB_{slot}_PAGE_TOKEN")
    return (pid, tok) if pid and tok else None


def _plain(text) -> str:
    text = unicodedata.normalize("NFD", (text or "").replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in text if c.isalnum()).lower()


def owner(p: dict) -> str | None:
    """Which account a Page belongs to, by its username or name. None if neither handle, or both, appear in it."""
    texts = [_plain(p.get("username")), _plain(p.get("name"))]
    hits = [slot for slot, acc in config.settings()["accounts"].items()
            if any(_plain(acc["handle"]) in t for t in texts)]
    return hits[0] if len(hits) == 1 else None


def _missing(tok) -> list[str]:
    """Permissions the token lacks. Raises SystemExit when Facebook does not say."""
    rows = _get("me/permissions", access_token=tok).get("data", [])
    granted = {r["permission"] for r in rows if r.get("status") == "granted"}
    return [n for n in NEEDS if n not in granted]


def auth(slot):
    handle = config.settings()["accounts"][slot]["handle"]
    tok = getpass(f"Paste the Facebook token for account {slot}, @{handle} (it stays invisible), then press Enter: ").strip()
    if not tok:
        sys.exit("Nothing pasted.")
    pages = _get("me/accounts", fields="id,name,username,tasks,access_token", limit=100, access_token=tok).get("data", [])
    if not pages:
        sys.exit("That token covers no Facebook Page. Give it access to the Page and generate it again. Nothing saved.")
    mine = [p for p in pages if owner(p) == slot]
    if len(mine) != 1:
        names = ", ".join(repr(p.get("name", "?")) for p in pages)
        sys.exit(f"Account {slot} is @{handle}; expected one Page with that name, but the token covers: {names}. Nothing saved.")
    p = mine[0]
    if "CREATE_CONTENT" not in p.get("tasks", []) or not p.get("access_token"):
        sys.exit(f"The token sees the Page {p['name']!r} but may not create content on it. Nothing saved.")
    try:
        missing = _missing(tok)
    except SystemExit as e:
        missing = []
        print(f"Note: could not read the token's permissions ({e}).", file=sys.stderr)
    if missing:
        sys.exit(f"The token lacks: {', '.join(missing)}. Add them and generate it again. Nothing saved.")
    set_key(threads._env_path(), f"FB_{slot}_PAGE_ID", str(p["id"]))
    set_key(threads._env_path(), f"FB_{slot}_PAGE_TOKEN", p["access_token"])
    print(f"Saved. Account {slot} (@{handle}) is connected to the Facebook Page {p['name']!r}. Nothing is posted there.")


def check():
    """Read-only: ask Facebook which Page each stored token belongs to."""
    ok = True
    for slot, acc in config.settings()["accounts"].items():
        stored = page(slot)
        if not stored:
            print(f"{slot} (@{acc['handle']}): not connected. Run: meta fb-auth {slot}")
            ok = False
            continue
        try:
            me = _get("me", fields="id,name,username", access_token=stored[1])
        except SystemExit as e:
            print(f"{slot} (@{acc['handle']}): {e}")
            ok = False
            continue
        good = str(me.get("id")) == stored[0] and owner(me) == slot
        ok = ok and good
        print(f"{slot} (@{acc['handle']}): " + ("OK, " if good else "WRONG PAGE, ") + f"token belongs to {me.get('name', '?')!r}")
    if not ok:
        sys.exit(1)
