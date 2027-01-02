-- Tables for the academic engine. Run once in your project's SQL editor; running it again is harmless.
-- Row level security is on with no policies, so only the secret key can read or write.

-- ── What the engine remembers (supabase_storage.py) ──────────────────────────

create table if not exists academic_progress (
  course_id      text not null,
  topic_id       text not null,
  mastery_score  double precision not null default 0,
  last_score     double precision not null default 0,
  last_reviewed  text not null default '',   -- YYYY-MM-DD, '' = never
  next_review    text not null default '',
  repetitions    integer not null default 0,
  interval_days  integer not null default 0,
  ease           double precision not null default 2.5,
  weak_spots     jsonb not null default '[]',
  feedback       text not null default '',
  primary key (course_id, topic_id)
);

create table if not exists academic_recordings (
  session_id  uuid primary key,
  course_id   text not null,
  topic_id    text not null,
  timestamp   timestamptz not null,
  transcript  text not null,
  scores      jsonb not null,
  weak_spots  jsonb not null,
  feedback    text not null default ''
);

-- ── Studying somewhere else, such as a web page (publishing.py) ──────────────

-- Out: every item of the course, with what to tell the tutor about it.
create table if not exists academic_items (
  course_id     text not null,
  topic_id      text not null,
  title         text not null,
  content_type  text not null,
  activity      text not null,               -- learn, review or practice
  instructions  text not null,               -- Claude's system prompt; includes worked answers
  primary key (course_id, topic_id)
);

-- Out: the latest plan, one row per course.
create table if not exists academic_plan (
  course_id     text primary key,
  published_at  timestamptz not null,
  plan          jsonb not null               -- date, week, pace, warnings, mastery
);

-- In: study sessions. The page's server writes them; the engine only sets collected_at.
create table if not exists academic_sessions (
  session_id    uuid primary key default gen_random_uuid(),
  course_id     text not null,
  topic_id      text not null,
  activity      text not null,
  day           date not null,               -- the student's own date, not the server's
  status        text not null default 'open' check (status in ('open', 'finished', 'stopped')),
  instructions  text not null,               -- as they were at the start; they must not change midway
  messages      json not null default '[]',  -- the exact conversation with Claude (json keeps its order)
  turn          integer not null default 0,  -- goes up with each saved reply, so two tabs can't clash
  result        jsonb,                       -- finish_session's input, when finished
  started_at    timestamptz not null default now(),
  ended_at      timestamptz,
  collected_at  timestamptz                  -- when the engine scored it
);
create index if not exists academic_sessions_by_day on academic_sessions (course_id, day);

alter table academic_progress   enable row level security;
alter table academic_recordings enable row level security;
alter table academic_items      enable row level security;
alter table academic_plan       enable row level security;
alter table academic_sessions   enable row level security;

grant select, insert, update on
  academic_progress, academic_recordings, academic_items, academic_plan, academic_sessions
  to service_role;
