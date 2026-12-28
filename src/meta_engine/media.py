"""Public media hosting: card PNGs and MP4s go to the public Tauwho/meta-media repo (cloned at ./media),
because the Threads API only accepts media by public URL."""

from __future__ import annotations

import subprocess
import time
import urllib.request
from pathlib import Path

from . import config

RAW = "https://raw.githubusercontent.com/Tauwho/meta-media/main/"
# Videos: jsDelivr sends video/mp4 (raw sends octet-stream). Always by commit: it caches `@main` for hours, so a new
# file would 404, and a commit URL keeps working after prune() removes the file from main.
CDN = "https://cdn.jsdelivr.net/gh/Tauwho/meta-media@{sha}/"
KEEP_VIDEO_DAYS = 3  # jsDelivr refuses a repo version over 150 MB


def repo() -> Path:
    d = config.root() / "media"
    if not (d / ".git").exists():
        raise SystemExit("media/ is not a clone of Tauwho/meta-media; run: git clone https://github.com/Tauwho/meta-media.git media")
    return d


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(repo()), *args], check=True, capture_output=True, text=True).stdout.strip()


def prune() -> int:
    """Take old videos off main (their commit URLs still serve); the caller's next push carries the removal."""
    old = [f for f in repo().glob("*/*.mp4") if time.time() - f.stat().st_mtime > KEEP_VIDEO_DAYS * 86400]
    old = [f.relative_to(repo()).as_posix() for f in old]
    if old:
        _git("rm", "-q", "--ignore-unmatch", "--", *old)
        if _git("diff", "--cached", "--name-only"):
            _git("commit", "-q", "-m", f"remove {len(old)} old video(s)")
    return len(old)


def host(png: Path) -> str:
    """Commit + push one PNG or MP4 that already sits inside media/, return its public URL once it serves."""
    rel = png.relative_to(repo()).as_posix()
    _git("pull", "-q", "--ff-only")
    _git("add", rel)
    # A retry after a failed push finds the card already committed: nothing staged, only push.
    if subprocess.run(["git", "-C", str(repo()), "diff", "--cached", "--quiet", "--", rel]).returncode:
        _git("commit", "-q", "-m", f"card {rel}")
    _git("push", "-q")
    url = (CDN.format(sha=_git("rev-parse", "HEAD")) if rel.endswith(".mp4") else RAW) + rel
    for _ in range(12):  # raw.githubusercontent.com can lag a few seconds after a push
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15) as r:
                if r.status == 200:
                    return url
        except Exception:
            pass
        time.sleep(5)
    raise SystemExit(f"media not reachable after push: {url}")
