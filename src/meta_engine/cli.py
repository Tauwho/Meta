"""`meta` command line."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv

from . import agent, card, config, facebook, films, ideas, instagram, media, metrics, posts, quality, story, story_make, threads, trends, video


def cmd_agent(a):
    if a.action == "next":
        print(json.dumps(agent.next_ticket(), ensure_ascii=False, indent=2))
    elif not a.job_id:
        sys.exit("job_id required")
    elif a.action == "submit":
        print(agent.submit(a.job_id))
    else:
        agent.abandon(a.job_id)
        print(f"abandoned {a.job_id}")


def _media_line(p):
    if p.get("video"):
        v = p["video"]
        state = ("OLD VOICELESS FORMAT, will not go out" if video.legacy(v) else "checked and hosted" if posts.can_go_out(p)
                 else "not rendered yet" if not p.get("refused") else "refused: " + "; ".join((p.get("quality") or {}).get("problems", [])))
        return (f"video {video.seconds(v):.0f}s ({state}): "
                + " | ".join(video.words(v).splitlines()))
    return f"card: {p.get('card') or '-'}"


def cmd_queue(a):
    for p in posts.load():
        if p["state"] in ("pending", "approved", "draft"):
            score = p.get("review", {}).get("score", "-")
            print(f"\n[{p['state']}] {p['id']}  ({p['account']}, {p.get('format') or 'old style'}, score {score}, "
                  f"{p['category']})\n{p['text']}\n  {_media_line(p)}\n  ↳ reply: {p['reply'] or '-'}\n  sources: {' '.join(p['sources'])}")


def _set_state(ids, frm, to):
    all_posts = posts.load()
    targets = [p for p in all_posts if p["state"] == frm] if ids == ["all"] else [posts.find(all_posts, i) for i in ids]
    for p in targets:
        if p["state"] != frm:
            sys.exit(f"{p['id']} is {p['state']}, not {frm}")
        p["state"] = to
    posts.save(all_posts)
    print(f"{len(targets)} post(s) -> {to}")


def cmd_approve(a):
    _set_state(a.ids, "pending", "approved")


def cmd_reject(a):
    all_posts = posts.load()
    targets = [posts.find(all_posts, i) for i in a.ids]
    if gone := [p["id"] for p in targets if p["state"] in ("published", "deleted")]:
        sys.exit(f"already public or deleted: {', '.join(gone)}; nothing changed (take a public post down with `meta delete`)")
    for p in targets:
        p["state"] = "rejected"
        posts.record(p["id"], state="rejected")  # events win over posts.jsonl: an earlier failed try left "approved" there
    posts.save(all_posts)
    print(f"{len(a.ids)} post(s) -> rejected")


def cmd_ideas(a):
    """With a folder or a file: take over the team's checked scripts or the board's approved ideas. Always: list them, and the post that used each."""
    if a.csv:
        try:
            n, problems = (ideas.import_team if a.csv.is_dir() else ideas.import_csv)(a.csv)
        except (OSError, ValueError) as e:
            sys.exit(str(e))
        print(f"{n} approved idea(s) imported")
        for p in problems:
            print(f"  skipped {p}", file=sys.stderr)
    done = ideas.used(posts.load())
    for x in ideas.load():
        print(f"{x['id']} [{x['account']} {x['format']}] {x['idea']} -> {done.get(x['id'], 'waiting')}")


def cmd_scores(a):
    """The AI reviewer's scorecards as CSV, next to its old 1-10 score, to compare with what people gave."""
    since = config.now() - timedelta(days=a.days)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["post", "format", "idea by", *posts.CARD, "total", "card says", "rank", "old score", "topic"])
    for p in posts.load():
        r = p.get("review") or {}
        if r.get("card") and posts._ts(p, "created") > since:
            out.writerow([p["id"], p.get("format", ""), p.get("idea_by", ""), *r["card"].values(), r["card_total"],
                          "Pass" if r["card_ok"] else "Fix", r.get("rank", ""), r["score"], p["topic"]])


