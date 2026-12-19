begin;
create table if not exists groups (
 chat_id bigint primary key, title text not null, member_count int default 0, active boolean default true,
 settings jsonb not null default '{}', created_at timestamptz default now());
create table if not exists members (
 chat_id bigint references groups on delete cascade, user_id bigint, name text default '', username text,
 joined_at timestamptz, messages_count bigint default 0, xp bigint default 0, level int default 0,
 reputation int default 0, last_active timestamptz, status text default 'member', primary key(chat_id,user_id));
create table if not exists group_admins(chat_id bigint references groups on delete cascade,user_id bigint,name text,primary key(chat_id,user_id));
create table if not exists group_roles(chat_id bigint references groups on delete cascade,user_id bigint,role text check(role in ('admin','moderator')),primary key(chat_id,user_id));
create table if not exists warns(id uuid primary key default gen_random_uuid(),chat_id bigint references groups on delete cascade,user_id bigint,reason text,admin_id bigint,active boolean default true,created_at timestamptz default now());
create table if not exists approvals(chat_id bigint references groups on delete cascade,user_id bigint,primary key(chat_id,user_id));
create table if not exists bans(chat_id bigint references groups on delete cascade,user_id bigint,reason text,expires_at timestamptz,created_at timestamptz default now(),primary key(chat_id,user_id));
create table if not exists mutes(chat_id bigint references groups on delete cascade,user_id bigint,reason text,expires_at timestamptz,created_at timestamptz default now(),primary key(chat_id,user_id));
create table if not exists locks(chat_id bigint references groups on delete cascade,name text,primary key(chat_id,name));
create table if not exists disabled_commands(chat_id bigint references groups on delete cascade,name text,primary key(chat_id,name));
create table if not exists allowlist(chat_id bigint references groups on delete cascade,name text,primary key(chat_id,name));
create table if not exists blocklist(chat_id bigint references groups on delete cascade,name text,action text check(action in ('delete','warn','mute','ban')),primary key(chat_id,name));
create table if not exists notes(chat_id bigint references groups on delete cascade,name text,body text,media jsonb,primary key(chat_id,name));
create table if not exists filters(chat_id bigint references groups on delete cascade,name text,body text,media jsonb,primary key(chat_id,name));
create table if not exists connections(user_id bigint primary key,chat_id bigint references groups on delete cascade);
create table if not exists bot_users(user_id bigint primary key,name text,created_at timestamptz default now());
create table if not exists federations(id uuid primary key default gen_random_uuid(),owner_id bigint,name text);
create table if not exists fed_members(chat_id bigint primary key references groups on delete cascade,fed_id uuid references federations on delete cascade);
create table if not exists fed_admins(fed_id uuid references federations on delete cascade,user_id bigint,primary key(fed_id,user_id));
create table if not exists fed_bans(fed_id uuid references federations on delete cascade,user_id bigint,reason text,proof text,created_at timestamptz default now(),primary key(fed_id,user_id));
create table if not exists scheduled_messages(id uuid primary key default gen_random_uuid(),chat_id bigint references groups on delete cascade,due timestamptz not null,kind text default 'post',payload jsonb not null,interval_seconds int default 0);
create table if not exists giveaways(id uuid primary key default gen_random_uuid(),chat_id bigint references groups on delete cascade,body text,due timestamptz,min_xp int default 0,winner bigint,closed boolean default false);
create table if not exists giveaway_entries(giveaway_id uuid references giveaways on delete cascade,user_id bigint,primary key(giveaway_id,user_id));
create table if not exists invite_links(link text primary key,chat_id bigint references groups on delete cascade,name text);
create table if not exists invite_joins(link text references invite_links on delete cascade,user_id bigint,created_at timestamptz default now(),primary key(link,user_id));
create table if not exists mod_log(id uuid primary key default gen_random_uuid(),chat_id bigint references groups on delete cascade,user_id bigint,admin_id bigint,admin_name text,action text not null,reason text,source text default 'bot',created_at timestamptz default now());
create table if not exists ai_knowledge(chat_id bigint primary key references groups on delete cascade,body text);
create table if not exists captcha_pending(chat_id bigint references groups on delete cascade,user_id bigint,stage text,answer text,expires_at timestamptz,message_id bigint,primary key(chat_id,user_id));
create table if not exists raid_state(chat_id bigint primary key references groups on delete cascade,expires_at timestamptz);
create table if not exists daily_stats(chat_id bigint references groups on delete cascade,day date,messages bigint default 0,active_users int default 0,joins int default 0,leaves int default 0,spam_blocked int default 0,actions int default 0,members int default 0,primary key(chat_id,day));
create table if not exists hourly_stats(chat_id bigint references groups on delete cascade,day date,hour int,messages bigint default 0,primary key(chat_id,day,hour));
create table if not exists daily_users(chat_id bigint references groups on delete cascade,day date,user_id bigint,messages int default 0,xp int default 0,primary key(chat_id,day,user_id));
create table if not exists stat_batches(id uuid primary key,created_at timestamptz default now());
create table if not exists panel_sessions(id uuid primary key,user_id bigint,expires_at timestamptz);
create table if not exists broadcasts(id uuid primary key default gen_random_uuid(),chat_id bigint references groups on delete cascade,admin_id bigint,target text,body text,media jsonb,due timestamptz,sent int default 0,failed int default 0,cursor_id bigint default 0,complete boolean default false);
create table if not exists errors(id uuid primary key default gen_random_uuid(),detail text,created_at timestamptz default now());
create index if not exists catalog_versions on mod_log(created_at desc) where chat_id is null and action='plan_catalog';
create index if not exists log_time on mod_log(chat_id,created_at desc);
create index if not exists log_user on mod_log(chat_id,user_id,created_at desc);
create index if not exists log_created on mod_log(created_at);
create index if not exists warnings on warns(chat_id,user_id,active);
create index if not exists xp_rank on members(chat_id,xp desc);
create index if not exists recent_members on members(chat_id,last_active desc);
create index if not exists scheduled_due on scheduled_messages(due);
create index if not exists daily_time on daily_stats(day);
create index if not exists hourly_time on hourly_stats(day);
create index if not exists daily_member on daily_users(chat_id,user_id);
create index if not exists fed_groups on fed_members(fed_id);
create index if not exists captcha_due on captcha_pending(expires_at);

