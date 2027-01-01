"""
shield_proxy.py — Stub for the external Shield system.

IN:  list[StudyItem]
OUT: ShieldResult  (accepted, rejected)

Shield is external to this module. This proxy speaks to it.
Real version will make an HTTP call and parse Shield's response.

Stub accepts everything so the full loop runs without a real Shield.
"""

from academic_engine.types import ShieldResult, StudyItem


def push(items: list[StudyItem]) -> ShieldResult:
    # STUB: accepts all items, rejects none.
    return ShieldResult(
        accepted=list(items),
        rejected=[],
    )
