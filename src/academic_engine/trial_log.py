"""
trial_log.py — Keeps what happened while you use the system, so you can review it later.

TrialLog   writes one line per event to <state folder>/trial_log.jsonl
report()   reads that file and sums up the last days as Markdown

Events: command, plan, session, switch (of tutor), error. What publish does by itself is
marked automatic, so a day only counts as used when you did something.
It only watches. Nothing reads the log to make a decision, and a log that can't be
written never stops a study session. Conversations and keys are never written here.
"""

import json
import os
import sys
from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from academic_engine import days_off
from academic_engine.types import EngineOutput, StudyLoopInput, StudyLoopOutput, TutorUnavailable

FILE = "trial_log.jsonl"
SECRETS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "SUPABASE_SECRET_KEY")

Loop = Callable[[StudyLoopInput, Any], StudyLoopOutput]


# ── writing ───────────────────────────────────────────────────────────────────

class TrialLog:
    def __init__(self, state_dir: str, day: str):
        self.path = Path(state_dir) / FILE if state_dir else None     # "" = keep nothing
        self.day = day if _is_day(day) else date.today().isoformat()

    def add(self, event: str, **data: Any) -> None:
        if self.path is None:
            return
        entry = {"at": _now().isoformat(timespec="seconds"), "day": self.day, "event": event, **data}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except (OSError, TypeError, ValueError) as problem:
            print(f"(Trial log not written: {problem})", file=sys.stderr)

    def plan(self, output: EngineOutput, **data: Any) -> None:
        progress = output.progress_report
        self.add(
            "plan",
            items=[{"activity": i.activity, "topic": i.topic_id} for i in output.pushed_items],
            pace=progress.pace_status,
            topics_left=progress.pace.topics_remaining,
            bad_weeks_ok={
                "sick": progress.stress_test.sick_one_week_ok,
                "unmotivated": progress.stress_test.unmotivated_one_week_ok,
                "both": progress.stress_test.both_ok,
            },
            warnings=progress.warnings,
            rejected=[
                {"activity": r.item.activity, "topic": r.item.topic_id, "reason": r.reason}
                for r in output.rejected_items
            ],
            **data,
        )

    def error(self, problem: BaseException, **data: Any) -> None:
        self.add("error", type=type(problem).__name__, message=_without_secrets(str(problem)), **data)

    def web_session(self, session: dict, result: StudyLoopOutput) -> None:
        """A session that took place on a web page, noted on the day it was done."""
        began, ended = (datetime.fromisoformat(session[k]) for k in ("started_at", "ended_at"))
        self._session(
            session["topic_id"], session["activity"], "web", (ended - began).total_seconds(), result,
            day=session["day"],
        )

    def _session(
        self, topic: str, activity: str, tutor: str, seconds: float, result: StudyLoopOutput, **data: Any
    ) -> None:
        update = result.update
        self.add(
            "session",
            topic=topic,
            activity=activity,
            tutor=tutor,
            minutes=round(seconds / 60, 1),
            first_try=update.new_last_score if update else None,     # None = no score
            final=update.new_mastery_score if update else None,
            passed=result.passed,
            weak_spots=result.recording.weak_spots,
            feedback=result.recording.feedback,
            **data,
        )

    def watch(self, *tutors: tuple[str, Loop] | None) -> list[Loop | None]:
        """The same study loops, each noting what it did. The clock runs across a switch of tutor."""
        began: list[datetime] = []

        def watched(name: str, loop: Loop) -> Loop:
            def run(loop_input: StudyLoopInput, student: Any) -> StudyLoopOutput:
                began.append(_now())
                try:
                    result = loop(loop_input, student)
                except TutorUnavailable as problem:
                    self.add("switch", topic=loop_input.item.topic_id, tutor=name,
                             reason=_without_secrets(str(problem)))
                    raise
                item = loop_input.item
                self._session(
                    item.topic_id, item.activity, name, (_now() - began[0]).total_seconds(), result
                )
                return result
            return run

        return [watched(*tutor) if tutor else None for tutor in tutors]


