"""
types.py — Every data shape used by every block.

Rule: if a block's input or output type changes, it changes here first.
      The block file itself only imports from this file.

kind vocabulary (used in TopicItem, CourseRow, StudyItem):
  "calculation"       — numeric / algebraic work (stats, econ, physics)
  "code_problem"      — write or trace code (CS)
  "proof"             — formal logical proof (CS theory, math)
  "derivation"        — step-by-step derivation (econ theory, physics)
  "essay"             — written argument or analysis
  "reading"           — consume lecture slides, textbook, video
  "multiple_choice"   — recall-style quiz
  "general"           — fallback when kind is not yet known
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


# A topic counts as learned at this mastery. The Planner and every study loop share it.
GOAL_MASTERY = 0.7
# Right on a retest counts a little less than right first time.
RETEST_CREDIT = 0.8


# ─── Adapter output types (shared contract between adapters and the engine) ───

@dataclass
class TopicItem:
    """
    The unified shape every adapter must produce.
    ContentPackage.items is a list of these.
    """
    topic_id: str
    course_id: str
    subtopic: str
    content_type: str    # "lecture" | "hw" | "test" | "video" | "textbook" | "problem_set" | "reading" | "project"
    kind: str            # see vocabulary at top of file
    details: dict        # loose bag for anything truly subject-specific
    resource_refs: list[str] = field(default_factory=list)


@dataclass
class NormalizedContent:
    """What every adapter returns. ContentPackage is built from this."""
    course_id: str
    items: list[TopicItem]


# ─── Primitive shared types ───────────────────────────────────────────────────

@dataclass
class KnownTopic:
    """Digital brain's verdict on one topic."""
    topic_id: str
    already_known: bool


@dataclass
class CourseRow:
    """
    One row in the Course Content table.
    Built once before the quarter; rarely changes.
    Mirrors TopicItem plus already_known (stamped later by DigitalBrainPort).
    """
    topic_id: str
    course_id: str
    subtopic: str
    content_type: str
    kind: str = "general"
    details: dict = field(default_factory=dict)
    resource_refs: list[str] = field(default_factory=list)
    already_known: bool = False


@dataclass
class ProgressRow:
    """
    One row in the Progress table.
    Updated daily after each StudyLoop session.
    """
    topic_id: str
    course_id: str
    mastery_score: float = 0.0   # 0.0 – 1.0, after retests
    last_score: float = 0.0      # first-try score of the latest session, 0.0 – 1.0
    last_reviewed: str = ""      # ISO date; "" = never studied
    next_review: str = ""        # ISO date the next review is due; "" = never studied
    repetitions: int = 0         # passes in a row
    interval_days: int = 0       # days between the last session and the next review
    ease: float = 2.5            # how fast the interval grows
    weak_spots: list[str] = field(default_factory=list)  # missed on the first try last time
    feedback: str = ""           # the tutor's note from the last session


@dataclass
class StudyItem:
    """One item the Planner emits and the StudyLoop consumes."""
    topic_id: str
    content_type: str
    kind: str = "general"
    details: dict = field(default_factory=dict)
    resource_refs: list[str] = field(default_factory=list)
    duration_minutes: int = 30
    activity: str = "learn"   # "learn" | "review" | "practice"
    day: str = ""          # ISO date the Planner put this item on
    why: str = ""          # the Planner's reason, in plain words


@dataclass
class RejectedItem:
    """An item Shield refused, plus the reason it gave back."""
    item: StudyItem
    reason: str


# ─── Planner types ────────────────────────────────────────────────────────────

@dataclass
class Exam:
    """One exam the Planner works back from."""
    name: str
    date: str                     # ISO date
    last_topic_id: str = ""       # covers topics up to and including this one; "" = all
    is_placeholder: bool = False  # True = a guess, not a confirmed date


@dataclass
class PaceStatus:
    flag: str                   # "on_track" | "behind" | "lock_in"
    days_remaining: int         # days until the next exam
    topics_remaining: int       # topics not finished yet
    projected_finish_date: str  # ISO date the last topic is planned to end; "" if none planned


@dataclass
class StressTestResult:
    """
    Planner runs three bad-week scenarios and flags whether finishing
    on time is still possible after each one.
    """
    sick_one_week_ok: bool
    unmotivated_one_week_ok: bool
    both_ok: bool
    warning_message: Optional[str] = None  # set when any scenario fails


