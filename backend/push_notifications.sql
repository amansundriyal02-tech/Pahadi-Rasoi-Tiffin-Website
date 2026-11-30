-- Run this once in Supabase SQL Editor to enable owner push notifications.
create table if not exists public.push_subscriptions (
  endpoint text primary key,
  subscription jsonb not null,
  created_at timestamptz not null default now()
);
alter table public.push_subscriptions enable row level security;
-- No public policies: only the backend service-role key accesses this table.
