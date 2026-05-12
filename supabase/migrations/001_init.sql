-- Run this in the Supabase SQL editor

create table if not exists profiles (
  id uuid references auth.users(id) on delete cascade primary key,
  plan text not null default 'free',
  stripe_customer_id text,
  created_at timestamptz not null default now()
);

create table if not exists monitors (
  id bigserial primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  url text not null,
  check_interval_hours int not null default 24,
  webhook_url text,
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists changes (
  id bigserial primary key,
  monitor_id bigint not null references monitors(id) on delete cascade,
  detected_at timestamptz not null default now(),
  old_content_hash text not null,
  new_content_hash text not null,
  diff_snippet text not null,
  ai_summary text,
  notified boolean not null default false
);

-- Auto-create profile when a new user signs up
create or replace function handle_new_user()
returns trigger language plpgsql security definer as $$
begin
  insert into profiles (id) values (new.id);
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure handle_new_user();

-- RLS: users can only see their own data
alter table profiles enable row level security;
alter table monitors enable row level security;
alter table changes enable row level security;

create policy "users read own profile"
  on profiles for select using (auth.uid() = id);

create policy "users update own profile"
  on profiles for update using (auth.uid() = id);

create policy "users manage own monitors"
  on monitors for all using (auth.uid() = user_id);

create policy "users read own changes"
  on changes for select
  using (exists (
    select 1 from monitors m
    where m.id = changes.monitor_id and m.user_id = auth.uid()
  ));

-- Service role bypasses RLS (used by backend with service key)
