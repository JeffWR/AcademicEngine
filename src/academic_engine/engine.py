"""
engine.py — Wires every block together.

This is the only file that knows the order of blocks.
No block imports any other block. They import only types.py and, for the study
loops, the shared helpers in teaching/.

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
  A study loop runs the session, then the recording and progress are saved.
  There are three loops with the same input and output:
    study_loop    you mark yourself, no AI
    claude_tutor  Claude teaches you through the API
    chat_tutor    Claude teaches you in a chat, and you paste the result back
  If the chosen loop is unavailable, `fallback` takes over where it left off.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import date

from academic_engine import types
from academic_engine.ports import input_port, output_port
from academic_engine.stores import course_content, progress as progress_store
from academic_engine.stores.storage import FileStorage, Storage
from academic_engine.teaching.conversation import Student
from academic_engine.blocks import (
    digital_brain,
    planner,
    study_loop,
    shield_proxy,
    swarm_view,
)


StudyLoop = Callable[[types.StudyLoopInput, Student], types.StudyLoopOutput]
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
    student: Student,
    storage: Storage | None = None,
    loop: StudyLoop = study_loop.run,
    fallback: StudyLoop | None = None,
    method: str = "",                           # teaching method, a name or a file, for the Claude tutors
) -> types.StudyLoopOutput:
    storage = storage or FileStorage(engine_input.state_dir)
    loop_input = session_inputs(engine_input, storage, method).get(topic_id)
    if loop_input is None:
        raise ValueError(f"No topic '{topic_id}' in this course")
    try:
        result = loop(loop_input, student)
    except types.TutorUnavailable as problem:
        if fallback is None:
            raise
        student.show(f"Switching tutor: {problem}.")
        result = fallback(replace(loop_input, so_far=problem.so_far), student)
    save(result, loop_input, storage)
    return result


def session_inputs(
    engine_input: types.EngineInput, storage: Storage, method: str = ""
) -> dict[str, types.StudyLoopInput]:
    """What a study loop needs for each item of the course, by topic_id."""
    validated_input = input_port.run(engine_input)
    course_rows, progress_rows = _load_tables(validated_input, storage)
    studied = {p.topic_id for p in progress_rows if p.mastery_score >= types.GOAL_MASTERY}

    def activity(row: types.CourseRow) -> str:
        if row.content_type != "lecture":
            return "practice"
        return "review" if row.topic_id in studied else "learn"

    return {
        row.topic_id: types.StudyLoopInput(
            item=types.StudyItem(row.topic_id, row.content_type, row.kind, activity=activity(row)),
            course_rows=course_rows,
            progress=progress_rows,
            today=validated_input.today or date.today().isoformat(),
            method=method,
        )
        for row in course_rows
    }


def save(result: types.StudyLoopOutput, loop_input: types.StudyLoopInput, storage: Storage) -> None:
    """Keep a session's recording, and its score if it has one."""
    storage.save_recording(result.recording, loop_input.course_rows[0].course_id)
    if result.update:
        storage.save_progress(progress_store.apply(loop_input.progress, result.update))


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
