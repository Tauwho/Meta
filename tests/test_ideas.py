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
