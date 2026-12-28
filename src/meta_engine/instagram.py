"""The same cartoons on Instagram, as Reels, through the official Instagram API.

Two kinds of token work. Unified Login (graph.facebook.com, tokens that can last forever) is the only setup Meta offers
new apps since late 2026; its account id is stored as "fb:<id>". Instagram Login (graph.instagram.com, 60-day tokens
starting with "IG") still works for older apps.

Dormant until an account has a token: `meta ig-auth A` stores IG_A_TOKEN and IG_A_USER_ID in .env (docs/INSTAGRAM.md).
Nothing here prints a token. After a video goes out on Threads, `crosspost` sends the same file to Instagram.

Never twice: the container id is recorded before publishing, and a container can only be published once. If the answer
to a publish call is lost, the next run asks Instagram for that container's status instead of sending the video again.
"""

from __future__ import annotations

import sys
import time
import unicodedata
import urllib.parse
from datetime import timedelta
from getpass import getpass

from dotenv import set_key

from . import config, posts, quality, threads

GRAPH = "https://graph.instagram.com"
FB_GRAPH = "https://graph.facebook.com/v27.0"
API = "Instagram"
WAIT_SECONDS, POLL = 300, 10  # Meta converts a Reel in a few seconds to a few minutes


def _call(url, data=None):
    return threads._call(url, data, api=API)


def _get(path, base=GRAPH, **params):
    return _call(f"{base}/{path}?" + urllib.parse.urlencode(params))


def account(slot) -> tuple[str, str] | None:
    """(user id, token), or None while the account is not set up."""
    env = threads._env()
    uid, tok = env.get(f"IG_{slot}_USER_ID"), env.get(f"IG_{slot}_TOKEN")
    return (uid, tok) if uid and tok else None


def enabled(slot) -> bool:
    return bool((config.settings().get("instagram") or {}).get("enabled", False) and account(slot))


def _api(slot) -> tuple[str, str, str]:
    """(API address, account id, token) for a connected account."""
    uid, tok = account(slot)
    return (FB_GRAPH, uid.removeprefix("fb:"), tok) if uid.startswith("fb:") else (GRAPH, uid, tok)


def renewable(slot) -> bool:
    """Only Instagram Login tokens have to be renewed here."""
    acc = account(slot)
    return bool(acc) and not acc[0].startswith("fb:")


def auth(slot):
    """Store the token the owner generated in the Meta App Dashboard, after checking whose it is."""
    tok = getpass(f"Paste the Instagram token for account {slot} (it stays invisible), then press Enter: ").strip()
    if not tok:
        sys.exit("Nothing pasted.")
    if tok.startswith("IG"):
        me = _get("me", fields="user_id,username", access_token=tok)
        me = me["data"][0] if isinstance(me.get("data"), list) else me
        found = {me["username"].lower(): str(me["user_id"])}
    else:
        shared = _get("me/assigned_instagram_accounts", base=FB_GRAPH, fields="id,username", access_token=tok)
        found = {x["username"].lower(): f"fb:{x['id']}" for x in shared.get("data", [])}
    if not found:
        sys.exit("That token shares no Instagram account. Generate it again and tick the account. Nothing saved.")
    handles = {k: acc.get("handle", "").lower() for k, acc in config.settings()["accounts"].items()}
    want = handles[slot]
    # one token may cover both accounts: take ours, and never the other one by mistake
    names = [want] if want in found else [n for n in found if n not in handles.values()]
    if len(names) != 1:
        sys.exit(f"Account {slot} is @{want}, but that token is for {', '.join('@' + n for n in found)}. Nothing saved.")
    set_key(threads._env_path(), f"IG_{slot}_USER_ID", found[names[0]])
    set_key(threads._env_path(), f"IG_{slot}_TOKEN", tok)
    set_key(threads._env_path(), f"IG_{slot}_REFRESHED", time.strftime("%Y-%m-%d"))
    print(f"Saved. Account {slot} posts to Instagram as @{names[0]}.")
    if names[0] != want:
        print(f"Note: the Threads handle is @{want}. If @{names[0]} is the wrong account, run this again.")


def refresh(slot):
    if not account(slot):
        sys.exit(f"No IG_{slot}_TOKEN in .env. Run: meta ig-auth {slot}")
    if not renewable(slot):
        print(f"IG_{slot}_TOKEN is a business token: nothing to renew here. If it stopped working, run: meta ig-auth {slot}")
        return
    r = _get("refresh_access_token", grant_type="ig_refresh_token", access_token=account(slot)[1])
    set_key(threads._env_path(), f"IG_{slot}_TOKEN", r["access_token"])
    set_key(threads._env_path(), f"IG_{slot}_REFRESHED", time.strftime("%Y-%m-%d"))
    print(f"Refreshed IG_{slot}_TOKEN (valid ~{r.get('expires_in', 0) // 86400} days).")


