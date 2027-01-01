"""
planner.py — One Planner per class; swappable.

IN:  PlannerInput  (course_rows, progress, available_days, shield_rejections)
OUT: PlannerOutput (today, this_week, pace, warnings, stress_test)

The Planner reads the two tables, picks today's work, projects pace,
stress-tests three bad-week scenarios, and warns when finishing on time
becomes impossible.

Real version will contain the actual scheduling logic.
Stub returns one fake StudyItem per course row so every downstream
block has something to process.
"""

from datetime import date
from academic_engine.types import (
    PlannerInput,
    PlannerOutput,
    PaceStatus,
    StressTestResult,
    StudyItem,
)


def run(planner_input: PlannerInput) -> PlannerOutput:
    # STUB: emits one item per course row, optimistic pace, no warnings.
    today_str = date.today().isoformat()

    today_items = [
        StudyItem(
            topic_id=row.topic_id,
            content_type=row.content_type,
            kind=row.kind,
            details=row.details,
            resource_refs=row.resource_refs,
            duration_minutes=30,
        )
        for row in planner_input.course_rows
    ]

    pace = PaceStatus(
        on_track=True,
        days_remaining=len(planner_input.available_days),
        topics_remaining=len(planner_input.course_rows),
        projected_finish_date=planner_input.available_days[-1]
        if planner_input.available_days
        else today_str,
    )

    stress = StressTestResult(
        sick_one_week_ok=True,
        unmotivated_one_week_ok=True,
        both_ok=True,
        warning_message=None,
    )

    return PlannerOutput(
        today=today_items,
        this_week=today_items,   # stub: same list for now
        pace=pace,
        warnings=[],
        stress_test=stress,
    )
