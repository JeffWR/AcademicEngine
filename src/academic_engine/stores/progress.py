"""
progress.py — Progress table (mastery per topic, updated after every session).

load()   IN:  list[CourseRow], state_dir       OUT: list[ProgressRow]
           Saved rows, plus an unstudied row for anything new in the course.
apply()  IN:  list[ProgressRow], ProgressUpdate OUT: list[ProgressRow]
           Records one session and works out the next review date.
save()   IN:  list[ProgressRow], state_dir     OUT: None

The table is one readable file: <state_dir>/<course_id>/progress.json.
state_dir "" means "don't touch the disk" (used by tests).

Review spacing is SM-2, as written in TUTOR_PROTOCOL.md.
"""

import json
import os
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path

from academic_engine.types import CourseRow, ProgressRow, ProgressUpdate


def load(course_rows: list[CourseRow], state_dir: str = "") -> list[ProgressRow]:
    saved: list[ProgressRow] = []
    if state_dir and course_rows:
        path = _path(state_dir, course_rows[0].course_id)
        if path.exists():
            saved = [ProgressRow(**row) for row in json.loads(path.read_text(encoding="utf-8"))]
    known = {row.topic_id for row in saved}
    return saved + [
        ProgressRow(topic_id=row.topic_id, course_id=row.course_id)
        for row in course_rows if row.topic_id not in known
    ]


def apply(current: list[ProgressRow], update: ProgressUpdate) -> list[ProgressRow]:
    return [_record(row, update) if row.topic_id == update.topic_id else row for row in current]


def save(rows: list[ProgressRow], state_dir: str) -> None:
    if not state_dir or not rows:
        return
    path = _path(state_dir, rows[0].course_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write a copy, then swap it in, so a crash can't leave a half-written table.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps([asdict(r) for r in rows], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    os.replace(temporary, path)


# ── helpers ───────────────────────────────────────────────────────────────────

def _path(state_dir: str, course_id: str) -> Path:
    return Path(state_dir) / course_id / "progress.json"


def _record(row: ProgressRow, update: ProgressUpdate) -> ProgressRow:
    """SM-2. The grade is the first-try score on a 0-5 scale; 3 or more is a pass."""
    grade = round(update.new_last_score * 5)
    if grade >= 3 and row.last_reviewed == update.reviewed_on:
        # A second pass on the same day is not spaced practice: keep the dates.
        return replace(row, mastery_score=update.new_mastery_score, last_score=update.new_last_score)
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
        mastery_score=update.new_mastery_score,
        last_score=update.new_last_score,
        last_reviewed=update.reviewed_on,
        repetitions=repetitions,
        interval_days=interval,
        ease=round(max(1.3, row.ease + 0.1 - miss * (0.08 + miss * 0.02)), 2),
        next_review=(date.fromisoformat(update.reviewed_on) + timedelta(days=interval)).isoformat(),
    )