def _location(account):
    """The account's home location id, or "" (not set, not approved yet, or lookup failed)."""
    name = config.settings()["accounts"][account].get("location")
    try:
        return threads.location_id(account, name) if name else ""
    except SystemExit:
        return ""


def _card_url(account, p):
    """Public URL of the post's text card, rendering and hosting it first if needed (local machine only)."""
    if not p.get("image_url"):
        p["image_url"] = media.host(_render(account, p, media.repo() / account / f"{p['id']}.png"))
    return p["image_url"]


def _render(account, p, out):
    return card.render(p["card"], config.settings()["accounts"][account].get("handle", ""), out, seed=p["id"])


def cmd_preview(a):
    """Render the videos and cards of drafts and queued posts to a local folder. Nothing is hosted or changed."""
    out = Path(a.out)
    for p in posts.load():
        if p["state"] not in ("draft", "pending", "approved") or (a.ids and p["id"] not in a.ids):
            continue
        if p.get("video") and video.legacy(p["video"]):
            print(f"{p['id']}: old voiceless format, not rendered")
        elif p.get("video"):
            print(video.sheet(p["video"], p["account"], out / f"{p['id']}.png"))
            if not a.stills:
                bad, r = quality.make(p["video"], p["account"], out / f"{p['id']}.mp4")
                print(f"{out / (p['id'] + '.mp4')}: " + ("; ".join(bad) or f"passed, {r['seconds']}s, {r['lufs']} LUFS"))
        elif p.get("card"):
            print(_render(p["account"], p, out / f"{p['id']}.png"))


def cmd_cards(a):
    """Render and host the card or video of every queued post now: the cloud publisher has no fonts, ffmpeg or media/."""
    all_posts = posts.load()
    n, refused, later = 0, [], []
    until = time.time() + 60 * story_make.settings()["minutes"]  # stories take half an hour or more each; the next engine needs the laptop too
    if any(p.get("video") and not posts.can_go_out(p) and p["state"] in ("approved", "pending") for p in all_posts):
        media.prune()
    for p in posts.render_order(all_posts):
        if p.get("video") and not posts.can_go_out(p):
            if story.is_story(p["video"]) and not story_make.fits(p["video"], p["account"], until):
                later.append(p["id"])
                continue
            out = media.repo() / p["account"] / f"{p['id']}.mp4"
            if video.legacy(p["video"]):
                bad, report = ["old voiceless format"], {}
            else:
                try:
                    bad, report = quality.make(p["video"], p["account"], out, until)
                except story_make.NoTime:
                    later.append(p["id"])
                    continue
            p["quality"] = quality.stamp(bad, report)
            if bad:
                out.unlink(missing_ok=True)
                state = posts.refuse_video(p, bad)
                refused.append(f"{p['id']} -> {state}: " + "; ".join(bad))
                posts.save(all_posts)
                continue
            p["video_url"] = media.host(out)
        elif p.get("card") and not p.get("image_url"):
            _card_url(p["account"], p)
        else:
            continue
        n += 1
        posts.save(all_posts)
    print(f"{n} card(s) and video(s) hosted")
    if later:
        print(f"out of time (stories.minutes), left for the next run: {', '.join(later)}")
    if refused:  # drafts go back through `meta agent next`; the exit code makes sure somebody notices
        sys.exit("refused:\n" + "\n".join(refused))


def _already_live(account, text):
    """Media id of a recent live post with exactly this text, or None (guards against lost publish state)."""
    norm = " ".join(text.split())
    return next((t["id"] for t in threads.recent_posts(account)
                 if " ".join((t.get("text") or "").split()) == norm), None)


