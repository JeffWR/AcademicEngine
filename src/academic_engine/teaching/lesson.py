"""
lesson.py — What both Claude tutors share: what Claude is told, and how its result is read.

method()    the teaching method, from a file you can swap
briefing()  the topic, the worked answers and your progress, as text
outcome()   Claude's result, checked and turned into a StudyLoopOutput

Claude marks each question right, partly or wrong. The scores are worked out here,
by the same rule as the self-marked loop, so every kind of session is comparable.
"""

import uuid
from datetime import datetime
from pathlib import Path

from academic_engine.types import (
    GOAL_MASTERY,
    RETEST_CREDIT,
    CourseRow,
    ProgressUpdate,
    RecordingEntry,
    StudyLoopInput,
    StudyLoopOutput,
)

METHODS = Path(__file__).parent / "methods"     # the built-in ones, used by name
DEFAULT_METHOD = "exam-prep-coach"
MARKS = {"right": 1.0, "partly": 0.5, "wrong": 0.0}

RULES = """\
You are tutoring one student, in one session, on the item below. Follow the teaching method.
- After asking, wait for the answers. Never answer for the student.
- You have only this conversation. Where the method calls for a file, a web page or a tracker, do the nearest thing in text; progress is saved for you.
- The worked answers below are for you. Don't show one before the student has tried.
- If something in the material looks wrong, say so and teach the correct version.
- Judge each answer on its reasoning, and be honest: a generous mark hides a weak spot."""


def method(path: str = "") -> str:
    """
    The teaching method's text, from a built-in name or a file. A skill file's
    settings block (between --- lines) is left out.
    """
    path = path or DEFAULT_METHOD
    built_in = METHODS / f"{path}.md"
    try:
        text = (built_in if built_in.exists() else Path(path)).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"Can't read the teaching method '{path}': {error}") from None
    if text.startswith("---\n") and "\n---" in text[4:]:
        text = text[4:].split("\n---", 1)[1].strip()
    if not text:
        raise ValueError(f"The teaching method '{path}' is empty")
    return text


def briefing(loop_input: StudyLoopInput) -> str:
    row = _row(loop_input)
    names = {r.topic_id: r.subtopic for r in loop_input.course_rows}
    progress = {p.topic_id: p for p in loop_input.progress}
    parts = [f"# This session\n{_ACTIVITY[loop_input.item.activity]}: {row.subtopic} ({row.kind})"]

    if row.details.get("key"):
        parts.append(f"# Key facts\n{row.details['key']}")
    covered = [r for r in loop_input.course_rows if r.topic_id in row.details.get("topics", [])]
    if covered:
        parts.append("# Topics it covers\n" + "\n".join(
            f"- {r.subtopic}: {r.details.get('key', '')}" for r in covered
        ))
    if row.details.get("questions"):
        parts.append("# Practice questions with worked answers\n" + "\n".join(
            f"- {q['prompt']}\n  Answer: {q['answer']}" for q in row.details["questions"]
        ))
    if row.resource_refs:
        parts.append(
            "# The student's own resources (you can't open files; point to them by name)\n"
            + "\n".join(f"- {_name(ref)}" for ref in row.resource_refs)
        )

    mine = progress.get(row.topic_id)
    if mine and mine.last_reviewed:
        lines = [
            f"Last studied {mine.last_reviewed}: {mine.last_score:.0%} on the first try, "
            f"{mine.mastery_score:.0%} by the end."
        ]
        lines += [f"- Weak spot: {spot}" for spot in mine.weak_spots]
        if mine.feedback:
            lines.append(f"Tutor's note: {mine.feedback}")
        parts.append("# The student on this item\n" + "\n".join(lines))
    else:
        parts.append("# The student on this item\nNot studied yet.")
    others = [
        f"- {names[p.topic_id]}: {p.mastery_score:.0%}"
        for p in loop_input.progress
        if p.last_reviewed and p.topic_id in names and p.topic_id != row.topic_id
    ]
    if others:
        parts.append("# The student on the rest of the course\n" + "\n".join(others))
    if loop_input.so_far:
        parts.append(
            "# This session so far\nIt was cut off. Carry on from here, and count these questions too.\n"
            + loop_input.so_far
        )
    return "\n\n".join(parts)


def outcome(loop_input: StudyLoopInput, result: dict, transcript: str) -> StudyLoopOutput:
    """Raises ValueError, with a message Claude or the student can act on, if the result is unusable."""
    questions, feedback = _checked(result, minimum=1 if loop_input.item.activity == "practice" else 2)
    first = [MARKS[q["first_try"]] for q in questions]
    final = [
        max(mark, MARKS[q["final"]] * RETEST_CREDIT) for mark, q in zip(first, questions)
    ]
    scores = [round(sum(marks) / len(marks), 2) for marks in (first, final)]
    weak_spots = [q["question"] for mark, q in zip(first, questions) if mark < 1]
    row = _row(loop_input)
    return StudyLoopOutput(
        update=ProgressUpdate(
            topic_id=row.topic_id,
            course_id=row.course_id,
            new_mastery_score=scores[1],
            new_last_score=scores[0],
            reviewed_on=loop_input.today,
            weak_spots=weak_spots,
            feedback=feedback,
        ),
        recording=_recording(row, transcript, scores, weak_spots, feedback),
        passed=scores[1] >= GOAL_MASTERY,
    )


def unscored(loop_input: StudyLoopInput, transcript: str) -> StudyLoopOutput:
    """A session that was stopped early: keep the conversation, change no score."""
    return StudyLoopOutput(None, _recording(_row(loop_input), transcript, [], [], ""), False)


# ── helpers ───────────────────────────────────────────────────────────────────

_ACTIVITY = {"learn": "A new topic", "review": "A review", "practice": "Homework or a practice exam"}


def _row(loop_input: StudyLoopInput) -> CourseRow:
    return next(r for r in loop_input.course_rows if r.topic_id == loop_input.item.topic_id)


def _name(ref: str) -> str:
    """Web links as they are; for files only the name, since the folder is nobody's business."""
    return ref if ref.startswith("http") else Path(ref).name


def _checked(result: dict, minimum: int) -> tuple[list[dict], str]:
    questions = result.get("questions") if isinstance(result, dict) else None
    if not isinstance(questions, list) or len(questions) < minimum:
        raise ValueError(f"the result needs a list of at least {minimum} questions")
    for q in questions:
        if not isinstance(q, dict) or not isinstance(q.get("question"), str) or not q["question"]:
            raise ValueError("every question needs its text in 'question'")
        for name in ("first_try", "final"):
            if q.get(name) not in list(MARKS):
                raise ValueError(f"'{name}' must be right, partly or wrong, not {q.get(name)!r}")
    feedback = result.get("feedback", "")
    if not isinstance(feedback, str):
        raise ValueError("'feedback' must be text")
    return questions, feedback


def _recording(
    row: CourseRow, transcript: str, scores: list[float], weak_spots: list[str], feedback: str
) -> RecordingEntry:
    return RecordingEntry(
        session_id=str(uuid.uuid4()),
        timestamp=datetime.now().astimezone().isoformat(),
        topic_id=row.topic_id,
        transcript=transcript,
        scores=scores,
        weak_spots=weak_spots,
        feedback=feedback,
    )
