"""
test_swarm_view.py — The graph shows the two tables and changes neither.
"""

from copy import deepcopy

from academic_engine.adapters import stats
from academic_engine.blocks import swarm_view
from academic_engine.data.stats120b import STATS120B_CONTENT
from academic_engine.stores import course_content
from academic_engine.types import CourseRow, ProgressRow

ROWS = course_content.load(stats.run(STATS120B_CONTENT).items)


def test_real_course_graph():
    swarm = swarm_view.snapshot(ROWS, [])
    following = [e for e in swarm.edges if e.relationship == "next"]
    assert len(swarm.nodes) == 28
    assert len(following) == 18
    assert (following[0].from_topic_id, following[0].to_topic_id) == ("stats120b-T01", "stats120b-T02")


def test_every_homework_and_exam_is_linked_to_its_topics():
    swarm = swarm_view.snapshot(ROWS, [])
    for row in ROWS:
        if row.content_type != "lecture":
            linked = [e.to_topic_id for e in swarm.edges if e.from_topic_id == row.topic_id]
            assert linked == row.details["topics"] != []


def test_snapshot_changes_neither_table():
    progress = [ProgressRow("stats120b-T01", "stats120b", 0.9)]
    before = deepcopy((ROWS, progress))
    swarm = swarm_view.snapshot(ROWS, progress)
    swarm.mastery_map["stats120b-T01"] = 0.0
    assert (ROWS, progress) == before


def test_mermaid_colours_by_mastery_and_keeps_quotes_safe():
    rows = [CourseRow(i, "c", f'The "{i}" topic', "lecture") for i in ("A", "B", "C")]
    progress = [ProgressRow("A", "c", 0.9), ProgressRow("B", "c", 0.4)]
    text = swarm_view.to_mermaid(swarm_view.snapshot(rows, progress))
    assert """n0["The 'A' topic 90%"]:::done""" in text
    assert "40%\"]:::started" in text and "0%\"]:::new" in text
    assert "n0 --> n1" in text
