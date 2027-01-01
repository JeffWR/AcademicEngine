-- Tables for supabase_storage.py. Run once in your project's SQL editor.
-- Row level security is on with no policies, so only the secret key can read or write.

create table academic_progress (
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

create table academic_recordings (
  session_id  uuid primary key,
  course_id   text not null,
  topic_id    text not null,
  timestamp   timestamptz not null,
  transcript  text not null,
  scores      jsonb not null,
  weak_spots  jsonb not null,
  feedback    text not null default ''
);

alter table academic_progress   enable row level security;
alter table academic_recordings enable row level security;

grant select, insert, update on academic_progress, academic_recordings to service_role;
