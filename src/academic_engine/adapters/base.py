"""
base.py — The contract every adapter must satisfy.

An adapter is any object that has a run() method matching this signature:
    run(raw) -> NormalizedContent

Using a Protocol means Python checks the shape at type-check time
(mypy / Pyright) without forcing inheritance on every adapter.
"""

from typing import Any, Protocol
from academic_engine.types import NormalizedContent


class Adapter(Protocol):
    def run(self, raw: Any) -> NormalizedContent: ...
