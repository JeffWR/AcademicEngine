"""
study_loop.py — One study session on one item, marked by yourself. Needs no AI.

IN:  StudyLoopInput  (item, course_rows, progress, today) + a Student to talk to
OUT: StudyLoopOutput (update, recording, passed)

A session:
  1. Learning: show the key facts and resources. Reviewing: go straight to the
     test, because recalling first works better than rereading.
  2. Test with the topic's questions. You answer, see the worked answer, and
     mark yourself.
  3. Explain each weak spot, then retest only those.
  4. Repeat until nothing is missed, or MAX_ROUNDS.

Homework and practice exams are done on paper; you enter your score.
Typing quit stops. Stopping during the first test saves the recording but no
score, because a half-finished test says nothing reliable.

This block saves nothing itself; engine.py does.
"""

import uuid
from datetime import datetime

from academic_engine.teaching.conversation import STOP, Conversation, Stopped, Student
from academic_engine.types import (
    GOAL_MASTERY,
    RETEST_CREDIT,
    CourseRow,
    ProgressUpdate,
    RecordingEntry,
    StudyLoopInput,
    StudyLoopOutput,
)

MAX_ROUNDS = 4
MARKS = {"1": 1.0, "0.5": 0.5, "0": 0.0}


def run(loop_input: StudyLoopInput, student: Student) -> StudyLoopOutput:
    row = next(r for r in loop_input.course_rows if r.topic_id == loop_input.item.topic_id)
    talk = Conversation(student)
    scores: list[float] = []        # overall score after each round
    weak_spots: list[str] = []      # questions missed on the first try

    try:
        if loop_input.item.activity == "practice":
            _practice(row, talk, scores)
        else:
            if loop_input.item.activity == "learn":
                _teach(row, talk)
            _test_until_done(row, talk, scores, weak_spots)
    except Stopped:
        talk.show("Stopped.")

    update = None
    if scores:
        update = ProgressUpdate(
            topic_id=row.topic_id,
            course_id=row.course_id,
            new_mastery_score=round(scores[-1], 2),
            new_last_score=round(scores[0], 2),
            reviewed_on=loop_input.today,
            weak_spots=weak_spots,
        )

    return StudyLoopOutput(
        update=update,
        recording=RecordingEntry(
            session_id=str(uuid.uuid4()),
            timestamp=datetime.now().astimezone().isoformat(),
            topic_id=row.topic_id,
            transcript=talk.transcript,
            scores=scores,
            weak_spots=weak_spots,
        ),
        passed=bool(scores) and scores[-1] >= GOAL_MASTERY,
    )


# ── the parts of a session ────────────────────────────────────────────────────

def _teach(row: CourseRow, talk: Conversation) -> None:
    talk.show(f"{row.subtopic} ({row.kind})")
    if row.details.get("key"):
        talk.show(f"Key facts: {row.details['key']}")
    _show_resources(row, talk)
    talk.ask(f"Study this, then press Enter for the test ({STOP} to stop): ")


def _test_until_done(
    row: CourseRow, talk: Conversation, scores: list[float], weak_spots: list[str]
) -> None:
    questions = _questions(row)
    credit = [0.0] * len(questions)
    to_ask = list(range(len(questions)))

    for round_number in range(1, MAX_ROUNDS + 1):
        missed = []
        for i in to_ask:
            mark = _ask_question(questions[i], talk)
            if mark < 1:
                missed.append(i)
            credit[i] = mark if round_number == 1 else max(credit[i], mark * RETEST_CREDIT)
        scores.append(sum(credit) / len(credit))
        if round_number == 1:
            weak_spots.extend(questions[i]["prompt"] for i in missed)
        if not missed or round_number == MAX_ROUNDS:
            return
        for i in missed:
            _explain(row, questions[i], talk)
        to_ask = missed


def _ask_question(question: dict, talk: Conversation) -> float:
    talk.ask(f"Question: {question['prompt']}\nYour answer: ")
    talk.show(f"Worked answer: {question['answer']}")
    while True:
        mark = talk.ask("Mark yourself (1 right, 0.5 partly, 0 wrong): ")
        if mark in MARKS:
            return MARKS[mark]


def _explain(row: CourseRow, question: dict, talk: Conversation) -> None:
    talk.show(f"Weak spot: {question['prompt']}\nHow it works: {question['answer']}")
    if row.details.get("key"):
        talk.show(f"Key facts: {row.details['key']}")
    _show_resources(row, talk)
    talk.ask("Redo it on paper without looking, then press Enter to be retested: ")


def _practice(row: CourseRow, talk: Conversation, scores: list[float]) -> None:
    talk.show(f"{row.subtopic}: do this on paper, then check it against the solutions if there are any.")
    _show_resources(row, talk)
    while True:
        answer = talk.ask(f"Your score in percent, 0-100 ({STOP} to stop): ").rstrip("%")
        if answer.isdigit() and int(answer) <= 100:
            scores.append(int(answer) / 100)
            return


# ── helpers ───────────────────────────────────────────────────────────────────

def _questions(row: CourseRow) -> list[dict]:
    """The topic's own questions. Topics with fewer than two also get a recall question."""
    questions = list(row.details.get("questions", []))
    if len(questions) < 2:
        questions.append({
            "prompt": f"From memory, write down the key facts for: {row.subtopic}",
            "answer": row.details.get("key") or "Check yourself against the resources for this topic.",
        })
    return questions


def _show_resources(row: CourseRow, talk: Conversation) -> None:
    if row.resource_refs:
        talk.show("Resources:\n" + "\n".join(f"  {ref}" for ref in row.resource_refs))
