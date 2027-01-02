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

When you can't study on a day, take it off and the plan moves around it:

```
PYTHONPATH=src python -m academic_engine dayoff 2027-01-05    # dayon takes it back, dayoff alone lists them
```

## Review how it went

Every command, plan, study session, tutor switch and error is noted in
`state/trial_log.jsonl`. To sum up the last two weeks:

```
PYTHONPATH=src python -m academic_engine report
PYTHONPATH=src python -m academic_engine report --days 7
PYTHONPATH=src python -m academic_engine report > review.md
```

It holds scores and feedback, never conversations or keys. When you try things with another
`--date`, use a throwaway `--state` folder too, or they end up in the real report.

## Three ways to study

| | Who teaches | Cost | Needs |
|---|---|---|---|
| `study` | Claude, here in the terminal | pay per use | an API key |
| `study --tutor chat` | Claude, in a chat at claude.ai | no extra cost | a Claude account |
| `study --tutor self` | you mark yourself | free | nothing |

Claude gets the teaching method, the topic with its worked answers, and your progress,
including last time's weak spots. It quizzes you and sends back a mark for each question
and a note. The scores are worked out here and go into the progress table, where the
planner picks them up.

If the API doesn't work, even halfway through, `study` switches to the chat version: it
puts a prompt on your clipboard, you paste it into a chat, and at the end you paste
Claude's `RESULT` line back.

Type `quit` to leave without a score.

### Set up the API key

The API is separate from a claude.ai subscription: it has its own account and is paid per use.

1. Sign in at https://platform.claude.com and add a small amount of credit under Billing.
   Set a spend limit there too if you want a hard cap.
2. Under API keys, create a key and copy it. It is shown only once.
3. In the terminal, install the Claude SDK and set the key:
   ```
   pip install "anthropic>=2.25"
   read -s ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
   ```
   Paste the key after the second line and press Enter; nothing shows while you paste. It
   lasts until you close that terminal window.
4. Run `PYTHONPATH=src python -m academic_engine study T01 --state /tmp/try`.

Treat the key like a password: never put it in the code, in git, or in a chat. If it leaks,
delete it on the same page and make a new one. Signing in through the browser also works
instead of a key: `ant auth login`, with the
[ant CLI](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart).

The model is set at the top of `blocks/claude_tutor.py`. It is Claude Opus 5.6, which keeps
requests for 30 days.

### Change how Claude teaches

The methods are text files in `src/academic_engine/teaching/methods/`:

- `exam-prep-coach` (the default): short teaching, then graded rounds of 6-10 questions, and
  retests with new numbers. Adapted from the skill of that name.
- `ask-first`: one question at a time, hints before explanations.

Edit them, or pick another by name or file, such as a skill's `SKILL.md`:

```
PYTHONPATH=src python -m academic_engine study --method ask-first
PYTHONPATH=src python -m academic_engine study --method path/to/SKILL.md
```

Only that one file is read, not other files the skill may refer to.

## Connect Supabase

Files are the default. Supabase keeps the same things online, and is needed for `publish`:

1. Create a project and run `supabase/schema.sql` in its SQL editor.
2. Install the client: `python3 -m venv .venv && .venv/bin/pip install "supabase>=2.34"`
3. Put the project's address in `state/supabase_url`:
   ```
   echo "https://YOUR-PROJECT.supabase.co" > state/supabase_url
   ```
4. Create a secret key under API Keys in the project's settings, and save it in the Mac's
   Keychain. It asks for the key twice and shows nothing while you paste:
   ```
   security add-generic-password -U -a "$USER" -s academic-engine-supabase -w
   ```

The secret key skips all access rules: keep it off web pages and out of git and chats.

For the other commands, set `SUPABASE_URL` and `SUPABASE_SECRET_KEY` yourself and add
`--storage supabase`. It starts empty; progress already in `state/` is not copied over.

## Study on a web page

```
./publish.sh
```

This collects the sessions finished since last time, scores them, plans again, and sends out the
next 7 days. Run it each morning. A plan lasts a week, so a missed morning only means that new
scores haven't changed it yet.

The page itself is not part of this module. It works with three tables:

| Table | Who writes it | What it holds |
|---|---|---|
| `academic_plan` | `publish` | the week, the pace and the warnings, one row per course |
| `academic_items` | `publish` | each topic's instructions for the tutor, with worked answers |
| `academic_sessions` | the page | one conversation with Claude, and its result when finished |

The page has to call Claude from a server, with `academic_items.instructions` as the system prompt,
and save the same result as the `finish_session` tool in `blocks/claude_tutor.py`. Only the secret
key can read or write these tables. Any other access is for the page's own project to grant.

## The blocks

| Block | File | Takes | Gives |
|---|---|---|---|
| Adapters | `adapters/` | one subject's own content format | topics in one shared shape |
| Input port | `ports/input_port.py` | `EngineInput` | the same, checked |
| Course content | `stores/course_content.py` | topics | the course table |
| Digital brain | `blocks/digital_brain.py` | topic ids | which are already known (port only, says none) |
| Progress | `stores/progress.py` | a session's score and feedback | the progress table, with review dates |
| Storage | `stores/storage.py` | the progress table, recordings | the same, saved in files or Supabase |
| Planner | `blocks/planner.py` | both tables, exams, free days, rejections | today, this week, pace, stress test, warnings |
| Shield | `blocks/shield_proxy.py` | today's items | accepted and rejected (stand-in, accepts all) |
| Output port | `ports/output_port.py` | pushed items, report | `EngineOutput` |
| Claude tutor | `blocks/claude_tutor.py` | one item, both tables, a student | score, weak spots, feedback, recording |
| Chat tutor | `blocks/chat_tutor.py` | the same | the same |
| Publishing | `publishing.py` | finished web sessions, both tables | saved scores, the week and its items online |
| Self-marked loop | `blocks/study_loop.py` | the same | the same, without feedback |
| Swarm view | `blocks/swarm_view.py` | both tables | a read-only graph |

Every input and output is defined in `types.py`. `engine.py` is the only file that knows the order.

## What plugs in later

- **Shield:** `engine.run(engine_input, push=your_function)`
- **An app or website:** `engine.study(engine_input, topic_id, student, loop=claude_tutor.run)`, where `student` has `show(text)`, `ask(prompt)` and `give(text)`
- **Another database:** anything with the three methods in `stores/storage.py`
- **Digital brain:** the inside of `digital_brain.query`

## Test it

```
python -m pytest tests
```

No test uses a key, the network or money. Seven of them check the real Claude SDK offline and
are skipped until `anthropic` is installed.