def _now() -> datetime:
    return datetime.now().astimezone()


def _without_secrets(text: str) -> str:
    for name in SECRETS:
        if os.environ.get(name):
            text = text.replace(os.environ[name], f"[{name}]")
    return text


def _is_day(text: Any) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except (TypeError, ValueError):
        return False


# ── the review ────────────────────────────────────────────────────────────────

def report(state_dir: str, until: str, days: int = 14) -> str:
    """What happened in the `days` days up to and including `until`."""
    if not _is_day(until):
        raise ValueError(f"'{until}' is not a YYYY-MM-DD date")
    if days < 1:
        raise ValueError("--days must be at least 1")
    everything, damaged = _read(Path(state_dir) / FILE)
    last = date.fromisoformat(until)
    earliest = (last - timedelta(days=days - 1)).isoformat()
    events = [e for e in everything if earliest <= e["day"] <= until]
    note = [f"{damaged} damaged lines in the log were skipped."] if damaged else []
    if not events:
        return "\n\n".join([f"# Trial report, {earliest} to {until}", "Nothing was recorded in these days.", *note])

    # Days before you first used the system don't count as missed.
    first = max(earliest, min(e["day"] for e in everything))
    window = [
        (date.fromisoformat(first) + timedelta(days=n)).isoformat()
        for n in range((last - date.fromisoformat(first)).days + 1)
    ]
    plans, sessions, switches, errors = (
        [e for e in events if e["event"] == kind] for kind in ("plan", "session", "switch", "error")
    )
    return "\n\n".join([
        f"# Trial report, {first} to {until}",
        _days(window, until, events, days_off.load(state_dir)),
        _day_table(window, plans, sessions),
        _sessions(sessions),
        _weak_spots(sessions),
        _pace(plans),
        _section("Shield rejections", sorted({
            f"{e['day']}: {r['activity']} {_short(r['topic'])}, {r['reason']}"
            for e in plans for r in e.get("rejected", [])
        })),
        _section("Tutor switches", [
            f"{e['day']}: {_short(e['topic'])}, {e['tutor']} stopped because {e['reason']}" for e in switches
        ]),
        _section("Errors", [f"{e['day']}: {e['type']}: {e['message']}" for e in errors]),
        *note,
    ])


