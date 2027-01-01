"""
engine.py — Wires every block together and runs one full cycle.

This is the only file that knows the order of blocks.
No block imports any other block; they all import only from types.py.

Cycle:
  1. InputPort       validates the incoming EngineInput
  2. CourseContent   loads rows from the content package
  3. DigitalBrain    stamps already_known onto each row
  4. Progress        seeds / loads mastery rows
  5. Planner         builds today's list + this week + pace flag
  6. StudyLoop       runs once per today-item (stub: one pass each)
     └─ writes back to Progress and RecordingStore after each item
  7. ShieldProxy     pushes today's items to Shield
     └─ rejected items loop back to Planner with the reason
  8. OutputPort      packages EngineOutput for Project Hub
  9. SwarmView       builds a read-only snapshot (available after cycle)
"""

from datetime import date

from academic_engine import types
from academic_engine.ports import input_port, output_port
from academic_engine.stores import course_content, progress as progress_store, recording
from academic_engine.blocks import (
    digital_brain,
    planner,
    study_loop,
    shield_proxy,
    swarm_view,
)


def run(engine_input: types.EngineInput) -> types.EngineOutput:
    # ── 1. InputPort ─────────────────────────────────────────────────────────
    validated_input = input_port.run(engine_input)
    today = validated_input.today or date.today().isoformat()
    start_date = validated_input.start_date or today

    # ── 2. CourseContentStore ────────────────────────────────────────────────
    course_rows = course_content.load(validated_input.content_package.items)

    # ── 3. DigitalBrainPort — stamp already_known ────────────────────────────
    topic_ids = [row.topic_id for row in course_rows]
    known_topics = digital_brain.query(topic_ids)
    known_map = {kt.topic_id: kt.already_known for kt in known_topics}
    for row in course_rows:
        row.already_known = known_map.get(row.topic_id, False)

    # ── 4. ProgressStore — seed ───────────────────────────────────────────────
    progress_rows = progress_store.load(course_rows, validated_input.state_dir)

    # ── 5. Planner — first pass (no rejections yet) ───────────────────────────
    shield_rejections: list[types.RejectedItem] = []

    planner_output = planner.run(
        types.PlannerInput(
            course_rows=course_rows,
            progress=progress_rows,
            exams=validated_input.exams,
            start_date=start_date,
            today=today,
            available_days=validated_input.available_days,
            shield_rejections=shield_rejections,
        )
    )

    # ── 6. StudyLoop — one pass per today-item ────────────────────────────────
    for item in planner_output.today:
        loop_result = study_loop.run(
            types.StudyLoopInput(
                item=item,
                course_rows=course_rows,
                progress=progress_rows,
            )
        )
        # write feedback back into the live progress list
        updated_map = {r.topic_id: r for r in loop_result.updated_progress}
        progress_rows = [
            updated_map.get(r.topic_id, r) for r in progress_rows
        ]
        # save the session recording
        recording.save(loop_result.recording, course_rows[0].course_id, validated_input.state_dir)
    progress_store.save(progress_rows, validated_input.state_dir)

    # ── 7. ShieldProxy — push today's items ───────────────────────────────────
    shield_result = shield_proxy.push(planner_output.today)

    # Rejected items go back to the planner.
    # The skeleton runs only one planning cycle; real version loops until
    # no rejections remain or the planner has nothing left to offer.
    if shield_result.rejected:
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

    # ── 8. OutputPort ─────────────────────────────────────────────────────────
    course_id = validated_input.content_package.course_id
    mastery_summary = {r.topic_id: r.mastery_score for r in progress_rows}

    progress_report = types.ProgressReport(
        course_id=course_id,
        date=today,
        mastery_summary=mastery_summary,
        pace_status=planner_output.pace.flag,
        warnings=planner_output.warnings,
    )

    engine_output = output_port.run(
        types.OutputPortInput(
            today_items=planner_output.today,
            progress_report=progress_report,
        ),
        shield_result=shield_result,
    )

    # ── 9. SwarmView — read-only snapshot (caller may use it) ─────────────────
    engine_output.swarm = swarm_view.snapshot(course_rows, progress_rows)

    return engine_output
