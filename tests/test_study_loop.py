"""test_study_loop.py — A scripted student works through sessions."""

import json

import pytest
from academic_engine import engine
from academic_engine.blocks import study_loop
from academic_engine.types import (
    ContentPackage, CourseRow, EngineInput, StudyItem, StudyLoopInput, TopicItem,
)

QUESTIONS = [
    {"prompt": "First?", "answer": "A1", "source": "Q1"},
    {"prompt": "Second?", "answer": "A2", "source": "Q2"},
]
DETAILS = {"key": "the key facts", "questions": QUESTIONS}


class Script:
    """Gives the listed marks in order; presses Enter at everything else."""

    def __init__(self, *marks):
        self.marks, self.shown, self.asked = list(marks), [], []

    def show(self, text):
        self.shown.append(text)

    def ask(self, prompt):
        self.asked.append(prompt)
        return self.marks.pop(0) if prompt.startswith(("Mark", "Your score")) else ""

    def times_asked(self, text):
        return sum(text in p for p in self.asked)


def session(student, activity="learn", details=DETAILS, content_type="lecture"):
    row = CourseRow("c-T01", "c", "Topic one", content_type, "proof", details, ["slides.pdf"])
    return study_loop.run(
        StudyLoopInput(StudyItem("c-T01", content_type, activity=activity), [row], [], "2027-01-04"),
        student,
    )


def test_all_right_first_time():
    out = session(Script("1", "1"))
    assert out.passed and out.recording.scores == [1.0]
    assert (out.update.new_mastery_score, out.update.new_last_score) == (1.0, 1.0)


def test_only_weak_spots_are_explained_and_retested():
    student = Script("1", "0", "1")
    out = session(student)
    assert student.times_asked("First?") == 1
    assert student.times_asked("Second?") == 2
    assert any("Weak spot: Second?" in t for t in student.shown)
    assert out.recording.weak_spots == ["Second?"]
    assert out.recording.scores == [0.5, 0.9]       # the retest earns 0.8, not 1
    assert out.update.new_last_score == 0.5         # first try is kept for spacing reviews


def test_never_right_stops_after_max_rounds_and_does_not_pass():
    out = session(Script(*["0"] * 8))
    assert len(out.recording.scores) == study_loop.MAX_ROUNDS
    assert not out.passed and out.update.new_mastery_score == 0


def test_learning_shows_facts_first_but_review_asks_first():
    learning, reviewing = Script("1", "1"), Script("1", "1")
    session(learning)
    session(reviewing, activity="review")
    assert any("the key facts" in t for t in learning.shown)
    assert not any("the key facts" in t for t in reviewing.shown)


def test_bad_mark_is_asked_again():
    assert session(Script("yes", "1", "1")).update.new_mastery_score == 1.0


def test_stopping_in_the_first_test_records_but_does_not_score():
    out = session(Script("1", "quit"))
    assert out.update is None and not out.passed
    assert "First?" in out.recording.transcript


def test_stopping_during_a_retest_keeps_the_score_so_far():
    assert session(Script("1", "0", "quit")).update.new_mastery_score == 0.5


def test_topic_without_questions_is_tested_on_its_key_facts():
    student = Script("1")
    session(student, details={"key": "facts"})
    assert student.times_asked("From memory") == 1


def test_practice_takes_a_percentage():
    out = session(Script("abc", "140", "85%"), activity="practice", content_type="hw")
    assert out.update.new_mastery_score == 0.85


def engine_input(tmp_path, today="2027-01-04"):
    item = TopicItem("c-T01", "c", "Topic one", "lecture", "proof", DETAILS, [])
    return EngineInput(ContentPackage("c", {}, [item]), [], state_dir=str(tmp_path), today=today)


def test_engine_saves_the_session_and_the_next_one_is_a_review(tmp_path):
    engine.study(engine_input(tmp_path), "c-T01", Script("1", "1"))
    saved = json.loads((tmp_path / "c" / "progress.json").read_text())
    assert saved[0]["mastery_score"] == 1.0 and saved[0]["next_review"] == "2027-01-05"
    assert len(list((tmp_path / "c" / "recordings").iterdir())) == 1

    second = Script("1", "1")
    engine.study(engine_input(tmp_path, "2027-01-05"), "c-T01", second)
    assert not any("the key facts" in t for t in second.shown)


def test_planning_alone_never_changes_progress(tmp_path):
    engine.run(engine_input(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_unknown_topic_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="T99"):
        engine.study(engine_input(tmp_path), "c-T99", Script())