do $$
declare t text;
begin
 foreach t in array string_to_array('groups members group_admins group_roles warns approvals bans mutes locks disabled_commands allowlist blocklist notes filters connections bot_users federations fed_members fed_admins fed_bans scheduled_messages giveaways giveaway_entries invite_links invite_joins mod_log ai_knowledge captcha_pending raid_state daily_stats hourly_stats daily_users stat_batches panel_sessions broadcasts errors',' ') loop
 execute format('alter table public.%I enable row level security',t);
 execute format('revoke all on public.%I from public, anon, authenticated',t);
 execute format('grant select,insert,update,delete on public.%I to service_role',t);
 end loop;
end $$;

create or replace function issue_warning(c bigint,u bigint,a bigint,r text,lim int,w uuid) returns int language plpgsql as $$
declare n int;
begin
 perform pg_advisory_xact_lock(hashtext(c::text||':'||u::text));
 insert into warns(id,chat_id,user_id,admin_id,reason) values(w,c,u,a,r) on conflict do nothing;
 select count(*) into n from warns where chat_id=c and user_id=u and active;
 return n;
end $$;

create or replace function flush_stats(batch uuid,rows_data jsonb) returns jsonb language plpgsql as $$
declare rec jsonb; person jsonb; h record; c bigint; d date; uid bigint; lvl int; oldlevel int; changes jsonb='[]';
begin
 insert into stat_batches(id) values(batch) on conflict do nothing;
 if not found then return changes; end if;
 delete from stat_batches where created_at<now()-interval '7 days';
 for rec in select * from jsonb_array_elements(rows_data) loop
 c=(rec->>'chat_id')::bigint; d=(rec->>'day')::date;
 if not exists(select 1 from groups where chat_id=c) then continue; end if;
 for person in select * from jsonb_array_elements(rec->'people') loop
 uid=(person->>'user_id')::bigint;
 select level into oldlevel from members where chat_id=c and user_id=uid;
 insert into members(chat_id,user_id,name,username,last_active,messages_count,xp,level)
 values(c,uid,person->>'name',person->>'username',(person->>'at')::timestamptz,(person->>'messages')::int,(person->>'xp')::int,floor(sqrt((person->>'xp')::numeric/100)))
 on conflict(chat_id,user_id) do update set messages_count=members.messages_count+excluded.messages_count,
 xp=members.xp+excluded.xp,level=floor(sqrt((members.xp+excluded.xp)::numeric/100)),
 name=excluded.name,username=excluded.username,last_active=greatest(members.last_active,excluded.last_active)
 returning level into lvl;
 if lvl>coalesce(oldlevel,0) then changes=changes||jsonb_build_array(jsonb_build_array(c,uid,lvl)); end if;
 insert into daily_users values(c,d,uid,(person->>'messages')::int,(person->>'xp')::int)
 on conflict(chat_id,day,user_id) do update set messages=daily_users.messages+excluded.messages,xp=daily_users.xp+excluded.xp;
 end loop;
 for h in select * from jsonb_each_text(rec->'hours') loop
 insert into hourly_stats values(c,d,h.key::int,h.value::int) on conflict(chat_id,day,hour) do update set messages=hourly_stats.messages+excluded.messages;
 end loop;
 insert into daily_stats values(c,d,(rec->>'messages')::int,(select count(*) from daily_users where chat_id=c and day=d),(rec->>'joins')::int,(rec->>'leaves')::int,(rec->>'spam_blocked')::int,(rec->>'actions')::int,(select member_count from groups where chat_id=c))
 on conflict(chat_id,day) do update set messages=daily_stats.messages+excluded.messages,active_users=excluded.active_users,
 joins=daily_stats.joins+excluded.joins,leaves=daily_stats.leaves+excluded.leaves,spam_blocked=daily_stats.spam_blocked+excluded.spam_blocked,actions=daily_stats.actions+excluded.actions,members=excluded.members;
 end loop;
 return changes;
