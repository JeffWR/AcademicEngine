"""
test_days_off.py — Days you can't study are entered once and the plan moves around them.
"""

import pytest
from academic_engine import days_off
from academic_engine.__main__ import main


def call(command, tmp_path, day="2027-01-04"):
    return main([*command.split(), "--date", day, "--state", str(tmp_path)])


def test_days_are_added_listed_and_taken_back(tmp_path, capsys):
    call("dayoff 2027-01-12", tmp_path)
    call("dayoff 2027-01-05", tmp_path)
    call("dayoff 2027-01-05", tmp_path)
    capsys.readouterr()
    call("dayoff", tmp_path)
    assert capsys.readouterr().out == "Days off: Tue 2027-01-05, Tue 2027-01-12\n"
    call("dayon 2027-01-05", tmp_path)
    assert capsys.readouterr().out == "Days off: Tue 2027-01-12\n"


def test_the_plan_skips_a_day_off_and_stays_on_track(tmp_path, capsys):
    call("dayoff 2027-01-05", tmp_path)
    call("week", tmp_path)
    text = capsys.readouterr().out
    assert "Mon 2027-01-04" in text and "Wed 2027-01-06" in text
    assert "\nTue 2027-01-05" not in text
    call("today", tmp_path, day="2027-01-05")
    text = capsys.readouterr().out
    assert "Nothing planned on 2027-01-05" in text and "on_track" in text


def test_no_days_off_means_every_day_is_free():
    assert days_off.free_days([], "2027-01-04", "2027-01-06") == []
    assert days_off.free_days(["2027-01-05"], "2027-01-04", "2027-01-06") == ["2027-01-04", "2027-01-06"]


@pytest.mark.parametrize("command", ["dayoff Tuesday", "dayoff 20270105", "dayon"])
def test_a_bad_date_gives_a_message_and_changes_nothing(tmp_path, capsys, command):
    assert call(command, tmp_path) == 1
    assert capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_a_typing_mistake_in_the_file_is_named(tmp_path, capsys):
    (tmp_path / days_off.FILE).write_text("2027-01-05\nnext week\n")
    assert call("today", tmp_path) == 1
    assert "next week" in capsys.readouterr().err


def test_the_report_does_not_count_a_day_off_as_missed(tmp_path, capsys):
    call("dayoff 2027-01-05", tmp_path)                 # entering it doesn't count as using the system
    for day in ("2027-01-04", "2027-01-07"):
        call("today", tmp_path, day=day)
    capsys.readouterr()
    call("report", tmp_path, day="2027-01-07")
    assert "Used on 2 of 4 days. Missed: 2027-01-06. Days off: 2027-01-05." in capsys.readouterr().out