def _read(path: Path) -> tuple[list[dict], int]:
    """Every usable line, and how many were not."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return [], 0
    except OSError as problem:
        raise ValueError(f"Can't read the trial log: {problem}") from None
    events, damaged = [], 0
    for line in filter(str.strip, lines):
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if isinstance(event, dict) and _is_day(event.get("day")) and set(event) >= _NEEDED.get(event.get("event"), {""}):
            events.append(event)
        else:
            damaged += 1
    return events, damaged


_NEEDED = {
    "command": {"command"},
    "plan": {"items", "pace", "topics_left", "bad_weeks_ok"},
    "session": {"topic", "activity", "tutor", "minutes", "first_try", "final", "passed", "weak_spots", "feedback"},
    "switch": {"topic", "tutor", "reason"},
    "error": {"type", "message"},
}


def _days(window: list[str], until: str, events: list[dict], off: list[str]) -> str:
    used = {e["day"] for e in events if not e.get("automatic")}
    missed = [d for d in window if d not in [*used, *off] and d != until]   # the last day may not be over
    off = [d for d in off if d in window]
    text = f"Used on {len(used)} of {len(window)} days."
    text += f" Missed: {', '.join(missed)}." if missed else " No day missed."
    return text + (f" Days off: {', '.join(off)}." if off else "")


def _day_table(window: list[str], plans: list[dict], sessions: list[dict]) -> str:
    rows = ["## Planned and studied", "| Day | Planned | Studied from the plan | Left undone | Extra |", "|---|---|---|---|---|"]
    for day in window:
        of_day = [p for p in plans if p["day"] == day]
        # The first plan of the day: later ones leave out what you have already done.
        planned = [i["topic"] for i in of_day[0]["items"]] if of_day else []
        studied = list(dict.fromkeys(s["topic"] for s in sessions if s["day"] == day and s["final"] is not None))
        cells = [
            _names(planned) if of_day else "not opened",
            _names([t for t in planned if t in studied]),
            _names([t for t in planned if t not in studied]),
            _names([t for t in studied if t not in planned]),
        ]
        rows.append(f"| {date.fromisoformat(day):%a} {day} | {' | '.join(cells)} |")
    return rows[0] + "\n\n" + "\n".join(rows[1:])


def _sessions(sessions: list[dict]) -> str:
    if not sessions:
        return "## Study sessions\n\nNone."
    scored = [s for s in sessions if s["final"] is not None]
    summary = f"{len(sessions)} sessions, {sum(s['minutes'] for s in sessions):.0f} minutes in all"
    if len(scored) < len(sessions):
        summary += f", {len(sessions) - len(scored)} stopped without a score"
    if scored:
        first, final = (sum(s[k] for s in scored) / len(scored) for k in ("first_try", "final"))
        summary += f". Average first try {first:.0%}, final {final:.0%}"
    reached = list(dict.fromkeys(s["topic"] for s in scored if s["passed"]))
    rows = ["| Day | Item | Activity | Tutor | Minutes | First try | Final |", "|---|---|---|---|---|---|---|"]
    for s in sessions:
        marks = "no score | no score" if s["final"] is None else f"{s['first_try']:.0%} | {s['final']:.0%}"
        rows.append(f"| {s['day']} | {_short(s['topic'])} | {s['activity']} | {s['tutor']} | {s['minutes']:g} | {marks} |")
    notes = [f"{s['day']}, {_short(s['topic'])}: {s['feedback']}" for s in sessions if s["feedback"]]
    return "\n\n".join([
        "## Study sessions", summary + ".", f"Reached the goal: {_names(reached)}.", "\n".join(rows),
        *([_section("Tutor's feedback", notes)] if notes else []),
    ])


def _weak_spots(sessions: list[dict]) -> str:
    """Topics with misses in two or more sessions. Wording differs each time, so topics are what repeat."""
    lines = []
    for topic in dict.fromkeys(s["topic"] for s in sessions):
        missed = [s["weak_spots"] for s in sessions if s["topic"] == topic and s["weak_spots"]]
        if len(missed) > 1:
            counts = Counter(spot for spots in missed for spot in spots)
            spots = "; ".join(f"{spot} (x{n})" if n > 1 else spot for spot, n in counts.most_common())
            lines.append(f"{_short(topic)}, missed something in {len(missed)} sessions: {spots}")
    return _section("Weak spots that came back", lines)


def _pace(plans: list[dict]) -> str:
    if not plans:
        return "## Pace\n\nNo plan was made."
    by_day = {p["day"]: p for p in plans}                   # the last plan of each day
    days = sorted(by_day)
    moves = [
        f"{day}: {by_day[day]['pace']}, {by_day[day]['topics_left']} topics left"
        for n, day in enumerate(days)
        if n in (0, len(days) - 1) or by_day[day]["pace"] != by_day[days[n - 1]]["pace"]
    ]
    risky = [day for day in days if not all(by_day[day]["bad_weeks_ok"].values())]
    if risky:
        moves.append(f"A bad week would have been too much on {len(risky)} of {len(days)} planned days, first on {risky[0]}")
    return _section("Pace", moves)


def _section(title: str, lines: list[str]) -> str:
    return f"## {title}\n\n" + ("\n".join(f"- {' '.join(line.split())}" for line in lines) or "None.")


def _names(topic_ids: list[str]) -> str:
    return ", ".join(map(_short, topic_ids)) or "none"


def _short(topic_id: str) -> str:
    return topic_id.split("-", 1)[-1]                       # stats120b-T01 -> T01
