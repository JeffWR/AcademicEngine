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
from academic_engine.stores import course_content, progress as progress_store
from academic_engine.types import (
    ContentPackage, CourseRow, EngineInput, Exam, PlannerInput, ProgressRow, ProgressUpdate,
)

ROWS = course_content.load(stats.run(STATS120B_CONTENT).items)
TOPIC_IDS = [f"stats120b-T{i:02d}" for i in range(1, 20)]


def plan(today, done=0, exams=STATS120B_EXAMS, rows=ROWS, progress=None, free=()):
    """Plan with the first `done` topics finished (0 = empty progress)."""
    if progress is None:
        progress = [ProgressRow(t, "stats120b", 0.9, 0.9, today) for t in TOPIC_IDS[:done]]
    return planner.run(PlannerInput(
        course_rows=rows, progress=progress, exams=exams,
        start_date=STATS120B_START, today=today, available_days=list(free),
    ))


def learning(items):
    return [i.topic_id for i in items if i.activity == "learn"]


def full_schedule():
    topics = [r for r in ROWS if r.content_type == "lecture"]
    return planner._schedule(
        topics, topics, STATS120B_EXAMS, date.fromisoformat(STATS120B_START), lambda day: True
    )


def simulate(last_day):
    """
    Live through the quarter from Jan 4: finish each topic on its last originally
    planned day, and do every review and practice item on today's list.
    Returns {day: output}.
    """
    rows, outputs, day = progress_store.load(ROWS), {}, date(2027, 1, 4)
    finish_on = {t: days[-1] for t, (days, _) in full_schedule().items()}
    while day <= date.fromisoformat(last_day):
        today = day.isoformat()
        out = outputs[today] = plan(today, progress=rows)
        finished = [t for t, d in finish_on.items() if d == day]
        for topic in finished + [i.topic_id for i in out.today if i.activity != "learn"]:
            rows = progress_store.apply(rows, ProgressUpdate(topic, "stats120b", 0.9, 0.9, today))
        day += timedelta(days=1)
    return outputs


# ── spreading topics ──────────────────────────────────────────────────────────

def test_all_topics_planned_in_course_order_without_overlap():
    schedule = full_schedule()
    assert list(schedule) == TOPIC_IDS
    days = [d for span, _ in schedule.values() for d in span]
    assert days == sorted(set(days))


def test_new_topics_end_before_exam_week():
    s = full_schedule()
    assert s["stats120b-T11"][0][-1] == date(2027, 1, 26)    # midterm Feb 3
    assert s["stats120b-T12"][0][0] == date(2027, 2, 3)
    assert s["stats120b-T19"][0][-1] == date(2027, 3, 11)    # final Mar 19


def test_heavier_topics_never_get_fewer_days():
    weights = {r.topic_id: r.details.get("exam_weight") for r in ROWS}
    for exam in STATS120B_EXAMS:
        days = {2: [], 3: []}
        for tid, (span, e) in full_schedule().items():
            if e == exam:
                days[weights[tid]].append(len(span))
        assert min(days[3]) >= max(days[2])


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


def test_exam_week_has_no_new_topics_when_ready():
    out = plan("2027-02-01", done=11)
    assert {i.day for i in out.this_week if i.activity == "learn"} == {
        f"2027-02-{d:02d}" for d in range(3, 8)
    }


def test_exam_week_is_used_when_topics_are_left():
    assert learning(plan("2027-02-01", done=10).today) == ["stats120b-T11"]


def test_finishing_midterm_topics_early_starts_final_topics_now():
    assert learning(plan("2027-01-20", done=11).today) == ["stats120b-T12"]


def test_everything_finished_leaves_no_new_topics():
    out = plan("2027-03-01", done=19)
    assert learning(out.this_week) == [] and out.pace.topics_remaining == 0


# ── reviews ───────────────────────────────────────────────────────────────────

def reviewed(topic, last, due, score=0.9):
    return ProgressRow(topic, "stats120b", score, score, last, due)


