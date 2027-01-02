"""
__main__.py — Run the module from the terminal.

  python -m academic_engine today          today's list, pace and warnings
  python -m academic_engine week           the next 7 days
  python -m academic_engine study [T01]    study one item (default: first on today's list)
  python -m academic_engine graph          the course graph, as Mermaid text
  python -m academic_engine publish        for studying on a web page: collect finished
                                           sessions, plan again, send out the week
  python -m academic_engine report         what happened in the last 14 days (--days N)
  python -m academic_engine dayoff [DATE]  plan nothing on that day (no date: list them)
  python -m academic_engine dayon DATE     take a day off back

  --tutor claude      Claude teaches you through the API (the default). If that
                      doesn't work, it switches to the chat version by itself.
  --tutor chat        get a prompt for a Claude chat, paste the result back (free)
  --tutor self        no AI: you mark yourself
  --method NAME       teach with another method: ask-first, or a file such as a skill
                      (default: exam-prep-coach)
  --date 2027-01-11   pretend it is another day
  --state FOLDER      keep progress somewhere else (default: state/ in this repo)
  --storage supabase  keep progress in Supabase instead (see README.md)

This is only a front end. It calls engine.run() and engine.study() like any
other caller would.
"""

import argparse
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

try:
    import readline  # noqa: F401  lets input() take long pastes; without it macOS cuts at 1024 characters
except ImportError:
    pass

from academic_engine import days_off, engine, publishing, trial_log
from academic_engine.adapters import dispatcher
from academic_engine.blocks import chat_tutor, claude_tutor, study_loop, swarm_view
from academic_engine.data import stats120b
from academic_engine.stores import supabase_storage
from academic_engine.stores.storage import FileStorage, Storage
from academic_engine.stores.supabase_storage import SupabaseStorage
from academic_engine.teaching.conversation import STOP
from academic_engine.types import ContentPackage, EngineInput, EngineOutput, StudyItem

DEFAULT_STATE = Path(__file__).resolve().parents[2] / "state"
TUTORS = {                                  # name: (study loop, what takes over if it can't run)
    "claude": (claude_tutor.run, chat_tutor.run),
    "chat": (chat_tutor.run, None),
    "self": (study_loop.run, None),
}


class TerminalStudent:
    """The Student the study loop talks to: you, at the keyboard."""

    def show(self, text: str) -> None:
        print(f"\n{text}")

    def ask(self, prompt: str) -> str:
        try:
            *above, line = f"\n{prompt}".split("\n")      # readline wants a one-line prompt
            print("\n".join(above))
            return input(line)
        except (EOFError, KeyboardInterrupt):   # Ctrl-D or Ctrl-C: stop, but save the recording
            return STOP

    def give(self, text: str) -> None:
        """Put it on the clipboard (Mac), or print it where there is none."""
        if shutil.which("pbcopy"):
            done = subprocess.run(["pbcopy"], input=text.encode(), env={**os.environ, "LC_CTYPE": "UTF-8"})
            if done.returncode == 0:
                print("\n(It is on your clipboard. Press Cmd-V in the chat.)")
                return
        print(f"\n{text}")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="academic_engine", description="Plan and study Stats 120B.")
    parser.add_argument("command", choices=["today", "week", "study", "graph", "publish", "report", "dayoff", "dayon"])
    parser.add_argument("topic", nargs="?", help="for study: a topic such as T01 or ps-01; for dayoff and dayon: a date")
    parser.add_argument("--tutor", choices=list(TUTORS), default="claude")
    parser.add_argument("--method", default="", help="exam-prep-coach (default), ask-first, or a file")
    parser.add_argument("--storage", choices=["files", "supabase"], default="files")
    parser.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD")
    parser.add_argument("--state", default=str(DEFAULT_STATE), help="folder for progress and recordings")
    parser.add_argument("--days", type=int, default=14, help="for report: how many days to look back")
    args = parser.parse_args(arguments)

    if args.command in ("dayoff", "dayon"):                 # settings, not use: kept out of the log
        return _change_days_off(args.command, args.topic, args.state)
    log = trial_log.TrialLog(args.state, args.date)
    by_itself = {"automatic": True} if args.command == "publish" else {}
    try:
        if args.command == "report":                        # reading the log is not using the system
            print(trial_log.report(args.state, args.date, args.days))
            return 0
        if args.command != "publish":                       # nor is the morning job
            log.add("command", command=args.command, topic=args.topic, tutor=args.tutor,
                    method=args.method, storage=args.storage)
        return _run(args, log)
    except ValueError as error:
        if args.command != "report":
            log.error(error, **by_itself)
        print(error, file=sys.stderr)
        return 1
    except BaseException as error:                          # a bug or Ctrl-C: note it, don't hide it
        log.error(error, **by_itself)
        raise


