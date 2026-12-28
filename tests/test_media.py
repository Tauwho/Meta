import os
import subprocess
from contextlib import nullcontext
from types import SimpleNamespace

from meta_engine import media


def test_host_retry_pushes_card_already_committed(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.run(["git", *map(str, args)], check=True, capture_output=True, text=True).stdout

    remote, clone = tmp_path / "remote.git", tmp_path / "media"
    git("init", "-q", "--bare", "-b", "main", remote)
    git("clone", "-q", remote, clone)
    git("-C", clone, "config", "user.name", "t")
    git("-C", clone, "config", "user.email", "t@example.com")
    git("-C", clone, "checkout", "-q", "-B", "main")
    git("-C", clone, "commit", "-q", "--allow-empty", "-m", "init")
    git("-C", clone, "push", "-q", "-u", "origin", "main")
    png = clone / "A" / "x.png"
    png.parent.mkdir()
    png.write_bytes(b"png")
    git("-C", clone, "add", "A/x.png")
    git("-C", clone, "commit", "-q", "-m", "card A/x.png")  # the earlier run's push failed here
    monkeypatch.setattr(media, "repo", lambda: clone)
    monkeypatch.setattr(media.urllib.request, "urlopen", lambda *a, **k: nullcontext(SimpleNamespace(status=200)))

    assert media.host(png) == media.RAW + "A/x.png"
    assert "card A/x.png" in git("-C", remote, "log", "--oneline", "main")

    png.write_bytes(b"png2")  # a normal, changed card still gets committed
    media.host(png)
    assert git("-C", remote, "show", "main:A/x.png") == "png2"

    mp4 = clone / "A" / "v.mp4"  # videos are linked by commit, so the link outlives the clean-up
    mp4.write_bytes(b"mp4")
    url = media.host(mp4)
    sha = url.split("@")[1].split("/")[0]
    assert git("-C", remote, "show", f"{sha}:A/v.mp4") == "mp4"
    os.utime(mp4, (0, 0))
    assert media.prune() == 1 and not mp4.exists() and png.exists()
