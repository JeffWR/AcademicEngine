"""
test_stats120b_import.py — Verifies real Stats 120B content flows through
the adapter and into the course content store correctly.

All assertions check shape and content, not scheduling logic.
"""

from pathlib import Path

import pytest
from academic_engine.adapters.stats import run as stats_run
from academic_engine.stores import course_content
from academic_engine.types import NormalizedContent, CourseRow
from academic_engine.data import stats120b
from academic_engine.data.stats120b import STATS120B_CONTENT


@pytest.fixture(scope="module")
def normalized() -> NormalizedContent:
    return stats_run(STATS120B_CONTENT)


@pytest.fixture(scope="module")
def course_rows(normalized) -> list[CourseRow]:
    return course_content.load(normalized.items)


# ── Adapter output ────────────────────────────────────────────────────────────

def test_normalized_content_has_right_course_id(normalized):
    assert normalized.course_id == "stats120b"


def test_total_item_count_is_28(normalized):
    # 19 topic slides + 5 HW problem sets + 4 exams = 28
    assert len(normalized.items) == 28


def test_all_19_topic_ids_present(normalized):
    lecture_ids = {
        item.topic_id
        for item in normalized.items
        if item.content_type == "lecture"
    }
    expected = {f"stats120b-T{i:02d}" for i in range(1, 20)}
    assert expected == lecture_ids


def test_hw_items_count(normalized):
    hw_items = [i for i in normalized.items if i.content_type == "hw"]
    assert len(hw_items) == 5   # HW 1-4 and HW 6


def test_exam_items_count(normalized):
    exam_items = [i for i in normalized.items if i.content_type == "test"]
    assert len(exam_items) == 4  # MT1 practice, MT2 practice, MT2, Final


# ── Kind correctness for key topics ──────────────────────────────────────────

def _find(normalized, topic_id):
    return next(i for i in normalized.items if i.topic_id == topic_id)


def test_T09_mle_is_calculation(normalized):
    assert _find(normalized, "stats120b-T09").kind == "calculation"


def test_T11_sufficiency_is_proof(normalized):
    assert _find(normalized, "stats120b-T11").kind == "proof"


def test_T12_ci_pivots_is_derivation(normalized):
    assert _find(normalized, "stats120b-T12").kind == "derivation"


def test_T07_consistency_is_proof(normalized):
    assert _find(normalized, "stats120b-T07").kind == "proof"


def test_T04_sampling_distributions_is_derivation(normalized):
    assert _find(normalized, "stats120b-T04").kind == "derivation"


# ── Resource refs ─────────────────────────────────────────────────────────────

def test_T02_has_slide_ref(normalized):
    item = _find(normalized, "stats120b-T02")
    assert any("1_Conditional_Expectation" in r for r in item.resource_refs)


def test_T03_has_both_transformation_slides(normalized):
    item = _find(normalized, "stats120b-T03")
    paths = " ".join(item.resource_refs)
    assert "2a_Univariate" in paths
    assert "2b_Multivariate" in paths


@pytest.mark.parametrize("topic, deck", [
    ("T04", "2b_Multivariate"), ("T05", "3_Estimation_part3"),
    ("T08", "3_Estimation_part3"), ("T09", "3_Estimation_part5"),
    ("T10", "4_Sufficiency"), ("T12", "5_Confidence_Intervals_part2"),
    ("T16", "6_Hypothesis_Testing_part2"),
])
def test_topic_links_to_the_deck_that_teaches_it(normalized, topic, deck):
    assert any(deck in r for r in _find(normalized, f"stats120b-{topic}").resource_refs)


def test_T05_video_urls_in_refs(normalized):
    refs = _find(normalized, "stats120b-T05").resource_refs
    assert sum(r.startswith("https://") for r in refs) == 3


def test_practice_tags_are_real_topics(normalized):
    topic_ids = {i.topic_id for i in normalized.items if i.content_type == "lecture"}
    for item in normalized.items:
        if item.content_type != "lecture":
            assert item.details["topics"] and set(item.details["topics"]) <= topic_ids


@pytest.mark.skipif(not stats120b._BASE.exists(), reason="course folder is not on this machine")
def test_every_linked_file_exists(normalized):
    files = {r for i in normalized.items for r in i.resource_refs if not r.startswith("https://")}
    assert [f for f in sorted(files) if not Path(f).exists()] == []


def test_hw1_has_solution_in_refs(normalized):
    hw1 = next(
        i for i in normalized.items
        if i.content_type == "hw" and "Problem Set 1" in i.subtopic
    )
    assert any("HW1_solutions" in r for r in hw1.resource_refs)


# ── Course content store ──────────────────────────────────────────────────────

def test_store_produces_28_rows(course_rows):
    assert len(course_rows) == 28


def test_store_rows_are_course_rows(course_rows):
    assert all(isinstance(r, CourseRow) for r in course_rows)


def test_store_rows_carry_kind(course_rows):
    for row in course_rows:
        assert row.kind != ""


def test_store_rows_carry_key_in_details(course_rows):
    lecture_rows = [r for r in course_rows if r.content_type == "lecture"]
    # every lecture row should have a non-empty key string from the brain file
    for row in lecture_rows:
        assert isinstance(row.details.get("key"), str)
        assert len(row.details["key"]) > 0


def test_store_T09_exam_weight_is_3(course_rows):
    t09 = next(r for r in course_rows if r.topic_id == "stats120b-T09")
    assert t09.details.get("exam_weight") == 3
