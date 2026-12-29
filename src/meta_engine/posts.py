"""Post queue on disk (data/posts.jsonl) and its state machine.

draft -> (review) -> pending (needs `meta approve`) | approved | rejected
approved -> published | expired
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from . import config, ideas, quality, story, video

MAX_CHARS = 500  # Threads hard limit per post
CARD_CHARS = 160  # beyond this the card text gets too small to read in the feed
TAG_CHARS = 50  # Threads topic_tag: 1-50 chars, no "." or "&"
POLL_BYTES = 25  # Threads poll option: 1-25 UTF-8 bytes (Vietnamese tone marks take 2-3 each), 2-4 options
CARD = ("hook", "clarity", "pace", "narration", "share", "originality", "accuracy")  # rows of docs/SCORECARD.md
CARD_MIN = 16  # of 21
STATES = ["draft", "pending", "approved", "rejected", "published", "expired", "deleted"]


def _path():
    return config.data_dir() / "posts.jsonl"


def _events_path():
    return config.data_dir() / "events.jsonl"


def load() -> list[dict]:
    """posts.jsonl with data/events.jsonl applied on top, in file order (later events win)."""
    p = _path()
    posts = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []
    ev = _events_path()
    if ev.exists():
        by_id = {x["id"]: x for x in posts}
        for line in ev.read_text(encoding="utf-8").splitlines():
            if line.strip():
                e = json.loads(line)
                if e["id"] in by_id:
                    by_id[e["id"]].update(e)
    return posts


def record(post_id: str, **fields) -> None:
    """Append a publish-side state change to data/events.jsonl. The hourly cloud publisher commits only
    this append-only file (git merge=union), so it never conflicts with the daily run's posts.jsonl."""
    with _events_path().open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": post_id, **fields}, ensure_ascii=False) + "\n")


def save(posts: list[dict]) -> None:
    _path().write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in posts), encoding="utf-8")


def find(posts: list[dict], post_id: str) -> dict:
    for p in posts:
        if p["id"] == post_id:
            return p
    raise SystemExit(f"no post {post_id}")


def _ts(p: dict, key: str) -> datetime:
    return datetime.fromisoformat(p[key])


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


# ---------- validation ----------

def parse_json(text: str) -> dict:
    """Agent output -> dict; tolerates a ```json fence around it."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip())
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("output must be a JSON object")
    return data


def check_text(text: str, field: str = "text") -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{field} is empty")
    text = text.strip()
    if len(text) > MAX_CHARS:
        raise ValueError(f"{field} is {len(text)} chars; Threads allows {MAX_CHARS}")
    return text


def check_tag(tag, field: str = "topic_tag") -> str:
    tag = str(tag or "").strip().lstrip("#").strip()
    if len(tag) > TAG_CHARS or "." in tag or "&" in tag:
        raise ValueError(f"{field} must be 1-{TAG_CHARS} chars without '.' or '&'")
    return tag


def check_poll(poll, field: str = "poll") -> list[str]:
    if not poll:
        return []
    if not isinstance(poll, list) or not 2 <= len(poll) <= 4:
        raise ValueError(f"{field} must be a list of 2-4 options")
    opts = [str(o).strip() for o in poll]
    for o in opts:
        if not o or len(o.encode()) > POLL_BYTES:
            raise ValueError(f"{field} option {o!r} is {len(o.encode())} bytes; Threads allows 1-{POLL_BYTES} UTF-8 bytes")
    return opts


def formats(account: str) -> dict[str, dict]:
    """The account's switched-on formats (share > 0); empty for an account that has none configured."""
    all_formats = config.settings()["accounts"][account].get("formats") or {}
    return {k: f for k, f in all_formats.items() if f.get("share", 0) > 0}


# a study, a survey, a police warning or a percentage is a factual claim: it needs a source in any format
CLAIM = re.compile(r"nghiên cứu|khảo sát|thí nghiệm|công an \w+ (?:vừa |đã )?(?:cảnh báo|cho biết)"
                   r"|\d\s?%\s+(?:người|số|các|dân)", re.IGNORECASE)



