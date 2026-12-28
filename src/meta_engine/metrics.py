"""What we learn from published posts: one fair reading per post, compared by format.

`p["insights"]` is the latest reading and keeps changing. `p["at48"]` is the first reading taken once the post is
`track.freeze_hours` old and never changes, so posts are always compared at about the same age.
"""

from __future__ import annotations

import json
from datetime import timedelta
from statistics import median

from . import config, posts

LATE_HOURS = 120  # a first reading later than this is not comparable (a missed week of runs)


def record(p: dict, insights: dict) -> None:
    """Store a reading; freeze the first one that is old enough."""
    now = config.now()
    p["insights"], p["insights_at"] = insights, posts.iso(now)
    age = (now - posts._ts(p, "published_at")).total_seconds() / 3600
    if "at48" not in p and age >= config.settings()["track"].get("freeze_hours", 48):
        p["at48"] = {**insights, "age_h": round(age)}


def record_reel(p: dict, insights: dict) -> None:
    """The same for the post's Instagram Reel; `ig48` is frozen once watch time is in it."""
    if not insights:
        return
    now = config.now()
    p["ig_insights"], p["ig_insights_at"] = insights, posts.iso(now)
    age = (now - posts._ts(p, "published_at")).total_seconds() / 3600
    if "ig48" not in p and "ig_reels_avg_watch_time" in insights and age >= config.settings()["track"].get("freeze_hours", 48):
        p["ig48"] = {**insights, "age_h": round(age)}


def watched(p: dict) -> float | None:
    """Average seconds watched on Instagram. Meta does not state the unit; the API answers in milliseconds."""
    v = (p.get("ig48") or {}).get("ig_reels_avg_watch_time")
    return None if v is None else v / 1000 if v > 100 else float(v)


def replies_from_others(p: dict, reading: dict) -> int:
    """Threads counts our own first reply as a reply; take it out."""
    return max(0, reading.get("replies", 0) - (1 if p.get("reply_id") else 0))


def comparable(all_posts: list[dict], account: str) -> list[dict]:
    cutoff = config.now() - timedelta(days=config.settings()["track"].get("compare_days", 45))
    return [p for p in all_posts if p["account"] == account and p["state"] == "published" and p.get("at48")
            and p["at48"]["age_h"] <= LATE_HOURS and posts._ts(p, "published_at") > cutoff]


def _sent(r: dict) -> int:
    return r.get("shares", 0) + r.get("reposts", 0) + r.get("quotes", 0)


def _row(p: dict) -> str:
    r = p["at48"]
    card = f" | card: {p['card'][:100]!r}" if p.get("card") else ""
    if p.get("video"):
        card = f" | video: {p['video'].get('title', '')!r}"
    return (f"- {r.get('views', 0)} views, {r.get('likes', 0)} likes, {replies_from_others(p, r)} replies from others, "
            f"{_sent(r)} shares+reposts | {p.get('format') or 'old style'} | {p['text'][:140]!r}{card}")


def summary(all_posts: list[dict], account: str) -> str:
    """The write job's performance block."""
    done = comparable(all_posts, account)
    # once the new formats have posts, the old style no longer teaches anything
    done = [p for p in done if p.get("format")] or done
    if not done:
        return "(no post is old enough to compare yet)"
    need = config.settings()["track"].get("min_posts", 8)
    by_format: dict[str, list[dict]] = {}
    for p in done:
        by_format.setdefault(p.get("format") or "old style", []).append(p)
    lines = ["All numbers are from 48 hours after publishing; our own first reply is not counted.", "By format:"]
    for name, ps in sorted(by_format.items()):
        rs = [p["at48"] for p in ps]
        answered = sum(1 for p in ps if replies_from_others(p, p["at48"]))
        lines.append(f"- {name}: {len(ps)} posts, median {median(r.get('views', 0) for r in rs):g} views, "
                     f"{answered} got a reply from someone else, {sum(map(_sent, rs))} shares+reposts in total"
                     + (" (too few to judge)" if len(ps) < need else ""))
        reels = [p for p in ps if watched(p) is not None]
        if reels:
            secs = [p["quality"]["seconds"] for p in reels if (p.get("quality") or {}).get("seconds")]
            skips = [p["ig48"]["reels_skip_rate"] for p in reels if p["ig48"].get("reels_skip_rate") is not None]
            lines.append(f"  on Instagram ({len(reels)} Reels): median {median(watched(p) for p in reels):.1f}s watched"
                         + (f" of {median(secs):.0f}s" if secs else "")
                         + (f", {median(skips):.0f}% left within 3 seconds" if skips else ""))
    if len(done) >= 2 * need:
        # what we want is people answering and sending; views break ties
        done.sort(key=lambda p: (replies_from_others(p, p["at48"]) + _sent(p["at48"]), p["at48"].get("views", 0)),
                  reverse=True)
        lines += ["Most answered and sent:", *map(_row, done[:4]), "Least:", *map(_row, done[-4:])]
    else:
        lines.append(f"Fewer than {2 * need} comparable posts: do not chase or avoid a topic because of these numbers.")
    return "\n".join(lines)


# ---------- followers ----------

def _followers_path():
    return config.data_dir() / "followers.jsonl"


def followers() -> list[dict]:
    p = _followers_path()
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def record_followers(account: str, count: int) -> None:
    """One line per account and day (Vietnam date)."""
    day = config.now().astimezone(config.VN).date().isoformat()
    rows = [r for r in followers() if (r["date"], r["account"]) != (day, account)]
    rows.append({"date": day, "account": account, "followers": count})
    _followers_path().write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
