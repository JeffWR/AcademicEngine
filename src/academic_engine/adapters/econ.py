"""
econ.py — Adapter for Economics courses.

Econ content style: concept-heavy slides, calculation/derivation problem sets,
required readings, and essay or calculation exams.

IN:  EconRawContent
OUT: NormalizedContent

EconRawContent shape (locked):
  course_id:     str
  lecture_slides: list[{week: int, title: str, file_path: str}]
  problem_sets:  list[{number: int, topics: list[str], file_path: str}]
  readings:      list[{title: str, author: str, file_path: str}]
  exams:         list[{name: str, exam_type: str, topics: list[str], file_path: str}]
                 exam_type: "calculation" | "essay" | "mixed"
"""

from dataclasses import dataclass, field
from academic_engine.types import NormalizedContent, TopicItem


@dataclass
class EconRawContent:
    course_id: str
    lecture_slides: list[dict] = field(default_factory=list)  # {week, title, file_path}
    problem_sets: list[dict] = field(default_factory=list)    # {number, topics, file_path}
    readings: list[dict] = field(default_factory=list)        # {title, author, file_path}
    exams: list[dict] = field(default_factory=list)           # {name, exam_type, topics, file_path}


def run(raw: EconRawContent) -> NormalizedContent:
    items: list[TopicItem] = []
    cid = raw.course_id

    for i, sl in enumerate(raw.lecture_slides):
        items.append(TopicItem(
            topic_id=f"{cid}-lecture-{i+1:02d}",
            course_id=cid,
            subtopic=sl.get("title", f"Lecture {i+1}"),
            content_type="lecture",
            kind="reading",
            details={"week": sl.get("week")},
            resource_refs=[sl["file_path"]] if sl.get("file_path") else [],
        ))

    for i, ps in enumerate(raw.problem_sets):
        items.append(TopicItem(
            topic_id=f"{cid}-ps-{i+1:02d}",
            course_id=cid,
            subtopic=f"Problem Set {ps.get('number', i+1)}",
            content_type="hw",
            kind="calculation",
            details={"topics": ps.get("topics", [])},
            resource_refs=[ps["file_path"]] if ps.get("file_path") else [],
        ))

    for i, r in enumerate(raw.readings):
        items.append(TopicItem(
            topic_id=f"{cid}-reading-{i+1:02d}",
            course_id=cid,
            subtopic=r.get("title", f"Reading {i+1}"),
            content_type="reading",
            kind="reading",
            details={"author": r.get("author", "")},
            resource_refs=[r["file_path"]] if r.get("file_path") else [],
        ))

    for i, ex in enumerate(raw.exams):
        exam_type = ex.get("exam_type", "calculation")
        kind = "essay" if exam_type == "essay" else "calculation"
        items.append(TopicItem(
            topic_id=f"{cid}-exam-{i+1:02d}",
            course_id=cid,
            subtopic=ex.get("name", f"Exam {i+1}"),
            content_type="test",
            kind=kind,
            details={"exam_type": exam_type, "topics": ex.get("topics", [])},
            resource_refs=[ex["file_path"]] if ex.get("file_path") else [],
        ))

    return NormalizedContent(course_id=cid, items=items)
