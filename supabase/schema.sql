-- Dimmi: cuentas y viajes compartidos (Supabase).
-- Se pega una sola vez en el SQL Editor del proyecto (es idempotente: se puede volver a correr).
--
-- Tablas
--   profiles      nombre visible de cada cuenta (lo ven solo quienes comparten un viaje con ella)
--   user_data     favoritos, pasaporte, intereses y bitácora de cada cuenta (solo la dueña)
--   trips         un viaje: el itinerario y los monumentos guardados (todos sus miembros)
--   trip_members  quién está en cada viaje
--   trip_invites  códigos para sumarse a un viaje (sin acceso directo: solo por las funciones)
-- Funciones que llama la app
--   create_invite(trip)   código nuevo para invitar a alguien (vale 7 días)
--   accept_invite(code)   sumarse al viaje del código; devuelve el id del viaje
--   leave_trip(trip)      salir de un viaje (si sale quien lo creó, pasa al miembro más antiguo)
--   delete_my_account()   borra la cuenta y sus datos; sus viajes compartidos quedan para los demás

create table if not exists public.profiles (
  id uuid primary key references auth.users on delete cascade,
  display_name text check (char_length(display_name) <= 40),
  updated_at timestamptz not null default now()
);

create table if not exists public.user_data (
  user_id uuid primary key references auth.users on delete cascade default auth.uid(),
  data jsonb not null default '{}'::jsonb check (pg_column_size(data) < 200000),
  updated_at timestamptz not null default now()
);

create table if not exists public.trips (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null references auth.users on delete cascade default auth.uid(),
  title text check (char_length(title) <= 80),
  plan jsonb,                                            -- itinerario (forma de storage.js)
  monuments jsonb not null default '[]'::jsonb,          -- ids "it/roma/coliseo"
  version bigint not null default 1,                     -- sube en cada cambio
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid default auth.uid(),
  check (pg_column_size(plan) < 200000 and pg_column_size(monuments) < 100000)
);

create table if not exists public.trip_members (
  trip_id uuid not null references public.trips on delete cascade,
  user_id uuid not null references auth.users on delete cascade,
  joined_at timestamptz not null default now(),
  primary key (trip_id, user_id)
);
create index if not exists trip_members_user on public.trip_members (user_id);

create table if not exists public.trip_invites (
  code text primary key default replace(gen_random_uuid()::text, '-', ''),
  trip_id uuid not null references public.trips on delete cascade,
  created_by uuid not null references auth.users on delete cascade default auth.uid(),
  expires_at timestamptz not null default now() + interval '7 days'
);

-- ¿La cuenta actual está en este viaje? (security definer: evita que las reglas se llamen a sí mismas)
create or replace function public.is_trip_member(t uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.trip_members where trip_id = t and user_id = auth.uid());
$$;

-- ¿Comparte algún viaje con esta cuenta?
create or replace function public.shares_trip_with(u uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.trip_members a join public.trip_members b on a.trip_id = b.trip_id
    where a.user_id = auth.uid() and b.user_id = u);
$$;

-- Quien crea un viaje queda como miembro.
create or replace function public.trips_add_owner() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.trip_members (trip_id, user_id) values (new.id, new.owner) on conflict do nothing;
  return new;
end $$;
drop trigger if exists trips_add_owner on public.trips;
create trigger trips_add_owner after insert on public.trips for each row execute function public.trips_add_owner();

-- Cada cambio sube la versión y anota quién y cuándo; el dueño no se cambia desde la app.
create or replace function public.trips_touch() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.owner is distinct from old.owner and current_setting('dimmi.transfer', true) is distinct from 'on' then
    raise exception 'owner can not change';
  end if;
  new.version := old.version + 1;
  new.updated_at := now();
  new.updated_by := auth.uid();
  new.created_at := old.created_at;
  return new;
end $$;
drop trigger if exists trips_touch on public.trips;
create trigger trips_touch before update on public.trips for each row execute function public.trips_touch();

create or replace function public.user_data_touch() returns trigger
language plpgsql set search_path = '' as $$
begin new.updated_at := now(); return new; end $$;
drop trigger if exists user_data_touch on public.user_data;
create trigger user_data_touch before update on public.user_data for each row execute function public.user_data_touch();

-- Reglas de acceso
alter table public.profiles enable row level security;
alter table public.user_data enable row level security;
alter table public.trips enable row level security;
alter table public.trip_members enable row level security;
alter table public.trip_invites enable row level security;

-- Permisos: Supabase ya no los da solos en las tablas nuevas. Las reglas de abajo deciden qué filas.
revoke all on public.profiles, public.user_data, public.trips, public.trip_members, public.trip_invites from anon, authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update, delete on public.user_data to authenticated;
grant select, insert, update, delete on public.trips to authenticated;
grant select on public.trip_members to authenticated;