@dataclass
class PlannerInput:
    course_rows: list[CourseRow]
    progress: list[ProgressRow]
    exams: list[Exam]
    start_date: str                 # ISO date the plan began; "behind" is measured from here
    today: str                      # ISO date; passed in so the same input gives the same plan
    available_days: list[str] = field(default_factory=list)  # ISO dates; empty = every day
    shield_rejections: list[RejectedItem] = field(default_factory=list)


@dataclass
class PlannerOutput:
    today: list[StudyItem]
    this_week: list[StudyItem]
    pace: PaceStatus
    warnings: list[str]
    stress_test: Optional[StressTestResult] = None  # None = this planner doesn't run one


# ─── Study loop types ─────────────────────────────────────────────────────────

@dataclass
class RecordingEntry:
    """Saved transcript + scores from one study session."""
    session_id: str
    timestamp: str          # ISO datetime
    topic_id: str
    transcript: str         # full conversation text
    scores: list[float]     # overall score after each round of testing
    weak_spots: list[str] = field(default_factory=list)  # questions missed on the first try
    feedback: str = ""


@dataclass
class ProgressUpdate:
    """What a study loop writes back into the Progress table."""
    topic_id: str
    course_id: str
    new_mastery_score: float
    new_last_score: float
    reviewed_on: str        # ISO date
    weak_spots: list[str] = field(default_factory=list)
    feedback: str = ""


@dataclass
class StudyLoopInput:
    item: StudyItem
    course_rows: list[CourseRow]
    progress: list[ProgressRow]
    today: str              # ISO date
    method: str = ""        # teaching method for the Claude tutors: a name or a file; "" = default
    so_far: str = ""        # the conversation, when taking over from a tutor that failed


class TutorUnavailable(Exception):
    """A study loop can't teach right now. Says why, and keeps the conversation so far."""
    so_far: str = ""


@dataclass
class StudyLoopOutput:
    update: Optional[ProgressUpdate]     # None when stopped before the first test ended
    recording: RecordingEntry
    passed: bool             # True when mastery goal reached


# ─── Shield / output types ────────────────────────────────────────────────────

@dataclass
class ShieldResult:
    accepted: list[StudyItem]
    rejected: list[RejectedItem]


@dataclass
class ProgressReport:
    course_id: str
    date: str
    mastery_summary: dict[str, float]   # topic_id -> mastery_score
    pace_status: str                    # same values as PaceStatus.flag
    warnings: list[str]
    this_week: list[StudyItem] = field(default_factory=list)
    pace: Optional[PaceStatus] = None                   # the numbers behind pace_status
    stress_test: Optional[StressTestResult] = None


@dataclass
class OutputPortInput:
    today_items: list[StudyItem]
    progress_report: ProgressReport


@dataclass
class EngineOutput:
    """The one object that leaves this module."""
    pushed_items: list[StudyItem]
    rejected_items: list[RejectedItem]
    progress_report: ProgressReport
    swarm: Optional["SwarmSnapshot"] = None  # read-only snapshot, optional


# ─── Top-level input port type ────────────────────────────────────────────────

@dataclass
class ContentPackage:
    """
    Everything gathered before the quarter starts.
    materials and user uploads have already been run through an adapter;
    this field holds the unified result.
    """
    course_id: str
    professor_info: dict        # name, office hours, email, style notes
    items: list[TopicItem]      # output of the adapter (replaces raw materials + uploads)


@dataclass
class EngineInput:
    """The single object that enters this module."""
    content_package: ContentPackage
    available_days: list[str]       # ISO dates you can study; empty = every day
    state_dir: str = ""             # where progress and recordings are saved; "" = nowhere
    exams: list[Exam] = field(default_factory=list)
    start_date: str = ""            # ISO date the plan began; "" = today
    today: str = ""                 # ISO date; "" = the real date


# ─── Swarm view types ────────────────────────────────────────────────────────

@dataclass
class SwarmNode:
    topic_id: str
    subtopic: str
    mastery_score: float
    content_type: str
    kind: str
    already_known: bool


@dataclass
class SwarmEdge:
    from_topic_id: str
    to_topic_id: str
    relationship: str  # "next" | "practices"


@dataclass
class SwarmSnapshot:
    nodes: list[SwarmNode]
    edges: list[SwarmEdge]
    mastery_map: dict[str, float]   # topic_id -> mastery_score
