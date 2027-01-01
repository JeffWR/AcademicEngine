"""
input_port.py — The single door into this module.

IN:  EngineInput
OUT: EngineInput  (the same object, once it is known to be usable)

Bad input stops here with one error that lists everything wrong, so no later
block has to check it again. The module never calls out; it only receives.
"""

from datetime import date

from academic_engine.types import EngineInput


def run(engine_input: EngineInput) -> EngineInput:
    problems = _content_problems(engine_input) + _date_problems(engine_input)
    if problems:
        raise ValueError("Bad engine input:\n" + "\n".join(f"  - {p}" for p in problems))
    return engine_input


def _content_problems(engine_input: EngineInput) -> list[str]:
    package = engine_input.content_package
    problems = []
    if not package.course_id:
        problems.append("course_id is empty")
    if not package.items:
        problems.append("the content package has no items")

    ids = [item.topic_id for item in package.items]
    if "" in ids:
        problems.append("an item has an empty topic_id")
    problems += [f"topic_id '{i}' is used {ids.count(i)} times" for i in sorted(set(ids)) if ids.count(i) > 1]
    problems += [
        f"'{item.topic_id}' belongs to course '{item.course_id}', not '{package.course_id}'"
        for item in package.items if item.course_id != package.course_id
    ]

    topics = {item.topic_id for item in package.items if item.content_type == "lecture"}
    problems += [
        f"{exam.name} covers up to '{exam.last_topic_id}', which is not a topic in this course"
        for exam in engine_input.exams if exam.last_topic_id and exam.last_topic_id not in topics
    ]
    return problems


def _date_problems(engine_input: EngineInput) -> list[str]:
    dates = [(f"{exam.name} date", exam.date) for exam in engine_input.exams]
    dates += [("available day", day) for day in engine_input.available_days]
    dates += [                                  # these two may be empty, meaning today
        (name, value) for name, value in
        (("start_date", engine_input.start_date), ("today", engine_input.today)) if value
    ]
    return [f"{name} '{value}' is not a YYYY-MM-DD date" for name, value in dates if not _is_iso(value)]


def _is_iso(value: str) -> bool:
    try:
        return date.fromisoformat(value).isoformat() == value   # 20270104 would sort wrongly
    except (TypeError, ValueError):
        return False
