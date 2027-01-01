"""
swarm_view.py — Read-only graph view of the two tables.

IN:  list[CourseRow] + list[ProgressRow]
OUT: SwarmSnapshot  (nodes, edges, mastery_map)

This block NEVER writes. It only reads the two tables and produces
a snapshot for display or analysis.

Real version will compute topic dependencies and build edges.
Stub creates one node per course row with no edges.
"""

from academic_engine.types import (
    CourseRow,
    ProgressRow,
    SwarmSnapshot,
    SwarmNode,
    SwarmEdge,
)


def snapshot(
    course_rows: list[CourseRow],
    progress: list[ProgressRow],
) -> SwarmSnapshot:
    # STUB: one node per topic, no edges.
    progress_map = {r.topic_id: r.mastery_score for r in progress}

    nodes = [
        SwarmNode(
            topic_id=row.topic_id,
            subtopic=row.subtopic,
            mastery_score=progress_map.get(row.topic_id, 0.0),
            content_type=row.content_type,
            kind=row.kind,
            already_known=row.already_known,
        )
        for row in course_rows
    ]

    return SwarmSnapshot(
        nodes=nodes,
        edges=[],                           # real version adds dependency edges
        mastery_map=dict(progress_map),
    )
