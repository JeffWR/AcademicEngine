"""
practice_bank.py — Turns your study notes into test questions.

IN:  the text of PRACTICE_BANK.md or *_BRAIN.md
OUT: {"T01": [{"prompt", "answer", "source"}, ...], ...}

The questions travel in TopicItem.details["questions"], the loose field, so no
contract changes.
"""

import re

Questions = dict[str, list[dict]]


def parse_practice_bank(text: str) -> Questions:
    """
    Reads entries like:
        **Q26 (T14/T16).** Question text
        > Answer text
    A question tagged with two topics is added to both.
    """
    found: Questions = {}
    pattern = r"^\*\*(Q\d+) \(([^)]+)\)\.\*\*[ ]*(.+)\n((?:>.*(?:\n|$))+)"
    for number, tags, prompt, answer in re.findall(pattern, text, re.M):
        answer = " ".join(line.lstrip("> ").strip() for line in answer.splitlines())
        for topic in tags.split("/"):
            found.setdefault(topic.strip(), []).append(
                {"prompt": prompt.strip(), "answer": answer.strip(), "source": number}
            )
    return found


def parse_recall_cards(text: str) -> Questions:
    """
    Reads the RECALL line under each "### T09 | ..." heading:
        RECALL: question? (answer) · question? (answer)
    """
    found: Questions = {}
    topic = ""
    for line in text.splitlines():
        heading = re.match(r"### (T\d+) \|", line)
        if heading:
            topic = heading.group(1)
        elif line.startswith("RECALL:") and topic:
            for card in line.removeprefix("RECALL:").split(" · "):
                prompt, _, answer = card.strip().partition("? (")
                if answer:
                    found.setdefault(topic, []).append(
                        {"prompt": prompt + "?", "answer": answer.removesuffix(")"), "source": "recall"}
                    )
    return found
