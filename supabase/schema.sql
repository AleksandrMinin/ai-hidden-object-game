create extension if not exists "pgcrypto";

create table if not exists public.levels (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  image_url text not null,
  image_width integer not null,
  image_height integer not null,
  status text not null default 'processing' check (status in ('processing', 'ready', 'failed')),
  created_at timestamptz not null default now()
);

create table if not exists public.level_objects (
  id uuid primary key default gen_random_uuid(),
  level_id uuid not null references public.levels(id) on delete cascade,
  label text not null,
  color_name text,
  display_name text not null,
  confidence double precision not null,
  bbox jsonb not null,
  mask_url text,
  mask_polygon jsonb,
  area_ratio double precision not null,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.game_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  level_id uuid not null references public.levels(id) on delete cascade,
  score integer not null default 0,
  found_count integer not null default 0,
  mistakes_count integer not null default 0,
  duration_seconds integer not null default 0,
  status text not null default 'active' check (status in ('active', 'completed', 'abandoned')),
  object_order jsonb not null default '[]'::jsonb,
  current_index integer not null default 0,
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create table if not exists public.game_rounds (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references public.game_sessions(id) on delete cascade,
  object_id uuid not null references public.level_objects(id) on delete cascade,
  target_text text not null,
  found boolean not null,
  click_x double precision not null,
  click_y double precision not null,
  time_spent_ms integer not null default 0,
  created_at timestamptz not null default now()
);

alter table public.levels enable row level security;
alter table public.level_objects enable row level security;
alter table public.game_sessions enable row level security;
alter table public.game_rounds enable row level security;

create policy "Users manage own levels" on public.levels
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users read objects from own levels" on public.level_objects
  for select using (exists (
    select 1 from public.levels where levels.id = level_objects.level_id and levels.user_id = auth.uid()
  ));

create policy "Users update objects from own levels" on public.level_objects
  for update using (exists (
    select 1 from public.levels where levels.id = level_objects.level_id and levels.user_id = auth.uid()
  ));

create policy "Users manage own sessions" on public.game_sessions
  for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "Users read own rounds" on public.game_rounds
  for select using (exists (
    select 1 from public.game_sessions
    where game_sessions.id = game_rounds.session_id and game_sessions.user_id = auth.uid()
  ));

create view public.leaderboard as
select
  user_id,
  sum(found_count)::integer as total_found_objects,
  sum(score)::integer as total_score,
  count(id)::integer as completed_levels_count
from public.game_sessions
where status = 'completed'
group by user_id
order by total_score desc;
