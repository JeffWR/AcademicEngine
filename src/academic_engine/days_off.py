"""
days_off.py — The days you can't study, kept in <state folder>/days_off.txt.

One date per line, so you can also edit the file by hand. The engine itself takes
the opposite, a list of days you can study; free_days() turns one into the other.
"""

from datetime import date, timedelta
from pathlib import Path

FILE = "days_off.txt"


def load(state_dir: str) -> list[str]:
    path = Path(state_dir) / FILE
    if not path.exists():
        return []
    return sorted({_checked(line.strip()) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()})


def add(state_dir: str, day: str) -> list[str]:
    return _save(state_dir, {*load(state_dir), _checked(day)})


def remove(state_dir: str, day: str) -> list[str]:
    return _save(state_dir, {*load(state_dir)} - {_checked(day)})


def free_days(off: list[str], first: str, last: str) -> list[str]:
    """Every day from first to last that isn't off. No days off gives [], which means every day."""
    if not off:
        return []
    start = date.fromisoformat(first)
    days = (start + timedelta(days=n) for n in range((date.fromisoformat(last) - start).days + 1))
    return [d.isoformat() for d in days if d.isoformat() not in off]


def _save(state_dir: str, days: set[str]) -> list[str]:
    path = Path(state_dir) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{day}\n" for day in sorted(days)), encoding="utf-8")
    return sorted(days)


def _checked(day: str) -> str:
    try:
        if date.fromisoformat(day).isoformat() == day:
            return day
    except ValueError:
        pass
    raise ValueError(f"day off '{day}' is not a YYYY-MM-DD date")