def cmd_publish(a):
    all_posts = posts.load()
    posts.expire_stale(all_posts)
    at = config.now()
    ai_label = config.settings()["publish"].get("ai_label", False)
    failed = []
    for account in config.active_accounts():
        p = posts.due(all_posts, account, at, ignore_gap=a.now, gap_minutes=a.min_gap)
        if not p:
            print(f"{account}: nothing due (window, gap or empty queue)")
            continue
        if a.dry_run:
            print(f"{account}: would publish {p['id']}" + (f" with card: {p['card']!r}" if p.get("card") else "")
                  + (f" with video: {p['video_url']}" if p.get("video") else "")
                  + f"\n{p['text']}")
            continue
        try:  # one account failing (no token, API error) must not stop the others
            live = _already_live(account, p["text"])
            if live:  # published earlier but its record was lost: record it, never post twice
                p["media_id"] = live
            else:
                image_url = _card_url(account, p) if p.get("card") and not p.get("video") else None
                # news without a card: show the article's preview so scrollers see who/what it is about
                link = (p["sources"][0] if p.get("kind") == "news" and not image_url and not p.get("poll")
                        and not p.get("quote_post_id") and p.get("sources") else None)
                p["media_id"] = threads.publish_text(account, p["text"], image_url=image_url, link=link,
                                                     topic_tag=p.get("topic_tag", ""), poll=p.get("poll"),
                                                     quote_post_id=p.get("quote_post_id", ""),
                                                     location_id=_location(account), ai_label=ai_label,
                                                     video_url=p.get("video_url"))
        except SystemExit as e:
            print(f"{account}: publish failed: {e}", file=sys.stderr)
            # a post the API keeps refusing must not block the account's queue every hour;
            # Meta/network hiccups say nothing about the post: no strike, no failed run, the next run retries.
            # An app/account block or bad token fails the run (so GitHub emails) but never strikes the post.
            if not threads.is_transient(e):
                failed.append(account)
                if not threads.is_account_level(e):
                    p["publish_errors"] = p.get("publish_errors", 0) + 1
            p["last_error"] = str(e)
            if p.get("publish_errors", 0) >= 2:
                p["state"] = "rejected"
                p["review"] = {**p.get("review", {}), "reason": f"publish failed twice: {e}"}
            posts.record(p["id"], **{k: p[k] for k in ("publish_errors", "last_error", "state", "review") if k in p})
            posts.save(all_posts)
            continue
        p["state"], p["published_at"] = "published", posts.iso(at)
        # recorded before the reply so a reply failure never re-posts the main text
        posts.record(p["id"], state="published", published_at=p["published_at"], media_id=p["media_id"],
                     image_url=p.get("image_url", ""))
        posts.save(all_posts)
        if p["reply"] and not live:
            try:
                p["reply_id"] = threads.publish_text(account, p["reply"], reply_to=p["media_id"],
                                                     ai_label=ai_label)
                posts.record(p["id"], reply_id=p["reply_id"])
            except SystemExit as e:
                print(f"{account}: reply failed: {e}", file=sys.stderr)
        try:
            p["permalink"] = threads.permalink(account, p["media_id"])
            posts.record(p["id"], permalink=p["permalink"])
        except SystemExit:
            p["permalink"] = ""
        print(f"{account}: published {p['id']} {p['permalink']}" + (" (was already live)" if live else ""))
    # after Threads, and never able to hold it up: does nothing until an account has an Instagram token
    for account in config.active_accounts():
        if not instagram.crosspost(all_posts, account, dry_run=a.dry_run):
            failed.append(f"{account} (Instagram)")
    posts.save(all_posts)
    if failed:  # non-zero exit makes the cloud run fail, so GitHub emails the owner
        sys.exit(f"publish failed for: {', '.join(failed)}")