end $$;

create or replace function dashboard(ids bigint[]) returns jsonb language sql stable as $$
select jsonb_build_object(
 'series',(select jsonb_agg(s order by day) from (
 select current_date-i as day,coalesce(sum(messages),0) messages,coalesce(sum(active_users),0) active_users,coalesce(sum(joins),0) joins,coalesce(sum(leaves),0) leaves,coalesce(sum(spam_blocked),0) spam_blocked,coalesce(sum(actions),0) actions,
 (select coalesce(sum(coalesce((select ds.members from daily_stats ds where ds.chat_id=g.chat_id and ds.day<=current_date-i order by ds.day desc limit 1),g.member_count)),0) from groups g where g.chat_id=any(ids)) members
 from generate_series(0,29) i left join daily_stats on day=current_date-i and chat_id=any(ids) group by i) s),
 'hours',coalesce((select jsonb_agg(h) from(select extract(isodow from day) weekday,hour,sum(messages) messages from hourly_stats where day>=current_date-29 and chat_id=any(ids) group by 1,2) h),'[]'),
 'top',coalesce((select jsonb_agg(t) from(select user_id,max(name) name,sum(messages_count) messages,sum(xp) xp from members where chat_id=any(ids) group by user_id order by messages desc limit 10)t),'[]'),
 'actions',coalesce((select jsonb_agg(a) from(select action,count(*) count from mod_log where chat_id=any(ids) and created_at>=current_date-29 and action in ('warn','mute','ban','kick','delete') group by action)a),'[]'),
 'feed',coalesce((select jsonb_agg(f) from(select * from mod_log where chat_id=any(ids) order by created_at desc limit 30)f),'[]'))
$$;
revoke execute on function dashboard(bigint[]),flush_stats(uuid,jsonb),issue_warning(bigint,bigint,bigint,text,int,uuid) from public,anon,authenticated;
grant execute on function dashboard(bigint[]),flush_stats(uuid,jsonb),issue_warning(bigint,bigint,bigint,text,int,uuid) to service_role;

create or replace function restore_group(c bigint,cfg jsonb,items jsonb) returns void language plpgsql as $$
declare t text;
begin
 update groups set settings=cfg where chat_id=c;
 foreach t in array array['locks','disabled_commands','allowlist','blocklist','notes','filters'] loop
 execute format('delete from %I where chat_id=$1',t) using c;
 execute format('insert into %I select (jsonb_populate_record(null::%I,x||jsonb_build_object(''chat_id'',$1))).* from jsonb_array_elements($2) x',t,t) using c,items->t;
 end loop;
end $$;
revoke execute on function restore_group(bigint,jsonb,jsonb) from public,anon,authenticated;
grant execute on function restore_group(bigint,jsonb,jsonb) to service_role;

create or replace function leaders(c bigint,days int) returns jsonb language sql stable as $$
select coalesce(jsonb_agg(x),'[]') from (
select m.user_id,m.name,case when days=0 then m.xp else sum(d.xp) end xp
from members m left join daily_users d on d.chat_id=c and d.user_id=m.user_id and d.day>current_date-days
where m.chat_id=c and (days=0 or d.day is not null)
group by m.chat_id,m.user_id order by xp desc limit 10)x
$$;
create or replace function give_rep(c bigint,giver bigint,recipient bigint) returns boolean language plpgsql as $$
begin
 perform pg_advisory_xact_lock(hashtext(c::text||':'||giver::text));
 if giver=recipient or exists(select 1 from mod_log where chat_id=c and admin_id=giver and action='reputation' and created_at>=current_date) then return false; end if;
 update members set reputation=reputation+1 where chat_id=c and user_id=recipient;
 if not found then return false; end if;
 insert into mod_log(chat_id,admin_id,user_id,action) values(c,giver,recipient,'reputation');
 return true;