def check_format(account: str, p: dict, where: str) -> None:
    """The rules config/meta.yaml sets for the post's format. Raises ValueError, so the writer fixes and resubmits."""
    name = p.get("format", "")
    if not name:  # posts written before formats existed
        return
    f = (config.settings()["accounts"][account].get("formats") or {}).get(name)
    if f is None:
        raise ValueError(f"{where}.format {name!r} is not one of account {account}'s formats")
    text = p["text"]
    if len(text) > f.get("max_chars", MAX_CHARS):
        raise ValueError(f"{where}.text is {len(text)} chars; {name} allows {f['max_chars']}")
    if bool(f.get("video")) != bool(p.get("video")):
        raise ValueError(f"{where} " + ("needs a video storyboard" if f.get("video") else "must not have a video") + f" ({name})")
    if p.get("video"):
        if bool(f.get("story")) != story.is_story(p["video"]):
            raise ValueError(f'{where}.video ' + ('must be a story: {"style": "story", ...}' if f.get('story') else 'must not be a story') + f' ({name})')
        video.check(p["video"], account, where, *f.get("secs", (5, 20)))
    if f.get("card") == "required" and not p.get("card"):
        raise ValueError(f"{where} needs a card ({name})")
    if f.get("card") == "none" and p.get("card"):
        raise ValueError(f"{where} must not have a card ({name})")
    if p.get("poll") and not f.get("poll"):
        raise ValueError(f"{where} has a poll; {name} does not use polls")
    if f.get("reply") and not p.get("reply"):
        raise ValueError(f"{where}.reply is required ({name})")
    words = " \n ".join([p.get("topic", ""), text, p.get("card", ""), p.get("reply", ""),
                         video.words(p.get("video") or {})])
    if not p.get("sources") and (f.get("sources") or CLAIM.search(words)):
        raise ValueError(f"{where} makes a factual claim or its format needs one; sources needs at least one opened URL")
    if f.get("kind") != "news":
        for w in config.settings()["accounts"][account].get("off_limits", []):
            if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", words, re.IGNORECASE):
                raise ValueError(f"{where} uses {w!r}, which belongs to the other account, to TikTok or to neither; "
                                 "pick another angle or topic")


def tiktok_topics() -> list[str]:
    """Recent topics of the TikTok engine (read only, when it is on this machine): Threads never repeats them."""
    for rel in config.settings().get("tiktok_videos") or []:
        path = config.root() / rel
        if path.exists():
            rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
            return [r.get("topic") or r.get("title") or "" for r in rows][-40:]
    return []


def _norm(topic: str) -> str:
    return re.sub(r"\s+", " ", topic.casefold()).strip()


def recent_topics(posts: list[dict], account: str, days: int = 14) -> set[str]:
    cutoff = config.now() - timedelta(days=days)
    return {_norm(p["topic"]) for p in posts
            if p["account"] == account and p["state"] != "rejected" and _ts(p, "created") > cutoff}


