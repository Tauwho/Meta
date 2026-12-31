import json

from meta_engine import ideas


def test_an_idea_for_a_switched_off_format_goes_to_the_one_that_is_on(tmp_path, monkeypatch):
    # the board still names the 2D formats that were switched off on 2026-12-30
    monkeypatch.setattr(ideas.config, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(ideas.config, "settings", lambda: {"accounts": {"A": {"handle": "goycoon", "formats": {
        "chuyennha": {"share": 1}, "noithiet": {"share": 0}}}}})
    board = tmp_path / "board.csv"
    board.write_text("ID,Engine,Account,Format,Season,Idea,Decision,Better title or first line\n"
                     "TH-A19,Threads,@goycoon,noithiet,,ngoại nói hơi cay thôi,Yes,\n"
                     "TH-A20,Threads,@goycoon,unknown,,x,Yes,\n", encoding="utf-8")
    kept, problems = ideas.import_csv(board)
    assert kept == 1 and ideas.load()[0]["format"] == "chuyennha" and "unknown" in problems[0]


def test_a_team_script_needs_somebody_elses_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(ideas.config, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(ideas.config, "settings", lambda: {"accounts": {"A": {"handle": "goycoon", "formats": {"chuyennha": {"share": 1}}}}})
    team = tmp_path / "team"
    team.mkdir()
    base = {"engine": "Threads", "account": "@goycoon", "format": "chuyennha", "idea": "ngoại nói hơi cay thôi", "first_line": "Hơi cay thôi.",
            "source": "a private note", "script": ["Ngoại nói hơi cay thôi.", "Tui tin."], "written_by": "Nhan"}
    for n, by in ((1, "Dat"), (2, "Nhan")):
        (team / f"TH-A-C1-00{n}.json").write_text(json.dumps({**base, "id": f"TH-A-C1-00{n}", "check": {"by": by, "verdict": "pass"}}), encoding="utf-8")
    kept, problems = ideas.import_team(team)
    assert kept == 1 and "wrote it" in problems[0]
    assert "private" not in (tmp_path / "ideas.jsonl").read_text(encoding="utf-8")  # this repo is public
    assert "\n    > Tui tin." in ideas.for_prompt([], "A", ["chuyennha"], "")


def test_board_ideas_stay_behind_the_team_scripts_and_a_season_goes_first(tmp_path, monkeypatch):
    monkeypatch.setattr(ideas.config, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(ideas.config, "settings", lambda: {"accounts": {"A": {"handle": "goycoon", "formats": {"chuyennha": {"share": 1}}}}})
    row = {"format": "chuyennha", "account": "A", "first_line": ""}
    (tmp_path / "ideas.jsonl").write_text("".join(json.dumps({**row, "id": i, "idea": i, "season": s, **more}) + "\n" for i, s, more in (
        ("TH-A01", "", {}), ("TH-A02", "Tết", {}), ("TH-A-C1-000", "", {"script": "taken back"}))), encoding="utf-8")
    team = tmp_path / "team"
    team.mkdir()
    (team / "TH-A-C1-001.json").write_text(json.dumps({**row, "id": "TH-A-C1-001", "engine": "Threads", "account": "@goycoon", "idea": "mới",
        "script": ["Một."], "written_by": "Nhan", "check": {"by": "Dat", "verdict": "pass"}}), encoding="utf-8")
    for _ in range(2):  # every day again: nothing doubles
        assert ideas.import_team(team) == (1, [])
        assert [x["id"] for x in ideas.load()] == ["TH-A-C1-001", "TH-A01", "TH-A02"]
    shown = lambda season: [x[3:].split("]")[0] for x in ideas.for_prompt([], "A", ["chuyennha"], season).splitlines() if x.startswith("- [")]
    assert shown("") == ["TH-A-C1-001", "TH-A01"]
    assert shown("Tết 2027") == ["TH-A02", "TH-A-C1-001", "TH-A01"]
