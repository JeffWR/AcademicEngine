"""
publishing.py — Lets you study somewhere other than this computer, such as a web page.

publish()  1. collects the sessions that were finished there: scores, progress, recording
           2. plans again with the new progress
           3. sends out the week's plan, and every item with the tutor's instructions

The other side only needs the four kinds of row described in supabase/schema.sql. It
shows the plan, gives an item's instructions to Claude, and saves the conversation with
Claude's marks. Scores, review dates and planning all stay here.

Desk is the place both sides can reach. SupabaseDesk is the only one so far.
"""

from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timezone
from typing import Any, Protocol

from academic_engine import engine
from academic_engine.stores.storage import Storage
from academic_engine.teaching import lesson
from academic_engine.types import CourseRow, EngineInput, EngineOutput, StudyLoopInput, StudyLoopOutput

ITEMS = "academic_items"
PLAN = "academic_plan"
SESSIONS = "academic_sessions"

WEB = (
    "The student reads your messages on a web page that shows Markdown and equations. Write maths as "
    "LaTeX between dollar signs, and a real dollar sign as \\$. They type plain text, so accept maths "
    "typed in any readable way, and ask if you can't tell what they mean. Number your questions. "
    "Keep each message short. When the session is over, call finish_session and put your closing "
    "words in its feedback."
)


class Desk(Protocol):
    def waiting(self, course_id: str) -> list[dict]: ...        # ended sessions, oldest first
    def mark_collected(self, session_id: str) -> None: ...
    def send(self, course_id: str, items: list[dict], plan: dict) -> None: ...


class SupabaseDesk:
    def __init__(self, client: Any):
        self.client = client

    def waiting(self, course_id: str) -> list[dict]:
        answer = (
            self.client.table(SESSIONS).select("*").eq("course_id", course_id)
            .in_("status", ["finished", "stopped"]).is_("collected_at", "null")
            .order("ended_at").execute()
        )
        return answer.data

    def mark_collected(self, session_id: str) -> None:
        self.client.table(SESSIONS).update({"collected_at": _now()}).eq("session_id", session_id).execute()

    def send(self, course_id: str, items: list[dict], plan: dict) -> None:
        # Items first, so the plan never names an item that isn't there yet.
        self.client.table(ITEMS).upsert(items, on_conflict="course_id,topic_id").execute()
        self.client.table(PLAN).upsert(
            {"course_id": course_id, "published_at": _now(), "plan": plan}, on_conflict="course_id"
        ).execute()


def publish(
    engine_input: EngineInput,
    storage: Storage,
    desk: Desk,
    method: str = "",
    collected: Callable[[dict, StudyLoopInput, StudyLoopOutput], None] = lambda *_: None,
) -> EngineOutput:
    """`collected` is told about each session, for a log."""
    course_id = engine_input.content_package.course_id
    for session in desk.waiting(course_id):
        loop_input = engine.session_inputs(engine_input, storage).get(session["topic_id"])
        if loop_input is None:                  # no longer in the course: leave it where it is
            continue
        result = _result(session, loop_input)
        engine.save(result, loop_input, storage)
        desk.mark_collected(session["session_id"])
        collected(session, loop_input, result)

    output = engine.run(engine_input, storage=storage)
    inputs = engine.session_inputs(engine_input, storage, method)
    desk.send(course_id, [_item(i) for i in inputs.values()], _plan(output, inputs))
    return output


# ── coming in ─────────────────────────────────────────────────────────────────

def _result(session: dict, loop_input: StudyLoopInput) -> StudyLoopOutput:
    """One ended session, scored by the same rules as every other study loop."""
    loop_input = replace(
        loop_input, today=session["day"], item=replace(loop_input.item, activity=session["activity"])
    )
    text = transcript(session["messages"] or [])
    result = lesson.unscored(loop_input, text)
    if session["status"] == "finished":
        try:
            result = lesson.outcome(loop_input, session["result"], text)
        except ValueError:
            pass                                # unusable marks: keep the conversation, change no score
    result.recording = replace(
        result.recording, session_id=session["session_id"], timestamp=session["ended_at"]
    )
    return result


def transcript(messages: list[dict]) -> str:
    """What was said, without Claude's thinking and tool calls."""
    lines = []
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            texts = [content]
        else:
            texts = [block["text"] for block in content if block.get("type") == "text"]
        text = "\n".join(texts).strip()
        if text:
            lines.append(f"You: {text}" if message["role"] == "user" else text)
    return "\n".join(lines)


# ── going out ─────────────────────────────────────────────────────────────────

def _item(loop_input: StudyLoopInput) -> dict:
    row = _row(loop_input)
    return {
        "course_id": row.course_id,
        "topic_id": row.topic_id,
        "title": row.subtopic,
        "content_type": row.content_type,
        "activity": loop_input.item.activity,
        "instructions": "\n\n".join(
            [lesson.RULES, WEB, lesson.method(loop_input.method), lesson.briefing(loop_input)]
        ),
    }


def _plan(output: EngineOutput, inputs: dict[str, StudyLoopInput]) -> dict:
    report = output.progress_report
    # Today is what Shield accepted; the other days are still only planned.
    week = output.pushed_items + [i for i in report.this_week if i.day != report.date]
    return {
        "date": report.date,
        "week": [
            {"day": i.day, "topic_id": i.topic_id, "activity": i.activity,
             "title": _row(inputs[i.topic_id]).subtopic, "minutes": i.duration_minutes, "why": i.why}
            for i in week
        ],
        "pace": asdict(report.pace),
        "warnings": report.warnings,
        "mastery": report.mastery_summary,
    }


def _row(loop_input: StudyLoopInput) -> CourseRow:
    return next(r for r in loop_input.course_rows if r.topic_id == loop_input.item.topic_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
