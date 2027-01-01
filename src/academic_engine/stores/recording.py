"""
recording.py — Keeps every study session, for improving the system later.

IN:  RecordingEntry, state_dir
OUT: None

One file per session: <state_dir>/<course_id>/recordings/<time>_<topic>_<id>.json
Files are only ever added, never changed. state_dir "" means "don't save".
"""

import json
from dataclasses import asdict
from pathlib import Path

from academic_engine.types import RecordingEntry


def save(entry: RecordingEntry, course_id: str, state_dir: str) -> None:
    if not state_dir:
        return
    folder = Path(state_dir) / course_id / "recordings"
    folder.mkdir(parents=True, exist_ok=True)
    time = entry.timestamp[:19].replace(":", "-")
    path = folder / f"{time}_{entry.topic_id}_{entry.session_id[:8]}.json"
    path.write_text(json.dumps(asdict(entry), indent=2, ensure_ascii=False), encoding="utf-8")
