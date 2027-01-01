"""
engine.py — Wires every block together.

This is the only file that knows the order of blocks.
No block imports any other block; they all import only from types.py.

run()    the daily cycle: what should I do today?
  1. InputPort       validates the incoming EngineInput
  2. CourseContent   loads rows from the content package
  3. DigitalBrain    stamps already_known onto each row
  4. Progress        loads the saved mastery rows
  5. Planner         builds today's list + this week + pace flag
  6. Shield          gets today's items through push()
     └─ rejected items go back to the Planner with the reason, and only new
        items are pushed again, until Shield has seen everything on offer
  7. OutputPort      packages EngineOutput
  8. SwarmView       builds a read-only snapshot

study()  one session on one item, whenever you sit down to study:
  StudyLoop runs the session, then Progress and Recording are saved.
"""

from collections.abc import Callable
from datetime import date

from academic_engine import types
from academic_engine.ports import input_port, output_port
from academic_engine.stores import course_content, progress as progress_store
from academic_engine.stores.storage import FileStorage, Storage
from academic_engine.blocks import (
    digital_brain,
    planner,
    study_loop,
    shield_proxy,
    swarm_view,
)


Push = Callable[[list[types.StudyItem]], types.ShieldResult]


def run(
    engine_input: types.EngineInput,
    push: Push = shield_proxy.push,
    storage: Storage | None = None,             # None = files in engine_input.state_dir
) -> types.EngineOutput:
    # ── 1. InputPort ─────────────────────────────────────────────────────────
    validated_input = input_port.run(engine_input)
    today = validated_input.today or date.today().isoformat()
    start_date = validated_input.start_date or today

    storage = storage or FileStorage(validated_input.state_dir)
    course_rows, progress_rows = _load_tables(validated_input, storage)

    # ── 5 and 6. Plan, push, and replan whatever Shield rejects ───────────────
    shield_result = types.ShieldResult(accepted=[], rejected=[])
    offered: set[tuple[str, str]] = set()
    while True:
        planner_output = planner.run(
            types.PlannerInput(
                course_rows=course_rows,
                progress=progress_rows,
                exams=validated_input.exams,
                start_date=start_date,
                today=today,
                available_days=validated_input.available_days,
                shield_rejections=shield_result.rejected,
            )
        )
        # Nothing is offered twice in a day, so this always ends.
        new = [i for i in planner_output.today if (i.activity, i.topic_id) not in offered]
        if not new:
            break
        offered |= {(i.activity, i.topic_id) for i in new}
        answer = push(new)
        shield_result.accepted += answer.accepted
        shield_result.rejected += answer.rejected
        if not answer.rejected:
            break

    # ── 7. OutputPort ─────────────────────────────────────────────────────────
    course_id = validated_input.content_package.course_id
    mastery_summary = {r.topic_id: r.mastery_score for r in progress_rows}

    progress_report = types.ProgressReport(
        course_id=course_id,
        date=today,
        mastery_summary=mastery_summary,
        pace_status=planner_output.pace.flag,
        warnings=planner_output.warnings,
        this_week=planner_output.this_week,
        pace=planner_output.pace,
        stress_test=planner_output.stress_test,
    )

    engine_output = output_port.run(
        types.OutputPortInput(
            today_items=shield_result.accepted,
            progress_report=progress_report,
        ),
        shield_result=shield_result,
    )

    # ── 8. SwarmView — read-only snapshot (caller may use it) ─────────────────
    engine_output.swarm = swarm_view.snapshot(course_rows, progress_rows)

    return engine_output


def study(
    engine_input: types.EngineInput,
    topic_id: str,
    student: study_loop.Student,
    storage: Storage | None = None,
) -> types.StudyLoopOutput:
    validated_input = input_port.run(engine_input)
    storage = storage or FileStorage(validated_input.state_dir)
    course_rows, progress_rows = _load_tables(validated_input, storage)
    row = next((r for r in course_rows if r.topic_id == topic_id), None)
    if row is None:
        raise ValueError(f"No topic '{topic_id}' in this course")
    studied = {p.topic_id for p in progress_rows if p.mastery_score >= types.GOAL_MASTERY}

    if row.content_type != "lecture":
        activity = "practice"
    elif topic_id in studied:
        activity = "review"
    else:
        activity = "learn"

    result = study_loop.run(
        types.StudyLoopInput(
            item=types.StudyItem(topic_id, row.content_type, row.kind, activity=activity),
            course_rows=course_rows,
            progress=progress_rows,
            today=validated_input.today or date.today().isoformat(),
        ),
        student,
    )
    storage.save_recording(result.recording, row.course_id)
    if result.update:
        storage.save_progress(progress_store.apply(progress_rows, result.update))
    return result


def _load_tables(
    engine_input: types.EngineInput, storage: Storage
) -> tuple[list[types.CourseRow], list[types.ProgressRow]]:
    """Steps 2-4: course content, stamped by the digital brain, plus saved progress."""
    course_rows = course_content.load(engine_input.content_package.items)
    known = digital_brain.query([row.topic_id for row in course_rows])
    known_ids = {k.topic_id for k in known if k.already_known}
    for row in course_rows:
        row.already_known = row.topic_id in known_ids
    saved = storage.load_progress(engine_input.content_package.course_id)
    return course_rows, progress_store.load(course_rows, saved)
