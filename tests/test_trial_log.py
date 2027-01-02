"""
test_trial_log.py — The trial log notes what happened, and never gets in the way.
"""

import json
from types import SimpleNamespace as Block

import pytest
from academic_engine import engine, trial_log
from academic_engine.__main__ import main
from academic_engine.blocks import claude_tutor, shield_proxy
from academic_engine.types import RejectedItem, ShieldResult, TutorUnavailable

RESULT = {
    "questions": [
        {"question": "MGF of a sum", "first_try": "wrong", "final": "right"},
        {"question": "Var", "first_try": "right", "final": "right"},
    ],
    "feedback": "Redo sums of MGFs.",
}


@pytest.fixture(autouse=True)
def nothing_outside_the_test(monkeypatch):
    """Never reach the real API or the real clipboard."""
    def no_key():
        raise TutorUnavailable("no API key is set")
    monkeypatch.setattr(claude_tutor, "connect", no_key)
    monkeypatch.setattr("shutil.which", lambda name: None)


def call(command, tmp_path, day="2027-01-04"):
    return main([*command.split(), "--date", day, "--state", str(tmp_path)])


def events(tmp_path, kind=None):
    lines = (tmp_path / trial_log.FILE).read_text(encoding="utf-8").splitlines()
    return [e for e in map(json.loads, lines) if kind in (None, e["event"])]


def types(monkeypatch, answer):
    monkeypatch.setattr("builtins.input", lambda prompt: answer)


def report(tmp_path, capsys, day="2027-01-17", more=""):
    capsys.readouterr()
    assert call(f"report {more}", tmp_path, day) == 0
    return capsys.readouterr().out


# ── what is noted ─────────────────────────────────────────────────────────────

def test_a_plan_is_noted_with_its_command(tmp_path):
    call("today", tmp_path)
    command, plan = events(tmp_path)
    assert (command["event"], command["command"], command["day"]) == ("command", "today", "2027-01-04")
    assert plan["items"] == [{"activity": "learn", "topic": "stats120b-T01"}]
    assert (plan["pace"], plan["topics_left"]) == ("on_track", 19)
    assert plan["bad_weeks_ok"] == {"sick": True, "unmotivated": True, "both": True}
    assert any("placeholder" in w for w in plan["warnings"])


def test_a_switch_and_the_session_that_followed(tmp_path, monkeypatch):
    types(monkeypatch, "RESULT " + json.dumps(RESULT))
    call("study T01", tmp_path)
    switch, session = events(tmp_path, "switch")[0], events(tmp_path, "session")[0]
    assert (switch["tutor"], switch["reason"]) == ("claude", "no API key is set")
    assert (session["tutor"], session["activity"]) == ("chat", "learn")
    assert (session["first_try"], session["final"], session["passed"]) == (0.5, 0.9, True)
    assert session["weak_spots"] == ["MGF of a sum"] and session["feedback"] == "Redo sums of MGFs."


def test_a_session_through_the_api_leaves_out_the_conversation(tmp_path, monkeypatch):
    replies = [
        Block(stop_reason="end_turn", content=[Block(type="text", text="What is an MGF?")]),
        Block(stop_reason="tool_use", content=[Block(type="tool_use", id="t", input=RESULT)]),
    ]
    monkeypatch.setattr(claude_tutor, "connect", lambda: lambda system, messages: replies.pop(0))
    types(monkeypatch, "my private answer")
    call("study T01", tmp_path)
    assert events(tmp_path, "session")[0]["tutor"] == "claude" and not events(tmp_path, "switch")
    text = (tmp_path / trial_log.FILE).read_text()
    assert "my private answer" not in text and "What is an MGF?" not in text


def test_a_stopped_session_has_no_score(tmp_path, monkeypatch):
    types(monkeypatch, "quit")
    call("study T01 --tutor self", tmp_path)
    session = events(tmp_path, "session")[0]
    assert session["final"] is None and not session["passed"] and session["minutes"] >= 0


def test_shield_rejections_are_noted(tmp_path):
    def shield(items):
        return ShieldResult([], [RejectedItem(i, "gym at 6pm") for i in items])
    from academic_engine.__main__ import _stats120b
    log = trial_log.TrialLog(str(tmp_path), "2027-01-04")
    log.plan(engine.run(_stats120b("2027-01-04", str(tmp_path)), push=shield))
    assert events(tmp_path)[0]["rejected"] == [
        {"activity": "learn", "topic": "stats120b-T01", "reason": "gym at 6pm"}
    ]
    assert events(tmp_path)[0]["items"] == []


