"""The same cartoons on Instagram, as Reels, through the official Instagram API (Instagram Login, graph.instagram.com).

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

from . import config, posts, threads

GRAPH = "https://graph.instagram.com"
API = "Instagram"
WAIT_SECONDS, POLL = 300, 10  # Meta converts a Reel in a few seconds to a few minutes


def _call(url, data=None):
    return threads._call(url, data, api=API)


def _get(path, **params):
    return _call(f"{GRAPH}/{path}?" + urllib.parse.urlencode(params))


def account(slot) -> tuple[str, str] | None:
    """(user id, token), or None while the account is not set up."""
    env = threads._env()
    uid, tok = env.get(f"IG_{slot}_USER_ID"), env.get(f"IG_{slot}_TOKEN")
    return (uid, tok) if uid and tok else None


def enabled(slot) -> bool:
    return bool((config.settings().get("instagram") or {}).get("enabled", False) and account(slot))


def auth(slot):
    """Store the token the owner generated in the Meta App Dashboard, after checking whose it is."""
    tok = getpass(f"Paste the Instagram token for account {slot} (it stays invisible), then press Enter: ").strip()
    if not tok:
        sys.exit("Nothing pasted.")
    me = _get("me", fields="user_id,username,account_type", access_token=tok)
    me = me["data"][0] if isinstance(me.get("data"), list) else me
    accounts = config.settings()["accounts"]
    for other, acc in accounts.items():
        if other != slot and me["username"].lower() == acc.get("handle", "").lower():
            sys.exit(f"That token belongs to @{me['username']}, which is account {other}. Nothing saved.")
    set_key(threads._env_path(), f"IG_{slot}_USER_ID", str(me["user_id"]))
    set_key(threads._env_path(), f"IG_{slot}_TOKEN", tok)
    set_key(threads._env_path(), f"IG_{slot}_REFRESHED", time.strftime("%Y-%m-%d"))
    print(f"Saved. Account {slot} posts to Instagram as @{me['username']} ({me.get('account_type', 'type unknown')}).")
    want = accounts[slot].get("handle", "")
    if me["username"].lower() != want.lower():
        print(f"Note: the Threads handle is @{want}. If @{me['username']} is the wrong account, run this again.")


def refresh(slot):
    uid_tok = account(slot)
    if not uid_tok:
        sys.exit(f"No IG_{slot}_TOKEN in .env. Run: meta ig-auth {slot}")
    r = _get("refresh_access_token", grant_type="ig_refresh_token", access_token=uid_tok[1])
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
    uid, tok = account(slot)
    data = {"media_type": "REELS", "video_url": video_url, "caption": text, "share_to_feed": "true", "access_token": tok}
    if ai_label:
        data["is_ai_generated"] = "true"
    return _call(f"{GRAPH}/{uid}/media", data)["id"]


def status(slot, container) -> str:
    return _get(container, fields="status_code", access_token=account(slot)[1]).get("status_code", "")


def publish(slot, container) -> str:
    """Wait for the container, publish it, return the media id ("" when an earlier try had already published it)."""
    uid, tok = account(slot)
    for _ in range(WAIT_SECONDS // POLL):
        state = status(slot, container)
        if state == "PUBLISHED":
            return ""
        if state == "FINISHED":
            return _call(f"{GRAPH}/{uid}/media_publish", {"creation_id": container, "access_token": tok})["id"]
        if state in ("ERROR", "EXPIRED"):
            sys.exit(f"Instagram container {state}")
        time.sleep(POLL)
    sys.exit(f"Instagram container timed out after {WAIT_SECONDS}s")


def due(all_posts: list[dict], slot: str) -> dict | None:
    """The oldest video already live on Threads, young enough, and not yet on Instagram."""
    cutoff = config.now() - timedelta(hours=(config.settings().get("instagram") or {}).get("max_age_hours", 12))
    waiting = [p for p in all_posts if p["account"] == slot and p["state"] == "published" and p.get("video_url")
               and not p.get("ig_done") and p.get("ig_errors", 0) < 3 and posts._ts(p, "published_at") > cutoff]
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
