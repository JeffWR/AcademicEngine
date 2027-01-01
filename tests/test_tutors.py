"""
test_tutors.py — The two Claude tutors. Claude is always a stand-in: no key, no network, no cost.
"""

import json
from types import SimpleNamespace as Block

import pytest
from academic_engine import engine
from academic_engine.blocks import chat_tutor, claude_tutor
from academic_engine.teaching import lesson
from academic_engine.types import (
    ContentPackage, CourseRow, EngineInput, ProgressRow, StudyItem, StudyLoopInput, TopicItem,
    TutorUnavailable,
)

ROWS = [
    CourseRow("c-T01", "c", "Estimators", "lecture", "proof", {
        "key": "E[X̄] = μ", "questions": [{"prompt": "Is X̄ unbiased?", "answer": "Yes, by linearity"}],
    }, ["/Users/someone/private/slides.pdf", "https://example.edu/video"]),
    CourseRow("c-T02", "c", "Likelihood", "lecture", "calculation", {"key": "L(θ)"}),
    CourseRow("c-hw", "c", "Homework 1", "hw", "calculation", {"topics": ["c-T01"]}),
]
STUDIED = [
    ProgressRow("c-T01", "c", 0.9, 0.5, "2027-01-04", "2027-01-05", 1, 1, 2.5, ["bias of S²"], "Check n-1."),
    ProgressRow("c-T02", "c", 0.4, 0.4, "2027-01-04"),
]


def lesson_input(topic="c-T01", activity="learn", progress=(), **more):
    return StudyLoopInput(StudyItem(topic, "lecture", activity=activity), ROWS, list(progress), "2027-01-06", **more)


def marks(*pairs, feedback="Good."):
    return {
        "questions": [{"question": f"Q{n}", "first_try": a, "final": b} for n, (a, b) in enumerate(pairs, 1)],
        "feedback": feedback,
    }


GOOD = marks(("right", "right"), ("wrong", "right"))


class Student:
    def __init__(self, *answers):
        self.answers, self.shown, self.given = list(answers), [], []

    def show(self, text):
        self.shown.append(text)

    def ask(self, prompt):
        return self.answers.pop(0)

    def give(self, text):
        self.given.append(text)