end $$;
create or replace function campaigns(c bigint) returns jsonb language sql stable as $$
select coalesce(jsonb_agg(x),'[]') from (
select l.link,l.name,count(j.user_id) joins,count(m.user_id) filter(where m.last_active>j.created_at and m.status='member') converted
from invite_links l left join invite_joins j using(link) left join members m on m.user_id=j.user_id and m.chat_id=c
where l.chat_id=c group by l.link)x
$$;
revoke execute on function leaders(bigint,int),give_rep(bigint,bigint,bigint),campaigns(bigint) from public,anon,authenticated;
grant execute on function leaders(bigint,int),give_rep(bigint,bigint,bigint),campaigns(bigint) to service_role;

create or replace function search_members(c bigint,term text,skip int) returns jsonb language sql stable as $$
select coalesce(jsonb_agg(x),'[]') from (
select m.*,(select count(*) from warns w where w.chat_id=c and w.user_id=m.user_id and w.active) warns
from members m where m.chat_id=c and (term='' or m.name ilike '%'||term||'%' or m.username ilike '%'||ltrim(term,'@')||'%' or m.user_id::text like term||'%')
order by last_active desc nulls last,user_id limit 50 offset skip)x
$$;
revoke execute on function search_members(bigint,text,int) from public,anon,authenticated;
grant execute on function search_members(bigint,text,int) to service_role;

create or replace function reset_group(c bigint) returns void language plpgsql as $$
declare g groups%rowtype;
begin
 delete from groups where chat_id=c returning * into g;
 insert into groups(chat_id,title,member_count) values(c,g.title,g.member_count);
end $$;
revoke execute on function reset_group(bigint) from public,anon,authenticated;
grant execute on function reset_group(bigint) to service_role;

create or replace function global_stats() returns jsonb language sql stable as $$
select jsonb_build_object('users',(select count(distinct user_id) from members),'groups',
 (select coalesce(jsonb_agg(x),'[]') from (select g.chat_id,g.title,g.active,g.member_count,
 coalesce(s.messages,0) messages,coalesce(s.active_users,0) active_users from groups g
 left join daily_stats s on g.chat_id=s.chat_id and s.day=current_date order by g.member_count desc)x))
$$;
revoke execute on function global_stats() from public,anon,authenticated;
grant execute on function global_stats() to service_role;

create or replace function sync_admins(c bigint,entries jsonb) returns void language plpgsql as $$
begin
 delete from group_admins where chat_id=c;
 insert into group_admins(chat_id,user_id,name)
 select c,(item->>'id')::bigint,item->>'name' from jsonb_array_elements(entries) item;
end $$;
revoke execute on function sync_admins(bigint,jsonb) from public,anon,authenticated;
grant execute on function sync_admins(bigint,jsonb) to service_role;
create index if not exists admin_lookup on group_admins(user_id,chat_id);
create index if not exists active_broadcasts on broadcasts(due) where not complete;
create index if not exists giveaway_due on giveaways(due) where not closed;
create index if not exists session_expiry on panel_sessions(expires_at);
create index if not exists warning_time on warns(created_at);
create index if not exists warning_history on warns(chat_id,user_id,created_at desc);

-- Yuki Pro. All prices are integer minor units, or whole Telegram Stars.
create table if not exists yuki_orders (
 id uuid primary key, user_id bigint not null, provider text not null check(provider in ('stars','razorpay','binance','nowpayments')),
 currency text not null, amount integer not null check(amount>0),
 state text not null default 'creating' check(state in ('creating','pending','paid','expired','refunded','failed')),
 ref text, charge text, checkout jsonb not null default '{}',
 created_at timestamptz not null default now(), expires_at timestamptz not null,
 checked_at timestamptz, paid_at timestamptz, unique(provider,ref), unique(provider,charge)
);
alter table yuki_orders add column if not exists precheckout text;
create index if not exists yuki_orders_user on yuki_orders(user_id,created_at desc);
create index if not exists yuki_orders_pending on yuki_orders(checked_at) where state in ('pending','expired');
alter table yuki_orders enable row level security;
revoke all on yuki_orders from public,anon,authenticated;
grant select,insert,update on yuki_orders to service_role;

