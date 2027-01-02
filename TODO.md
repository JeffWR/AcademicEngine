# To do

What to set up, expand or change. Tick things off as they are done.

## Before or during the two-week trial

- [ ] **Try one real session with Claude.** Everything so far was tested with a stand-in for Claude.
      The chat version needs no setup: `study T01 --tutor chat --state /tmp/try`.
- [ ] **Set up the API key,** if you want Claude in the terminal. Steps are in the README.
- [ ] **Put in the real midterm date and the topics it covers.** February 3 and T01-T11 are guesses,
      and the plan before the midterm depends on them. Change `STATS120B_EXAMS` in `data/stats120b.py`.
- [ ] **Compare the topic order and exam weights with your syllabus.** They come from your December
      notes, and most of the material is from UCSB's version of the course.
- [ ] **Review the trial** with the `report` command, and add what you find to this list.

The trial runs Monday, January 4 to Sunday, January 17, 2027. If you change something during it, note the
day, so the report can be read as before and after.

## After the trial: package it for other people

Your goal: either a separate website where clients pay, or a file that other people can use themselves.

- [ ] **Choose which one,** using what the trial shows. The file is much less work, because each person runs
      it with their own Claude key. A paid website also needs the last four points below.
- [ ] **Separate your course from the engine.** Stats 120B, with your folder names, is inside the code today.
      Other people need a way to add their own course, which is the course builder's job.
- [ ] **Check what you may share.** Slides, homework and exams belong to the people who wrote them, so a
      product probably can't include them. Ask before selling anything built on them.
- [ ] **Choose the licence and who can see the code.** The repo is public, under the licence in `LICENSE`.
- [ ] **Website: accounts.** The tables hold one student today. Each person's data has to be kept apart.
- [ ] **Website: who pays for Claude.** Work out the cost per session from the trial, then set a price and a
      limit per person.
- [ ] **Website: payments.**
- [ ] **Website: other students' data.** Conversations and scores are personal, so it needs a privacy policy
      and a way to delete an account.

## After the trial: split off the course builder

The big redesign. Written down from a summary of your call, so check that it says what you meant.

- [ ] **Course builder:** a separate system or agent that researches a course, takes your uploads as
      homework and slides arrive through the quarter, and puts out finished course packages in one
      fixed format.
- [ ] **This engine gets smaller:** it no longer needs internet research or uploads. The dispatcher and
      the subject adapters may go.
- [ ] **New input port:** takes only finished packages and later updates, with a strict checker in front.
- [ ] **Fixed IDs:** every topic keeps its ID for good, so an update never loses your progress. Today
      homework, exams and some lectures get their ID from their position in the list, which would
      shift if something were added in the middle.
- [ ] **Updates replan only what changed:** changed content marks its topics, and the planner redoes
      that part.

To decide first: what exactly is in a package, and what happens to your score when a topic you have
already finished changes.

## After the trial: parts that are still stand-ins

- [ ] **Shield:** connect the real one. The stand-in accepts everything.
- [ ] **Digital brain:** only a port, so every topic counts as new. Your idea, from a summary of your call:
      - It holds everything you already know. When course content is stored, it is compared with that.
      - A match is marked "probably knows this already", and the planner treats the topic as a review
        instead of new learning.
      - To change: today the planner skips a known topic completely, with no review at all.
      - Suggestion, not decided: a match only sets a starting guess, and the first session is a quick
        quiz. Do well and it stays a review; otherwise it becomes new learning again. That way a wrong
        match can't make you skip something you need.
- [ ] **Supabase:** `publish` uses it. Decide whether to copy over the progress saved in files,
      which doesn't happen by itself.
- [ ] **Publish by itself every morning.** For now you run `./publish.sh`. A scheduled job may need
      your permission once, because macOS protects the Desktop folder.

## After the trial: teaching

- [ ] **Timed mock exams.** Practice exams are done in text, without a timer.
- [ ] **Give Claude the slides and homework.** It gets key facts, questions and file names, but not
      the PDFs, so you have to paste homework problems in.
- [ ] **Remember mistakes for longer.** Only the last session's weak spots and feedback reach the next one.
- [ ] **Mix weak earlier topics into a session.** Each session covers one topic; older ones come back
      only as separate reviews.
- [ ] **Check Claude's marking.** Compare some of its marks with the worked answers. With
      `--tutor self` you mark yourself.
- [ ] **Photos of handwritten work.** On the web page you type your answers.
- [ ] **Answers on several lines.** In the terminal a whole round has to fit on one line.

## After the trial: split up the planner

Your design, from a summary of your call, so check that it says what you meant. Each part does one job:

- [ ] **Planner:** says what is expected today and this week, and never when in the day. It doesn't read
      your calendar. It gives two things:
      1. **Time per task,** such as "this takes 45 minutes", learned from your real sessions: which
         topics take you longer, and how long you usually study.
      2. **Required pace.** For example, 20 topics at an hour each with 10 days left is 2 hours a day.
- [ ] **Shield:** blocks items, for example when you aren't free.
- [ ] **Scheduler:** separate, outside this module. Takes what is left after Shield and puts it into your
      free time, such as 12-3 and 5-6. This is the part that reads your calendar.
- [ ] **Stress test:** its own part with its own report, from the best case (more free time, faster
      learning) to the worst (sick for a week, extra commitments). Today it is inside the planner and
      only tests bad weeks.

What is missing today:

- [ ] **Session times don't reach the planner.** The trial log notes how many minutes each session took,
      but nothing uses it yet. Every item says 30 minutes. In the chat version, the minutes include any
      breaks you take.

Suggestions, not decided:

- The scheduler decides whether you are behind, by comparing the required pace with your real free time.
- Days off move to the scheduler. `dayoff` is only for the trial.

## After the trial: Stats 120B content

- [ ] Likelihood ratio tests are in your study notes but aren't one of the 19 topics, so they are never
      planned. Add them if your syllabus has them.
- [ ] T17, T18 and T19 have no slide deck, and T18 has no links at all.
- [ ] T07 has no practice questions. T02, T08 and T11 have one each.
- [ ] Problem Sets 2, 3, 4 and 6, the MT2 practice problems and the final have no solutions linked.
- [ ] Every homework and exam counts as calculation, even when it has proofs.
- [ ] The course folder's location is written into `data/stats120b.py`. Moving the folder breaks the links.

## After the trial: other courses

Some of this goes away if the course builder replaces the adapters.

- [ ] Load CS 161 and CS 171. The terminal only knows Stats 120B.
- [ ] Try the CS and Econ adapters on real courses. They have only seen made-up content.
- [ ] CS marks every exam as coding, even one that is mostly proofs.
- [ ] CS homework doesn't say which topics it covers, so the planner can't schedule it.
