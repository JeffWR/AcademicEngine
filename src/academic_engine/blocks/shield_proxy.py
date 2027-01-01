"""
shield_proxy.py — Stand-in for Shield, which lives outside this module.

IN:  list[StudyItem]
OUT: ShieldResult  (accepted, rejected)

It accepts everything, so the module runs on its own. To connect the real
Shield, pass any function with this same shape: engine.run(engine_input, push=...).
"""

from academic_engine.types import ShieldResult, StudyItem


def push(items: list[StudyItem]) -> ShieldResult:
    return ShieldResult(accepted=list(items), rejected=[])
