"""
swarm_view.py — Read-only graph of the two tables.

snapshot()    IN:  list[CourseRow] + list[ProgressRow]   OUT: SwarmSnapshot
to_mermaid()  IN:  SwarmSnapshot                         OUT: text that Mermaid draws

Nodes are everything in the course. Edges are:
  next       one topic to the following topic, in course order
  practices  a homework or practice exam to each topic it covers

This block never writes to either table.
"""

from academic_engine.types import (
    GOAL_MASTERY,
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
    mastery = {r.topic_id: r.mastery_score for r in progress}
    topics = [r.topic_id for r in course_rows if r.content_type == "lecture"]

    edges = [SwarmEdge(a, b, "next") for a, b in zip(topics, topics[1:])]
    edges += [
        SwarmEdge(row.topic_id, topic_id, "practices")
        for row in course_rows if row.content_type != "lecture"
        for topic_id in row.details.get("topics", []) if topic_id in topics
    ]
    return SwarmSnapshot(
        nodes=[
            SwarmNode(
                topic_id=row.topic_id,
                subtopic=row.subtopic,
                mastery_score=mastery.get(row.topic_id, 0.0),
                content_type=row.content_type,
                kind=row.kind,
                already_known=row.already_known,
            )
            for row in course_rows
        ],
        edges=edges,
        mastery_map=mastery,
    )


def to_mermaid(swarm: SwarmSnapshot) -> str:
    """Green = at the goal, yellow = started, grey = not started."""
    names = {node.topic_id: f"n{i}" for i, node in enumerate(swarm.nodes)}
    lines = [
        "graph LR",
        "  classDef done fill:#b7e4c7,color:#000",
        "  classDef started fill:#ffe8a1,color:#000",
        "  classDef new fill:#e9ecef,color:#000",
    ]
    for node in swarm.nodes:
        if node.already_known or node.mastery_score >= GOAL_MASTERY:
            style = "done"
        else:
            style = "started" if node.mastery_score > 0 else "new"
        label = node.subtopic.replace('"', "'")
        lines.append(f'  {names[node.topic_id]}["{label} {node.mastery_score:.0%}"]:::{style}')
    for edge in swarm.edges:
        arrow = "-->" if edge.relationship == "next" else "-.->"
        lines.append(f"  {names[edge.from_topic_id]} {arrow} {names[edge.to_topic_id]}")
    return "\n".join(lines)
