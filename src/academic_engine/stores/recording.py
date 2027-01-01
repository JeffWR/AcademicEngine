"""
recording.py — Append-only store for session transcripts and scores.

IN:  RecordingEntry
OUT: None  (write-only from the engine's perspective)

Real version will persist to disk / database.
Stub prints a confirmation line so you can see it was called.
"""

from academic_engine.types import RecordingEntry


_in_memory: list[RecordingEntry] = []   # stub backing store


def save(entry: RecordingEntry) -> None:
    # STUB: holds entries in a list so tests can inspect them.
    _in_memory.append(entry)
    print(f"[RecordingStore] saved session {entry.session_id} for {entry.topic_id}")


def all_entries() -> list[RecordingEntry]:
    """Test / swarm helper — not called by the normal engine path."""
    return list(_in_memory)
