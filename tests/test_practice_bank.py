"""test_practice_bank.py — Questions are read correctly from the study notes."""

import pytest
from academic_engine.adapters.practice_bank import parse_practice_bank, parse_recall_cards
from academic_engine.data import stats120b

BANK = """# Bank
**Q1 (T01).** First question?
> First answer.

**Q26 (T14/T16).** Second question?
> Line one.
> Line two.

## Real exam questions log
"""

BRAIN = """### T01 | Toolkit | prereq | 0-1 | 3
KEY: facts
RECALL: Var of Bin(n,p)? (np(1−p)) · Mean of Exp(λ)? (1/λ)
### T02 | No cards | prereq | 1 | 2
KEY: facts
"""


def test_bank_reads_question_answer_and_number():
    assert parse_practice_bank(BANK)["T01"] == [
        {"prompt": "First question?", "answer": "First answer.", "source": "Q1"}
    ]


def test_question_with_two_tags_goes_to_both_topics():
    found = parse_practice_bank(BANK)
    assert found["T14"] == found["T16"]
    assert found["T14"][0]["answer"] == "Line one. Line two."


def test_recall_cards_keep_brackets_inside_answers():
    found = parse_recall_cards(BRAIN)
    assert [c["answer"] for c in found["T01"]] == ["np(1−p)", "1/λ"]
    assert "T02" not in found


@pytest.mark.skipif(not stats120b._BASE.exists(), reason="course folder is not on this machine")
def test_all_38_real_questions_are_imported():
    questions = [q for t in stats120b.STATS120B_CONTENT.slides for q in t["questions"]]
    assert {q["source"] for q in questions} - {"recall"} == {f"Q{n}" for n in range(1, 39)}
    assert all(q["prompt"] and q["answer"] for q in questions)
