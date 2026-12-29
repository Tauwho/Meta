"""Agent backend: a Claude Code session (scheduled task on a Claude subscription) is the model.

Protocol, one job at a time:
  meta agent next          -> prints a JSON job ticket, writes jobs/<id>.prompt.md + jobs/system.md
  (session writes its JSON answer to the ticket's output_file)
  meta agent submit <id>   -> validates + applies the output
Repeat until `next` prints {"done": true}.

Jobs: review (drafts waiting) first, then write (an active account's queue is below target).
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from . import config, ideas, metrics, posts, props, sound, stage, story, trends, video, voice


def jobs_dir() -> Path:
    d = config.root() / "jobs"
    d.mkdir(exist_ok=True)
    return d


def _recent(all_posts: list[dict], account: str) -> str:
    cutoff = config.now() - timedelta(days=14)
    rows = [p for p in all_posts if p["account"] == account and p["state"] != "rejected"
            and posts._ts(p, "created") > cutoff]
    return "\n".join(f"- [{p['state']}] {p['topic']}" for p in rows[-40:]) or "(none yet)"


def _others(all_posts: list[dict], account: str) -> str:
    """The other accounts' recent topics: neither the writer nor the reviewer may cross into them."""
    rows = [f"@{acc.get('handle', other)}:\n{_recent(all_posts, other)}"
            for other, acc in config.settings()["accounts"].items() if other != account]
    tiktok = [t for t in posts.tiktok_topics() if t]
    if tiktok:
        rows.append("On our TikTok:\n" + "\n".join(f"- {t[:90]}" for t in tiktok))
    return "\n".join(rows) or "(no other account)"


def _assign(all_posts: list[dict], account: str, n: int) -> list[str]:
    """Which format each of the n new posts uses, so the last 14 days follow the configured shares."""
    shares = {k: f["share"] for k, f in posts.formats(account).items()}
    if not shares:
        return []
    cutoff = config.now() - timedelta(days=14)
    have = dict.fromkeys(shares, 0)
    for p in all_posts:
        if p["account"] == account and p.get("format") in have and p["state"] not in ("rejected", "expired") \
                and posts._ts(p, "created") > cutoff:
            have[p["format"]] += 1
    out = []
    for _ in range(n):
        k = min(shares, key=lambda f: ((have[f] + 1) / shares[f], list(shares).index(f)))
        have[k] += 1
        out.append(k)
    return out


def _rules(f: dict) -> str:
    """The format's machine-checked rules in words, so the writer meets them the first time."""
    r = [f"text max {f.get('max_chars', posts.MAX_CHARS)} characters"]
    if f.get("video"):
        lo, hi = f.get("secs", (5, 20))
        r.append(f"video storyboard required, {lo}-{hi} seconds in total, no card" + (f"; {story.SHOTS[0]}-{story.SHOTS[1]} shots, {story.SENTENCES[0]}-{story.SENTENCES[1]} sentences of at most "
                 f"{story.LONGEST_SENTENCE} letters, no shot over {story.LONGEST_SHOT}s, at least 4 framings, 2 places (or day and night) and 3 music changes" if f.get("story") else ""))
    else:
        r.append({"required": "card required", "none": "no card"}.get(f.get("card"), "card optional"))
    r += [text for key, text in (("reply", "reply required"), ("sources", "sources required")) if f.get(key)]
    return "; ".join(r)


def _format_guide(account: str, names: list[str], examples: bool) -> str:
    fs = config.settings()["accounts"][account].get("formats") or {}
    out = []
    for name in dict.fromkeys(names):
        f = fs.get(name)
        if not f:
            continue
        out.append(f"### `{name}` ({f.get('name', name)})\n\n{f['brief'].strip()}\n\nChecked by code: {_rules(f)}.")
        ex = config.root() / "prompts" / "examples" / f"{name}.json"
        if examples and ex.exists():
            out.append("Example (learn the shape, never reuse its topic or wording):\n\n```json\n"
                       + ex.read_text(encoding="utf-8").strip() + "\n```")
    return "\n\n".join(out) or "(no formats configured: use the kinds in your instructions)"


