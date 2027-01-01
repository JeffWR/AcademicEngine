"""
dispatcher.py — Routes raw content to the right adapter by subject name.

Usage:
    from academic_engine.adapters import dispatcher
    from academic_engine.adapters.stats import StatsRawContent

    raw = StatsRawContent(course_id="stats110", slides=[...], ...)
    normalized = dispatcher.dispatch("stats", raw)

To add a new subject:
    1. Create adapters/<subject>.py with a run() function and a Raw dataclass.
    2. Import it here and add one line to the _ROUTES dict.
    Nothing else changes.
"""

from typing import Any
from academic_engine.types import NormalizedContent
from academic_engine.adapters import stats, cs, econ

_ROUTES: dict[str, Any] = {
    "stats": stats.run,
    "cs":    cs.run,
    "econ":  econ.run,
}


def dispatch(subject: str, raw_content: Any) -> NormalizedContent:
    subject_key = subject.lower().strip()
    if subject_key not in _ROUTES:
        known = ", ".join(sorted(_ROUTES.keys()))
        raise ValueError(
            f"No adapter for subject '{subject}'. "
            f"Known subjects: {known}. "
            f"Add one in adapters/dispatcher.py."
        )
    return _ROUTES[subject_key](raw_content)


def registered_subjects() -> list[str]:
    """Return all subject keys the dispatcher knows about."""
    return sorted(_ROUTES.keys())