def test_errors_are_noted_and_bugs_still_surface(tmp_path, monkeypatch):
    assert call("study T99", tmp_path) == 1

    def broken(items):
        raise RuntimeError("a bug")
    monkeypatch.setattr(engine.planner, "run", broken)
    with pytest.raises(RuntimeError):
        call("today", tmp_path)
    assert [e["type"] for e in events(tmp_path, "error")] == ["ValueError", "RuntimeError"]


def test_keys_never_reach_the_log(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "very-secret")
    trial_log.TrialLog(str(tmp_path), "2027-01-04").error(ValueError("bad header: very-secret"))
    assert events(tmp_path)[0]["message"] == "bad header: [ANTHROPIC_API_KEY]"


# ── it never gets in the way ──────────────────────────────────────────────────

def test_a_log_that_cannot_be_written_does_not_stop_a_session(tmp_path, capsys, monkeypatch):
    (tmp_path / trial_log.FILE).mkdir()                       # a folder where the file should be
    types(monkeypatch, "RESULT " + json.dumps(RESULT))
    assert call("study T01 --tutor chat", tmp_path) == 0
    assert (tmp_path / "stats120b" / "progress.json").exists()
    assert "Trial log not written" in capsys.readouterr().err


def test_no_folder_means_no_log(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    trial_log.TrialLog("", "2027-01-04").add("command", command="today")
    assert list(tmp_path.iterdir()) == []


# ── the report ────────────────────────────────────────────────────────────────

def test_report_without_data_says_so_and_leaves_no_trace(tmp_path, capsys):
    assert "Nothing was recorded" in report(tmp_path, capsys)
    assert list(tmp_path.iterdir()) == []


def test_report_covers_days_plans_scores_and_repeats(tmp_path, capsys, monkeypatch):
    types(monkeypatch, "RESULT " + json.dumps(RESULT))
    call("today", tmp_path, "2027-01-04")
    call("study", tmp_path, "2027-01-04")                     # T01, as planned
    call("study T05 --tutor chat", tmp_path, "2027-01-04")    # not on the plan
    call("study T01 --tutor chat", tmp_path, "2027-01-05")
    call("today", tmp_path, "2027-01-07")
    text = report(tmp_path, capsys, "2027-01-07")
    assert "Used on 3 of 4 days. Missed: 2027-01-06." in text
    assert "| Mon 2027-01-04 | T01 | T01 | none | T05 |" in text
    assert "| Tue 2027-01-05 | not opened | none | none | T01 |" in text
    assert "3 sessions" in text and "Average first try 50%, final 90%." in text
    assert "Reached the goal: T01, T05." in text
    assert "T01, missed something in 2 sessions: MGF of a sum (x2)" in text
    assert "claude stopped because no API key is set" in text


def test_report_shows_the_pace_changing(tmp_path, capsys):
    call("today", tmp_path, "2027-01-04")
    call("today", tmp_path, "2027-01-17")
    text = report(tmp_path, capsys, "2027-01-17")
    assert "2027-01-04: on_track" in text and "2027-01-17: lock_in" in text
    assert "A bad week would have been too much on 1 of 2" in text


def test_report_looks_back_only_as_far_as_asked(tmp_path, capsys):
    call("today", tmp_path, "2027-01-04")
    call("today", tmp_path, "2027-01-17")
    text = report(tmp_path, capsys, "2027-01-17", "--days 3")
    assert "2027-01-15 to 2027-01-17" in text and "2027-01-04" not in text
    assert "Nothing was recorded" in report(tmp_path, capsys, "2027-03-01")


def test_reporting_is_not_using(tmp_path, capsys):
    call("today", tmp_path, "2027-01-04")
    before = events(tmp_path)
    report(tmp_path, capsys, "2027-01-05")
    assert call("report", tmp_path, "tomorrow") == 1
    assert events(tmp_path) == before


def test_damaged_lines_are_skipped_and_counted(tmp_path, capsys):
    call("today", tmp_path)
    with (tmp_path / trial_log.FILE).open("a") as file:
        file.write('{"cut off\n[1, 2]\n{"day": "2027-01-04", "event": "session"}\n')
    text = report(tmp_path, capsys)
    assert "3 damaged lines in the log were skipped." in text and "T01" in text
