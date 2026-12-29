"""Each account's own Facebook Page, through the official Graph API: the connection, and one Reel a day.

`crosspost` runs in the hourly cloud publisher and does nothing while `facebook.videos` in config/meta.yaml is empty:
what goes on Facebook is the owner's choice.

`meta fb-auth A` takes a token from the owner's Meta app (a system user's, or a person's), finds account A's Page among
the Pages it covers, and stores that Page's own token as FB_A_PAGE_ID and FB_A_PAGE_TOKEN in .env. `meta fb-check` asks
Facebook which Page each stored token belongs to. Both only read, and neither prints a token.

Never twice: the video id is recorded before publishing. If an answer is lost, the next run asks Facebook what became of
that video instead of starting a new one.
"""

from __future__ import annotations

import sys
import time
import unicodedata
import urllib.parse
from datetime import timedelta
from getpass import getpass

from dotenv import set_key

from . import config, instagram, posts, quality, threads

GRAPH = "https://graph.facebook.com/v27.0"
UPLOAD = "https://rupload.facebook.com/video-upload/v27.0"
WAIT_SECONDS, POLL = 300, 10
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


# ---------- posting ----------

def _set() -> dict:
    return config.settings().get("facebook") or {}


def enabled(slot) -> bool:
    return bool(_set().get("videos") and page(slot))


def upload(slot, video_url) -> str:
    """Open an upload and let Facebook fetch the hosted file. Nothing is visible to anyone yet. Returns the video id."""
    pid, tok = page(slot)
    vid = str(threads._call(f"{GRAPH}/{pid}/video_reels", {"upload_phase": "start", "access_token": tok}, api="Facebook")["video_id"])
    threads._call(f"{UPLOAD}/{vid}", api="Facebook", headers={"Authorization": f"OAuth {tok}", "file_url": video_url})
    return vid


def status(slot, vid) -> str:
    """"live", "dead" (start again), "sent" (publishing) or "waiting"."""
    s = _get(vid, fields="status", access_token=page(slot)[1]).get("status", {})
    out = s.get("publishing_phase", {})
    if out.get("publish_status") == "published" or out.get("status") in ("complete", "completed"):
        return "live"
    if s.get("video_status") in ("error", "expired", "upload_failed") or any(
            s.get(k, {}).get("status") == "error" for k in ("uploading_phase", "processing_phase", "publishing_phase")):
        return "dead"
    return "sent" if out.get("status") == "in_progress" else "waiting"


def _finish(slot, vid, text, ai_label):
    pid, tok = page(slot)
    data = {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": text, "access_token": tok}
    if ai_label:
        data["is_ai_generated"] = "true"
    threads._call(f"{GRAPH}/{pid}/video_reels", data, api="Facebook")


def due(all_posts: list[dict], slot: str) -> dict | None:
    """The newest checked video already live on Threads, once a day inside the window. A half-sent one comes first."""
    cfg, at = _set(), config.now()
    if cfg.get("videos") != "threads":
        return None
    mine = [p for p in all_posts if p["account"] == slot]
    ready = [p for p in mine if p["state"] == "published" and p.get("video_url") and quality.passed(p)
             and not p.get("fb_done") and p.get("fb_errors", 0) < 3
             and posts._ts(p, "published_at") > at - timedelta(hours=cfg.get("max_age_hours", 24))]
    half = [p for p in ready if p.get("fb_video_id")]
    if half:
        return half[0]
    local = at.astimezone(config.VN)
    start, end = cfg["window_vn"]
    today = any(p.get("fb_at") and posts._ts(p, "fb_at").astimezone(config.VN).date() == local.date() for p in mine)
    return max(ready, key=lambda p: p["published_at"]) if ready and not today and start <= local.hour < end else None


def crosspost(all_posts: list[dict], slot: str, dry_run=False) -> bool:
    """Send today's video to the account's Page. True unless the owner has to act. Never touches Threads or Instagram."""
    p = due(all_posts, slot) if enabled(slot) else None
    if not p:
        return True
    if dry_run:
        print(f"{slot}: would send {p['id']} to Facebook")
        return True

    def keep(**fields):
        p.update(fields)
        posts.record(p["id"], **fields)
    try:
        if not p.get("fb_video_id"):
            keep(fb_video_id=upload(slot, p["video_url"]))
        state = status(slot, p["fb_video_id"])
        if state == "waiting":
            _finish(slot, p["fb_video_id"], instagram.caption(p), config.settings()["publish"].get("ai_label", False))
        for _ in range(WAIT_SECONDS // POLL):
            state = status(slot, p["fb_video_id"])
            if state in ("live", "dead"):
                break
            time.sleep(POLL)
        if state == "dead":
            sys.exit("Facebook video failed")
        if state != "live":
            sys.exit("Facebook video timed out")  # a hiccup: the next run asks again
        keep(fb_done=True, fb_at=posts.iso(config.now()))
    except SystemExit as e:
        print(f"{slot}: Facebook failed for {p['id']}: {e}", file=sys.stderr)
        fields = {"fb_error": str(e)}
        if not threads.is_transient(e):
            fields["fb_errors"] = p.get("fb_errors", 0) + 1
        if str(e) == "Facebook video failed":
            fields["fb_video_id"] = ""
        keep(**fields)
        return not threads.is_account_level(e) and fields.get("fb_errors", 0) < 3
    print(f"{slot}: Facebook has {p['id']}")
    return True
