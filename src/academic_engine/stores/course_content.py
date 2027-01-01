"""
course_content.py — Course Content table (built once, rarely changes).

IN:  list[TopicItem]    (output of an adapter, from ContentPackage.items)
OUT: list[CourseRow]

TopicItem and CourseRow carry the same fields; the only thing this store
adds is already_known=False as a default (DigitalBrainPort stamps it later).
"""

from academic_engine.types import TopicItem, CourseRow


def load(items: list[TopicItem]) -> list[CourseRow]:
    return [
        CourseRow(
            topic_id=item.topic_id,
            course_id=item.course_id,
            subtopic=item.subtopic,
            content_type=item.content_type,
            kind=item.kind,
            details=item.details,
            resource_refs=item.resource_refs,
            already_known=False,
        )
        for item in items
    ]
