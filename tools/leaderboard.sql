-- The public daily leaderboard (Supabase). Everyone may read the table; rows are written only by post_run().
create table public.runs (
  day date not null,
  id text not null check (id ~ '^[0-9a-f]{24}$'),
  name text not null check (char_length(name) between 1 and 16),
  t numeric(8,3) not null check (t >= 45 and t <= 1800),
  colour text not null default '#c8161d' check (colour ~ '^#[0-9a-f]{6}$'),
  posted_at timestamptz not null default now(),
  primary key (day, id)
);
comment on table public.runs is 'Best run per player per day. Rows are written only by post_run(); id is a hash of a secret kept on the player''s device.';
create index runs_day_t on public.runs (day, t);
alter table public.runs enable row level security;
create policy "anyone may read the table" on public.runs for select to anon, authenticated using (true);
revoke all on public.runs from anon, authenticated;
grant select (day, id, name, t, colour) on public.runs to anon, authenticated;

create function public.post_run(p_secret uuid, p_day date, p_t numeric, p_name text, p_colour text)
returns text language plpgsql security definer set search_path = '' as $$
declare
  v_id text := substr(encode(sha256(convert_to(p_secret::text, 'UTF8')), 'hex'), 1, 24);
  v_now timestamp := now() at time zone 'Asia/Kolkata';
  v_name text := left(btrim(regexp_replace(regexp_replace(coalesce(p_name, ''), '[[:cntrl:]<>]', '', 'g'), '\s+', ' ', 'g')), 16);
  v_colour text := case when lower(p_colour) ~ '^#[0-9a-f]{6}$' then lower(p_colour) else '#c8161d' end;
begin
  if p_secret is null or p_day is null or p_t is null or p_t < 45 or p_t > 1800 then raise exception 'bad run' using errcode = '22023'; end if;
  -- today's challenge, or yesterday's for a run that crossed midnight
  if not (p_day = v_now::date or p_day = (v_now - interval '30 minutes')::date) then raise exception 'not today' using errcode = '22023'; end if;
  if v_name = '' then v_name := 'Driver'; end if;
  if not exists (select 1 from public.runs where day = p_day and id = v_id)
     and ((select count(*) from public.runs where day = p_day and posted_at > now() - interval '1 minute') >= 120
       or (select count(*) from public.runs where day = p_day) >= 20000) then
    raise exception 'busy' using errcode = '54000';
  end if;
  insert into public.runs as r (day, id, name, t, colour) values (p_day, v_id, v_name, p_t, v_colour)
  on conflict (day, id) do update set name = excluded.name, t = least(r.t, excluded.t), colour = case when excluded.t < r.t then excluded.colour else r.colour end, posted_at = now();
  delete from public.runs where day < v_now::date - 60;
  return v_id;
end $$;
revoke all on function public.post_run(uuid, date, numeric, text, text) from public;
grant execute on function public.post_run(uuid, date, numeric, text, text) to anon, authenticated;
