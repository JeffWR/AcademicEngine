"""
test_terminal.py — The terminal commands, from typing to saved progress.
"""

import json

import pytest
from academic_engine.__main__ import main
from academic_engine.blocks import claude_tutor
from academic_engine.types import TutorUnavailable


@pytest.fixture(autouse=True)
def nothing_outside_the_test(monkeypatch):
    """Never reach the real API or the real clipboard."""
    def no_key():
        raise TutorUnavailable("no API key is set")
    monkeypatch.setattr(claude_tutor, "connect", no_key)
    monkeypatch.setattr("shutil.which", lambda name: None)


def call(command, tmp_path, day="2027-01-04"):
    return main([*command.split(), "--date", day, "--state", str(tmp_path)])


def answer_with(monkeypatch, mark):
    monkeypatch.setattr("builtins.input", lambda prompt: mark if "Mark yourself" in prompt else "x")


def test_today_shows_the_list_pace_and_warnings(tmp_path, capsys):
    assert call("today", tmp_path) == 0
    text = capsys.readouterr().out
    assert "stats120b-T01" in text and "Pace: on_track" in text and "placeholder" in text


def test_week_and_graph(tmp_path, capsys):
    call("week", tmp_path)
    assert "Sun 2027-01-10" in capsys.readouterr().out
    call("graph", tmp_path)
    assert capsys.readouterr().out.startswith("graph LR")


def test_studying_moves_the_plan_forward(tmp_path, capsys, monkeypatch):
    answer_with(monkeypatch, "1")
    call("study --tutor self", tmp_path)
    assert "Goal reached" in capsys.readouterr().out
    saved = json.loads((tmp_path / "stats120b" / "progress.json").read_text())
    assert next(r for r in saved if r["topic_id"] == "stats120b-T01")["mastery_score"] == 1.0
    call("today", tmp_path, day="2027-01-05")
    text = capsys.readouterr().out
    assert "review   stats120b-T01" in text and "learn    stats120b-T02" in text


def test_short_names_work_for_topics_and_homework(tmp_path, monkeypatch):
    answer_with(monkeypatch, "1")
    call("study t05 --tutor self", tmp_path)
    monkeypatch.setattr("builtins.input", lambda prompt: "80")
    call("study ps-01 --tutor self", tmp_path)
    names = [p.name for p in (tmp_path / "stats120b" / "recordings").iterdir()]
    assert any("T05" in n for n in names) and any("ps-01" in n for n in names)


@pytest.mark.parametrize("tutor", ["claude", "chat", "self"])
@pytest.mark.parametrize("key", [EOFError, KeyboardInterrupt])
def test_ctrl_c_stops_and_keeps_the_recording(tmp_path, capsys, monkeypatch, key, tutor):
    def interrupt(prompt):
        raise key
    monkeypatch.setattr("builtins.input", interrupt)
    assert call(f"study --tutor {tutor}", tmp_path) == 0
    assert "No score saved" in capsys.readouterr().out
    assert len(list((tmp_path / "stats120b" / "recordings").iterdir())) == 1


def test_mistakes_give_a_message_not_a_crash(tmp_path, capsys):
    assert call("study T99", tmp_path) == 1
    assert "T99" in capsys.readouterr().err
    assert call("today", tmp_path, day="tomorrow") == 1
    assert "not a YYYY-MM-DD date" in capsys.readouterr().err


def test_before_the_quarter_there_is_nothing_to_do_yet(tmp_path, capsys):
    call("study", tmp_path, day="2027-01-01")
    assert "Nothing planned today" in capsys.readouterr().out
    call("today", tmp_path, day="2027-01-01")
    assert "The plan starts on 2027-01-04" in capsys.readouterr().out


def test_without_a_key_study_switches_to_the_chat_and_saves_its_result(tmp_path, capsys, monkeypatch):
    result = (
        'RESULT {"questions": [{"question": "MGF of a sum", "first_try": "wrong", "final": "right"}, '
        '{"question": "Var", "first_try": "right", "final": "right"}], "feedback": "Redo sums of MGFs."}'
    )
    monkeypatch.setattr("builtins.input", lambda prompt: result)
    assert call("study", tmp_path) == 0
    text = capsys.readouterr().out
    assert "Switching tutor: no API key is set." in text
    assert "120A toolkit" in text and "Teaching method" in text        # the prompt to paste
    assert "First try 50%, final 90%" in text and "Redo sums of MGFs." in text
    saved = json.loads((tmp_path / "stats120b" / "progress.json").read_text())
    row = next(r for r in saved if r["topic_id"] == "stats120b-T01")
    assert row["weak_spots"] == ["MGF of a sum"] and row["feedback"] == "Redo sums of MGFs."


def test_missing_method_file_and_missing_supabase_give_a_message(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert call("study --tutor chat --method nowhere.md", tmp_path) == 1
    assert "nowhere.md" in capsys.readouterr().err
    assert call("today --storage supabase", tmp_path) == 1
    assert "SUPABASE_URL" in capsys.readouterr().err
