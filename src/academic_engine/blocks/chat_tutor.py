"""
chat_tutor.py — The free study loop: you do the session in a Claude chat.

IN:  StudyLoopInput  + a Student
OUT: StudyLoopOutput (update, recording, passed)     same shape as study_loop.py

It gives you one prompt with the method, the topic and your progress. You paste
that into a chat, study there, and paste Claude's RESULT line back here. The
result is checked and saved exactly like one from the API.

The chat itself stays in Claude; the recording holds only what came back.
"""

import json

from academic_engine.teaching import lesson
from academic_engine.teaching.conversation import STOP, Conversation, Stopped, Student
from academic_engine.types import StudyLoopInput, StudyLoopOutput

RESULT_RULE = """\
# How to end
When the method says to finish, or I ask to wrap up, give me feedback and then one code block with a single line in exactly this form, listing every question you marked:
RESULT {"questions": [{"question": "the question in a few words", "first_try": "right", "final": "right"}], "feedback": "two to four sentences on what is solid, what is shaky and why, and what to do next"}
Marks are "right", "partly" or "wrong". "final" is the mark after retests, or the same as first_try if there was none. Leave out the opening check of what I know. Start the session now with your first question."""


def prompt(loop_input: StudyLoopInput) -> str:
    return "\n\n".join([
        lesson.RULES, lesson.method(loop_input.method), lesson.briefing(loop_input), RESULT_RULE,
    ])


def run(loop_input: StudyLoopInput, student: Student) -> StudyLoopOutput:
    talk = Conversation(student)
    if loop_input.so_far:
        talk.lines.append(loop_input.so_far)
    talk.lines.append("(Taught in a Claude chat. Only the result was brought back.)")
    student.show("Paste this prompt into a new chat at claude.ai and do the session there:")
    student.give(prompt(loop_input))
    try:
        while True:
            pasted = _paste(talk)
            try:
                output = lesson.outcome(loop_input, _read(pasted), talk.transcript)
            except ValueError as problem:
                student.show(f"That can't be used: {problem}. Ask Claude for the RESULT line again.")
                continue
            student.show(output.update.feedback)
            return output
    except Stopped:
        return lesson.unscored(loop_input, talk.transcript)


def _paste(talk: Conversation) -> str:
    """One paste, even when it arrives as several lines."""
    text = talk.ask(f"When you're done, paste Claude's RESULT line here ({STOP} to leave): ")
    while text.count("{") > text.count("}"):
        text += "\n" + talk.ask("")
    return text


def _read(pasted: str) -> dict:
    start, end = pasted.find("{"), pasted.rfind("}")
    if start < 0 or end < start:
        raise ValueError("there is no result in it")
    try:
        return json.loads(pasted[start : end + 1], strict=False)    # allows a line break inside text
    except json.JSONDecodeError:
        raise ValueError("the result is cut off or changed") from None
