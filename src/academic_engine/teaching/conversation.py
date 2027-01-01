"""
conversation.py — The talk between a tutor and the student, shared by every study loop.
"""

from typing import Protocol

STOP = "quit"   # a whole word, because "q" can be a real answer in a statistics course


class Student(Protocol):
    """Whoever is studying: the terminal now, an app later."""
    def show(self, text: str) -> None: ...
    def ask(self, prompt: str) -> str: ...
    def give(self, text: str) -> None: ...      # text to take elsewhere, such as the clipboard


class Stopped(Exception):
    """The student typed quit."""


class Conversation:
    """Passes everything to the student and keeps a copy for the recording."""

    def __init__(self, student: Student):
        self.student = student
        self.lines: list[str] = []

    @property
    def transcript(self) -> str:
        return "\n".join(self.lines)

    def show(self, text: str) -> None:
        self.lines.append(text)
        self.student.show(text)

    def ask(self, prompt: str) -> str:
        answer = self.student.ask(prompt).strip()
        self.lines.append(f"{prompt}{answer}")
        if answer.lower() == STOP:
            raise Stopped
        return answer
