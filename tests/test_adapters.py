"""
test_adapters.py — Shape tests for every adapter and the dispatcher.

Every test checks output shape only, not scheduling logic.
Goal: confirm each adapter returns NormalizedContent with the right fields,
and the dispatcher routes correctly.
"""

import pytest
from academic_engine.types import NormalizedContent, TopicItem
from academic_engine.adapters import dispatcher
from academic_engine.adapters.stats import StatsRawContent, run as stats_run
from academic_engine.adapters.cs   import CSRawContent,    run as cs_run
from academic_engine.adapters.econ import EconRawContent,  run as econ_run


# ─── Stats adapter ────────────────────────────────────────────────────────────

@pytest.fixture
def stats_raw():
    return StatsRawContent(
        course_id="stats110",
        slides=[{"week": 1, "title": "Probability Basics", "file_path": "wk1.pdf"}],
        problem_sets=[{"number": 1, "topics": ["counting"], "file_path": "ps1.pdf"}],
        exams=[{"name": "Midterm", "topics": ["counting", "bayes"], "file_path": "mid.pdf"}],
        videos=[{"title": "Lecture 1 recording", "url": "https://video.uni.edu/1", "week": 1}],
    )


def test_stats_returns_normalized_content(stats_raw):
    result = stats_run(stats_raw)
    assert isinstance(result, NormalizedContent)
    assert result.course_id == "stats110"


def test_stats_produces_one_item_per_source(stats_raw):
    result = stats_run(stats_raw)
    # 1 slide + 1 problem_set + 1 exam + 1 video = 4 items
    assert len(result.items) == 4


def test_stats_items_are_topic_items(stats_raw):
    result = stats_run(stats_raw)
    for item in result.items:
        assert isinstance(item, TopicItem)
        assert item.kind != ""
        assert isinstance(item.details, dict)


# ─── CS adapter ───────────────────────────────────────────────────────────────

@pytest.fixture
def cs_raw():
    return CSRawContent(
        course_id="cs161",
        lecture_notes=[{"week": 1, "title": "Sorting Algorithms", "file_path": "lec1.pdf"}],
        homework=[{"number": 1, "description": "Implement merge sort", "file_path": "hw1.pdf"}],
        programming_projects=[{"name": "Project 1", "language": "Python", "file_path": "proj1.zip"}],
        exams=[{"name": "Final", "topics": ["graphs", "dp"], "file_path": "final.pdf"}],
    )


def test_cs_returns_normalized_content(cs_raw):
    result = cs_run(cs_raw)
    assert isinstance(result, NormalizedContent)
    assert result.course_id == "cs161"


def test_cs_produces_one_item_per_source(cs_raw):
    result = cs_run(cs_raw)
    # 1 lecture + 1 hw + 1 project + 1 exam = 4 items
    assert len(result.items) == 4


def test_cs_homework_has_code_problem_kind(cs_raw):
    result = cs_run(cs_raw)
    hw_items = [i for i in result.items if i.content_type == "hw"]
    assert all(i.kind == "code_problem" for i in hw_items)


# ─── Econ adapter ─────────────────────────────────────────────────────────────

@pytest.fixture
def econ_raw():
    return EconRawContent(
        course_id="econ101",
        lecture_slides=[{"week": 1, "title": "Supply and Demand", "file_path": "lec1.pdf"}],
        problem_sets=[{"number": 1, "topics": ["elasticity"], "file_path": "ps1.pdf"}],
        readings=[{"title": "Principles of Economics Ch 1", "author": "Mankiw", "file_path": "ch1.pdf"}],
        exams=[{"name": "Midterm", "exam_type": "essay", "topics": ["markets"], "file_path": "mid.pdf"}],
    )


def test_econ_returns_normalized_content(econ_raw):
    result = econ_run(econ_raw)
    assert isinstance(result, NormalizedContent)
    assert result.course_id == "econ101"


def test_econ_produces_one_item_per_source(econ_raw):
    result = econ_run(econ_raw)
    # 1 slide + 1 ps + 1 reading + 1 exam = 4 items
    assert len(result.items) == 4


def test_econ_essay_exam_has_essay_kind(econ_raw):
    result = econ_run(econ_raw)
    exam_items = [i for i in result.items if i.content_type == "test"]
    assert all(i.kind == "essay" for i in exam_items)


# ─── Dispatcher ───────────────────────────────────────────────────────────────

def test_dispatcher_routes_stats(stats_raw):
    result = dispatcher.dispatch("stats", stats_raw)
    assert isinstance(result, NormalizedContent)


def test_dispatcher_routes_cs(cs_raw):
    result = dispatcher.dispatch("cs", cs_raw)
    assert isinstance(result, NormalizedContent)


def test_dispatcher_routes_econ(econ_raw):
    result = dispatcher.dispatch("econ", econ_raw)
    assert isinstance(result, NormalizedContent)


def test_dispatcher_unknown_subject_raises():
    with pytest.raises(ValueError, match="No adapter for subject"):
        dispatcher.dispatch("philosophy", object())


def test_dispatcher_registered_subjects_are_sorted():
    subjects = dispatcher.registered_subjects()
    assert subjects == sorted(subjects)
