import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from meta_engine import cli, config, facebook, films, threads
from test_pipeline import repo  # noqa: F401  (fixture)

NOW = datetime(2026, 12, 30, 4, 0, tzinfo=timezone.utc)  # 11:00 in Vietnam
KEY = "doa"


def put(at, name, data):
    p = at / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


@pytest.fixture(scope="session")
def reel(tmp_path_factory):
    out = tmp_path_factory.mktemp("reel") / "r.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=gray:s=1080x1920:r=30:d=16", "-f", "lavfi", "-i",
                    "sine=440:r=48000:d=16", "-af", "loudnorm=I=-18:TP=-3", "-ac", "2", "-ar", "48000", "-c:v", "libx264",
                    "-preset", "ultrafast", "-c:a", "aac", str(out)], check=True)
    return out


@pytest.fixture
def film(repo, reel, monkeypatch):  # noqa: F811
    """One finished review that may go out, and the Page of account A connected."""
    at = repo / "ReviewPhim"
    monkeypatch.setitem(config.settings(), "facebook", {"enabled": True, "post_at": "12:00", "films": str(at)})
    monkeypatch.setattr(config, "now", lambda: NOW)
    (repo / ".env").write_text("FB_A_PAGE_ID=1\nFB_A_PAGE_TOKEN=pageA\n")
    (at / "films").mkdir(parents=True)
    (at / "films/doa.mp4").write_bytes(b"film")
    put(at, "rights/doa.json", {"title": "D.O.A.", "year": 1949, "director": "Rudolph Maté", "us": "Free.", "us_sources": ["x"],
        "vietnam": "Free.", "underlying": "none", "copy": "plain", "source": "x", "checked": "2026-12-29",
        "sha1": films._hash(at / "films/doa.mp4", "sha1"), "approved_for": "posting"})
    s = put(at, "scripts/doa.json", {"account": "A", "title": "Báo án", "caption": "D.O.A. (1949), Rudolph Maté",
            "lines": [{"text": "a", "kind": "plot"}, {"text": "b", "kind": "joke"}]})
    put(at, "reviews/doa.json", {"script": films._hash(s), "verdict": "pass"})
    put(at, "work/doa/voice.json", [{"cer": 0.0}, {"cer": 0.1}])
    (at / "out").mkdir()
    shutil.copy(reel, at / "out/doa.mp4")
    return at


class Page:
    def __init__(self):
        self.started, self.finished, self.state, self.lost = 0, [], {}, False

    def __call__(self, url, data=None, api=""):
        if not data:
            return {"status": self.state}
        if data["upload_phase"] == "start":
            self.started += 1
            return {"video_id": f"v{self.started}"}
        self.finished.append(data)
        self.state = {"publishing_phase": {"publish_status": "scheduled"}}
        if self.lost:
            raise SystemExit("Facebook API network error: timed out")
        return {"success": True}


@pytest.fixture
def fb(film, monkeypatch):
    p = Page()
    monkeypatch.setattr(threads, "_call", p)
    monkeypatch.setattr(facebook, "_send_file", lambda url, tok, path: None)
    return p


def test_goes_out_once_at_the_next_noon(fb):
    films.post(KEY)
    d = fb.finished[0]
    assert d["video_state"] == "SCHEDULED" and d["scheduled_publish_time"] == int((NOW + timedelta(hours=1)).timestamp())
    films.post(KEY)
    assert fb.started == 1 and len(fb.finished) == 1


def test_one_a_day_per_page(fb):
    films.post(KEY)
    assert films.next_time("A", films.sent()).day == 31 and films.next_time("B", films.sent()).day == 30


def test_a_lost_answer_never_posts_twice(fb):
    fb.lost = True
    with pytest.raises(SystemExit):
        films.post(KEY)
    films.post(KEY)
    assert fb.started == 1 and len(fb.finished) == 1 and films.sent()[KEY]["state"] == "sent"


def test_switched_off_sends_nothing(fb):
    config.settings()["facebook"]["enabled"] = False
    with pytest.raises(SystemExit, match="switched off"):
        films.post(KEY)
    assert fb.started == 0


