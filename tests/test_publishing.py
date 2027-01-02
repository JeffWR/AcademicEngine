"""
test_publishing.py — Studying on a web page: the plan goes out, finished sessions come back.
"""

import json
from copy import deepcopy
from pathlib import Path

import pytest
from academic_engine import publishing, trial_log
from academic_engine.__main__ import main
from academic_engine.stores import supabase_storage
from academic_engine.stores.supabase_storage import SupabaseStorage

T01 = "stats120b-T01"
GOOD = {"questions": [
    {"question": "MGF of a sum", "first_try": "right", "final": "right"},
    {"question": "Variance rule", "first_try": "wrong", "final": "right"},
], "feedback": "Solid on sums."}


class Database:
    """Stands in for Supabase, with just the calls the engine makes."""

    def __init__(self):
        self.tables = {}

    def table(self, name):
        return Query(self.tables.setdefault(name, []))


class Query:
    def __init__(self, rows):
        self.rows, self.filters, self.change, self.sort, self.columns = rows, [], None, None, "*"

    def select(self, columns):
        self.columns = columns
        return self

    def eq(self, column, value):
        self.filters.append(lambda r: r.get(column) == value)
        return self

    def in_(self, column, values):
        self.filters.append(lambda r: r.get(column) in values)
        return self

    def is_(self, column, value):
        assert value == "null"
        self.filters.append(lambda r: r.get(column) is None)
        return self

    def order(self, column):
        self.sort = column
        return self

    def update(self, change):
        self.change = change
        return self

    def upsert(self, rows, on_conflict):
        keys = on_conflict.split(",")
        for row in deepcopy(rows if isinstance(rows, list) else [rows]):
            json.dumps(row)                     # everything sent has to be plain data
            self.rows[:] = [r for r in self.rows if any(r[k] != row[k] for k in keys)] + [row]
        self.change = {}
        return self

    def execute(self):
        found = [r for r in self.rows if all(f(r) for f in self.filters)]
        if self.change is not None:
            for row in found if self.filters else []:
                row.update(self.change)
        if self.sort:
            found.sort(key=lambda r: r[self.sort])
        columns = None if self.columns == "*" else self.columns.split(",")
        self.data = [deepcopy(r if columns is None else {c: r[c] for c in columns}) for r in found]
        return self


@pytest.fixture
def database(monkeypatch):
    database = Database()
    monkeypatch.setattr(supabase_storage, "connect", lambda: SupabaseStorage(database))
    return database


def publish(tmp_path, day="2027-01-04"):
    assert main(["publish", "--date", day, "--state", str(tmp_path)]) == 0


