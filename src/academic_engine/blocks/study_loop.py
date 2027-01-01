"""
study_loop.py — The core learning cycle for one StudyItem.

IN:  StudyLoopInput  (item, course_rows, progress)
OUT: StudyLoopOutput (updated_progress, recording, passed)

Real version will:
  1. Show content and resources for the topic.
  2. Test the user from the course content table.
  3. Write feedback to progress + recording stores.
  4. Explain and practice weak spots.
  5. Retest until mastery goal is reached.

Stub simulates a single pass that always passes with score 0.85,
producing a recording and one progress update.
"""

import uuid
from datetime import datetime, date
from academic_engine.types import (
    StudyLoopInput,
    StudyLoopOutput,
    RecordingEntry,
    ProgressRow,
    ProgressUpdate,
)
from academic_engine.stores import progress as progress_store


def run(loop_input: StudyLoopInput) -> StudyLoopOutput:
    # STUB: one fake test attempt, always passes.
    item = loop_input.item
    today = date.today().isoformat()
    now = datetime.now().isoformat()

    fake_score = 0.85

    recording = RecordingEntry(
        session_id=str(uuid.uuid4()),
        timestamp=now,
        topic_id=item.topic_id,
        transcript=f"[STUB] Studied {_find_subtopic(item.topic_id, loop_input.course_rows)}. "
                   f"Asked 3 questions. All correct.",
        scores=[fake_score],
    )

    update = ProgressUpdate(
        topic_id=item.topic_id,
        course_id=_find_course_id(item.topic_id, loop_input.course_rows),
        new_mastery_score=fake_score,
        new_last_score=fake_score,
        reviewed_on=today,
    )

    updated = progress_store.apply(loop_input.progress, [update])

    return StudyLoopOutput(
        updated_progress=[r for r in updated if r.topic_id == item.topic_id],
        recording=recording,
        passed=fake_score >= 0.7,
    )


# ── helpers ────────────────────────────────────────────────────────────────────

def _find_course_id(topic_id: str, course_rows) -> str:
    for row in course_rows:
        if row.topic_id == topic_id:
            return row.course_id
    return "unknown"


def _find_subtopic(topic_id: str, course_rows) -> str:
    for row in course_rows:
        if row.topic_id == topic_id:
            return row.subtopic
    return topic_id