def _kit(account: str) -> str:
    """What the engine can draw, film and play, straight from the engine, so prompt and code never disagree."""
    if any(f.get("story") for f in posts.formats(account).values()):
        return story.kit(account)
    def names(d):
        return "; ".join(f"`{k}` {v}" for k, v in d.items())
    return "\n".join([
        f"- place: {names(video.PLACES)}", f"- who (only these; each has its own voice): {names(video.CAST[account])}",
        f"- at: {', '.join(stage.AT)} (one character per place). look: {', '.join(video.LOOKS)}, or the name of a character or thing in the shot",
        f"- mood: {', '.join(video.MOODS)}", f"- pose: {', '.join(video.POSES)}",
        f"- move: {', '.join(stage.MOVES)}. `chomp` eats what the other one holds (or the prop with move `eaten`), `full` a round belly, "
        "`lurk` two eyes rising in the dark (with fx dark), `peek` a head from below, `sink` melting from shame, `float` the soul leaving",
        f"- holds: any prop below, with holds_state and holds_text; pose `hold` shows it best. `\"bag\": true` puts a backpack on",
        "- props.what: " + "; ".join(f"`{k}` {v[3]}" for k, v in props.PROPS.items()),
        f"- props.level: {', '.join(stage.LEVELS)} (`front` = big, near the camera). props.move: {', '.join(stage.PROP_MOVES)}. "
        "size 0.4-2.5. `face`: a mood; the thing gets a face and may speak",
        "- cam: wide | two | mid:<who> | close:<who> | eyes:<who> | prop:<what>. cam_move: " + ", ".join(stage.CAM_MOVES),
        f"- music: {names(sound.MUSIC)}; `stop` silence", f"- sfx: {names(sound.SFX)}", f"- fx: {names(video.FX)}",
        f"- say.how: {', '.join(voice.HOW)}. say.act: how the actor says this line, 2-6 plain English words (at most {video.MAX_ACT} letters)"])


def _stills(batch: list[dict]) -> str:
    """A sheet of stills per drafted video, so the reviewer judges pictures and not only JSON."""
    rows = []
    for p in batch:
        if not p.get("video") or video.legacy(p["video"]):
            continue
        try:
            rows.append(f"- {p['id']}: {video.sheet(p['video'], p['account'], jobs_dir() / 'stills' / (p['id'] + '.png'))}")
        except OSError as e:  # no fonts on this machine
            return f"(no stills: {e})"
    return "\n".join(rows) or "(no videos)"


def _season(account: str) -> str:
    today = config.now().astimezone(config.VN).date()
    rows = []
    for s in config.settings().get("seasons") or []:
        start, end = (d if isinstance(d, date) else date.fromisoformat(str(d)) for d in (s["from"], s["date"]))
        if start <= today <= end:
            rows.append(f"- {s['name']}, {(end - today).days} days until this season ends. "
                        f"Your angle: {s.get(account, '(none)')}")
    return "\n".join(rows) or "(nothing special)"


def _ideas(account: str) -> str:
    """The researched idea bank, prompts/ideas/<account>.md."""
    f = config.root() / "prompts" / "ideas" / f"{account}.md"
    return f.read_text(encoding="utf-8").strip() if f.exists() else "(none)"


def _scorecard() -> str:
    """The card people score with, so the reviewer and they use the same words."""
    f = config.root() / "docs" / "SCORECARD.md"
    return f.read_text(encoding="utf-8").strip() if f.exists() else "(none)"


