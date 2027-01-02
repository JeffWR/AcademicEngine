"""
planner.py — One Planner per class; swappable.

IN:  PlannerInput  (course_rows, progress, exams, start_date, today, available_days,
                    shield_rejections)
OUT: PlannerOutput (today, this_week, pace, warnings, stress_test)

It plans three kinds of work:
  learn     new topics, in course order. _schedule() works back from each exam:
            the topics it covers share the days before it, and a heavier
            exam_weight earns a topic more days.
  review    finished topics, on the date the progress table says they are due.
  practice  homework once its topics are finished, practice exams in exam week.
            At most one a day.

The last 7 days before an exam ("exam week") are kept free of new topics, and
reviews come at most 3 days apart (the crunch rule in TUTOR_PROTOCOL.md).

Pace: the schedule is built twice, once from start_date with every topic (the
original plan) and once from today with what is left. Comparing them gives the
pace flag.

Stress test: asks whether every unfinished topic could still get one study day
before its exam if you lost a week, studied at half speed for a week, or both.
If that is already impossible with no bad week, the flag is lock_in.

Shield rejections: an item Shield turned down today is not offered again today.
It moves to the next free day, and the reason goes in the warnings. Everything
else stays where it was.

Nothing new is planned before start_date. There is no daily study-time limit.
"""

from collections.abc import Callable
from datetime import date, timedelta
from math import ceil
from academic_engine.types import (
    GOAL_MASTERY,
    CourseRow,
    Exam,
    PaceStatus,
    PlannerInput,
    PlannerOutput,
    ProgressRow,
    RejectedItem,
    StressTestResult,
    StudyItem,
)

LOCK_IN_RATIO = 2.0   # behind AND needing this many times the planned pace
WEEK_DAYS = 7         # "this week" = today plus the next 6 days
EXAM_WEEK = 7         # days before an exam kept for reviews and practice exams
CRUNCH_GAP = 3        # in exam week, review each topic at least this often

# topic_id -> (the days to study it, the exam it is for)
Schedule = dict[str, tuple[list[date], Exam]]


def run(planner_input: PlannerInput) -> PlannerOutput:
    today = date.fromisoformat(planner_input.today)
    start = date.fromisoformat(planner_input.start_date)
    exams = sorted(planner_input.exams, key=lambda e: e.date)
    upcoming = [e for e in exams if _day(e) > today]
    is_free = _free_day_check(planner_input.available_days)
    begin = max(today, start)                   # no new topics before the plan starts
    rejected = [r for r in planner_input.shield_rejections if r.item.day == planner_input.today]
    blocked = {(r.item.activity, r.item.topic_id) for r in rejected}

    topics = [r for r in planner_input.course_rows if r.content_type == "lecture"]
    practice = [r for r in planner_input.course_rows if r.content_type in ("hw", "project", "test")]
    progress = {p.topic_id: p for p in planner_input.progress}
    unfinished = [t for t in topics if not _is_finished(t, progress)]

    original = _schedule(topics, topics, exams, start, is_free)
    current = _schedule(topics, unfinished, exams, begin, is_free)
    current = _without_rejected(current, blocked, today, is_free)

    week = [today + timedelta(days=n) for n in range(WEEK_DAYS)]
    this_week = [
        *_review_items(topics, progress, upcoming, week, is_free, blocked),
        *_learn_items(topics, current, week),
        *_practice_items(topics, practice, progress, current, upcoming, week, is_free, blocked),
    ]
    this_week.sort(key=lambda item: item.day)   # keeps review, learn, practice order in a day

    shortfalls = _shortfalls(topics, unfinished, upcoming, begin, is_free)
    stress_test = _stress_test(topics, unfinished, upcoming, begin, is_free)
    flag = _pace_flag(topics, unfinished, original, current, today)
    warnings = _warnings(topics, unfinished, practice, current, upcoming)
    no_rule = [r.topic_id for r in planner_input.course_rows if r not in topics and r not in practice]
    if no_rule:
        warnings.append(f"Not planned, because they are only extra material: {', '.join(no_rule)}.")
    if shortfalls:
        flag = "lock_in"
        warnings.append(
            f"Finishing on time is no longer possible at one topic a day: {'; '.join(shortfalls)}. "
            "Lock in and choose what to double up or skip."
        )
    elif stress_test.warning_message:
        warnings.append(stress_test.warning_message)
    warnings += [_rejection_note(r, this_week) for r in rejected]

    return PlannerOutput(
        today=[item for item in this_week if item.day == planner_input.today],
        this_week=this_week,
        pace=PaceStatus(
            flag=flag,
            days_remaining=(_day(upcoming[0]) - today).days if upcoming else 0,
            topics_remaining=len(unfinished),
            projected_finish_date=max(
                (days[-1].isoformat() for days, _ in current.values()), default=""
            ),
        ),
        warnings=warnings,
        stress_test=stress_test,
    )


