"""
claude_tutor.py — A study loop taught by Claude, through the Claude API.

IN:  StudyLoopInput  (item, course_rows, progress, today, method) + a Student
OUT: StudyLoopOutput (update, recording, passed)     same shape as study_loop.py

Claude gets the teaching method, the topic and your progress, then teaches and
quizzes you. It ends by calling finish_session with a mark
for every question and a note for next time; lesson.py turns that into scores.

If the API can't be used, TutorUnavailable says why and carries the conversation
so far, so another tutor can take over.

The key is never in the code: the Claude SDK reads ANTHROPIC_API_KEY itself.
"""

from collections.abc import Callable
from typing import Any

from academic_engine.teaching import lesson
from academic_engine.teaching.conversation import STOP, Conversation, Stopped, Student
from academic_engine.types import StudyLoopInput, StudyLoopOutput, TutorUnavailable

MODEL = "claude-opus-5-6"
MAX_TOKENS = 16000          # room for one reply, including Claude's thinking
MAX_BAD_RESULTS = 3         # unusable results in a row before giving up

FINISH_TOOL = {
    "name": "finish_session",
    "description": (
        "End the session and save the result. Call it once, when the method says to finish or the "
        "student asks to wrap up, and only after at least two questions (one for homework)."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "description": "Every question you marked, in order. Leave out the opening check of what they know.",
                "items": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "The question in a few words"},
                        "first_try": {"type": "string", "enum": ["right", "partly", "wrong"]},
                        "final": {
                            "type": "string",
                            "enum": ["right", "partly", "wrong"],
                            "description": "After retests. The same as first_try if there was none.",
                        },
                    },
                    "required": ["question", "first_try", "final"],
                    "additionalProperties": False,
                },
            },
            "feedback": {
                "type": "string",
                "description": (
                    "Two to four sentences to the student: what is solid, what is shaky and why, and "
                    "what to do next. It is shown now and given to the tutor next time."
                ),
            },
        },
        "required": ["questions", "feedback"],
        "additionalProperties": False,
    },
}

TERMINAL = (
    "The student reads plain text in a terminal: write maths with Unicode symbols, not LaTeX, and "
    "don't use Markdown, even for tables; use one line per item. They can only send one line at a "
    "time, so when you ask several questions, number them and ask for answers like: 1: ... 2: ... "
    "Keep each message short. When the session is over, call finish_session and "
    "put your closing words in its feedback."
)

Send = Callable[[str, list[dict]], Any]     # (system prompt, messages) -> Claude's reply


def run(loop_input: StudyLoopInput, student: Student, send: Send | None = None) -> StudyLoopOutput:
    talk = Conversation(student)
    try:
        return _teach(loop_input, talk, send or connect())
    except (Stopped, KeyboardInterrupt):        # Ctrl-C while Claude is replying counts as quit
        talk.show("Stopped.")
        return lesson.unscored(loop_input, talk.transcript)
    except TutorUnavailable as problem:
        problem.so_far = talk.transcript
        raise


def _teach(loop_input: StudyLoopInput, talk: Conversation, send: Send) -> StudyLoopOutput:
    system = "\n\n".join([lesson.RULES, TERMINAL, lesson.method(loop_input.method), lesson.briefing(loop_input)])
    messages: list[dict] = [{"role": "user", "content": "I'm ready. Let's start."}]
    talk.student.show(f"Claude is your tutor. Say so when you want to wrap up, or type {STOP} to leave without a score.")
    bad_results = 0

    while True:
        reply = send(system, messages)
        if reply.stop_reason == "schema_enforcement_failed":        # unusable: ask again
            bad_results += 1
            if bad_results >= MAX_BAD_RESULTS:
                raise TutorUnavailable("Claude couldn't write a usable result")
            continue
        if reply.stop_reason not in ("end_turn", "tool_use"):
            raise TutorUnavailable(f"Claude's reply ended early ({reply.stop_reason})")

        # The whole reply goes back unchanged each time; the API rejects an edited history.
        messages.append({"role": "assistant", "content": reply.content})
        text = "\n".join(block.text for block in reply.content if block.type == "text").strip()
        if text:
            talk.show(text)

        calls = [block for block in reply.content if block.type == "tool_use"]
        if not calls:
            messages.append({"role": "user", "content": talk.ask("You: ") or "(no answer)"})
            continue
        try:
            output = lesson.outcome(loop_input, calls[0].input, talk.transcript)
        except ValueError as problem:
            bad_results += 1
            if bad_results >= MAX_BAD_RESULTS:
                raise TutorUnavailable("Claude couldn't write a usable result") from None
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": call.id, "is_error": True,
                 "content": f"Not saved: {problem}. Fix it, or carry on teaching."}
                for call in calls
            ]})
            continue
        talk.student.show(output.update.feedback)
        return output


def connect() -> Send:
    """The real connection. Every way it can fail becomes one TutorUnavailable with a plain reason."""
    try:
        import anthropic
    except ImportError:
        raise TutorUnavailable("the Claude SDK isn't installed (pip install anthropic)") from None

    try:
        client = anthropic.Anthropic()
    except anthropic.AnthropicError as error:
        raise TutorUnavailable(f"the Claude sign-in doesn't work: {error}") from None

    def send(system: str, messages: list[dict]) -> Any:
        try:
            return client.beta.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=messages,
                tools=[FINISH_TOOL],
                output_config={"effort": "medium"},
                # Keeps the lesson cached for an hour, since working on paper takes longer
                # than the usual five minutes. Repeats then cost a fraction of the price.
                cache_control={"type": "ephemeral", "ttl": "1h"},
                # If a safety filter wrongly stops a reply, another Claude model answers instead.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except TypeError as error:
            if "authentication" not in str(error):
                raise
            raise TutorUnavailable("no API key is set (ANTHROPIC_API_KEY)") from None
        except anthropic.AuthenticationError:
            raise TutorUnavailable("the API key was refused") from None
        except anthropic.PermissionDeniedError as error:
            raise TutorUnavailable(f"the API key isn't allowed to do this: {error.message}") from None
        except anthropic.RateLimitError:
            raise TutorUnavailable("the API limit is reached for now") from None
        except anthropic.APIStatusError as error:       # includes running out of credit
            raise TutorUnavailable(f"the API answered {error.status_code}: {error.message}") from None
        except anthropic.APIConnectionError:
            raise TutorUnavailable("the API can't be reached; check your internet connection") from None

    return send