def _run(args: argparse.Namespace, log: trial_log.TrialLog) -> int:
    engine_input = _stats120b(args.date, args.state)
    online = args.storage == "supabase" or args.command == "publish"    # publishing needs a place both can reach
    storage = supabase_storage.connect() if online else FileStorage(args.state)
    if args.command == "publish":
        return _publish(engine_input, storage, args.method, log)
    if args.command == "study":
        return _study(engine_input, args.topic, storage, args.tutor, args.method, log)
    output = engine.run(engine_input, storage=storage)
    log.plan(output)

    if args.command == "graph":
        print(swarm_view.to_mermaid(output.swarm))
    elif args.command == "week":
        _print_items(output.progress_report.this_week, "Nothing planned this week.")
    else:
        _print_today(output)
    return 0


def _change_days_off(command: str, day: str | None, state_dir: str) -> int:
    try:
        if command == "dayon" and not day:
            raise ValueError("Which day? For example: dayon 2027-01-05")
        change = days_off.add if command == "dayoff" else days_off.remove
        days = change(state_dir, day) if day else days_off.load(state_dir)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print("Days off: " + (", ".join(f"{date.fromisoformat(d):%a} {d}" for d in days) or "none"))
    return 0


def _stats120b(today: str, state_dir: str) -> EngineInput:
    content = dispatcher.dispatch("stats", stats120b.STATS120B_CONTENT)
    return EngineInput(
        content_package=ContentPackage(content.course_id, {}, content.items),
        available_days=days_off.free_days(
            days_off.load(state_dir),
            first=stats120b.STATS120B_START,
            last=max(exam.date for exam in stats120b.STATS120B_EXAMS),
        ),
        state_dir=state_dir,
        exams=stats120b.STATS120B_EXAMS,
        start_date=stats120b.STATS120B_START,
        today=today,
    )


def _study(
    engine_input: EngineInput, topic: str | None, storage: Storage, tutor: str, method: str,
    log: trial_log.TrialLog,
) -> int:
    if topic:
        ids = [item.topic_id for item in engine_input.content_package.items]
        wanted = topic.lower()
        topic_id = next((i for i in ids if i.lower() == wanted or i.lower().endswith(f"-{wanted}")), topic)
    else:
        output = engine.run(engine_input, storage=storage)
        log.plan(output)
        today = output.pushed_items
        if not today:
            print("Nothing planned today. Name a topic to study anyway, for example: study T01")
            return 0
        topic_id = today[0].topic_id
    main_loop, backup = TUTORS[tutor]
    loop, fallback = log.watch((tutor, main_loop), ("chat", backup) if backup else None)
    result = engine.study(
        engine_input, topic_id, TerminalStudent(), storage, loop=loop, fallback=fallback, method=method
    )
    if result.update is None:
        print("\nNo score saved.")
    else:
        print(f"\nFirst try {result.update.new_last_score:.0%}, final {result.update.new_mastery_score:.0%}.")
        print("Goal reached." if result.passed else "Not at the goal yet; it stays on the plan.")
    return 0


def _publish(engine_input: EngineInput, storage: SupabaseStorage, method: str, log: trial_log.TrialLog) -> int:
    collected = []

    def note(session, loop_input, result):
        log.web_session(session, result)
        collected.append(result)

    output = publishing.publish(
        engine_input, storage, publishing.SupabaseDesk(storage.client), method, collected=note
    )
    log.plan(output, automatic=True)
    print(f"Collected {len(collected)} finished session(s), and sent out the week.")
    _print_today(output)
    return 0


def _print_today(output: EngineOutput) -> None:
    report = output.progress_report
    nothing = f"Nothing planned on {report.date}."
    if report.date < stats120b.STATS120B_START:
        nothing += f" The plan starts on {stats120b.STATS120B_START}."
    _print_items(output.pushed_items, nothing)
    print(
        f"\nPace: {report.pace_status}. {report.pace.topics_remaining} topics left, "
        f"{report.pace.days_remaining} days to the next exam."
    )
    for warning in report.warnings:
        print(f"! {warning}")


def _print_items(items: list[StudyItem], nothing: str) -> None:
    if not items:
        print(nothing)
    day = ""
    for item in items:
        if item.day != day:
            day = item.day
            print(f"\n{date.fromisoformat(day):%a} {day}")
        print(f"  {item.activity:<8} {item.topic_id:<18} {item.why}")


if __name__ == "__main__":
    sys.exit(main())