def _hashtag(text: str) -> str:
    """"Gia đình" -> "#giadinh": Vietnamese hashtags are mostly typed without tone marks."""
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    word = "".join(c for c in text if c.isalnum()).lower()
    return f"#{word}" if word else ""


def caption(p: dict) -> str:
    """The Threads caption plus a few hashtags: Instagram has no topic field."""
    extra = (config.settings().get("instagram") or {}).get("hashtags", {}).get(p["account"], [])
    tags = dict.fromkeys(t for t in map(_hashtag, [p.get("topic_tag", ""), *extra]) if t)
    return p["text"] + ("\n\n" + " ".join(list(tags)[:5]) if tags else "")


def create(slot, video_url, text, ai_label=False) -> str:
    base, uid, tok = _api(slot)
    data = {"media_type": "REELS", "video_url": video_url, "caption": text, "share_to_feed": "true", "access_token": tok}
    if ai_label:
        data["is_ai_generated"] = "true"
    return _call(f"{base}/{uid}/media", data)["id"]


def status(slot, container) -> str:
    base, _, tok = _api(slot)
    return _get(container, base=base, fields="status_code", access_token=tok).get("status_code", "")


def publish(slot, container) -> str:
    """Wait for the container, publish it, return the media id ("" when an earlier try had already published it)."""
    base, uid, tok = _api(slot)
    for _ in range(WAIT_SECONDS // POLL):
        state = status(slot, container)
        if state == "PUBLISHED":
            return ""
        if state == "FINISHED":
            return _call(f"{base}/{uid}/media_publish", {"creation_id": container, "access_token": tok})["id"]
        if state in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram container {state}")
        time.sleep(POLL)
    sys.exit(f"Instagram container timed out after {WAIT_SECONDS}s")


READ = "views,reach,likes,comments,shares,saved,ig_reels_avg_watch_time,reels_skip_rate"
NEEDS = "instagram_manage_insights"


class NoPermission(Exception):
    """The token may post but not read numbers."""


def insights(slot, media_id) -> dict:
    """A Reel's numbers as Instagram gives them. Watch time and skip rate can take 48 hours to appear."""
    base, _, tok = _api(slot)
    try:
        rows = _get(f"{media_id}/insights", base=base, metric=READ, access_token=tok).get("data", [])
    except SystemExit as e:
        if "(#10)" in str(e) or "does not have permission" in str(e):
            raise NoPermission(f"the Instagram token of account {slot} lacks the permission {NEEDS} (docs/INSTAGRAM.md)") from None
        raise
    out = {}
    for r in rows:
        value = (r.get("values") or [{}])[0].get("value", (r.get("total_value") or {}).get("value"))
        if value is not None:
            out[r["name"]] = value
    return out


def due(all_posts: list[dict], slot: str) -> dict | None:
    """The oldest video already live on Threads, young enough, and not yet on Instagram."""
    cutoff = config.now() - timedelta(hours=(config.settings().get("instagram") or {}).get("max_age_hours", 12))
    waiting = [p for p in all_posts if p["account"] == slot and p["state"] == "published" and p.get("video_url")
               and quality.passed(p) and not p.get("ig_done") and p.get("ig_errors", 0) < 3 and posts._ts(p, "published_at") > cutoff]
    return min(waiting, key=lambda p: p["published_at"]) if waiting else None


def crosspost(all_posts: list[dict], slot: str, dry_run=False) -> bool:
    """Send one waiting video to Instagram. True unless the owner has to act. Never touches the Threads side."""
    if not enabled(slot):
        return True
    p = due(all_posts, slot)
    if not p:
        return True
    if dry_run:
        print(f"{slot}: would send {p['id']} to Instagram")
        return True

    def keep(**fields):
        p.update(fields)
        posts.record(p["id"], **fields)
    try:
        if not p.get("ig_container"):
            keep(ig_container=create(slot, p["video_url"], caption(p),
                                     config.settings()["publish"].get("ai_label", False)))
        media_id = publish(slot, p["ig_container"])
        keep(ig_done=True, ig_media_id=media_id)
    except SystemExit as e:
        print(f"{slot}: Instagram failed for {p['id']}: {e}", file=sys.stderr)
        fields = {"ig_error": str(e)}
        if not threads.is_transient(e):  # three real refusals and this video is left alone
            fields["ig_errors"] = p.get("ig_errors", 0) + 1
        if str(e).startswith("Instagram container E"):  # dead container: the next try makes a new one
            fields["ig_container"] = ""
        keep(**fields)
        return not threads.is_account_level(e) and fields.get("ig_errors", 0) < 3  # False: the owner should look
    print(f"{slot}: Instagram has {p['id']}" + (f" (media {media_id})" if media_id else " (was already live)"))
    return True