# ── small facts ───────────────────────────────────────────────────────────────

def _day(exam: Exam) -> date:
    return date.fromisoformat(exam.date)


def _weight(topic: CourseRow) -> int:
    return topic.details.get("exam_weight", 1)


def _is_finished(topic: CourseRow, progress: dict[str, ProgressRow]) -> bool:
    row = progress.get(topic.topic_id)
    return topic.already_known or (row is not None and row.mastery_score >= GOAL_MASTERY)


def _in_exam_week(day: date, exam: Exam) -> bool:
    return _day(exam) - timedelta(days=EXAM_WEEK) <= day < _day(exam)


def _free_day_check(available_days: list[str]) -> Callable[[date], bool]:
    """No list means every day is free. Days before the list starts count as free."""
    if not available_days:
        return lambda day: True
    free = {date.fromisoformat(d) for d in available_days}
    return lambda day: day in free or day < min(free)


def _covered(topics: list[CourseRow], exam: Exam) -> list[CourseRow]:
    if not exam.last_topic_id:
        return topics
    ids = [t.topic_id for t in topics]
    if exam.last_topic_id not in ids:
        raise ValueError(f"{exam.name}: unknown last_topic_id '{exam.last_topic_id}'")
    return topics[: ids.index(exam.last_topic_id) + 1]


# ── scheduling new topics ─────────────────────────────────────────────────────

def _schedule(
    topics: list[CourseRow],
    wanted: list[CourseRow],
    exams: list[Exam],
    start: date,
    is_free: Callable[[date], bool],
) -> Schedule:
    """Give every wanted topic its days before the first exam that covers it."""
    schedule: Schedule = {}
    wanted_ids = {t.topic_id for t in wanted}
    earlier: list[Exam] = []
    for exam in exams:
        if _day(exam) <= start:
            continue
        group = [
            t for t in _covered(topics, exam)
            if t.topic_id in wanted_ids and t.topic_id not in schedule
        ]
        days = [
            d for d in _dates(start, _day(exam))
            if is_free(d) and not any(_in_exam_week(d, e) for e in earlier)
        ]
        earlier.append(exam)
        if not group or not days:               # nothing left to learn, or no free day:
            continue                            # whatever is left moves to the next exam
        before_exam_week = [d for d in days if not _in_exam_week(d, exam)]
        if len(before_exam_week) >= len(group):
            days = before_exam_week             # otherwise exam week is needed too
        for topic, (first, last) in zip(group, _spread([_weight(t) for t in group], len(days))):
            schedule[topic.topic_id] = (days[first : last + 1], exam)
        start = _day(exam)                      # the next exam's topics begin here
    return schedule


def _dates(start: date, end: date) -> list[date]:
    return [start + timedelta(days=n) for n in range((end - start).days)]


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


# ── Shield rejections ─────────────────────────────────────────────────────────

def _without_rejected(
    schedule: Schedule,
    blocked: set[tuple[str, str]],
    today: date,
    is_free: Callable[[date], bool],
) -> Schedule:
    """Take today away from rejected topics. One with no other day gets the next free one."""
    result: Schedule = {}
    for topic_id, (days, exam) in schedule.items():
        if ("learn", topic_id) in blocked:
            later = [d for d in _dates(today + timedelta(days=1), _day(exam)) if is_free(d)]
            days = [d for d in days if d != today] or later[:1]
        if days:                                # none left before the exam: not planned
            result[topic_id] = (days, exam)
    return result


def _rejection_note(rejection: RejectedItem, this_week: list[StudyItem]) -> str:
    item = rejection.item
    next_day = next(
        (i.day for i in this_week if (i.activity, i.topic_id) == (item.activity, item.topic_id)), ""
    )
    return (
        f"Shield turned down {item.activity} {item.topic_id} today: {rejection.reason}. "
        + (f"Moved to {next_day}." if next_day else "No other day this week.")
    )


