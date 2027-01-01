"""
test_skeleton.py — Runs the full engine loop with fake inputs.

Every assertion checks the OUTPUT SHAPE only, not logic.
Purpose: confirm every block hands off the right type to the next block.
"""

import pytest
from academic_engine import engine
from academic_engine.types import (
    EngineInput,
    ContentPackage,
    Exam,
    TopicItem,
    EngineOutput,
    ProgressReport,
    SwarmSnapshot,
)


@pytest.fixture
def fake_input() -> EngineInput:
    # TopicItem objects replace the old loose dict lists.
    # These are built as if an adapter had already run.
    items = [
        TopicItem(
            topic_id="cs161-lecture-01",
            course_id="cs161",
            subtopic="Intro to Algorithms",
            content_type="lecture",
            kind="reading",
            details={"week": 1},
            resource_refs=["slides_week1.pdf"],
        ),
        TopicItem(
            topic_id="cs161-hw-01",
            course_id="cs161",
            subtopic="HW 1: Sorting",
            content_type="hw",
            kind="code_problem",
            details={"description": "Implement merge sort"},
            resource_refs=["hw1.pdf"],
        ),
    ]
    return EngineInput(
        content_package=ContentPackage(
            course_id="cs161",
            professor_info={"name": "Dr. Smith", "email": "smith@uni.edu"},
            items=items,
        ),
        available_days=[
            "2027-01-06",
            "2027-01-07",
            "2027-01-08",
            "2027-01-09",
            "2027-01-10",
        ],
        exams=[Exam(name="Midterm", date="2027-02-03")],
        start_date="2027-01-04",
        today="2027-01-06",
    )


def test_engine_returns_engine_output(fake_input):
    result = engine.run(fake_input)
    assert isinstance(result, EngineOutput)


def test_output_has_progress_report(fake_input):
    result = engine.run(fake_input)
    assert isinstance(result.progress_report, ProgressReport)
    assert result.progress_report.course_id == "cs161"


def test_output_has_pushed_items(fake_input):
    result = engine.run(fake_input)
    assert isinstance(result.pushed_items, list)
    assert len(result.pushed_items) > 0


def test_output_has_no_rejections_from_stub_shield(fake_input):
    result = engine.run(fake_input)
    assert result.rejected_items == []


def test_swarm_snapshot_is_read_only_view(fake_input):
    result = engine.run(fake_input)
    assert isinstance(result.swarm, SwarmSnapshot)
    assert len(result.swarm.nodes) > 0
    assert result.swarm.edges == []


def test_mastery_summary_keys_match_topics(fake_input):
    result = engine.run(fake_input)
    topic_ids_in_report = set(result.progress_report.mastery_summary.keys())
    pushed_topic_ids    = {item.topic_id for item in result.pushed_items}
    assert pushed_topic_ids.issubset(topic_ids_in_report)


def test_pushed_items_carry_kind_and_details(fake_input):
    result = engine.run(fake_input)
    for item in result.pushed_items:
        assert hasattr(item, "kind")
        assert hasattr(item, "details")
        assert item.kind != ""