drop policy if exists "profiles: own or co-member" on public.profiles;
create policy "profiles: own or co-member" on public.profiles for select to authenticated
  using (id = (select auth.uid()) or public.shares_trip_with(id));
drop policy if exists "profiles: insert own" on public.profiles;
create policy "profiles: insert own" on public.profiles for insert to authenticated with check (id = (select auth.uid()));
drop policy if exists "profiles: update own" on public.profiles;
create policy "profiles: update own" on public.profiles for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

drop policy if exists "user_data: own" on public.user_data;
create policy "user_data: own" on public.user_data for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists "trips: members read" on public.trips;
create policy "trips: members read" on public.trips for select to authenticated
  using (owner = (select auth.uid()) or public.is_trip_member(id));   -- the owner too: right after creating it, before the trigger adds them
drop policy if exists "trips: create own" on public.trips;
create policy "trips: create own" on public.trips for insert to authenticated with check (owner = (select auth.uid()));
drop policy if exists "trips: members edit" on public.trips;
create policy "trips: members edit" on public.trips for update to authenticated
  using (public.is_trip_member(id)) with check (public.is_trip_member(id));
drop policy if exists "trips: owner deletes" on public.trips;
create policy "trips: owner deletes" on public.trips for delete to authenticated using (owner = (select auth.uid()));

drop policy if exists "members: see co-members" on public.trip_members;
create policy "members: see co-members" on public.trip_members for select to authenticated using (public.is_trip_member(trip_id));

-- Invitar: solo un miembro, como mucho 20 códigos vivos por viaje.
create or replace function public.create_invite(trip uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare c text;
begin
  if auth.uid() is null or not public.is_trip_member(trip) then raise exception 'not a member'; end if;
  delete from public.trip_invites where expires_at < now();
  if (select count(*) from public.trip_invites where trip_id = trip) >= 20 then raise exception 'too many invites'; end if;
  insert into public.trip_invites (trip_id, created_by) values (trip, auth.uid()) returning code into c;
  return c;
end $$;

-- Sumarse con un código: hasta 10 personas por viaje.
create or replace function public.accept_invite(invite text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare t uuid;
begin
  if auth.uid() is null then raise exception 'not signed in'; end if;
  select trip_id into t from public.trip_invites where code = invite and expires_at > now();
  if t is null then raise exception 'invite not valid'; end if;
  if not public.is_trip_member(t) and (select count(*) from public.trip_members where trip_id = t) >= 10 then
    raise exception 'trip is full';
  end if;
  insert into public.trip_members (trip_id, user_id) values (t, auth.uid()) on conflict do nothing;
  return t;
end $$;

-- Salir de un viaje. Si quien sale es el dueño, el viaje pasa al miembro más antiguo; si no queda nadie, se borra.
create or replace function public.leave_trip(trip uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare heir uuid;
begin
  if auth.uid() is null or not public.is_trip_member(trip) then return; end if;
  delete from public.trip_members where trip_id = trip and user_id = auth.uid();
  if exists (select 1 from public.trips where id = trip and owner = auth.uid()) then
    select user_id into heir from public.trip_members where trip_id = trip order by joined_at limit 1;
    if heir is null then
      delete from public.trips where id = trip;
    else
      perform set_config('dimmi.transfer', 'on', true);
      update public.trips set owner = heir where id = trip;
      perform set_config('dimmi.transfer', 'off', true);
    end if;
  end if;
end $$;

-- Borrar la cuenta: primero sale de cada viaje (los compartidos quedan para los demás), después se borra todo lo suyo.
create or replace function public.delete_my_account() returns void
language plpgsql security definer set search_path = '' as $$
declare t uuid; me uuid := auth.uid();
begin
  if me is null then raise exception 'not signed in'; end if;
  for t in select trip_id from public.trip_members where user_id = me loop
    perform public.leave_trip(t);
  end loop;
  delete from auth.users where id = me;
end $$;

revoke execute on function public.create_invite(uuid), public.accept_invite(text), public.leave_trip(uuid),
  public.delete_my_account(), public.is_trip_member(uuid), public.shares_trip_with(uuid) from public, anon;
grant execute on function public.create_invite(uuid), public.accept_invite(text), public.leave_trip(uuid),
  public.delete_my_account(), public.is_trip_member(uuid), public.shares_trip_with(uuid) to authenticated;

-- Cambios en vivo: los miembros de un viaje reciben sus cambios al momento.
do $$ begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and tablename = 'trips') then
      alter publication supabase_realtime add table public.trips;
    end if;
    if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and tablename = 'trip_members') then
      alter publication supabase_realtime add table public.trip_members;
    end if;
  end if;
end $$;
