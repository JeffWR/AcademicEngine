"""
supabase_storage.py — Progress and recordings in Supabase.

To connect it (steps in README.md): run supabase/schema.sql in your project,
install the client, and set SUPABASE_URL and SUPABASE_SECRET_KEY. The secret key
skips the tables' access rules, so it belongs on your own computer or server
only, never in a web page.
"""

import os
from dataclasses import asdict, fields
from typing import Any

from academic_engine.types import ProgressRow, RecordingEntry

PROGRESS = "academic_progress"
RECORDINGS = "academic_recordings"


class SupabaseStorage:
    def __init__(self, client: Any):
        self.client = client

    def load_progress(self, course_id: str) -> list[ProgressRow]:
        columns = ",".join(field.name for field in fields(ProgressRow))
        answer = self.client.table(PROGRESS).select(columns).eq("course_id", course_id).execute()
        return [ProgressRow(**row) for row in answer.data]

    def save_progress(self, rows: list[ProgressRow]) -> None:
        if rows:
            self.client.table(PROGRESS).upsert(
                [asdict(row) for row in rows], on_conflict="course_id,topic_id"
            ).execute()

    def save_recording(self, entry: RecordingEntry, course_id: str) -> None:
        # An upsert, so saving the same session again after a lost connection is harmless.
        self.client.table(RECORDINGS).upsert(
            {**asdict(entry), "course_id": course_id}, on_conflict="session_id"
        ).execute()


def connect() -> SupabaseStorage:
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SECRET_KEY")
    if not url or not key:
        raise ValueError("Supabase isn't set up: SUPABASE_URL and SUPABASE_SECRET_KEY are needed (see README).")
    try:
        from supabase import create_client
    except ImportError:
        raise ValueError("The Supabase client isn't installed: pip install supabase") from None
    return SupabaseStorage(create_client(url, key))