def test_review_appears_on_its_due_date_with_a_reason():
    out = plan("2027-01-10", progress=[reviewed(TOPIC_IDS[0], "2027-01-06", "2027-01-12")])
    reviews = [i for i in out.this_week if i.activity == "review"]
    assert [(i.topic_id, i.day) for i in reviews] == [(TOPIC_IDS[0], "2027-01-12")]
    assert "last scored 90% on 2027-01-06" in reviews[0].why


def test_overdue_review_is_first_on_todays_list():
    out = plan("2027-01-10", progress=[reviewed(TOPIC_IDS[0], "2027-01-05", "2027-01-06")])
    assert out.today[0].activity == "review"


def test_topic_that_slipped_below_the_goal_is_relearned_not_reviewed():
    out = plan("2027-01-10", progress=[reviewed(TOPIC_IDS[0], "2027-01-05", "2027-01-06", score=0.4)])
    assert [i.activity for i in out.today if i.topic_id == TOPIC_IDS[0]] == ["learn"]


def test_exam_week_reviews_every_topic_without_piling_up():
    quarter = simulate("2027-03-19")
    for first, last, topics, most in (("2027-01-27", "2027-02-02", 11, 4), ("2027-03-12", "2027-03-18", 19, 7)):
        days = [[i.topic_id for i in quarter[d].today if i.activity == "review"]
                for d in quarter if first <= d <= last]
        assert {t for day in days for t in day} == set(TOPIC_IDS[:topics])
        assert max(len(day) for day in days) <= most


def test_following_the_plan_stays_on_track_all_quarter():
    assert {out.pace.flag for out in simulate("2027-03-19").values()} == {"on_track"}


# ── homework and practice exams ───────────────────────────────────────────────

def test_homework_waits_for_its_topics():
    assert not any(i.topic_id == "stats120b-ps-01" for i in plan("2027-01-04", done=1).today)
    assert any(i.topic_id == "stats120b-ps-01" for i in plan("2027-01-04", done=2).today)


def test_all_practice_is_done_once_and_at_most_one_a_day():
    days = [[i.topic_id for i in out.today if i.activity == "practice"]
            for out in simulate("2027-03-19").values()]
    assert max(len(d) for d in days) == 1
    done = sorted(t for d in days for t in d)
    assert done == sorted(r.topic_id for r in ROWS if r.content_type != "lecture")


def test_practice_exams_wait_for_exam_week():
    quarter = simulate("2027-02-03")
    exam_days = [d for d, out in quarter.items() if any(i.content_type == "test" for i in out.today)]
    assert exam_days and min(exam_days) >= "2027-01-27"


def test_practice_without_known_topics_is_reported():
    rows = ROWS + [CourseRow("stats120b-x", "stats120b", "Mystery", "hw")]
    assert any("stats120b-x" in w for w in plan("2027-01-04", rows=rows).warnings)


# ── available days ────────────────────────────────────────────────────────────

WEEKDAYS = [d.isoformat() for d in (date(2027, 1, 4) + timedelta(days=n) for n in range(75)) if d.weekday() < 5]


def test_nothing_is_planned_on_days_you_are_not_free():
    out = plan("2027-01-08", free=WEEKDAYS, done=2)
    assert out.this_week and {i.day for i in out.this_week} <= set(WEEKDAYS)
    assert plan("2027-01-09", free=WEEKDAYS).today == []      # a Saturday


def test_no_free_day_before_the_midterm_moves_topics_to_the_final():
    out = plan("2027-01-05", free=["2027-01-04", "2027-02-10", "2027-02-11"])
    assert out.this_week == []
    assert out.pace.projected_finish_date == "2027-02-11"


