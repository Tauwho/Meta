"""Film reviews for the two Facebook Pages: may this one go out, and send it. Rules: docs/POLICY.md.

The films project (`facebook.films` in config/meta.yaml) makes the video; this reads what it left behind for one film:

    scripts/<key>.json      account, title, credit, caption, lines [{text, kind}] (kind "plot" = only retells)
    rights/<key>.json       the rights record; `approved_for` must be "posting", and only the owner sets that.
                            "drawn": true = a review with our own drawings only, for a film we hold no rights to
    reviews/<key>.json      {"script": sha256 of the script, "verdict": "pass"}, from a separate review job
    work/<key>/voice.json   how well speech recognition understood each line
    out/<key>.mp4           the video

`problems` lists everything wrong. `post` sends the file and lets Facebook publish it at the next free noon.
Never twice: the video id is written to data/facebook.jsonl before it is scheduled, and a second run asks Facebook
what became of that video first.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import config, facebook, posts, sound, voice

RIGHTS = ("title", "year", "director", "us", "us_sources", "vietnam", "underlying", "copy", "source", "sha1", "checked")
DRAWN = ("title", "year", "director", "facts", "good_until", "checked")  # a review that shows nothing of the film
OWN = 0.5            # at least this share of the lines is our own comment, joke or opinion
SECONDS = (15, 90)   # Facebook's Reels stop at 90
CAPTION = 2000


def folder() -> Path:
    return (config.root() / config.settings()["facebook"]["films"]).resolve()


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _hash(path: Path, kind="sha256") -> str:
    h = hashlib.new(kind)
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def _probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
                        "-of", "json", str(path)], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    of = {s["codec_type"]: s for s in d.get("streams", [])}
    v, a = of.get("video", {}), of.get("audio", {})
    top, _, low = v.get("r_frame_rate", "0/1").partition("/")
    return {"video": [v.get("codec_name"), v.get("width"), v.get("height")], "fps": int(top) / max(1, int(low or 1)),
            "audio": [a.get("codec_name"), a.get("sample_rate"), a.get("channels")],
            "seconds": float(d.get("format", {}).get("duration", 0))}


def load(key: str) -> dict:
    if not re.fullmatch(r"[a-z0-9_]+", key):
        sys.exit(f"film name {key!r} may only use a-z, 0-9 and _")
    return _read(folder() / "scripts" / f"{key}.json") or {}


def problems(key: str) -> list[str]:
    """Everything that stops this review; an empty list means it may go out."""
    s, at, bad = load(key), folder(), []
    if not s:
        return [f"no readable script scripts/{key}.json"]
    if s.get("account") not in ("A", "B"):
        bad.append("the script does not say which Page (account A or B)")
    lines, film = s.get("lines") or [], s.get("film", key)  # parts of one film share its rights record
    own = sum(x.get("kind", "plot") != "plot" for x in lines)
    if not lines or own < OWN * len(lines):
        bad.append(f"only {own} of {len(lines)} lines are our own comment; at least half are needed")

    r = _read(at / "rights" / f"{film}.json") or {}
    drawn = r.get("drawn") is True
    if missing := [k for k in (DRAWN if drawn else RIGHTS) if not r.get(k)]:
        bad.append(f"the rights record lacks {', '.join(missing)}")
    if drawn:
        shots = [x.get("shots") or [{}] for x in lines]
        if film_shots := [i for i, x in enumerate(shots) if any(not isinstance(g.get("t"), str) for g in x)]:
            bad.append(f"a drawn review may show nothing of the film; lines {film_shots} do not play over our own drawings")
        if s.get("account") in ("A", "B") and r.get("good_until") and f"{next_time(s['account'], sent()):%Y-%m-%d}" > str(r["good_until"]):
            bad.append(f"its figures are only good until {r['good_until']}, before it would be public")
    elif any(not str(r.get(k, "")).startswith("Free") for k in ("us", "vietnam")) and not r.get("licence"):
        bad.append("the film is not recorded as free in both Vietnam and the United States, and there is no licence")
    if (address := re.sub(r"^https?://|/$", "", r.get("licence_url") or "")) and address not in s.get("caption", ""):
        bad.append(f"the caption does not name the licence address {address}")  # no line on the picture says it (owner, 2026-12-30)
    if r.get("approved_for") != "posting":
        bad.append("the owner has not approved this film for posting (approved_for in the rights record)")
    source = at / "films" / f"{film}.mp4"
    if not drawn and r.get("sha1") and (not source.exists() or _hash(source, "sha1") != r["sha1"]):
        bad.append("the film on disk is not the copy whose rights were checked")
    caption = s.get("caption", "")
    if not 0 < len(caption) <= CAPTION or "http" in caption:
        bad.append(f"the caption must have 1 to {CAPTION} characters and no link")
    if lost := [k for k in ("title", "year", "director") if str(r.get(k, "-")) not in caption]:
        bad.append(f"the caption does not name the film's {', '.join(lost)}")

    review = _read(at / "reviews" / f"{key}.json") or {}
    if review.get("verdict") != "pass" or review.get("script") != _hash(at / "scripts" / f"{key}.json"):
        bad.append("this version of the script has not passed the review")

    takes = _read(at / "work" / key / "voice.json") or []
    if len(takes) != len(lines):
        bad.append(f"{len(lines)} lines but {len(takes)} recordings")
    bad += [f"garbled voice: line {i} sounds like {t.get('heard')!r}" for i, t in enumerate(takes) if t.get("cer", 1) > voice.MAX_CER]

    out = at / "out" / f"{key}.mp4"
    if not out.exists():
        return bad + [f"no video out/{key}.mp4"]
    if out.stat().st_mtime < (at / "scripts" / f"{key}.json").stat().st_mtime:
        bad.append("the script changed after the video was made")
    p = _probe(out)
    if p["video"] != ["h264", 1080, 1920] or not 24 <= p["fps"] <= 60 or p["audio"] != ["aac", "48000", 2]:
        bad.append(f"not a Reel: {p['video']} at {p['fps']:g} fps with sound {p['audio']}")
    if not SECONDS[0] <= p["seconds"] <= SECONDS[1]:
        bad.append(f"{p['seconds']:.1f} seconds long; {SECONDS[0]} to {SECONDS[1]} is allowed")
    level = sound.loudness(out)
    if abs(level["lufs"] - sound.FILM_LOUDNESS) > 1.5 or level["peak_db"] > sound.PEAK:
        bad.append(f"loudness {level['lufs']} LUFS, peak {level['peak_db']} dBTP")
    return bad


# ---------- what was sent ----------

def _log() -> Path:
    return config.data_dir() / "facebook.jsonl"


def sent() -> dict[str, dict]:
    """The latest state of every film review that reached Facebook."""
    out: dict[str, dict] = {}
    if _log().exists():
        for line in _log().read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            out.setdefault(d["key"], {}).update(d)
    return out


def _note(key: str, **fields) -> None:
    with _log().open("a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, **fields}, ensure_ascii=False) + "\n")


def next_time(account: str, done: dict[str, dict]) -> datetime:
    """The next noon on which this Page has nothing yet, at least half an hour away."""
    hour, minute = map(int, config.settings()["facebook"]["post_at"].split(":"))
    now = config.now().astimezone(config.VN)
    taken = {posts._ts(d, "at").astimezone(config.VN).date() for d in done.values()
             if d.get("account") == account and d.get("state") == "sent"}
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    while at < now + timedelta(minutes=30) or at.date() in taken:
        at += timedelta(days=1)
    return at


def post(key: str) -> None:
    done = sent()
    mine = done.get(key, {})
    if mine.get("state") == "sent":
        print(f"{key}: already sent, public at {mine['at']}")
        return
    if not config.settings()["facebook"]["enabled"]:
        sys.exit("Facebook is switched off (facebook.enabled in config/meta.yaml)")
    if bad := problems(key):
        sys.exit(f"{key} may not go out:\n- " + "\n- ".join(bad))
    s, out = load(key), folder() / "out" / f"{key}.mp4"
    account, sha = s["account"], _hash(out)
    if not facebook.page(account):
        sys.exit(f"account {account} has no Facebook Page connected: meta fb-auth {account}")
    vid = mine.get("video_id")
    state = facebook.status(account, vid) if vid else "dead"
    if state in ("live", "scheduled"):  # the answer to an earlier run was lost
        _note(key, state="sent")
        print(f"{key}: Facebook already has it, public at {mine['at']}")
        return
    if state == "dead" or mine.get("sha256") != sha:
        vid = facebook.upload(account, out)
    at = next_time(account, done)
    _note(key, account=account, video_id=vid, sha256=sha, at=posts.iso(at), state="uploaded")
    facebook.schedule(account, vid, s["caption"], at)
    _note(key, state="sent")
    print(f"{key}: on {account}'s Page, public at {at:%d/%m %H:%M}")


def listing() -> None:
    done = sent()
    for p in sorted((folder() / "scripts").glob("*.json")):
        d = done.get(p.stem, {})
        print(f"{p.stem} [{load(p.stem).get('account', '?')}] " + (f"{d['state']}, {d['at']}" if d else "not sent"))