def add_drafts(account: str, data: dict) -> list[str]:
    """Validate a write-job output and append its posts as drafts. Raises ValueError on bad output."""
    items = data.get("posts")
    if not isinstance(items, list) or not items:
        raise ValueError('expected {"posts": [...]} with at least one post')
    posts = load()
    seen = recent_topics(posts, account)
    others = set().union(*(recent_topics(posts, a) for a in config.settings()["accounts"] if a != account))
    others |= {_norm(t) for t in tiktok_topics() if t}
    allowed = formats(account)
    stamp = config.now()
    open_ideas = {x["id"] for x in ideas.waiting(posts, account)}
    added = []
    for i, it in enumerate(items):
        topic = str(it.get("topic", "")).strip()
        if not topic:
            raise ValueError(f"posts[{i}].topic is empty")
        text = check_text(it.get("text"), f"posts[{i}].text")
        if "http" in text:
            raise ValueError(f"posts[{i}].text has a link; put sources in reply")
        reply = check_text(it["reply"], f"posts[{i}].reply") if it.get("reply") else ""
        card_text = str(it.get("card") or "").strip()
        if len(card_text) > CARD_CHARS:
            raise ValueError(f"posts[{i}].card is {len(card_text)} chars; max {CARD_CHARS}")
        topic_tag = check_tag(it.get("topic_tag"), f"posts[{i}].topic_tag")
        poll = check_poll(it.get("poll"), f"posts[{i}].poll")
        if poll and card_text:
            raise ValueError(f"posts[{i}] has a poll and a card; Threads polls are text-only")
        quote_id = str(it.get("quote_post_id") or "").strip()
        if quote_id and not quote_id.isdigit():
            raise ValueError(f"posts[{i}].quote_post_id must be a Threads post id from the signals")
        fmt = str(it.get("format") or "").strip()
        if allowed and fmt not in allowed:
            raise ValueError(f"posts[{i}].format must be one of {', '.join(allowed)}")
        kind = allowed[fmt].get("kind", "take") if allowed else it.get("kind", "news")
        if kind not in ("take", "news"):
            raise ValueError(f"posts[{i}].kind must be take|news")
        sources = [s for s in it.get("sources", []) if isinstance(s, str) and s.startswith("http")]
        if kind == "news" and not sources:
            raise ValueError(f"posts[{i}] is news; sources needs at least one URL")
        if allowed and _norm(topic) in others:
            raise ValueError(f"posts[{i}].topic {topic!r} was just covered by the other account or on TikTok; topics are never shared")
        check_format(account, {"format": fmt, "topic": topic, "text": text, "card": card_text, "reply": reply,
                               "poll": poll, "sources": sources, "video": it.get("video")}, f"posts[{i}]")
        if _norm(topic) in seen:
            continue  # already covered this topic recently; drop silently
        seen.add(_norm(topic))
        idea = str(it.get("idea_id") or "")  # an id that is not waiting on the board counts as the writer's own idea
        chosen = idea in open_ideas
        open_ideas.discard(idea)
        pid = f"{stamp.strftime('%Y%m%dT%H%M%S')}-{account}{i}"
        posts.append({
            "id": pid, "account": account, "state": "draft", "created": iso(stamp),
            "topic": topic, "format": fmt, "kind": kind, "category": str(it.get("category", "")),
            "idea_by": "person" if chosen else "ai", **({"idea_id": idea} if chosen else {}),
            "why_now": str(it.get("why_now", "")), **({"video": it["video"]} if it.get("video") else {}),
            "text": text, "card": card_text, "reply": reply, "sources": sources,
            "topic_tag": topic_tag, "poll": poll, "quote_post_id": quote_id,
        })
        added.append(pid)
    save(posts)
    return added


def scorecard(r: dict) -> dict:
    """The reviewer's scorecard (docs/SCORECARD.md) and its rank in the batch. Recorded so people can compare it
    with their own scores; it decides nothing, and a missing or broken card never fails a review."""
    c = r.get("card_scores")
    if not isinstance(c, dict) or any(c.get(k) not in (1, 2, 3) for k in CARD):
        return {}
    c = {k: c[k] for k in CARD}
    ok = sum(c.values()) >= CARD_MIN and min(c.values()) > 1 and c["accuracy"] == 3 and 3 in (c["hook"], c["share"])
    return {"card": c, "card_total": sum(c.values()), "card_ok": ok,
            **({"rank": r["rank"]} if isinstance(r.get("rank"), int) else {})}


def apply_reviews(data: dict) -> dict:
    """Validate a review-job output and move each draft on. Returns counts by new state."""
    items = data.get("reviews")
    if not isinstance(items, list) or not items:
        raise ValueError('expected {"reviews": [...]}')
    posts = load()
    min_score = config.settings()["review"]["min_score"]
    ok_state = "pending" if config.settings()["publish"]["require_approval"] else "approved"
    counts: dict[str, int] = {}
    for i, r in enumerate(items):
        p = find(posts, str(r.get("id")))
        if p["state"] != "draft":
            continue
        verdict = r.get("verdict")
        if verdict not in ("pass", "fix", "reject"):
            raise ValueError(f"reviews[{i}].verdict must be pass|fix|reject")
        score = int(r.get("score", 0))
        if verdict == "fix":
            p["text"] = check_text(r.get("text"), f"reviews[{i}].text")
            if "http" in p["text"]:
                raise ValueError(f"reviews[{i}].text has a link")
            if r.get("reply"):
                p["reply"] = check_text(r["reply"], f"reviews[{i}].reply")
            if r.get("sources"):
                p["sources"] = [s for s in r["sources"] if isinstance(s, str) and s.startswith("http")]
            if "card" in r:
                p["card"] = str(r.get("card") or "").strip()[:CARD_CHARS]
            if "topic_tag" in r:
                p["topic_tag"] = check_tag(r["topic_tag"], f"reviews[{i}].topic_tag")
            if "poll" in r:
                p["poll"] = check_poll(r["poll"], f"reviews[{i}].poll")
            if p.get("poll") and p.get("card"):
                p["poll"] = []  # polls are text-only; the card wins
            if r.get("video"):
                p["video"] = r["video"]
        if verdict != "reject":  # a fix must still meet the format's rules, and "pass" cannot wave a breach through
            check_format(p["account"], p, f"reviews[{i}]")
        p["review"] = {"verdict": verdict, "score": score, "reason": str(r.get("reason", "")), **scorecard(r)}
        p["state"] = "rejected" if verdict == "reject" or score < min_score else ok_state
        counts[p["state"]] = counts.get(p["state"], 0) + 1
    save(posts)
    return counts


