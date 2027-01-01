"""
progress.py — Progress table (mastery per topic, updated daily).

load()   IN:  list[CourseRow]  →  OUT: list[ProgressRow]
           Seeds an initial 0.0 mastery row for every course row.

apply()  IN:  list[ProgressRow] (current) + list[ProgressUpdate]
         OUT: list[ProgressRow] (updated rows only)
           Merges updates back into the store.
"""

from academic_engine.types import CourseRow, ProgressRow, ProgressUpdate
from datetime import date


def load(course_rows: list[CourseRow]) -> list[ProgressRow]:
    # STUB: seeds one zero-mastery row per course row.
    today = date.today().isoformat()
    return [
        ProgressRow(
            topic_id=row.topic_id,
            course_id=row.course_id,
            mastery_score=0.0,
            last_score=0.0,
            last_reviewed=today,
            needs_review=False,
        )
        for row in course_rows
    ]


def apply(
    current: list[ProgressRow],
    updates: list[ProgressUpdate],
) -> list[ProgressRow]:
    # STUB: returns the updates already cast to ProgressRow shape.
    today = date.today().isoformat()
    updated: dict[str, ProgressRow] = {row.topic_id: row for row in current}
    for u in updates:
        updated[u.topic_id] = ProgressRow(
            topic_id=u.topic_id,
            course_id=u.course_id,
            mastery_score=u.new_mastery_score,
            last_score=u.new_last_score,
            last_reviewed=u.reviewed_on or today,
            needs_review=u.new_mastery_score < 0.7,
        )
    return list(updated.values())
