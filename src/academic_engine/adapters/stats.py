"""
stats.py — Adapter for Statistics courses.

Stats content style: derivation-heavy slides, calculation problem sets,
timed exams, and lecture videos.

IN:  StatsRawContent
OUT: NormalizedContent

StatsRawContent shape (locked):
  course_id:    str
  slides:       list[{week: int, title: str, file_path: str}]
  problem_sets: list[{number: int, topics: list[str], file_path: str}]
  exams:        list[{name: str, topics: list[str], file_path: str}]
  videos:       list[{title: str, url: str, week: int}]
"""

from dataclasses import dataclass, field
from academic_engine.types import NormalizedContent, TopicItem


@dataclass
class StatsRawContent:
    course_id: str
    slides: list[dict] = field(default_factory=list)        # {week, title, file_path}
    problem_sets: list[dict] = field(default_factory=list)  # {number, topics, file_path}
    exams: list[dict] = field(default_factory=list)         # {name, topics, file_path}
    videos: list[dict] = field(default_factory=list)        # {title, url, week}


def run(raw: StatsRawContent) -> NormalizedContent:
    items: list[TopicItem] = []
    cid = raw.course_id

    for i, s in enumerate(raw.slides):
        items.append(TopicItem(
            topic_id=f"{cid}-lecture-{i+1:02d}",
            course_id=cid,
            subtopic=s.get("title", f"Lecture {i+1}"),
            content_type="lecture",
            kind="reading",
            details={"week": s.get("week"), "source": "slides"},
            resource_refs=[s["file_path"]] if s.get("file_path") else [],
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

    for i, ex in enumerate(raw.exams):
        items.append(TopicItem(
            topic_id=f"{cid}-exam-{i+1:02d}",
            course_id=cid,
            subtopic=ex.get("name", f"Exam {i+1}"),
            content_type="test",
            kind="calculation",
            details={"topics": ex.get("topics", [])},
            resource_refs=[ex["file_path"]] if ex.get("file_path") else [],
        ))

    for i, v in enumerate(raw.videos):
        items.append(TopicItem(
            topic_id=f"{cid}-video-{i+1:02d}",
            course_id=cid,
            subtopic=v.get("title", f"Video {i+1}"),
            content_type="video",
            kind="reading",
            details={"week": v.get("week"), "url": v.get("url")},
            resource_refs=[v["url"]] if v.get("url") else [],
        ))

    return NormalizedContent(course_id=cid, items=items)
