"""
storage.py — Where progress and recordings are kept.

Storage is the contract: three methods. Two places keep to it:
  FileStorage       files in a folder (the default)
  SupabaseStorage   a Supabase database, in supabase_storage.py

Nothing else in the module knows which one is in use.
"""

import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

from academic_engine.types import ProgressRow, RecordingEntry


class Storage(Protocol):
    def load_progress(self, course_id: str) -> list[ProgressRow]: ...
    def save_progress(self, rows: list[ProgressRow]) -> None: ...
    def save_recording(self, entry: RecordingEntry, course_id: str) -> None: ...


class FileStorage:
    """
    <folder>/<course_id>/progress.json                     the whole table, readable
    <folder>/<course_id>/recordings/<time>_<topic>_<id>.json   one file per session
    An empty folder name means "save nothing" (used by tests).
    """

    def __init__(self, folder: str):
        self.folder = folder

    def load_progress(self, course_id: str) -> list[ProgressRow]:
        path = Path(self.folder) / course_id / "progress.json"
        if not self.folder or not path.exists():
            return []
        return [ProgressRow(**row) for row in json.loads(path.read_text(encoding="utf-8"))]

    def save_progress(self, rows: list[ProgressRow]) -> None:
        if not self.folder or not rows:
            return
        path = Path(self.folder) / rows[0].course_id / "progress.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write a copy, then swap it in, so a crash can't leave a half-written table.
        temporary = path.with_suffix(".tmp")
        temporary.write_text(_json([asdict(row) for row in rows]), encoding="utf-8")
        os.replace(temporary, path)

    def save_recording(self, entry: RecordingEntry, course_id: str) -> None:
        if not self.folder:
            return
        folder = Path(self.folder) / course_id / "recordings"
        folder.mkdir(parents=True, exist_ok=True)
        time = entry.timestamp[:19].replace(":", "-")
        path = folder / f"{time}_{entry.topic_id}_{entry.session_id[:8]}.json"
        path.write_text(_json(asdict(entry)), encoding="utf-8")


def _json(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)