def cmd_delete(a):
    """Delete published posts (and their source reply) from Threads; keeps the record as state 'deleted'."""
    all_posts = posts.load()
    for pid in a.ids:
        p = posts.find(all_posts, pid)
        if p["state"] != "published":
            sys.exit(f"{pid} is {p['state']}, not published")
        if p.get("reply_id"):
            threads.delete(p["account"], p["reply_id"])
        threads.delete(p["account"], p["media_id"])
        p["state"], p["deleted_at"] = "deleted", posts.iso(config.now())
        posts.record(pid, state="deleted", deleted_at=p["deleted_at"])  # else its "published" event wins and Instagram may still get it
        posts.save(all_posts)
        print(f"deleted {pid} {p.get('permalink', '')}")
        if p.get("ig_done"):
            print("  still up on Instagram: delete it there by hand")


CLEARABLE = ("video_url", "poll", "card", "topic_tag", "quote_post_id")


def cmd_clear(a):
    """Drop optional features from a queued post (e.g. a poll the API rejects) and reset its error count."""
    all_posts = posts.load()
    p = posts.find(all_posts, a.id)
    if p["state"] not in ("approved", "pending", "draft"):
        sys.exit(f"{a.id} is {p['state']}; only queued posts can be changed")
    for f in a.fields:
        p[f] = [] if f == "poll" else ""
    p.pop("publish_errors", None)
    p.pop("last_error", None)
    # events win over posts.jsonl for good, so a cleared file link stays out of them: `meta cards` writes a new one
    posts.record(a.id, **{f: p[f] for f in a.fields if f not in ("video_url", "image_url")}, publish_errors=0, last_error="")
    posts.save(all_posts)
    print(f"{a.id}: cleared {', '.join(a.fields)}")


def cmd_film(a):
    if a.action == "list":
        return films.listing()
    if not a.key:
        sys.exit("which film?")
    if a.action == "post":
        return films.post(a.key)
    bad = films.problems(a.key)
    print(f"{a.key}: " + ("ready to go out" if not bad else "not ready\n- " + "\n- ".join(bad)))
    if bad:
        sys.exit(1)


def cmd_push_secrets(a):
    """Copy the Threads tokens from .env into this repo's GitHub Actions secrets (via stdin, never argv)."""
    from dotenv import dotenv_values
    import subprocess
    env = dotenv_values(config.root() / ".env")
    names = [f"THREADS_{s}_{k}" for s in ("A", "B") for k in ("TOKEN", "USER_ID")]
    names += [f"IG_{s}_{k}" for s in ("A", "B") if instagram.account(s) for k in ("TOKEN", "USER_ID")]
    for n in names:
        if not env.get(n):
            sys.exit(f"{n} missing in .env")
        subprocess.run(["gh", "secret", "set", n], input=env[n], text=True, check=True, cwd=config.root(),
                       stdout=subprocess.DEVNULL)
    print(f"pushed {len(names)} secrets to GitHub")


def cmd_keepalive(a):
    """Refresh each token at most once every 6 days and copy them to GitHub, so the cloud never expires."""
    from dotenv import dotenv_values
    env, today = dotenv_values(config.root() / ".env"), config.now().date()
    stale = [s for s in config.active_accounts()
             if not env.get(f"THREADS_{s}_REFRESHED")
             or (today - date.fromisoformat(env[f"THREADS_{s}_REFRESHED"])).days >= 6]
    for s in stale:
        threads.refresh(s)
    for s in config.active_accounts():  # same rule for Instagram, once an account has a token
        last = env.get(f"IG_{s}_REFRESHED")
        if instagram.renewable(s) and (not last or (today - date.fromisoformat(last)).days >= 6):
            instagram.refresh(s)
            stale.append(s)
    if stale:
        cmd_push_secrets(a)
    else:
        print("tokens refreshed within 6 days; nothing to do")


