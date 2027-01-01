"""test_stores.py — Progress and recordings survive between runs, and reviews are spaced."""

import json

import pytest
from academic_engine import engine
from academic_engine.stores import progress, supabase_storage
from academic_engine.stores.storage import FileStorage
from academic_engine.stores.supabase_storage import SupabaseStorage
from academic_engine.types import (
    ContentPackage, CourseRow, EngineInput, ProgressUpdate, RecordingEntry, TopicItem,
)

ROWS = [CourseRow("c-T01", "c", "One", "lecture"), CourseRow("c-T02", "c", "Two", "lecture")]


def session(rows, day, first_try, mastery=None, topic="c-T01"):
    score = first_try if mastery is None else mastery
    return progress.apply(rows, ProgressUpdate(topic, "c", score, first_try, day))


def test_new_topics_start_unstudied():
    row = progress.load(ROWS)[0]
    assert (row.mastery_score, row.last_reviewed, row.next_review) == (0.0, "", "")


def test_progress_survives_a_restart(tmp_path):
    rows = session(progress.load(ROWS), "2027-01-04", 1.0)
    FileStorage(str(tmp_path)).save_progress(rows)
    assert progress.load(ROWS, FileStorage(str(tmp_path)).load_progress("c")) == rows


def test_topic_added_later_keeps_saved_progress(tmp_path):
    storage = FileStorage(str(tmp_path))
    storage.save_progress(session(progress.load(ROWS[:1]), "2027-01-04", 1.0))
    rows = progress.load(ROWS, storage.load_progress("c"))
    assert [r.mastery_score for r in rows] == [1.0, 0.0]


def test_review_gaps_grow_1_then_6_then_by_ease():
    rows = progress.load(ROWS)
    gaps = []
    for day in ("2027-01-04", "2027-01-05", "2027-01-11"):
        rows = session(rows, day, 1.0)
        gaps.append(rows[0].interval_days)
    assert gaps == [1, 6, 16]              # 6 x ease 2.7
    assert rows[0].next_review == "2027-01-27"
    assert rows[1].next_review == ""       # the other topic is untouched


def test_failing_the_first_try_brings_the_topic_back_tomorrow():
    rows = session(session(progress.load(ROWS), "2027-01-04", 1.0), "2027-01-05", 0.2, mastery=0.8)
    assert rows[0].repetitions == 0
    assert rows[0].next_review == "2027-01-06"
    assert rows[0].ease < 2.5


def test_passing_twice_in_one_day_does_not_stretch_the_gap():
    rows = session(session(progress.load(ROWS), "2027-01-04", 1.0), "2027-01-04", 1.0)
    assert rows[0].next_review == "2027-01-05"


def test_ease_never_drops_below_the_floor():
    rows = progress.load(ROWS)
    for _ in range(10):
        rows = session(rows, "2027-01-04", 0.0)
    assert rows[0].ease == 1.3


def test_each_session_gets_its_own_recording_file(tmp_path):
    for n in ("a" * 8, "b" * 8):
        entry = RecordingEntry(n, "2027-01-04T09:00:00", "c-T01", "θ̂ talk", [1.0])
        FileStorage(str(tmp_path)).save_recording(entry, "c")
    files = sorted((tmp_path / "c" / "recordings").iterdir())
    assert len(files) == 2
    assert json.loads(files[0].read_text(encoding="utf-8"))["transcript"] == "θ̂ talk"


def test_without_a_state_dir_nothing_is_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    FileStorage("").save_progress(progress.load(ROWS))
    FileStorage("").save_recording(RecordingEntry("x", "2027-01-04T09:00:00", "c-T01", "", []), "c")
    assert list(tmp_path.iterdir()) == []


def test_progress_saved_before_feedback_existed_still_loads(tmp_path):
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "progress.json").write_text('[{"topic_id": "c-T01", "course_id": "c", "mastery_score": 0.9}]')
    row = FileStorage(str(tmp_path)).load_progress("c")[0]
    assert (row.mastery_score, row.weak_spots, row.feedback) == (0.9, [], "")


# ── Supabase (not connected; a stand-in client that keeps rows in memory) ─────

class FakeSupabase:
    def __init__(self):
        self.tables = {}

    def table(self, name):
        return FakeQuery(self.tables.setdefault(name, {}))


class FakeQuery:
    def __init__(self, rows):
        self.rows, self.result, self.columns = rows, None, []

    def select(self, columns):
        self.columns = columns.split(",")
        return self

    def eq(self, column, value):
        self.result = [{c: r[c] for c in self.columns} for r in self.rows.values() if r[column] == value]
        return self

    def upsert(self, rows, on_conflict):
        self.rows.update({tuple(r[k] for k in on_conflict.split(",")): r for r in rows})
        return self

    def insert(self, row):
        assert row["session_id"] not in self.rows
        self.rows[row["session_id"]] = row
        return self

    def execute(self):
        self.data = self.result
        return self


def test_supabase_gives_back_exactly_what_was_saved():
    storage = SupabaseStorage(FakeSupabase())
    rows = session(progress.load(ROWS), "2027-01-04", 1.0)
    storage.save_progress(rows)
    storage.save_progress(rows)                     # saving again replaces, never doubles
    assert storage.load_progress("c") == rows
    assert storage.load_progress("other") == []


def test_engine_runs_a_session_on_supabase_without_touching_files(tmp_path):
    class Student:
        def show(self, text): pass
        def ask(self, prompt): return "1"

    database = FakeSupabase()
    engine_input = EngineInput(
        ContentPackage("c", {}, [TopicItem("c-T01", "c", "One", "lecture", "general", {"key": "k"})]),
        [], state_dir=str(tmp_path), today="2027-01-04",
    )
    engine.study(engine_input, "c-T01", Student(), storage=SupabaseStorage(database))
    assert len(database.tables["academic_recordings"]) == 1
    report = engine.run(engine_input, storage=SupabaseStorage(database)).progress_report
    assert report.mastery_summary["c-T01"] == 1.0
    assert list(tmp_path.iterdir()) == []


def test_schema_has_every_column_the_code_writes():
    from dataclasses import fields
    from pathlib import Path
    from academic_engine.types import ProgressRow
    schema = (Path(__file__).parents[1] / "supabase" / "schema.sql").read_text()
    first, second = schema.split("create table academic_recordings")
    assert all(f"\n  {f.name} " in first for f in fields(ProgressRow))
    assert all(f"\n  {name} " in second for name in [f.name for f in fields(RecordingEntry)] + ["course_id"])


def test_supabase_without_settings_says_what_is_missing(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SECRET_KEY", raising=False)
    with pytest.raises(ValueError, match="SUPABASE_URL and SUPABASE_SECRET_KEY"):
        supabase_storage.connect()
