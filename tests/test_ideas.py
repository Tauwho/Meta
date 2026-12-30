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
