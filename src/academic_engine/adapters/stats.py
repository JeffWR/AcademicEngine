"""
stats.py — Adapter for Statistics courses.

Stats content style: derivation-heavy slides, calculation problem sets,
timed exams, and lecture videos.

IN:  StatsRawContent
OUT: NormalizedContent

StatsRawContent shape (locked):
  course_id:    str
  slides:       list[{week, title, file_path,
                      topic_id?,      ← pin the ID (e.g. "stats120b-T01")
                      kind?,          ← override default "reading"
                      extra_refs?,    ← additional PDFs for this topic
                      exam_weight?,   ← 1-3 difficulty signal for planner
                      key?,           ← key formulas string for study loop
                      videos?,        ← [{title, url}] embedded per-topic
                      questions?}]    ← [{prompt, answer, source}] for the study loop
  problem_sets: list[{number, topics, file_path,
                      solution_path?}]  ← solution PDF added to resource_refs
  exams:        list[{name, topics, file_path,
                      solution_path?}]
  videos:       list[{title, url, week}]  ← course-level standalone videos
"""

from dataclasses import dataclass, field
from academic_engine.types import NormalizedContent, TopicItem


@dataclass
class StatsRawContent:
    course_id: str
    slides: list[dict] = field(default_factory=list)
    problem_sets: list[dict] = field(default_factory=list)
    exams: list[dict] = field(default_factory=list)
    videos: list[dict] = field(default_factory=list)


def run(raw: StatsRawContent) -> NormalizedContent:
    items: list[TopicItem] = []
    cid = raw.course_id

    for i, s in enumerate(raw.slides):
        tid = s.get("topic_id") or f"{cid}-lecture-{i+1:02d}"
        kind = s.get("kind", "reading")

        refs: list[str] = []
        if s.get("file_path"):
            refs.append(s["file_path"])
        refs.extend(s.get("extra_refs", []))
        for v in s.get("videos", []):
            if v.get("url"):
                refs.append(v["url"])

        items.append(TopicItem(
            topic_id=tid,
            course_id=cid,
            subtopic=s.get("title", f"Lecture {i+1}"),
            content_type="lecture",
            kind=kind,
            details={
                "week": s.get("week"),
                "source": "slides",
                "exam_weight": s.get("exam_weight", 1),
                "key": s.get("key", ""),
                "videos": s.get("videos", []),
                "questions": s.get("questions", []),
            },
            resource_refs=refs,
        ))

    for i, ps in enumerate(raw.problem_sets):
        refs = [ps["file_path"]] if ps.get("file_path") else []
        if ps.get("solution_path"):
            refs.append(ps["solution_path"])
        items.append(TopicItem(
            topic_id=f"{cid}-ps-{i+1:02d}",
            course_id=cid,
            subtopic=f"Problem Set {ps.get('number', i+1)}",
            content_type="hw",
            kind="calculation",
            details={"topics": ps.get("topics", [])},
            resource_refs=refs,
        ))

    for i, ex in enumerate(raw.exams):
        refs = [ex["file_path"]] if ex.get("file_path") else []
        if ex.get("solution_path"):
            refs.append(ex["solution_path"])
        items.append(TopicItem(
            topic_id=f"{cid}-exam-{i+1:02d}",
            course_id=cid,
            subtopic=ex.get("name", f"Exam {i+1}"),
            content_type="test",
            kind="calculation",
            details={"topics": ex.get("topics", [])},
            resource_refs=refs,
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
