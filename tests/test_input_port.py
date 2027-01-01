"""
test_input_port.py — Bad input is refused at the door, with every problem named.
"""

from dataclasses import replace

import pytest
from academic_engine.ports import input_port
from academic_engine.types import ContentPackage, EngineInput, Exam, TopicItem

T1 = TopicItem("T1", "c", "First", "lecture", "general", {})
HW = TopicItem("HW", "c", "Homework", "hw", "general", {})
GOOD = EngineInput(
    content_package=ContentPackage("c", {}, [T1, HW]),
    available_days=["2027-01-05"],
    exams=[Exam("Final", "2027-03-19", last_topic_id="T1")],
    start_date="2027-01-04", today="2027-01-05",
)


def test_good_input_passes_through_unchanged():
    assert input_port.run(GOOD) is GOOD


def test_start_and_today_may_be_empty():
    input_port.run(replace(GOOD, start_date="", today=""))


@pytest.mark.parametrize("bad, message", [
    (replace(GOOD, content_package=ContentPackage("", {}, [])), "course_id is empty"),
    (replace(GOOD, content_package=ContentPackage("c", {}, [])), "no items"),
    (replace(GOOD, content_package=ContentPackage("c", {}, [T1, T1])), "'T1' is used 2 times"),
    (replace(GOOD, content_package=ContentPackage("d", {}, [T1])), "belongs to course 'c'"),
    (replace(GOOD, exams=[Exam("Final", "2027-03-19", "T9")]), "'T9', which is not a topic"),
    (replace(GOOD, exams=[Exam("Final", "2027-03-19", "HW")]), "'HW', which is not a topic"),
    (replace(GOOD, exams=[Exam("Final", "March 19")]), "Final date 'March 19'"),
    (replace(GOOD, available_days=["20270105"]), "available day '20270105'"),
    (replace(GOOD, today="2027-02-30"), "today '2027-02-30'"),
])
def test_bad_input_is_refused(bad, message):
    with pytest.raises(ValueError, match="Bad engine input") as error:
        input_port.run(bad)
    assert message in str(error.value)


def test_every_problem_is_listed_at_once():
    with pytest.raises(ValueError) as error:
        input_port.run(replace(GOOD, today="soon", start_date="later"))
    assert "soon" in str(error.value) and "later" in str(error.value)