def session(**changes):
    return {
        "session_id": "s1", "course_id": "stats120b", "topic_id": T01, "activity": "learn",
        "day": "2027-01-04", "status": "finished", "result": GOOD, "collected_at": None,
        "started_at": "2027-01-04T18:00:00+00:00", "ended_at": "2027-01-04T18:30:00+00:00",
        "messages": [
            {"role": "user", "content": "I'm ready."},
            {"role": "assistant", "content": [
                {"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": "1. What is an MGF?"}]},
            {"role": "user", "content": "E of e to the tX"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t", "name": "finish_session", "input": GOOD}]},
        ], **changes,
    }


def progress_of(database, topic=T01):
    return next(r for r in database.tables["academic_progress"] if r["topic_id"] == topic)


def test_the_week_and_every_item_go_out(tmp_path, database):
    publish(tmp_path)
    sent = database.tables["academic_plan"][0]["plan"]
    assert [(i["day"], i["topic_id"], i["activity"]) for i in sent["week"]][0] == ("2027-01-04", T01, "learn")
    assert sent["week"][-1]["day"] == "2027-01-10"
    assert sent["pace"]["flag"] == "on_track" and sent["warnings"]
    items = {i["topic_id"]: i for i in database.tables["academic_items"]}
    assert len(items) == 28
    assert {i["topic_id"] for i in sent["week"]} <= set(items)
    text = items[T01]["instructions"]
    assert "Exam prep coach" in text and "LaTeX" in text and "terminal" not in text
    assert "/Users/" not in "".join(i["instructions"] for i in items.values())


def test_a_finished_session_is_scored_once_and_changes_the_plan(tmp_path, database):
    database.tables["academic_sessions"] = [session()]
    publish(tmp_path, "2027-01-05")
    row = progress_of(database)
    assert (row["last_score"], row["mastery_score"]) == (0.5, 0.9)
    assert (row["last_reviewed"], row["weak_spots"]) == ("2027-01-04", ["Variance rule"])
    recording = database.tables["academic_recordings"][0]
    assert recording["session_id"] == "s1"
    assert recording["transcript"] == "You: I'm ready.\n1. What is an MGF?\nYou: E of e to the tX"
    week = database.tables["academic_plan"][0]["plan"]["week"]
    assert week[0]["topic_id"] == T01 and week[0]["activity"] == "review"
    item = next(i for i in database.tables["academic_items"] if i["topic_id"] == T01)
    assert item["activity"] == "review" and "Variance rule" in item["instructions"]

    publish(tmp_path, "2027-01-05")                 # nothing is counted twice
    assert progress_of(database) == row and len(database.tables["academic_recordings"]) == 1


def test_sessions_are_collected_in_the_order_they_ended(tmp_path, database):
    bad = {**GOOD, "questions": [{"question": "Variance rule", "first_try": "wrong", "final": "wrong"}] * 2}
    database.tables["academic_sessions"] = [
        session(session_id="late", day="2027-01-06", ended_at="2027-01-06T18:30:00+00:00"),
        session(session_id="early", result=bad),
    ]
    publish(tmp_path, "2027-01-06")
    assert progress_of(database)["last_reviewed"] == "2027-01-06"
    assert progress_of(database)["mastery_score"] == 0.9


@pytest.mark.parametrize("changes", [
    {"status": "stopped", "result": None},
    {"result": {"questions": [], "feedback": "x"}},     # marks that can't be used
    {"result": None},
])
def test_without_usable_marks_only_the_conversation_is_kept(tmp_path, database, changes):
    database.tables["academic_sessions"] = [session(**changes)]
    publish(tmp_path)
    assert database.tables["academic_sessions"][0]["collected_at"]
    assert "MGF" in database.tables["academic_recordings"][0]["transcript"]
    assert not database.tables.get("academic_progress")


def test_open_sessions_and_unknown_topics_are_left_alone(tmp_path, database):
    database.tables["academic_sessions"] = [
        session(status="open", result=None, ended_at=None), session(session_id="s2", topic_id="gone"),
    ]
    publish(tmp_path)
    assert all(s["collected_at"] is None for s in database.tables["academic_sessions"])
    assert not database.tables.get("academic_recordings")


def test_the_report_counts_sessions_from_the_web_on_their_own_day(tmp_path, database):
    database.tables["academic_sessions"] = [session()]
    publish(tmp_path, "2027-01-05")
    report = trial_log.report(str(tmp_path), "2027-01-05")
    assert "| 2027-01-04 | T01 | learn | web | 30 | 50% | 90% |" in report
    assert "Solid on sums." in report


def test_publishing_by_itself_does_not_count_as_a_day_of_study(tmp_path, database):
    for day in ("2027-01-04", "2027-01-05", "2027-01-06"):
        publish(tmp_path, day)
    report = trial_log.report(str(tmp_path), "2027-01-06")
    assert "Used on 0 of 3 days. Missed: 2027-01-04, 2027-01-05." in report
    assert "| Mon 2027-01-04 | T01 | none | T01 | none |" in report


def test_the_schema_has_every_column_that_is_used():
    schema = (Path(__file__).parents[1] / "supabase" / "schema.sql").read_text()
    sessions = schema.split("create table if not exists academic_sessions")[1]
    assert all(f"\n  {column} " in sessions for column in session())
    for table in (publishing.ITEMS, publishing.PLAN, publishing.SESSIONS):
        assert f"alter table {table} " in schema
