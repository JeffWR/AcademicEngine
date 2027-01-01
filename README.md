# Academic Engine

Plans what to study each day, runs the study sessions, and keeps track of what you know.

It is one self-contained module: one input (`EngineInput`), one output (`EngineOutput`).
Stats 120B is the only course loaded so far.

## Run it

From this folder (Python 3.11 or newer, nothing to install):

```
PYTHONPATH=src python -m academic_engine today
PYTHONPATH=src python -m academic_engine week
PYTHONPATH=src python -m academic_engine study        # first item on today's list
PYTHONPATH=src python -m academic_engine study T01    # a topic you pick
PYTHONPATH=src python -m academic_engine graph        # paste the text into a Mermaid viewer
```

To try things without touching your real progress, pick a date and a throwaway folder:

```
PYTHONPATH=src python -m academic_engine today --date 2027-01-20 --state /tmp/try
```

Progress and recordings are saved in `state/`, which git ignores.

## The blocks

| Block | File | Takes | Gives |
|---|---|---|---|
| Adapters | `adapters/` | one subject's own content format | topics in one shared shape |
| Input port | `ports/input_port.py` | `EngineInput` | the same, checked |
| Course content | `stores/course_content.py` | topics | the course table |
| Digital brain | `blocks/digital_brain.py` | topic ids | which are already known (port only, says none) |
| Progress | `stores/progress.py` | a session's score | the progress table, with review dates |
| Recordings | `stores/recording.py` | a session | one file per session |
| Planner | `blocks/planner.py` | both tables, exams, free days, rejections | today, this week, pace, stress test, warnings |
| Shield | `blocks/shield_proxy.py` | today's items | accepted and rejected (stand-in, accepts all) |
| Output port | `ports/output_port.py` | pushed items, report | `EngineOutput` |
| Study loop | `blocks/study_loop.py` | one item and a student | score, recording |
| Swarm view | `blocks/swarm_view.py` | both tables | a read-only graph |

Every input and output is defined in `types.py`. `engine.py` is the only file that knows the order.

## What plugs in later

- **Shield:** `engine.run(engine_input, push=your_function)`
- **An app or AI tutor:** `engine.study(engine_input, topic_id, student)`, where `student` has `show(text)` and `ask(prompt)`
- **Digital brain:** the inside of `digital_brain.query`

## Test it

```
python -m pytest tests
```
