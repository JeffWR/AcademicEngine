"""
digital_brain.py — Port stub for "what I already know."

IN:  list[str]       (topic_ids to check)
OUT: list[KnownTopic]

This block is a PORT, not built here. The real version will query
an external system. The stub marks everything as not-yet-known so
the engine can run without it.
"""

from academic_engine.types import KnownTopic


def query(topic_ids: list[str]) -> list[KnownTopic]:
    # STUB: returns not-known for every topic.
    return [KnownTopic(topic_id=t, already_known=False) for t in topic_ids]