def test_the_cloud_publisher_never_posts_there():
    from pathlib import Path
    root = Path(__file__).parents[1]
    assert "FB_" not in (root / ".github/workflows/publish.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize("name, change, why", [
    ("rights/doa.json", {"approved_for": "private pilot only"}, "owner has not approved"),
    ("rights/doa.json", {"vietnam": "Protected until 2044"}, "not recorded as free"),
    ("rights/doa.json", {"underlying": ""}, "lacks underlying"),
    ("rights/doa.json", {"sha1": "0"}, "not the copy"),
    ("reviews/doa.json", {"script": "older"}, "not passed the review"),
    ("reviews/doa.json", {"verdict": "reject"}, "not passed the review"),
    ("scripts/doa.json", {"lines": [{"kind": "plot"}, {"kind": "plot"}]}, "our own comment"),
    ("scripts/doa.json", {"caption": "Phim hay lắm"}, "does not name the film's title, year, director"),
    ("scripts/doa.json", {"account": "C"}, "which Page"),
])
def test_each_rule_stops_it(fb, film, name, change, why, capsys):
    p = film / name
    p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), **change}), encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main(["film", "check", KEY])
    assert why in capsys.readouterr().out
    with pytest.raises(SystemExit):
        films.post(KEY)
    assert fb.started == 0


def drawn(film, shots=({"t": "cinema"},), **record):
    """The same review as one with our own drawings only: no film file, no rights."""
    (film / "films/doa.mp4").unlink()
    put(film, "rights/doa.json", {"title": "D.O.A.", "year": 1949, "director": "Rudolph Maté", "drawn": True, "facts": {"x": "source"},
        "good_until": "2026-12-31", "checked": "2026-12-29", "approved_for": "posting", **record})
    s = json.loads((film / "scripts/doa.json").read_text(encoding="utf-8"))
    p = put(film, "scripts/doa.json", {**s, "lines": [{**x, "shots": list(shots)} for x in s["lines"]]})
    put(film, "reviews/doa.json", {"script": films._hash(p), "verdict": "pass"})
    os.utime(p, (1, 1))
    return films.problems(KEY)


def test_a_drawn_review_needs_no_rights_to_the_film(film):
    assert drawn(film) == []


@pytest.mark.parametrize("shots, record, why", [
    (({"t": "cinema"}, {"t": 12.5}), {}, "nothing of the film"),
    ((), {}, "nothing of the film"),
    (({"t": "cinema"},), {"good_until": "2026-12-29"}, "only good until"),
    (({"t": "cinema"},), {"facts": {}}, "lacks facts"),
    (({"t": "cinema"},), {"approved_for": "private pilot only"}, "owner has not approved"),
    (({"t": "cinema"},), {"drawn": "yes"}, "lacks us"),
])
def test_what_stops_a_drawn_review(film, shots, record, why):
    assert why in " ".join(drawn(film, shots, **record))


def test_a_bad_voice_or_an_old_video_stops_it(film):
    put(film, "work/doa/voice.json", [{"cer": 0.0}, {"cer": 0.6, "heard": "hả"}])
    os.utime(film / "out/doa.mp4", (1, 1))
    bad = " ".join(films.problems(KEY))
    assert "garbled voice: line 1" in bad and "changed after the video" in bad


def test_a_licensed_film_names_the_licence_address_in_its_caption(film):
    r = json.loads((film / "rights/doa.json").read_text())
    put(film, "rights/doa.json", {**r, "licence": "CC BY 4.0", "licence_url": "https://creativecommons.org/licenses/by/4.0/"})
    assert any("licence address creativecommons.org/licenses/by/4.0" in b for b in films.problems("doa"))
    s = json.loads((film / "scripts/doa.json").read_text())
    p = put(film, "scripts/doa.json", {**s, "caption": s["caption"] + ". CC BY 4.0: creativecommons.org/licenses/by/4.0"})
    put(film, "reviews/doa.json", {"script": films._hash(p), "verdict": "pass"})
    assert not any("licence" in b or "link" in b for b in films.problems("doa"))
