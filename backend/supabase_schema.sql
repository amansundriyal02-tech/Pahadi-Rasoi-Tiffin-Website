-- Pahadi Rasoi persistent data schema for Supabase PostgreSQL.
-- Run this file once in Supabase SQL Editor. Backend uses the service-role key;
-- never expose that key in the website or commit it to GitHub.

create extension if not exists pgcrypto;

create table if not exists public.menu_items (
  id text primary key,
  name text not null,
  category text not null default 'Food',
  price_inr integer not null check (price_inr >= 0),
  description text not null default '',
  photo_url text not null default '',
  emoji text not null default '🍲',
  is_available boolean not null default true,
  sort_order integer not null default 0,
  updated_at timestamptz not null default now()
);

create table if not exists public.tiffin_plans (
  id text primary key,
  name text not null,
  price_inr integer not null check (price_inr >= 0),
  duration text not null,
  description text not null default '',
  meals jsonb not null default '[]'::jsonb,
  is_available boolean not null default true,
  sort_order integer not null default 0,
  updated_at timestamptz not null default now()
);

create table if not exists public.daily_menu (
  id uuid primary key default gen_random_uuid(),
  service_date date not null,
  meal_type text not null check (meal_type in ('Breakfast','Lunch','Dinner')),
  title text not null default '',
  items jsonb not null default '[]'::jsonb,
  photo_url text not null default '',
  is_available boolean not null default true,
  updated_at timestamptz not null default now(),
  unique(service_date, meal_type)
);

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  display_order_id text unique,
  customer_name text not null,
  phone text not null,
  address text not null,
  order_type text not null default 'Food',
  meal_preferences jsonb not null default '[]'::jsonb,
  delivery_days jsonb not null default '[]'::jsonb,
  start_date date,
  duration text not null default '',
  items jsonb not null default '[]'::jsonb,
  total_inr integer not null check (total_inr >= 0),
  order_status text not null default 'Placed',
  payment_status text not null default 'Pending',
  razorpay_order_id text unique,
  razorpay_payment_id text unique,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  order_id uuid references public.orders(id) on delete set null,
  customer_name text not null,
  phone text not null,
  plan_id text not null,
  meals jsonb not null default '[]'::jsonb,
  service_days jsonb not null default '[]'::jsonb,
  start_date date,
  end_date date,
  status text not null default 'Active',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.delivery_tasks (
  id uuid primary key default gen_random_uuid(),
  order_id uuid references public.orders(id) on delete cascade,
  delivery_person text not null default '',
  delivery_status text not null default 'Pending',
  notes text not null default '',
  updated_at timestamptz not null default now()
);

create table if not exists public.app_settings (
  key text primary key,
  value jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.admin_audit_log (
  id bigint generated always as identity primary key,
  actor_username text not null,
  actor_role text not null,
  action text not null,
  entity_type text not null,
  entity_id text not null default '',
  created_at timestamptz not null default now()
);

create index if not exists orders_created_at_idx on public.orders(created_at desc);
create index if not exists orders_phone_idx on public.orders(phone);
create index if not exists subscriptions_phone_idx on public.subscriptions(phone);
create index if not exists daily_menu_date_idx on public.daily_menu(service_date);

-- All access is routed through the authenticated Flask backend.
alter table public.menu_items enable row level security;
alter table public.tiffin_plans enable row level security;
alter table public.daily_menu enable row level security;
alter table public.orders enable row level security;
alter table public.subscriptions enable row level security;
alter table public.delivery_tasks enable row level security;
alter table public.app_settings enable row level security;
alter table public.admin_audit_log enable row level security;

-- Public read access is intentionally not granted here. The backend serves
-- public catalogue data and uses its server-only Supabase service-role key.