# ── pace flag ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("today, done, flag", [
    ("2027-01-01", 0, "on_track"),    # before the quarter starts
    ("2027-01-06", 0, "on_track"),
    ("2027-01-07", 0, "behind"),      # T01 was planned to end Jan 6
    ("2027-01-10", 2, "on_track"),
    ("2027-01-25", 0, "lock_in"),     # 11 topics, 9 days to the midterm
    ("2027-02-03", 11, "on_track"),
    ("2027-02-10", 3, "lock_in"),     # unfinished midterm topics carry to the final
    ("2027-03-18", 19, "on_track"),
])
def test_pace_flag(today, done, flag):
    assert plan(today, done).pace.flag == flag


@pytest.mark.parametrize("done", range(12))
def test_the_flag_never_improves_while_nothing_gets_done(done):
    order = ["on_track", "behind", "lock_in"]
    days = [(date(2027, 1, 4) + timedelta(days=n)).isoformat() for n in range(30)]   # to the midterm
    flags = [order.index(plan(day, done).pace.flag) for day in days]
    assert flags == sorted(flags)


def test_nothing_new_is_planned_before_the_start_date():
    out = plan("2027-01-01")
    assert out.today == []
    assert out.this_week[0].day == STATS120B_START


# ── stress test ───────────────────────────────────────────────────────────────

def survives(out):
    s = out.stress_test
    return s.sick_one_week_ok, s.unmotivated_one_week_ok, s.both_ok


@pytest.mark.parametrize("today, expected", [      # nothing finished, 11 topics, midterm Feb 3
    ("2027-01-04", (True, True, True)),            # 30 days left
    ("2027-01-13", (True, True, False)),           # 21 days: both bad weeks leave 10.5
    ("2027-01-18", (False, True, False)),          # 16 days: a sick week leaves 9
    ("2027-01-21", (False, False, False)),         # 13 days: a half-speed week leaves 9.5
])
def test_bad_weeks_become_fatal_one_by_one(today, expected):
    out = plan(today)
    assert survives(out) == expected
    assert any("Lock in now" in w for w in out.warnings) == (expected != (True, True, True))


def test_warning_names_the_bad_week_and_the_numbers():
    warning = plan("2027-01-18").stress_test.warning_message
    assert "sick for a week" in warning
    assert "11 topics but 9 study days before the Midterm" in warning


def test_impossible_even_without_a_bad_week_is_lock_in():
    out = plan("2027-01-26")                       # 8 days for 11 topics
    assert out.pace.flag == "lock_in"
    assert any("no longer possible" in w for w in out.warnings)


def test_days_you_are_not_free_count_against_you():
    assert survives(plan("2027-01-13")) != survives(plan("2027-01-13", free=WEEKDAYS))


def test_finished_student_survives_everything():
    out = plan("2027-02-01", done=19)
    assert survives(out) == (True, True, True) and out.stress_test.warning_message is None


# ── edges and warnings ────────────────────────────────────────────────────────

def test_placeholder_date_is_warned_until_the_exam_passes():
    assert any("placeholder" in w for w in plan("2027-01-04").warnings)
    assert not any("placeholder" in w for w in plan("2027-02-03", done=11).warnings)


def test_no_exams_plans_nothing_and_says_so():
    out = plan("2027-01-04", exams=[])
    assert out.today == [] and out.this_week == []
    assert any("Not planned" in w for w in out.warnings)


def test_unknown_last_topic_is_an_error():
    with pytest.raises(ValueError, match="T99"):
        plan("2027-01-04", exams=[Exam("Midterm", "2027-02-03", last_topic_id="T99")])


def test_extra_material_is_reported_not_silently_dropped():
    extra = CourseRow("stats120b-video-01", "stats120b", "Extra video", "video")
    assert any("stats120b-video-01" in w for w in plan("2027-01-04", rows=[*ROWS, extra]).warnings)
    assert not any("extra material" in w for w in plan("2027-01-04").warnings)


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
    assert out.progress_report.this_week[0].topic_id == "stats120b-T01"
    assert out.progress_report.pace.topics_remaining == 19
    assert out.progress_report.stress_test.both_ok
