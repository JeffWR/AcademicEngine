"""
test_planner.py — The planner against the real Stats 120B rows.

`today` is always passed in, so these tests give the same answer on any date.
"""

from datetime import date, timedelta

import pytest
from academic_engine import engine
from academic_engine.adapters import stats
from academic_engine.blocks import planner
from academic_engine.data.stats120b import (
    STATS120B_CONTENT, STATS120B_EXAMS, STATS120B_START,
)
from academic_engine.stores import course_content
from academic_engine.types import (
    ContentPackage, EngineInput, Exam, PlannerInput, ProgressRow,
)

ROWS = course_content.load(stats.run(STATS120B_CONTENT).items)
TOPIC_IDS = [f"stats120b-T{i:02d}" for i in range(1, 20)]


def plan(today, done=0, exams=STATS120B_EXAMS, rows=ROWS):
    """Plan with the first `done` topics finished (0 = empty progress)."""
    progress = [ProgressRow(t, "stats120b", 0.9, 0.9, today) for t in TOPIC_IDS[:done]]
    return planner.run(PlannerInput(
        course_rows=rows, progress=progress, exams=exams,
        start_date=STATS120B_START, today=today,
    ))


def full_schedule(today=STATS120B_START):
    topics = [r for r in ROWS if r.content_type == "lecture"]
    return planner._schedule(topics, topics, STATS120B_EXAMS, date.fromisoformat(today))


# ── spreading topics ──────────────────────────────────────────────────────────

def test_all_topics_planned_in_course_order_with_no_gaps():
    spans = list(full_schedule().items())
    assert [k for k, _ in spans] == TOPIC_IDS
    for (_, a), (_, b) in zip(spans, spans[1:]):
        assert b[0] == a[1] + timedelta(days=1)


def test_topics_end_the_day_before_their_exam():
    s = full_schedule()
    assert s["stats120b-T11"][1] == date(2027, 2, 2)    # midterm Feb 3
    assert s["stats120b-T19"][1] == date(2027, 3, 18)   # final Mar 19


def test_heavier_topics_never_get_fewer_days():
    weights = {r.topic_id: r.details.get("exam_weight") for r in ROWS}
    for exam in STATS120B_EXAMS:
        days = {2: [], 3: []}
        for tid, (first, last, e) in full_schedule().items():
            if e == exam:
                days[weights[tid]].append((last - first).days + 1)
        assert min(days[3]) >= max(days[2])
        assert sum(days[3]) / len(days[3]) > sum(days[2]) / len(days[2])


def test_fewer_days_than_topics_doubles_up_instead_of_dropping():
    assert planner._spread([3, 2, 3, 2], 2) == [(0, 0), (0, 0), (1, 1), (1, 1)]


# ── today and this week ───────────────────────────────────────────────────────

def test_today_has_first_unfinished_topic_and_a_reason():
    out = plan("2027-01-04")
    assert [i.topic_id for i in out.today] == ["stats120b-T01"]
    assert "topic 1 of 19" in out.today[0].why
    assert "Midterm on 2027-02-03 (placeholder date)" in out.today[0].why


def test_finished_and_already_known_topics_are_skipped():
    assert plan("2027-01-04", done=2).today[0].topic_id == "stats120b-T03"
    rows = course_content.load(stats.run(STATS120B_CONTENT).items)
    rows[0].already_known = True
    assert plan("2027-01-04", rows=rows).today[0].topic_id == "stats120b-T02"


def test_week_covers_seven_days_and_includes_today():
    out = plan("2027-01-04")
    assert sorted({i.day for i in out.this_week}) == [f"2027-01-{d:02d}" for d in range(4, 11)]
    assert out.today == [i for i in out.this_week if i.day == "2027-01-04"]


def test_week_continues_across_the_midterm():
    out = plan("2027-02-01", done=10)
    assert {i.topic_id for i in out.this_week if i.day < "2027-02-03"} == {"stats120b-T11"}
    assert {i.topic_id for i in out.this_week if i.day >= "2027-02-03"} == {"stats120b-T12"}


def test_finishing_midterm_topics_early_starts_final_topics_now():
    assert [i.topic_id for i in plan("2027-01-20", done=11).today] == ["stats120b-T12"]


def test_everything_finished_leaves_an_empty_plan():
    out = plan("2027-03-01", done=19)
    assert out.today == [] and out.this_week == []
    assert out.pace.topics_remaining == 0 and out.warnings == []


def test_homework_and_exam_rows_are_not_scheduled():
    assert all(i.content_type == "lecture" for i in plan("2027-01-04").this_week)


# ── pace flag ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("today, done, flag", [
    ("2027-01-01", 0, "on_track"),    # before the quarter starts
    ("2027-01-04", 0, "on_track"),
    ("2027-01-10", 0, "behind"),      # T01 should be finished by now
    ("2027-01-10", 2, "on_track"),
    ("2027-01-25", 0, "lock_in"),     # 11 topics, 9 days to the midterm
    ("2027-02-03", 11, "on_track"),
    ("2027-02-10", 3, "lock_in"),     # unfinished midterm topics carry to the final
    ("2027-03-18", 19, "on_track"),
])
def test_pace_flag(today, done, flag):
    assert plan(today, done).pace.flag == flag


# ── edges and warnings ────────────────────────────────────────────────────────

def test_placeholder_date_is_warned_until_the_exam_passes():
    assert any("placeholder" in w for w in plan("2027-01-04").warnings)
    assert plan("2027-02-03", done=11).warnings == []


def test_no_exams_plans_nothing_and_says_so():
    out = plan("2027-01-04", exams=[])
    assert out.today == [] and out.this_week == []
    assert "No upcoming exam covers" in out.warnings[0]


def test_unknown_last_topic_is_an_error():
    with pytest.raises(ValueError, match="T99"):
        plan("2027-01-04", exams=[Exam("Midterm", "2027-02-03", last_topic_id="T99")])


def test_real_content_runs_through_the_whole_engine():
    content = stats.run(STATS120B_CONTENT)
    out = engine.run(EngineInput(
        content_package=ContentPackage("stats120b", {}, content.items),
        available_days=[], exams=STATS120B_EXAMS,
        start_date=STATS120B_START, today="2027-01-04",
    ))
    assert [i.topic_id for i in out.pushed_items] == ["stats120b-T01"]
    assert out.progress_report.pace_status == "on_track"
    assert out.progress_report.date == "2027-01-04"
