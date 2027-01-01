"""
planner.py — One Planner per class; swappable.

IN:  PlannerInput  (course_rows, progress, exams, start_date, today)
OUT: PlannerOutput (today, this_week, pace, warnings)

How it works:
  1. Topics are the "lecture" rows, in course order. Homework and practice
     exams are not scheduled yet.
  2. _schedule() works back from each exam: the topics it covers share the days
     before it, and a heavier exam_weight earns a topic more days.
  3. It runs twice. From start_date with every topic = the original plan.
     From today with only unfinished topics = the plan to follow now.
  4. Comparing the two gives the pace flag.

Not here yet (later steps): reviews, stress tests, Shield rejections,
available_days. There is no daily study-time limit.
"""

from datetime import date, timedelta
from academic_engine.types import (
    CourseRow,
    Exam,
    PaceStatus,
    PlannerInput,
    PlannerOutput,
    StudyItem,
)

DONE_MASTERY = 0.7    # a topic counts as finished at this mastery score
LOCK_IN_RATIO = 2.0   # behind AND needing this many times the planned pace
WEEK_DAYS = 7         # "this week" = today plus the next 6 days

# topic_id -> (first day, last day, the exam it is for)
Schedule = dict[str, tuple[date, date, Exam]]


def run(planner_input: PlannerInput) -> PlannerOutput:
    today = date.fromisoformat(planner_input.today)
    start = date.fromisoformat(planner_input.start_date)
    exams = sorted(planner_input.exams, key=lambda e: e.date)

    topics = [r for r in planner_input.course_rows if r.content_type == "lecture"]
    mastery = {p.topic_id: p.mastery_score for p in planner_input.progress}
    unfinished = [
        t for t in topics
        if not t.already_known and mastery.get(t.topic_id, 0.0) < DONE_MASTERY
    ]

    original = _schedule(topics, topics, exams, start)
    current = _schedule(topics, unfinished, exams, today)

    this_week = _week_items(topics, current, today)
    upcoming = [e for e in exams if date.fromisoformat(e.date) > today]

    return PlannerOutput(
        today=[item for item in this_week if item.day == planner_input.today],
        this_week=this_week,
        pace=PaceStatus(
            flag=_pace_flag(topics, unfinished, original, current, today),
            days_remaining=_days_until(upcoming[0], today) if upcoming else 0,
            topics_remaining=len(unfinished),
            projected_finish_date=max(
                (last.isoformat() for _, last, _ in current.values()), default=""
            ),
        ),
        warnings=_warnings(unfinished, current, upcoming),
    )


# ── scheduling ────────────────────────────────────────────────────────────────

def _schedule(
    topics: list[CourseRow], wanted: list[CourseRow], exams: list[Exam], start: date
) -> Schedule:
    """Give every wanted topic a run of days before the first exam that covers it."""
    schedule: Schedule = {}
    wanted_ids = {t.topic_id for t in wanted}
    for exam in exams:
        exam_day = date.fromisoformat(exam.date)
        if exam_day <= start:
            continue
        group = [
            t for t in _covered(topics, exam)
            if t.topic_id in wanted_ids and t.topic_id not in schedule
        ]
        if not group:
            continue                            # ready early: next exam's topics start now
        days = (exam_day - start).days          # the exam day itself is not a study day
        for topic, (first, last) in zip(group, _spread([_weight(t) for t in group], days)):
            schedule[topic.topic_id] = (
                start + timedelta(days=first), start + timedelta(days=last), exam
            )
        start = exam_day                        # the next exam's topics begin here
    return schedule


def _covered(topics: list[CourseRow], exam: Exam) -> list[CourseRow]:
    if not exam.last_topic_id:
        return topics
    ids = [t.topic_id for t in topics]
    if exam.last_topic_id not in ids:
        raise ValueError(f"{exam.name}: unknown last_topic_id '{exam.last_topic_id}'")
    return topics[: ids.index(exam.last_topic_id) + 1]


def _spread(weights: list[int], days: int) -> list[tuple[int, int]]:
    """Split `days` between topics. Returns (first, last) day numbers, in order."""
    n = len(weights)
    if days < n:                                # fewer days than topics: double up
        return [(i * days // n, i * days // n) for i in range(n)]
    share = [1] * n                             # every topic gets at least one day
    for _ in range(days - n):                   # each spare day goes to the topic
        i = max(range(n), key=lambda k: weights[k] / share[k])  # shortest for its weight
        share[i] += 1
    spans, first = [], 0
    for size in share:
        spans.append((first, first + size - 1))
        first += size
    return spans


def _weight(topic: CourseRow) -> int:
    return topic.details.get("exam_weight", 1)


def _days_until(exam: Exam, today: date) -> int:
    return (date.fromisoformat(exam.date) - today).days


# ── outputs ───────────────────────────────────────────────────────────────────

def _week_items(topics: list[CourseRow], schedule: Schedule, today: date) -> list[StudyItem]:
    """One StudyItem per topic per day, for the next WEEK_DAYS days."""
    items = []
    for offset in range(WEEK_DAYS):
        day = today + timedelta(days=offset)
        for number, topic in enumerate(topics, start=1):
            if topic.topic_id not in schedule:
                continue
            first, last, exam = schedule[topic.topic_id]
            if not first <= day <= last:
                continue
            placeholder = " (placeholder date)" if exam.is_placeholder else ""
            items.append(StudyItem(
                topic_id=topic.topic_id,
                content_type=topic.content_type,
                kind=topic.kind,
                details=topic.details,
                resource_refs=topic.resource_refs,
                day=day.isoformat(),
                why=(
                    f"{topic.subtopic}: topic {number} of {len(topics)} in course order, "
                    f"exam weight {_weight(topic)}, planned {first} to {last}, "
                    f"for the {exam.name} on {exam.date}{placeholder}"
                ),
            ))
    return items


def _pace_flag(
    topics: list[CourseRow],
    unfinished: list[CourseRow],
    original: Schedule,
    current: Schedule,
    today: date,
) -> str:
    """
    on_track: every topic the original plan ended before today is finished.
    behind:   at least one is not.
    lock_in:  behind, and the next exam now needs LOCK_IN_RATIO x the planned pace.
    """
    late = [
        t for t in unfinished
        if t.topic_id in original and original[t.topic_id][1] < today
    ]
    if not late:
        return "on_track"
    if not current:                             # no exam left to work towards
        return "behind"
    weights = {t.topic_id: _weight(t) for t in topics}
    next_exam = min((exam for _, _, exam in current.values()), key=lambda e: e.date)
    planned = _pace(original, next_exam, weights)
    needed = _pace(current, next_exam, weights)
    return "lock_in" if needed >= LOCK_IN_RATIO * planned else "behind"


def _pace(schedule: Schedule, exam: Exam, weights: dict[str, int]) -> float:
    """Exam weight to cover per day before this exam."""
    spans = {k: v for k, v in schedule.items() if v[2] == exam} or schedule
    days = (max(v[1] for v in spans.values()) - min(v[0] for v in spans.values())).days + 1
    return sum(weights[k] for k in spans) / days


def _warnings(
    unfinished: list[CourseRow], current: Schedule, upcoming: list[Exam]
) -> list[str]:
    warnings = [
        f"{e.name} date {e.date} is a placeholder, not confirmed."
        for e in upcoming if e.is_placeholder
    ]
    unplanned = [t.topic_id for t in unfinished if t.topic_id not in current]
    if unplanned:
        warnings.append(f"No upcoming exam covers: {', '.join(unplanned)}. Not planned.")
    return warnings