# ── building the week ─────────────────────────────────────────────────────────

def _item(row: CourseRow, activity: str, day: date, why: str) -> StudyItem:
    return StudyItem(
        topic_id=row.topic_id,
        content_type=row.content_type,
        kind=row.kind,
        details=row.details,
        resource_refs=row.resource_refs,
        activity=activity,
        day=day.isoformat(),
        why=f"{row.subtopic}: {why}",
    )


def _exam_label(exam: Exam) -> str:
    return f"the {exam.name} on {exam.date}" + (" (placeholder date)" if exam.is_placeholder else "")


def _learn_items(topics: list[CourseRow], schedule: Schedule, week: list[date]) -> list[StudyItem]:
    items = []
    for number, topic in enumerate(topics, start=1):
        days, exam = schedule.get(topic.topic_id, ([], None))
        for day in days:
            if day in week:
                items.append(_item(topic, "learn", day, (
                    f"topic {number} of {len(topics)} in course order, exam weight "
                    f"{_weight(topic)}, planned {days[0]} to {days[-1]}, for {_exam_label(exam)}"
                )))
    return items


def _review_items(
    topics: list[CourseRow],
    progress: dict[str, ProgressRow],
    upcoming: list[Exam],
    week: list[date],
    is_free: Callable[[date], bool],
    blocked: set[tuple[str, str]],
) -> list[StudyItem]:
    """
    The next review of each finished topic, if it falls in this week.
    In exam week the reviews are shared out, oldest first, so that every covered
    topic comes round each CRUNCH_GAP days instead of all on one day.
    """
    waiting = {
        t.topic_id: t for t in topics
        if t.topic_id in progress
        and progress[t.topic_id].next_review
        and progress[t.topic_id].mastery_score >= GOAL_MASTERY
        and any(t in _covered(topics, e) for e in upcoming)
    }
    items = []
    for day in filter(is_free, week):
        exam = next((e for e in upcoming if _in_exam_week(day, e)), None)
        covered = {t.topic_id for t in _covered(topics, exam)} if exam else set()
        due = []
        for topic_id in waiting:
            if day == week[0] and ("review", topic_id) in blocked:
                continue
            row = progress[topic_id]
            crunch_due = date.fromisoformat(row.last_reviewed) + timedelta(days=CRUNCH_GAP)
            if day.isoformat() >= row.next_review or (topic_id in covered and day >= crunch_due):
                due.append(topic_id)
        if exam:
            due.sort(key=lambda t: (progress[t].last_reviewed, progress[t].last_score))
            due = due[: ceil(len(covered) / CRUNCH_GAP)]
        for topic_id in due:
            row = progress[topic_id]
            reason = f"before {_exam_label(exam)}" if exam else f"due {row.next_review}"
            items.append(_item(waiting.pop(topic_id), "review", day, (
                f"review, last scored {row.last_score:.0%} on {row.last_reviewed}, {reason}"
            )))
    return items


def _practice_items(
    topics: list[CourseRow],
    practice: list[CourseRow],
    progress: dict[str, ProgressRow],
    schedule: Schedule,
    upcoming: list[Exam],
    week: list[date],
    is_free: Callable[[date], bool],
    blocked: set[tuple[str, str]],
) -> list[StudyItem]:
    """Each untried homework or practice exam once, on the first open day it is ready."""
    by_id = {t.topic_id: t for t in topics}
    waiting = []
    for row in practice:
        tags = row.details.get("topics", [])
        exam = next(
            (e for e in upcoming if set(tags) <= {t.topic_id for t in _covered(topics, e)}), None
        )
        tried = row.topic_id in progress and progress[row.topic_id].last_reviewed
        if tried or not tags or exam is None:
            continue
        left = [t for t in tags if not _is_finished(by_id[t], progress)]
        if any(t not in schedule for t in left):
            continue
        ready = max([week[0]] + [schedule[t][0][-1] + timedelta(days=1) for t in left])
        if row.content_type == "test":
            ready = max(ready, _day(exam) - timedelta(days=EXAM_WEEK))
        if ("practice", row.topic_id) in blocked:
            ready = max(ready, week[0] + timedelta(days=1))
        waiting.append((ready, row, exam))

    items: list[StudyItem] = []
    taken: set[date] = set()
    for ready, row, exam in sorted(waiting, key=lambda w: w[0]):
        day = next((d for d in _dates(ready, _day(exam)) if is_free(d) and d not in taken), None)
        if day is None:
            continue
        taken.add(day)
        if day in week:
            names = ", ".join(t.rsplit("-", 1)[-1] for t in row.details["topics"])
            items.append(_item(row, "practice", day, f"practice on {names}, for {_exam_label(exam)}"))
    return items