def cmd_track(a):
    """Read each recent post's numbers and the follower counts. One failing post never loses the rest."""
    all_posts = posts.load()
    cutoff = config.now() - timedelta(days=config.settings()["track"]["days"])
    n, errors = 0, []
    blocked = set()  # accounts with a dead token: do not hammer the API once per post
    for p in all_posts:
        if p["state"] != "published" or p["account"] in blocked or posts._ts(p, "published_at") <= cutoff:
            continue
        try:
            metrics.record(p, threads.insights(p["account"], p["media_id"]))
            n += 1
        except SystemExit as e:
            errors.append(f"{p['id']}: {e}")
            if threads.is_account_level(e):
                blocked.add(p["account"])
    reels, closed = 0, set()  # Instagram never holds up the Threads numbers
    for p in all_posts:
        slot = p["account"]
        if p["state"] != "published" or not p.get("ig_media_id") or slot in closed or not instagram.account(slot) \
                or posts._ts(p, "published_at") <= cutoff:
            continue
        try:
            metrics.record_reel(p, instagram.insights(slot, p["ig_media_id"]))
            reels += 1
        except instagram.NoPermission as e:
            print(f"note: no Instagram watch time or skip rate: {e}", file=sys.stderr)
            closed.add(slot)
        except SystemExit as e:
            errors.append(f"{p['id']} on Instagram: {e}")
    posts.save(all_posts)
    for account in config.active_accounts():
        if account in blocked:
            continue
        try:
            count = threads.followers(account)
            metrics.record_followers(account, count)
            print(f"{account}: {count} follower(s)")
        except (SystemExit, KeyError, IndexError) as e:
            errors.append(f"{account} followers: {e}")
    print(f"insights updated for {n} post(s) and {reels} Reel(s)")
    for e in errors:
        print(f"warning: {e}", file=sys.stderr)
    if blocked or (errors and not n):
        sys.exit("track failed for: " + (", ".join(sorted(blocked)) or "every post"))


def cmd_replies(a):
    """List replies from other people that still wait for an answer. The owner answers by hand in the app;
    nothing is posted, stored or logged (names and texts are other people's, and this repo is public)."""
    cutoff = config.now() - timedelta(days=a.days)
    waiting = 0
    for p in posts.load():
        if p["state"] != "published" or posts._ts(p, "published_at") <= cutoff:
            continue
        if a.slot and p["account"] != a.slot:
            continue
        if p.get("insights") and not metrics.replies_from_others(p, p["insights"]) and not a.all:
            continue
        try:
            found = threads.unanswered(p["account"], p["media_id"])
        except SystemExit as e:
            print(f"warning: {p['id']}: {e}", file=sys.stderr)
            continue
        if found:
            print(f"\n[{p['account']}] {' '.join(p['text'].split())[:80]}\n  {p.get('permalink', '')}")
        for r in found:
            waiting += 1
            print(f"  - @{r.get('username', '?')}: {' '.join((r.get('text') or '(no text)').split())[:200]}")
    print(f"\n{waiting} reply(ies) waiting for you")


def cmd_status(a):
    all_posts = posts.load()
    for account in config.settings()["accounts"]:
        mine = [p for p in all_posts if p["account"] == account]
        counts = {s: sum(1 for p in mine if p["state"] == s) for s in posts.STATES}
        print(f"{account}: " + (", ".join(f"{k} {v}" for k, v in counts.items() if v) or "empty"))


