"""
cs.py — Adapter for Computer Science courses.

CS content style: lecture notes, coding homework, programming projects,
and exams that mix code tracing with short proofs.

IN:  CSRawContent
OUT: NormalizedContent

CSRawContent shape (locked):
  course_id:            str
  lecture_notes:        list[{week: int, title: str, file_path: str}]
  homework:             list[{number: int, description: str, file_path: str}]
  programming_projects: list[{name: str, language: str, file_path: str}]
  exams:                list[{name: str, topics: list[str], file_path: str}]
"""

from dataclasses import dataclass, field
from academic_engine.types import NormalizedContent, TopicItem


@dataclass
class CSRawContent:
    course_id: str
    lecture_notes: list[dict] = field(default_factory=list)         # {week, title, file_path}
    homework: list[dict] = field(default_factory=list)              # {number, description, file_path}
    programming_projects: list[dict] = field(default_factory=list)  # {name, language, file_path}
    exams: list[dict] = field(default_factory=list)                 # {name, topics, file_path}


def run(raw: CSRawContent) -> NormalizedContent:
    items: list[TopicItem] = []
    cid = raw.course_id

    for i, ln in enumerate(raw.lecture_notes):
        items.append(TopicItem(
            topic_id=f"{cid}-lecture-{i+1:02d}",
            course_id=cid,
            subtopic=ln.get("title", f"Lecture {i+1}"),
            content_type="lecture",
            kind="reading",
            details={"week": ln.get("week")},
            resource_refs=[ln["file_path"]] if ln.get("file_path") else [],
        ))

    for i, hw in enumerate(raw.homework):
        items.append(TopicItem(
            topic_id=f"{cid}-hw-{i+1:02d}",
            course_id=cid,
            subtopic=f"HW {hw.get('number', i+1)}: {hw.get('description', '')}".strip(": "),
            content_type="hw",
            kind="code_problem",
            details={"description": hw.get("description", "")},
            resource_refs=[hw["file_path"]] if hw.get("file_path") else [],
        ))

    for i, proj in enumerate(raw.programming_projects):
        items.append(TopicItem(
            topic_id=f"{cid}-proj-{i+1:02d}",
            course_id=cid,
            subtopic=proj.get("name", f"Project {i+1}"),
            content_type="project",
            kind="code_problem",
            details={"language": proj.get("language", "")},
            resource_refs=[proj["file_path"]] if proj.get("file_path") else [],
        ))

    for i, ex in enumerate(raw.exams):
        items.append(TopicItem(
            topic_id=f"{cid}-exam-{i+1:02d}",
            course_id=cid,
            subtopic=ex.get("name", f"Exam {i+1}"),
            content_type="test",
            kind="code_problem",
            details={"topics": ex.get("topics", [])},
            resource_refs=[ex["file_path"]] if ex.get("file_path") else [],
        ))

    return NormalizedContent(course_id=cid, items=items)
