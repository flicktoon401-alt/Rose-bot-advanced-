begin;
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
