"""Ideas a person said yes to (data/ideas.jsonl): the engine's copy of the team's idea board.

People decide on the board. The daily run reads only this copy, so it never depends on the board being reachable.
`meta ideas <export.csv>` replaces the copy with the rows of that export marked Yes. An idea is used once a post
that was not rejected carries its `idea_id`; after two rejected posts it is not tried again.

This repo is public: only the columns in COLUMNS are copied. Who chose an idea, whom it is for and any notes stay out.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from . import config

ENGINE = "Threads"
COLUMNS = {"id": "ID", "format": "Format", "season": "Season", "idea": "Idea", "first_line": "Better title or first line"}


def _path() -> Path:
    return config.data_dir() / "ideas.jsonl"


def load() -> list[dict]:
    p = _path()
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def import_csv(path: Path) -> tuple[int, list[str]]:
    """Replace the copy with this export's approved rows. Returns how many were kept, and why others were not."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    top = next((i for i, r in enumerate(rows) if "ID" in r and "Decision" in r), None)  # a note sits above the header
    if top is None:
        raise ValueError(f"{path}: no header row with ID and Decision; export the ideas as CSV")
    missing = [c for c in (*COLUMNS.values(), "Engine", "Account") if c not in rows[top]]
    if missing:
        raise ValueError(f"{path}: missing column(s) {', '.join(missing)}")
    accounts = {acc["handle"]: (key, acc) for key, acc in config.settings()["accounts"].items() if acc.get("handle")}
    kept, problems = {}, []
    for cells in rows[top + 1:]:
        r = {k: v.strip() for k, v in zip(rows[top], cells)}
        if r.get("Engine") != ENGINE or r.get("Decision") != "Yes":
            continue
        idea = {k: r.get(c, "") for k, c in COLUMNS.items()}
        key, acc = accounts.get(r["Account"].lstrip("@"), (None, {}))
        formats = acc.get("formats") or {}
        live = [f for f, v in formats.items() if v.get("share")]
        if idea["format"] in formats and idea["format"] not in live and len(live) == 1:
            idea["format"] = live[0]  # its format is switched off: the idea is still good, tell it in the one that is on
        if not idea["id"] or not idea["idea"] or idea["id"] in kept:
            problems.append(f"{idea['id'] or '(no id)'}: needs its own ID and an idea")
        elif not key or idea["format"] not in live:
            problems.append(f"{idea['id']}: no format {idea['format']!r} on account {r['Account']!r}")
        else:
            kept[idea["id"]] = {**idea, "account": key}
    _path().write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in kept.values()), encoding="utf-8")
    return len(kept), problems


def used(all_posts: list[dict]) -> dict[str, str]:
    """{idea id: the post made from it, or "rejected twice"}."""
    tries = [(p["idea_id"], p) for p in all_posts if p.get("idea_id")]
    lost = [i for i, p in tries if p["state"] == "rejected"]
    return {**{i: "rejected twice" for i in lost if lost.count(i) > 1},
            **{i: p["id"] for i, p in tries if p["state"] != "rejected"}}


def waiting(all_posts: list[dict], account: str) -> list[dict]:
    done = used(all_posts)
    return [x for x in load() if x["account"] == account and x["id"] not in done]


def for_prompt(all_posts: list[dict], account: str, formats: list[str], season: str) -> str:
    """The chosen ideas for these formats; one marked with a season shows only while that season is on."""
    now = [x for x in waiting(all_posts, account) if x["format"] in formats and x["season"] in season]
    return "\n".join(f"- [{x['id']}] `{x['format']}` {x['idea']}"
                     + (f" | first line a person wrote: {x['first_line']}" if x["first_line"] else "")
                     for x in now[:20]) or "(none waiting for these formats: use the idea bank and your own)"
