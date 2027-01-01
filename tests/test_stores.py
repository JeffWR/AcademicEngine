"""test_stores.py — Progress and recordings survive between runs, and reviews are spaced."""

import json

from academic_engine.stores import progress, recording
from academic_engine.types import CourseRow, ProgressUpdate, RecordingEntry

ROWS = [CourseRow("c-T01", "c", "One", "lecture"), CourseRow("c-T02", "c", "Two", "lecture")]


def session(rows, day, first_try, mastery=None, topic="c-T01"):
    score = first_try if mastery is None else mastery
    return progress.apply(rows, ProgressUpdate(topic, "c", score, first_try, day))


def test_new_topics_start_unstudied():
    row = progress.load(ROWS)[0]
    assert (row.mastery_score, row.last_reviewed, row.next_review) == (0.0, "", "")


def test_progress_survives_a_restart(tmp_path):
    rows = session(progress.load(ROWS, str(tmp_path)), "2027-01-04", 1.0)
    progress.save(rows, str(tmp_path))
    assert progress.load(ROWS, str(tmp_path)) == rows


def test_topic_added_later_keeps_saved_progress(tmp_path):
    progress.save(session(progress.load(ROWS[:1]), "2027-01-04", 1.0), str(tmp_path))
    rows = progress.load(ROWS, str(tmp_path))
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
        recording.save(RecordingEntry(n, "2027-01-04T09:00:00", "c-T01", "θ̂ talk", [1.0]), "c", str(tmp_path))
    files = sorted((tmp_path / "c" / "recordings").iterdir())
    assert len(files) == 2
    assert json.loads(files[0].read_text(encoding="utf-8"))["transcript"] == "θ̂ talk"


def test_without_a_state_dir_nothing_is_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    progress.save(progress.load(ROWS), "")
    recording.save(RecordingEntry("x", "2027-01-04T09:00:00", "c-T01", "", []), "c", "")
    assert list(tmp_path.iterdir()) == []