# ---------- publishing choice ----------

def _expires(p: dict) -> datetime:
    """`take` posts are timeless, so they live longer and carry the feed through missed daily runs."""
    cad = config.settings()["cadence"]
    hours = cad.get("take_max_age_hours", cad["max_age_hours"]) if p.get("kind") == "take" else cad["max_age_hours"]
    return _ts(p, "created") + timedelta(hours=hours)


def expire_stale(posts: list[dict]) -> int:
    now = config.now()
    n = 0
    for p in posts:
        if p["state"] in ("pending", "approved") and _expires(p) < now:
            p["state"] = "expired"
            n += 1
    return n


def render_order(posts: list[dict]) -> list[dict]:
    """Queued posts in the order to make them: the accounts take turns, whatever expires first goes first."""
    rows = {}
    for p in sorted((p for p in posts if p["state"] in ("approved", "pending")), key=lambda p: (_expires(p), p["created"])):
        rows.setdefault(p["account"], []).append(p)
    return [q[i] for i in range(max(map(len, rows.values()), default=0)) for q in rows.values() if i < len(q)]


def can_go_out(p: dict) -> bool:
    """A video needs a hosted file that passed every check in quality.py; without the stamp it never leaves."""
    return not p.get("video") or bool(p.get("video_url")) and quality.passed(p)


def refuse_video(p: dict, problems: list[str]) -> str:
    """A video that failed its checks goes back to the reviewer with the reasons, once; the second time it is dropped."""
    p["refused"] = p.get("refused", 0) + 1
    p["video_url"] = ""
    if p["refused"] >= 2 or video.legacy(p["video"]):
        p["state"] = "rejected"
        p["review"] = {**p.get("review", {}), "reason": "video refused: " + "; ".join(problems)[:400]}
    else:
        p["state"] = "draft"
    return p["state"]


def due(posts: list[dict], account: str, at: datetime, ignore_gap: bool = False,
        gap_minutes: int | None = None) -> dict | None:
    """Approved post that expires soonest (news before reserve takes), if the window and gap allow one now."""
    cad = config.settings()["cadence"]
    start, end = cad["post_hours_vn"]
    if not start <= at.astimezone(config.VN).hour < end:
        return None
    published = [p for p in posts if p["account"] == account and p["state"] == "published"]
    ready = [p for p in posts if p["account"] == account and p["state"] == "approved" and can_go_out(p)]
    slots, gap = cad.get("slots_vn") or [], gap_minutes or cad["min_gap_minutes"]
    first = cad.get("finish_first")
    old = [p for p in ready if first and _ts(p, "created") < datetime.fromisoformat(first["created_before"])]
    if old:  # an earlier queue goes out at its own pace before the present one starts
        ready, slots, gap = old, [], gap_minutes or first["gap_minutes"]
    if slots and not ignore_gap:  # one post per window per day
        local = at.astimezone(config.VN)
        slot = next(((a, b) for a, b in slots if a <= local.hour < b), None)
        if slot is None:
            return None
        opened = local.replace(hour=slot[0], minute=0, second=0, microsecond=0)
        if any(_ts(p, "published_at") >= opened for p in published):
            return None
    if published and not ignore_gap:
        last = max(_ts(p, "published_at") for p in published)
        if at - last < timedelta(minutes=gap):
            return None
    return min(ready, key=lambda p: (_expires(p), p["created"])) if ready else None