def plan() -> dict | None:
    """The next job as {stage, account, prompt, web}, or None."""
    all_posts = posts.load()
    if posts.expire_stale(all_posts):
        posts.save(all_posts)
    drafts = [p for p in all_posts if p["state"] == "draft"]
    if drafts:
        account = drafts[0]["account"]
        batch = [p for p in drafts if p["account"] == account]
        acc = config.settings()["accounts"][account]
        view = [{**{k: p.get(k, "") for k in ("id", "format", "topic", "kind", "category", "video", "why_now", "text", "card", "reply", "topic_tag", "poll", "quote_post_id", "sources")},
                 **({"refused_by_the_renderer": p["quality"]["problems"]} if p.get("refused") and p.get("quality") else {})}
                for p in batch]
        return {"stage": "review", "account": account, "web": True, "prompt": config.prompt(
            "review", account=account, persona=acc["persona"], min_score=config.settings()["review"]["min_score"],
            drafts=json.dumps(view, ensure_ascii=False, indent=2), recent=_recent(all_posts, account),
            others=_others(all_posts, account), kit=_kit(account), stills=_stills(batch), scorecard=_scorecard(),
            formats=_format_guide(account, [p.get("format", "") for p in batch], examples=False))}
    cad = config.settings()["cadence"]
    def ready_count(account):
        return sum(1 for p in all_posts if p["account"] == account and p["state"] in ("pending", "approved")
                   and not video.legacy(p.get("video")))  # the old voiceless ones never go out

    # emptiest queue first, so one account never starves the others within a run's job limit
    for account, acc in sorted(config.active_accounts().items(), key=lambda kv: ready_count(kv[0])):
        ready = ready_count(account)
        if ready >= cad["queue_target"]:
            continue
        n = min(cad["write_batch"], cad["queue_target"] - ready)
        assigned = _assign(all_posts, account, n)
        counts = ", ".join(f"{assigned.count(k)} `{k}`" for k in dict.fromkeys(assigned))
        return {"stage": "write", "account": account, "web": True, "prompt": config.prompt(
            "write", account=account, handle=acc.get("handle", ""), persona=acc["persona"], n=n,
            now_vn=config.now().astimezone(config.VN).strftime("%A %d %B %Y, %H:%M"),
            signals=trends.render(trends.collect(account)), recent=_recent(all_posts, account),
            others=_others(all_posts, account), season=_season(account), kit=_kit(account), ideas=_ideas(account),
            approved=ideas.for_prompt(all_posts, account, assigned, _season(account)),
            assignment=counts or "your choice", formats=_format_guide(account, assigned, examples=True),
            performance=metrics.summary(all_posts, account))}
    return None


def next_ticket() -> dict:
    pending = sorted(jobs_dir().glob("*.job.json"))
    if pending:  # finish an open job before handing out a new one
        return json.loads(pending[0].read_text(encoding="utf-8"))["ticket"]
    job = plan()
    if job is None:
        return {"done": True, "reason": "queues full and no drafts to review"}
    job_id = f"{config.now().strftime('%Y%m%dT%H%M%S')}-{job['stage']}-{job['account']}"
    d = jobs_dir()
    (d / "system.md").write_text(config.prompt("system"), encoding="utf-8")
    prompt_file = d / f"{job_id}.prompt.md"
    prompt_file.write_text(job["prompt"], encoding="utf-8")
    ticket = {
        "done": False, "job_id": job_id, "stage": job["stage"], "account": job["account"], "web": job["web"],
        "system_file": str(d / "system.md"), "prompt_file": str(prompt_file),
        "output_file": str(d / f"{job_id}.out.json"),
        "instructions": ("Adopt system_file as your instructions and complete prompt_file. "
                         "Use web search/fetch to research and verify. "
                         f"Write ONLY a valid JSON object to output_file. Then run: meta agent submit {job_id}"),
    }
    (d / f"{job_id}.job.json").write_text(json.dumps({"ticket": ticket}, indent=2), encoding="utf-8")
    return ticket


def submit(job_id: str) -> str:
    d = jobs_dir()
    jf = d / f"{job_id}.job.json"
    if not jf.exists():
        raise SystemExit(f"no open job {job_id}")
    t = json.loads(jf.read_text(encoding="utf-8"))["ticket"]
    out = Path(t["output_file"])
    if not out.exists():
        raise SystemExit(f"output file missing: {out}")
    data = posts.parse_json(out.read_text(encoding="utf-8"))  # raises on bad output; job stays open
    if t["stage"] == "write":
        result = f"{len(posts.add_drafts(t['account'], data))} draft(s) added"
    else:
        result = ", ".join(f"{v} {k}" for k, v in posts.apply_reviews(data).items()) or "nothing changed"
    done = d / "done"
    done.mkdir(exist_ok=True)
    for f in d.glob(f"{job_id}.*"):
        f.replace(done / f.name)
    return f"{t['stage']} {t['account']}: {result}"


def abandon(job_id: str) -> None:
    for f in jobs_dir().glob(f"{job_id}.*"):
        f.unlink()