def cmd_trends(a):
    print(trends.render(trends.collect(a.slot)))


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # Vietnamese text on a cp1252 Windows console
    load_dotenv(config.root() / ".env")
    p = argparse.ArgumentParser(prog="meta", description="Threads content engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("auth", threads.auth), ("whoami", threads.whoami), ("refresh", threads.refresh),
                     ("recent", threads.recent), ("ig-auth", instagram.auth), ("ig-refresh", instagram.refresh),
                     ("fb-auth", facebook.auth)):
        s = sub.add_parser(name, help=f"account connection: {name}")
        s.add_argument("slot", type=str.upper, choices=["A", "B"])
        s.set_defaults(fn=lambda a, fn=fn: fn(a.slot))
    sub.add_parser("fb-check", help="which Facebook Page each stored token belongs to (read only)").set_defaults(
        fn=lambda a: facebook.check())
    ag = sub.add_parser("agent", help="job protocol for a Claude Code session acting as the model")
    ag.add_argument("action", choices=["next", "submit", "abandon"])
    ag.add_argument("job_id", nargs="?")
    ag.set_defaults(fn=cmd_agent)
    sub.add_parser("queue", help="show drafts, pending and approved posts").set_defaults(fn=cmd_queue)
    ap = sub.add_parser("approve", help="approve pending posts (ids or 'all')")
    ap.add_argument("ids", nargs="+")
    ap.set_defaults(fn=cmd_approve)
    rj = sub.add_parser("reject", help="reject posts by id")
    rj.add_argument("ids", nargs="+")
    rj.set_defaults(fn=cmd_reject)
    im = sub.add_parser("ideas", help="list the ideas people approved; with a folder of team scripts or a CSV export of the board, take them over first")
    im.add_argument("csv", nargs="?", type=Path)
    im.set_defaults(fn=cmd_ideas)
    sc = sub.add_parser("scores", help="the AI reviewer's scorecards as CSV")
    sc.add_argument("--days", type=int, default=7)
    sc.set_defaults(fn=cmd_scores)
    pb = sub.add_parser("publish", help="publish at most one due post per active account")
    pb.add_argument("--dry-run", action="store_true")
    pb.add_argument("--now", action="store_true", help="skip the min-gap check (window still applies)")
    pb.add_argument("--min-gap", type=int, help="override cadence.min_gap_minutes (cloud cron uses 50)")
    pb.set_defaults(fn=cmd_publish)
    dl = sub.add_parser("delete", help="permanently delete published posts (and their reply) from Threads")
    dl.add_argument("ids", nargs="+")
    dl.set_defaults(fn=cmd_delete)
    cl = sub.add_parser("clear", help="drop optional features from a queued post: poll, card, topic_tag, quote_post_id")
    cl.add_argument("id")
    cl.add_argument("fields", nargs="+", choices=CLEARABLE)
    cl.set_defaults(fn=cmd_clear)
    sub.add_parser("track", help="pull insights for recent posts").set_defaults(fn=cmd_track)
    rp = sub.add_parser("replies", help="list other people's replies you have not answered yet (read only)")
    rp.add_argument("slot", type=str.upper, choices=["A", "B"], nargs="?")
    rp.add_argument("--days", type=int, default=7)
    rp.add_argument("--all", action="store_true", help="also ask the API about posts whose last count shows no replies")
    rp.set_defaults(fn=cmd_replies)
    pv = sub.add_parser("preview", help="render videos and cards of drafts and queued posts to a local folder (nothing is hosted)")
    pv.add_argument("ids", nargs="*")
    pv.add_argument("--out", default="preview")
    pv.add_argument("--stills", action="store_true", help="only a sheet of stills per video: seconds, not minutes")
    pv.set_defaults(fn=cmd_preview)
    fl = sub.add_parser("film", help="Facebook film reviews: list them, check one, or send it to its Page")
    fl.add_argument("action", choices=["list", "check", "post"])
    fl.add_argument("key", nargs="?")
    fl.set_defaults(fn=cmd_film)
    sub.add_parser("push-secrets", help="copy Threads tokens from .env to GitHub Actions secrets").set_defaults(fn=cmd_push_secrets)
    sub.add_parser("keepalive", help="refresh tokens older than 6 days, then push-secrets").set_defaults(fn=cmd_keepalive)
    sub.add_parser("cards", help="render and host cards and videos for every queued post (before the cloud publisher)").set_defaults(fn=cmd_cards)
    sub.add_parser("status", help="post counts by state").set_defaults(fn=cmd_status)
    tr = sub.add_parser("trends", help="print today's trend signals for an account")
    tr.add_argument("slot", type=str.upper, choices=["A", "B"], nargs="?", default="A")
    tr.set_defaults(fn=cmd_trends)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
