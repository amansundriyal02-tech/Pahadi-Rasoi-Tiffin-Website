-- Customer accounts for mobile-number + password login (no SMS OTP).
-- Apply this migration in Supabase SQL Editor only after reviewing it.
-- Existing orders remain unclaimed; only new orders placed while logged in
-- receive customer_id and appear in that account's order history.

create extension if not exists pgcrypto;

create table if not exists public.customer_accounts (
  id uuid primary key default gen_random_uuid(),
  phone text not null unique check (phone ~ '^[6-9][0-9]{9}$'),
  name text not null,
  password_hash text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.orders
  add column if not exists customer_id uuid
  references public.customer_accounts(id) on delete set null;

create index if not exists orders_customer_created_idx
  on public.orders(customer_id, created_at desc);

create table if not exists public.customer_login_attempts (
  id bigint generated always as identity primary key,
  ip_hash text not null,
  created_at timestamptz not null default now()
);

create index if not exists customer_login_attempts_ip_created_idx
  on public.customer_login_attempts(ip_hash, created_at desc);

alter table public.customer_accounts enable row level security;
alter table public.customer_login_attempts enable row level security;

-- No client-side policies: access is only through the Flask backend's
-- server-side Supabase service-role key. Never expose that key in the app.
