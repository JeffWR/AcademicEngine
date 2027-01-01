"""
progress.py — Progress table (mastery per topic, updated after every session).

load()   IN:  list[CourseRow], saved rows       OUT: list[ProgressRow]
           Saved rows, plus an unstudied row for anything new in the course.
apply()  IN:  list[ProgressRow], ProgressUpdate OUT: list[ProgressRow]
           Records one session and works out the next review date.

Where the table is kept is storage.py's job.
Review spacing is SM-2, as written in TUTOR_PROTOCOL.md.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta

from academic_engine.types import CourseRow, ProgressRow, ProgressUpdate


def load(course_rows: list[CourseRow], saved: Sequence[ProgressRow] = ()) -> list[ProgressRow]:
    known = {row.topic_id for row in saved}
    return list(saved) + [
        ProgressRow(topic_id=row.topic_id, course_id=row.course_id)
        for row in course_rows if row.topic_id not in known
    ]


def apply(current: list[ProgressRow], update: ProgressUpdate) -> list[ProgressRow]:
    return [_record(row, update) if row.topic_id == update.topic_id else row for row in current]


def _record(row: ProgressRow, update: ProgressUpdate) -> ProgressRow:
    """SM-2. The grade is the first-try score on a 0-5 scale; 3 or more is a pass."""
    grade = round(update.new_last_score * 5)
    if grade >= 3 and row.last_reviewed == update.reviewed_on:
        # A second pass on the same day is not spaced practice: keep the dates.
        return replace(row, **_scores(update))
    repetitions = row.repetitions + 1 if grade >= 3 else 0
    if repetitions <= 1:
        interval = 1
    elif repetitions == 2:
        interval = 6
    else:
        interval = round(row.interval_days * row.ease)
    miss = 5 - grade
    return replace(
        row,
        **_scores(update),
        last_reviewed=update.reviewed_on,
        repetitions=repetitions,
        interval_days=interval,
        ease=round(max(1.3, row.ease + 0.1 - miss * (0.08 + miss * 0.02)), 2),
        next_review=(date.fromisoformat(update.reviewed_on) + timedelta(days=interval)).isoformat(),
    )


def _scores(update: ProgressUpdate) -> dict:
    return {
        "mastery_score": update.new_mastery_score,
        "last_score": update.new_last_score,
        "weak_spots": update.weak_spots,
        "feedback": update.feedback,
    }