create or replace function yuki_settle(oid uuid, buyer bigint, gateway text, price integer, unit text, receipt text, refund boolean default false)
returns boolean language plpgsql as $$
declare item yuki_orders%rowtype;
begin
 select * into item from yuki_orders where id=oid for update;
 if not found or receipt is null or receipt='' or
 (item.user_id,item.provider,item.amount,item.currency) is distinct from (buyer,gateway,price,unit)
 or (item.charge is not null and item.charge<>receipt) then return false; end if;
 if refund then
   if item.state not in ('pending','paid','expired') then return false; end if;
   update yuki_orders set state='refunded',charge=receipt where id=oid;
 elsif item.state in ('pending','expired') then
   update yuki_orders set state='paid',paid_at=now(),charge=receipt where id=oid;
 else return false;
 end if;
 insert into mod_log(user_id,admin_name,action,reason,source)
 values(buyer,'Yuki',case when item.checkout#>>'{terms,kind}'='donation' then case when refund then 'donation_refund' else 'donation' end when refund then 'pro_refund' else 'pro_purchase' end,gateway||' · '||oid::text,'bot');
 return true;
end $$;
create or replace function yuki_until(buyer bigint) returns timestamptz language plpgsql stable as $$
declare until_at timestamptz; payment record;
begin
 for payment in select paid_at, coalesce((checkout #>> '{terms,days}')::int,30) duration from yuki_orders where user_id=buyer and state='paid' and checkout#>>'{terms,kind}' is distinct from 'donation' order by paid_at,id loop
   until_at:=greatest(until_at,payment.paid_at)+make_interval(days=>payment.duration);
 end loop;
 return until_at;
end $$;
create index if not exists donor_totals on yuki_orders(paid_at,user_id) where state='paid' and provider='stars' and checkout #>> '{terms,kind}'='donation';
create or replace function yuki_donors(period_days integer) returns jsonb language sql stable as $$
 select coalesce(jsonb_agg(d order by stars desc,user_id),'[]') from (
  select user_id,sum(amount) stars,count(*) donations from yuki_orders
  where state='paid' and provider='stars' and currency='XTR' and checkout #>> '{terms,kind}'='donation'
  and (period_days=0 or paid_at>=current_date-6)
  group by user_id order by stars desc,user_id limit 50
 ) d
$$;
revoke execute on function yuki_donors(integer) from public,anon,authenticated;
grant execute on function yuki_donors(integer) to service_role;
create or replace function yuki_ranks(period_days integer) returns jsonb language sql stable as $$
 select coalesce(jsonb_agg(x),'[]') from (
   select user_id,sum(xp) xp,sum(messages) messages from (
     select user_id,xp,messages_count messages from members where period_days=0
     union all
     select user_id,xp,messages from daily_users where period_days=7 and day>=current_date-6
   ) scores group by user_id having sum(xp)>0 or sum(messages)>0
   order by sum(xp) desc,sum(messages) desc,user_id limit 50
 )x
$$;
create index if not exists daily_users_person on daily_users(user_id,day);
revoke execute on function yuki_settle(uuid,bigint,text,integer,text,text,boolean),yuki_until(bigint),yuki_ranks(integer) from public,anon,authenticated;
grant execute on function yuki_settle(uuid,bigint,text,integer,text,text,boolean),yuki_until(bigint),yuki_ranks(integer) to service_role;
create or replace function yuki_quote(oid uuid) returns text language plpgsql as $$
declare item yuki_orders%rowtype; quote text;
begin
 perform pg_advisory_xact_lock(991247121);
 select * into item from yuki_orders where id=oid and provider='binance' and state='creating' for update;
 if not found or item.amount<100 then return null; end if;
 if item.checkout ? 'usdt' then return item.checkout->>'usdt'; end if;
 -- Subtract a unique fraction of one cent, never add a surcharge.
 for i in 1..50 loop
   quote:=to_char(item.amount::numeric/100-(1+floor(random()*9999))::numeric/1000000,'FM999999990.000000');
   if not exists(select 1 from yuki_orders where provider='binance' and checkout->>'usdt'=quote and created_at>now()-interval '24 hours') then
     update yuki_orders set checkout=checkout || jsonb_build_object('usdt',quote) where id=oid;
     return quote;
   end if;
 end loop;
 return null;
end $$;
create index if not exists yuki_tag on yuki_orders((checkout->>'usdt')) where provider='binance';
revoke execute on function yuki_quote(uuid) from public,anon,authenticated;
grant execute on function yuki_quote(uuid) to service_role;
notify pgrst,'reload schema';
commit;
