-- Snipwell initial schema.
-- Auth is Clerk (Supabase third-party auth): the Clerk user id arrives as auth.jwt()->>'sub'.
-- Workers use the service-role key and bypass RLS; browsers only ever see their own rows.

create extension if not exists pgcrypto;

create or replace function public.clerk_uid() returns text
language sql stable as $$ select nullif(auth.jwt() ->> 'sub', '') $$;

-- ---------------------------------------------------------------- jobs (one per source video; also the work queue)
create table public.jobs (
  id            uuid primary key default gen_random_uuid(),
  user_id       text not null default public.clerk_uid(),
  source_kind   text not null check (source_kind in ('link', 'upload')),
  source_url    text,                 -- link jobs
  upload_key    text,                 -- R2 object key for upload jobs
  mode          text not null default 'viral' check (mode in ('viral','topic','phrases','jokes','product','custom')),
  prompt        text check (char_length(prompt) <= 500),
  max_clips     int check (max_clips between 1 and 30),
  cold_open     boolean not null default true,
  preset        text not null default 'ink',
  stage         text not null default 'queued'
                check (stage in ('queued','downloading','transcribing','picking','rendering','done','failed')),
  progress      real not null default 0,
  planned_clips int not null default 0,
  error         text,
  title         text,
  language      text,
  duration_s    real,
  thumbnail_url text,
  worker_id     text,
  claimed_at    timestamptz,
  heartbeat_at  timestamptz,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  constraint source_present check (
    (source_kind = 'link' and source_url is not null) or (source_kind = 'upload' and upload_key is not null))
);
create index jobs_user_created on public.jobs (user_id, created_at desc);
create index jobs_queue on public.jobs (created_at) where stage = 'queued';

-- ---------------------------------------------------------------- clips
create table public.clips (
  id          uuid primary key default gen_random_uuid(),
  job_id      uuid not null references public.jobs (id) on delete cascade,
  user_id     text not null,
  idx         int not null,
  start_s     real not null,
  end_s       real not null,
  duration_s  real not null,
  title       text not null,
  title_lines text[] not null default '{}',
  score       int not null,
  reason      text,
  transcript  text,
  layouts     text[] not null default '{}',
  video_key   text not null,          -- R2 object key
  thumb_key   text not null,
  favorite    boolean not null default false,
  created_at  timestamptz not null default now(),
  unique (job_id, idx)
);
create index clips_user_created on public.clips (user_id, created_at desc);

-- ---------------------------------------------------------------- minutes ledger (grants and debits)
create table public.usage_ledger (
  id         bigint generated always as identity primary key,
  user_id    text not null,
  job_id     uuid references public.jobs (id) on delete set null,
  minutes    numeric(10, 2) not null,   -- positive = grant, negative = usage
  reason     text not null,             -- 'monthly_free', 'plan', 'job'
  created_at timestamptz not null default now()
);
create index usage_user on public.usage_ledger (user_id, created_at desc);

create or replace view public.usage_balance with (security_invoker = true) as
  select user_id, sum(minutes) as minutes_left from public.usage_ledger group by user_id;

-- ---------------------------------------------------------------- updated_at
create or replace function public.touch() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
create trigger jobs_touch before update on public.jobs for each row execute function public.touch();

-- ---------------------------------------------------------------- queue: workers claim the oldest queued job
create or replace function public.claim_job(p_worker text) returns setof public.jobs
language sql security definer set search_path = public as $$
  update public.jobs j
     set stage = 'downloading', worker_id = p_worker, claimed_at = now(), heartbeat_at = now()
   where j.id = (select id from public.jobs where stage = 'queued'
                 order by created_at for update skip locked limit 1)
  returning j.*;
$$;
revoke all on function public.claim_job(text) from public, anon, authenticated;

-- Jobs whose worker stopped heartbeating for 10 minutes go back to the queue.
create or replace function public.requeue_stale_jobs() returns int
language sql security definer set search_path = public as $$
  with r as (
    update public.jobs set stage = 'queued', worker_id = null, progress = 0
     where stage in ('downloading','transcribing','picking','rendering')
       and heartbeat_at < now() - interval '10 minutes'
    returning 1)
  select count(*)::int from r;
$$;
revoke all on function public.requeue_stale_jobs() from public, anon, authenticated;

-- ---------------------------------------------------------------- row level security
alter table public.jobs enable row level security;
alter table public.clips enable row level security;
alter table public.usage_ledger enable row level security;

create policy "own jobs: read"   on public.jobs for select to authenticated using (user_id = public.clerk_uid());
create policy "own jobs: create" on public.jobs for insert to authenticated
  with check (user_id = public.clerk_uid() and stage = 'queued' and worker_id is null and progress = 0);
create policy "own clips: read"  on public.clips for select to authenticated using (user_id = public.clerk_uid());
create policy "own usage: read"  on public.usage_ledger for select to authenticated using (user_id = public.clerk_uid());

-- Users may only toggle favourite on their clips.
create policy "own clips: favourite" on public.clips for update to authenticated
  using (user_id = public.clerk_uid()) with check (user_id = public.clerk_uid());
revoke update on public.clips from authenticated;
grant update (favorite) on public.clips to authenticated;

-- ---------------------------------------------------------------- realtime (live progress in the dashboard)
alter publication supabase_realtime add table public.jobs, public.clips;
