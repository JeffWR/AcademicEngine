"""
__main__.py — Run the module from the terminal.

  python -m academic_engine today          today's list, pace and warnings
  python -m academic_engine week           the next 7 days
  python -m academic_engine study [T01]    study one item (default: first on today's list)
  python -m academic_engine graph          the course graph, as Mermaid text

  --date 2027-01-11   pretend it is another day
  --state FOLDER      keep progress somewhere else (default: state/ in this repo)

This is only a front end. It calls engine.run() and engine.study() like any
other caller would.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

from academic_engine import engine
from academic_engine.adapters import dispatcher
from academic_engine.blocks import swarm_view
from academic_engine.data import stats120b
from academic_engine.types import ContentPackage, EngineInput, EngineOutput, StudyItem

DEFAULT_STATE = Path(__file__).resolve().parents[2] / "state"


class TerminalStudent:
    """The Student the study loop talks to: you, at the keyboard."""

    def show(self, text: str) -> None:
        print(f"\n{text}")

    def ask(self, prompt: str) -> str:
        try:
            return input(f"\n{prompt}")
        except (EOFError, KeyboardInterrupt):   # Ctrl-D or Ctrl-C: stop, but save the recording
            return "q"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="academic_engine", description="Plan and study Stats 120B.")
    parser.add_argument("command", choices=["today", "week", "study", "graph"])
    parser.add_argument("topic", nargs="?", help="for study: a topic such as T01 or ps-01")
    parser.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD")
    parser.add_argument("--state", default=str(DEFAULT_STATE), help="folder for progress and recordings")
    args = parser.parse_args(arguments)

    try:
        engine_input = _stats120b(args.date, args.state)
        if args.command == "study":
            return _study(engine_input, args.topic)
        output = engine.run(engine_input)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1

    if args.command == "graph":
        print(swarm_view.to_mermaid(output.swarm))
    elif args.command == "week":
        _print_items(output.progress_report.this_week, "Nothing planned this week.")
    else:
        _print_today(output)
    return 0


def _stats120b(today: str, state_dir: str) -> EngineInput:
    content = dispatcher.dispatch("stats", stats120b.STATS120B_CONTENT)
    return EngineInput(
        content_package=ContentPackage(content.course_id, {}, content.items),
        available_days=[],
        state_dir=state_dir,
        exams=stats120b.STATS120B_EXAMS,
        start_date=stats120b.STATS120B_START,
        today=today,
    )


def _study(engine_input: EngineInput, topic: str | None) -> int:
    if topic:
        ids = [item.topic_id for item in engine_input.content_package.items]
        wanted = topic.lower()
        topic_id = next((i for i in ids if i.lower() == wanted or i.lower().endswith(f"-{wanted}")), topic)
    else:
        today = engine.run(engine_input).pushed_items
        if not today:
            print("Nothing planned today. Name a topic to study anyway, for example: study T01")
            return 0
        topic_id = today[0].topic_id
    result = engine.study(engine_input, topic_id, TerminalStudent())
    if result.update is None:
        print("\nNo score saved.")
    else:
        print("\nGoal reached." if result.passed else "\nNot at the goal yet; it stays on the plan.")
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