class Claude:
    """Plays back replies, and keeps what it was sent."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, system, messages):
        self.sent.append((system, list(messages)))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def says(text):
    return Block(stop_reason="end_turn", content=[Block(type="thinking"), Block(type="text", text=text)])


def finishes(result):
    return Block(stop_reason="tool_use", content=[Block(type="tool_use", id="t1", input=result)])


# ── what Claude is told ───────────────────────────────────────────────────────

def test_briefing_has_the_content_and_the_students_history():
    text = lesson.briefing(lesson_input(activity="review", progress=STUDIED))
    for part in ("A review", "E[X̄] = μ", "Is X̄ unbiased?", "Yes, by linearity",
                 "50% on the first try", "Weak spot: bias of S²", "Check n-1.", "Likelihood: 40%"):
        assert part in text


def test_briefing_names_files_without_revealing_folders():
    text = lesson.briefing(lesson_input())
    assert "slides.pdf" in text and "https://example.edu/video" in text
    assert "/Users/" not in text


def test_homework_briefing_includes_the_topics_it_covers():
    assert "Estimators: E[X̄] = μ" in lesson.briefing(lesson_input("c-hw", "practice"))


def test_the_teaching_method_can_be_swapped(tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text("---\nname: socratic\n---\nOnly ever ask questions.")
    claude = Claude(finishes(GOOD))
    claude_tutor.run(lesson_input(method=str(skill)), Student(), claude)
    chat = chat_tutor.prompt(lesson_input(method=str(skill)))
    for text in (claude.sent[0][0], chat):
        assert "Only ever ask questions." in text
        assert "name: socratic" not in text and "Exam prep coach" not in text


def test_exam_prep_coach_is_the_default_and_ask_first_is_still_there():
    claude = Claude(finishes(GOOD))
    claude_tutor.run(lesson_input(), Student(), claude)
    for text in (claude.sent[0][0], chat_tutor.prompt(lesson_input())):
        assert "6-10 numbered questions per round" in text and "mark guesses with ?" in text
        assert "one question at a time" not in text.lower()          # would fight the rounds
    other = chat_tutor.prompt(lesson_input(method="ask-first"))
    assert "Ask before you explain" in other and "Exam prep coach" not in other


# ── scoring ───────────────────────────────────────────────────────────────────

def test_scores_follow_the_same_rule_as_the_self_marked_loop():
    out = lesson.outcome(lesson_input(), GOOD, "talk")
    assert out.recording.scores == [0.5, 0.9]
    assert out.update.weak_spots == ["Q2"] and out.passed


@pytest.mark.parametrize("bad", [
    {}, [], marks(), marks(("right", "right")), marks(("right", "great"), ("right", "right")),
    {"questions": ["Q1", "Q2"]}, {**GOOD, "feedback": 3}, marks((["right"], "right"), ("right", "right")),
])
def test_unusable_results_are_refused(bad):
    with pytest.raises(ValueError):
        lesson.outcome(lesson_input(), bad, "")


def test_one_question_is_enough_for_homework():
    assert lesson.outcome(lesson_input("c-hw", "practice"), marks(("right", "right")), "").passed


# ── through the API ───────────────────────────────────────────────────────────

def test_a_whole_session():
    claude, student = Claude(says("What is bias?"), says("And E[X̄]?"), finishes(GOOD)), Student("E[θ̂]-θ", "")
    out = claude_tutor.run(lesson_input(), student, claude)
    assert out.update.feedback == "Good." and "Good." in student.shown
    assert "What is bias?" in out.recording.transcript and "You: E[θ̂]-θ" in out.recording.transcript
    history = claude.sent[-1][1]
    assert [m["role"] for m in history] == ["user", "assistant", "user", "assistant", "user"]
    assert history[1]["content"][0].type == "thinking"                # replies go back whole
    assert history[4]["content"] == "(no answer)"                     # the API refuses empty messages
    assert len({system for system, _ in claude.sent}) == 1            # unchanged, so it stays cached


def test_a_bad_result_goes_back_to_claude_to_fix():
    claude = Claude(finishes(marks()), finishes(GOOD))
    assert claude_tutor.run(lesson_input(), Student(), claude).passed
    answer = claude.sent[1][1][-1]["content"][0]
    assert answer["is_error"] and answer["tool_use_id"] == "t1" and "at least 2" in answer["content"]


@pytest.mark.parametrize("reply", [
    finishes(marks()), Block(stop_reason="schema_enforcement_failed", content=[]),
])
def test_endless_bad_results_give_up(reply):
    with pytest.raises(TutorUnavailable, match="usable result"):
        claude_tutor.run(lesson_input(), Student(), Claude(*[reply] * 10))


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
def test_a_reply_that_is_cut_off_never_scores(reason):
    reply = finishes(GOOD)
    reply.stop_reason = reason
    with pytest.raises(TutorUnavailable, match=reason):
        claude_tutor.run(lesson_input(), Student(), Claude(reply))


def test_quit_keeps_the_conversation_but_no_score_and_q_is_an_answer():
    out = claude_tutor.run(lesson_input(), Student("q", "quit"), Claude(says("1 - p = ?"), says("Yes")))
    assert out.update is None and "You: q" in out.recording.transcript


def test_ctrl_c_while_claude_is_replying_keeps_the_conversation(tmp_path, monkeypatch):
    replies = [says("What is bias?")]

    def claude(system, messages):
        if not replies:
            raise KeyboardInterrupt
        return replies.pop()

    monkeypatch.setattr(claude_tutor, "connect", lambda: claude)
    item = TopicItem("c-T01", "c", "Estimators", "lecture", "proof", {})
    out = engine.study(
        EngineInput(ContentPackage("c", {}, [item]), [], str(tmp_path), today="2027-01-04"),
        "c-T01", Student("my answer"), loop=claude_tutor.run, fallback=chat_tutor.run,
    )
    saved = [p.read_text() for p in (tmp_path / "c" / "recordings").iterdir()]
    assert out.update is None and len(saved) == 1
    assert "What is bias?" in saved[0] and "You: my answer" in saved[0]


def test_the_chat_takes_over_where_the_api_stopped(tmp_path, monkeypatch):
    claude = Claude(says("What is bias?"), TutorUnavailable("the API limit is reached for now"))
    monkeypatch.setattr(claude_tutor, "connect", lambda: claude)
    student = Student("no idea", "RESULT " + json.dumps(GOOD))
    item = TopicItem("c-T01", "c", "Estimators", "lecture", "proof", {})
    out = engine.study(
        EngineInput(ContentPackage("c", {}, [item]), [], str(tmp_path), today="2027-01-04"),
        "c-T01", student, loop=claude_tutor.run, fallback=chat_tutor.run,
    )
    assert out.passed
    assert any("limit is reached" in text for text in student.shown)
    assert "You: no idea" in student.given[0] and "You: no idea" in out.recording.transcript


# ── through a chat ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("pasted", [
    ["RESULT " + json.dumps(GOOD)],
    ["```", json.dumps(GOOD)],                                          # first line is not it: asked again
    json.dumps(GOOD, indent=1).split("\n"),                             # spread over many lines
    ["RESULT {\"questions\": oops}", "RESULT " + json.dumps(GOOD)],
])
def test_pasted_results_are_read(pasted):
    out = chat_tutor.run(lesson_input(), Student(*pasted))
    assert out.recording.scores == [0.5, 0.9]


def test_leaving_the_chat_scores_nothing():
    assert chat_tutor.run(lesson_input(), Student("quit")).update is None


# ── the real SDK, talking to a stand-in server ────────────────────────────────

def real_send(monkeypatch, status, body, seen=None):
    anthropic = pytest.importorskip("anthropic")
    import httpx2

    def server(request):
        if seen is not None:
            seen.append((dict(request.headers), json.loads(request.content)))
        return httpx2.Response(status, json=body)

    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(server))
    real = anthropic.Anthropic
    monkeypatch.setattr(anthropic, "Anthropic", lambda: real(api_key="test", http_client=http, max_retries=0))
    return claude_tutor.connect()


def test_real_sdk_sends_the_request_and_reads_the_result(monkeypatch):
    seen = []
    send = real_send(monkeypatch, 200, {
        "id": "m", "type": "message", "role": "assistant", "model": claude_tutor.MODEL,
        "stop_reason": "tool_use", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
        "content": [{"type": "tool_use", "id": "t1", "name": "finish_session", "input": GOOD}],
    }, seen)
    assert claude_tutor.run(lesson_input(), Student(), send).passed
    headers, request = seen[0]
    assert request["model"] == "claude-opus-5-6" and request["tools"][0]["strict"] is True
    assert request["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]


@pytest.mark.parametrize("status, message", [
    (401, "key was refused"), (403, "isn't allowed"), (429, "limit is reached"),
    (400, "credit balance is too low"), (529, "answered 529"),
])
def test_real_sdk_errors_become_plain_reasons(monkeypatch, status, message):
    send = real_send(monkeypatch, status, {
        "type": "error", "error": {"type": "x", "message": "Your credit balance is too low"},
    })
    with pytest.raises(TutorUnavailable, match=message):
        claude_tutor.run(lesson_input(), Student(), send)


def test_real_sdk_without_a_key_says_so(monkeypatch, tmp_path):
    pytest.importorskip("anthropic")
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))                            # no saved sign-in either
    with pytest.raises(TutorUnavailable, match="no API key is set"):
        claude_tutor.run(lesson_input(), Student(), claude_tutor.connect())
