"""
test_shield.py — What happens when Shield turns items down.
"""

from academic_engine import engine
from academic_engine.adapters import stats
from academic_engine.data.stats120b import STATS120B_CONTENT, STATS120B_EXAMS, STATS120B_START
from academic_engine.stores import progress as progress_store
from academic_engine.types import (
    ContentPackage, EngineInput, ProgressRow, RejectedItem, ShieldResult,
)

ITEMS = stats.run(STATS120B_CONTENT).items


class FakeShield:
    """Rejects what `refuse` says to, and remembers every push."""

    def __init__(self, refuse):
        self.refuse, self.pushes = refuse, []

    def __call__(self, items):
        self.pushes.append([i.topic_id for i in items])
        return ShieldResult(
            accepted=[i for i in items if not self.refuse(i)],
            rejected=[RejectedItem(i, "gym at 6pm") for i in items if self.refuse(i)],
        )


def run(today, refuse, tmp_path, done=0, free=()):
    rows = [
        ProgressRow(f"stats120b-T{n:02d}", "stats120b", 0.9, 0.9, "2027-01-10", today, 1, 1)
        for n in range(1, done + 1)
    ]
    progress_store.save(rows, str(tmp_path))
    shield = FakeShield(refuse)
    out = engine.run(EngineInput(
        content_package=ContentPackage("stats120b", {}, ITEMS), available_days=list(free),
        state_dir=str(tmp_path), exams=STATS120B_EXAMS, start_date=STATS120B_START, today=today,
    ), push=shield)
    return out, shield


def test_accepted_items_are_pushed_once(tmp_path):
    out, shield = run("2027-01-11", lambda i: False, tmp_path, done=3)
    assert len(shield.pushes) == 1
    assert len(out.pushed_items) == len(shield.pushes[0]) >= 4      # 3 reviews + a new topic


def test_rejected_new_topic_moves_and_the_reason_is_reported(tmp_path):
    out, shield = run("2027-01-04", lambda i: i.activity == "learn", tmp_path)
    assert shield.pushes == [["stats120b-T01"]]
    assert out.pushed_items == []
    assert [r.reason for r in out.rejected_items] == ["gym at 6pm"]
    note = next(w for w in out.progress_report.warnings if "Shield" in w)
    assert "learn stats120b-T01" in note and "gym at 6pm" in note and "2027-01-05" in note


def test_rejecting_one_review_keeps_the_rest(tmp_path):
    out, _ = run("2027-01-11", lambda i: i.topic_id == "stats120b-T02", tmp_path, done=3)
    pushed = [i.topic_id for i in out.pushed_items]
    assert "stats120b-T01" in pushed and "stats120b-T02" not in pushed
    assert any("review stats120b-T02" in w and "2027-01-12" in w for w in out.progress_report.warnings)


def test_rejected_homework_lets_the_next_one_take_its_place(tmp_path):
    out, shield = run("2027-01-20", lambda i: i.topic_id.endswith("ps-01"), tmp_path, done=11)
    practice = [i.topic_id for i in out.pushed_items if i.activity == "practice"]
    assert len(shield.pushes) == 2
    assert len(practice) == 1 and not practice[0].endswith("ps-01")


def test_shield_that_rejects_everything_still_ends(tmp_path):
    out, shield = run("2027-01-28", lambda i: True, tmp_path, done=11)
    offered = [t for push in shield.pushes for t in push]
    assert out.pushed_items == []
    assert len(offered) == len(set(offered)) == len(out.rejected_items)


def test_no_later_day_before_the_exam_is_reported(tmp_path):
    out, _ = run("2027-03-18", lambda i: i.topic_id == "stats120b-T19", tmp_path, done=18)
    assert any("No other day this week" in w for w in out.progress_report.warnings)
    assert any("Not planned" in w and "T19" in w for w in out.progress_report.warnings)


def test_nothing_is_pushed_on_a_day_off(tmp_path):
    out, shield = run("2027-01-05", lambda i: False, tmp_path, free=["2027-01-04", "2027-01-06"])
    assert shield.pushes == [] and out.pushed_items == []