# ── stress test ───────────────────────────────────────────────────────────────

def _stress_test(
    topics: list[CourseRow],
    unfinished: list[CourseRow],
    upcoming: list[Exam],
    today: date,
    is_free: Callable[[date], bool],
) -> StressTestResult:
    """What if a bad week started today? speeds = how much of each coming week's days count."""
    scenarios = {
        "sick for a week": [0.0],
        "unmotivated for a week (half speed)": [0.5],
        "sick for a week, then unmotivated for a week": [0.0, 0.5],
    }
    failed = {
        name: short for name, speeds in scenarios.items()
        if (short := _shortfalls(topics, unfinished, upcoming, today, is_free, speeds))
    }
    sick, unmotivated, both = (name not in failed for name in scenarios)
    message = None
    if failed:
        name, short = next(iter(failed.items()))
        message = f"Lock in now. If you were {name}, you could not finish on time: {'; '.join(short)}."
    return StressTestResult(sick, unmotivated, both, message)


def _shortfalls(
    topics: list[CourseRow],
    unfinished: list[CourseRow],
    upcoming: list[Exam],
    today: date,
    is_free: Callable[[date], bool],
    speeds: list[float] | None = None,
) -> list[str]:
    """Exams with fewer study days left than topics left to learn."""
    short = []
    for exam in upcoming:
        needed = sum(t in unfinished for t in _covered(topics, exam))
        days = 0.0
        for n, day in enumerate(_dates(today, _day(exam))):
            week = n // 7
            if is_free(day):
                days += speeds[week] if speeds and week < len(speeds) else 1.0
        if needed > days:
            short.append(f"{needed} topics but {days:g} study days before the {exam.name}")
    return short


# ── pace and warnings ─────────────────────────────────────────────────────────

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
    lock_in:  behind, and the next exam now needs LOCK_IN_RATIO x the planned pace,
              or new topics no longer fit before exam week.
    """
    late = [
        t for t in unfinished
        if t.topic_id in original and original[t.topic_id][0][-1] < today
    ]
    if not late:
        return "on_track"
    if not current:                             # no exam left to work towards
        return "behind"
    # Using exam week adds study days, so the pace alone would look better here, not worse.
    if any(_in_exam_week(d, exam) for days, exam in current.values() for d in days):
        return "lock_in"
    weights = {t.topic_id: _weight(t) for t in topics}
    next_exam = min((exam for _, exam in current.values()), key=lambda e: e.date)
    planned = _pace(original, next_exam, weights)
    needed = _pace(current, next_exam, weights)
    return "lock_in" if needed >= LOCK_IN_RATIO * planned else "behind"


def _pace(schedule: Schedule, exam: Exam, weights: dict[str, int]) -> float:
    """Exam weight to cover per study day before this exam."""
    chosen = {k: days for k, (days, e) in schedule.items() if e == exam}
    if not chosen:                              # all its topics were due for earlier exams
        chosen = {k: days for k, (days, _) in schedule.items()}
    study_days = {d for days in chosen.values() for d in days}
    return sum(weights[k] for k in chosen) / len(study_days)


def _warnings(
    topics: list[CourseRow],
    unfinished: list[CourseRow],
    practice: list[CourseRow],
    current: Schedule,
    upcoming: list[Exam],
) -> list[str]:
    warnings = [
        f"{e.name} date {e.date} is a placeholder, not confirmed."
        for e in upcoming if e.is_placeholder
    ]
    unplanned = [t.topic_id for t in unfinished if t.topic_id not in current]
    if unplanned:
        warnings.append(
            f"Not planned, because no upcoming exam with free days covers them: {', '.join(unplanned)}."
        )
    topic_ids = {t.topic_id for t in topics}
    untagged = [
        r.topic_id for r in practice
        if not r.details.get("topics") or not set(r.details["topics"]) <= topic_ids
    ]
    if untagged:
        warnings.append(f"Not planned, because their topics are unknown: {', '.join(untagged)}.")
    return warnings
