import { PGlite } from "@electric-sql/pglite";
import fs from "node:fs";
import assert from "node:assert/strict";
const db = new PGlite();
const sql = fs.readFileSync(
  new URL("../supabase_setup.sql", import.meta.url),
  "utf8",
);
const query = async (sql, args = []) => (await db.query(sql, args)).rows[0];
try {
  await db.exec(
    "create role anon;create role authenticated;create role service_role bypassrls",
  );
  for (let i = 0; i < 2; i++) await db.exec(sql);
  await db.exec(
    fs.readFileSync(new URL("../billing_upgrade.sql", import.meta.url), "utf8"),
  );
  for (const role of ["anon", "authenticated"]) {
    await db.exec("set role " + role);
    await assert.rejects(
      query("select * from yuki_orders"),
      /permission denied/,
    );
    await assert.rejects(query("select yuki_donors(7)"), /permission denied/);
    await assert.rejects(query("select yuki_ranks(7)"), /permission denied/);
    await assert.rejects(query("select * from groups"), /permission denied/);
    await assert.rejects(
      query("select dashboard(array[-1]::bigint[])"),
      /permission denied/,
    );
    await db.exec("reset role");
  }
  const { count } = await query(
    "select count(*) from pg_class where relnamespace='public'::regnamespace and relkind='r' and not relrowsecurity",
  );
  assert.equal(count, 0);
  await db.exec(
    "set role service_role;insert into groups(chat_id,title,member_count) values(-1,'first',25),(-2,'second',250)",
  );
  await query("select sync_admins(-1,$1)", [
    JSON.stringify([{ id: 123, name: "Milan" }]),
  ]);
  assert.equal(
    (await query("select name from group_admins where chat_id=-1")).name,
    "Milan",
  );
  const data = [
    {
      chat_id: -1,
      day: new Date().toISOString().slice(0, 10),
      people: [
        { user_id: 1, name: "Ana", messages: 5, xp: 120, at: new Date() },
      ],
      hours: { 5: 5 },
      messages: 5,
      joins: 1,
      leaves: 0,
      actions: 1,
      spam_blocked: 1,
    },
  ];
  const flush =
    "select flush_stats('12345678-1234-1234-1234-123456789012',$1) levels";
  assert.deepEqual((await query(flush, [JSON.stringify(data)])).levels, [
    [-1, 1, 1],
  ]);
  assert.deepEqual((await query(flush, [JSON.stringify(data)])).levels, []);
  const d = (await query("select dashboard(array[-1]::bigint[]) d")).d;
  assert.equal(d.series.length, 30);
  assert.equal(d.series.at(-1).messages, 5);
  assert.equal(d.series.at(-1).active_users, 1);
  assert.equal(d.series.at(-1).members, 25);
  assert.equal(d.hours[0].messages, 5);
  assert.equal(d.top[0].xp, 120);
  assert.equal(
    (await query("select dashboard(array[-2]::bigint[]) d")).d.top.length,
    0,
  );
  for (let i = 1; i <= 3; i++)
    assert.equal(
      (await query("select issue_warning(-1,1,2,'test',3,gen_random_uuid()) n"))
        .n,
      i,
    );
  assert.equal(
    (await query("select search_members(-1,'ana',0) m")).m[0].warns,
    3,
  );
  assert.equal((await query("select leaders(-1,0) m")).m[0].xp, 120);
  assert.equal((await query("select give_rep(-1,2,1) added")).added, true);
  assert.equal((await query("select give_rep(-1,2,1) added")).added, false);
  assert.equal((await query("select global_stats() d")).d.users, 1);
  await query("select restore_group(-1,'{}',$1)", [
    JSON.stringify({
      locks: [{ name: "photo" }],
      notes: [{ name: "intro", body: "hello" }],
    }),
  ]);
  assert.equal(
    (await query("select body from notes where chat_id=-1")).body,
    "hello",
  );
  assert.equal((await query("select yuki_ranks(7) r")).r[0].xp, 120);
  assert.equal((await query("select yuki_ranks(0) r")).r[0].messages, 5);
  const order = async (provider = "stars", unit = "XTR", n = 75) =>
    (
      await query(
        "insert into yuki_orders (id,user_id,provider,currency,amount,state,expires_at) values(gen_random_uuid(),1,$1,$2,$3,'pending',now()+interval '15 minutes') returning id",
        [provider, unit, n],
      )
    ).id;
  const id = await order();
  const pay = async (oid, receipt, refund = false, n = 75) =>
    (
      await query("select yuki_settle($1,1,'stars',$2,'XTR',$3,$4) ok", [
        oid,
        n,
        receipt,
        refund,
      ])
    ).ok;
  assert.equal(await pay(id, "first", false, 74), false);
  assert.equal(await pay(id, "first"), true);
  assert.equal(await pay(id, "first"), false);
  const second = await order();
  await assert.rejects(pay(second, "first"), /duplicate key/);
  assert.equal(await pay(second, "second"), true);
  const remaining = async () =>
    (
      await query(
        "select round(extract(epoch from yuki_until(1)-now())/86400)::int as days",
      )
    ).days;
  assert.equal(await remaining(), 60);
  assert.equal(await pay(id, "bad", true), false);
  assert.equal(await pay(id, "first", true), true);
  assert.equal(await pay(id, "first"), false);
  assert.equal(await remaining(), 30);
  const special = await order();
  await query("update yuki_orders set checkout=$1 where id=$2", [
    JSON.stringify({ terms: { days: 17 } }),
    special,
  ]);
  assert.equal(await pay(special, "third"), true);
  assert.equal(await remaining(), 47);
  assert.equal(await pay(special, "third", true), true);
  const gift = await order();
  await query("update yuki_orders set checkout=$1 where id=$2", [
    JSON.stringify({ terms: { kind: "donation", days: 0 } }),
    gift,
  ]);
  assert.equal(await pay(gift, "gift"), true);
  assert.equal(await pay(gift, "gift"), false);
  assert.equal(await remaining(), 30);
  assert.deepEqual((await query("select yuki_donors(7) r")).r, [
    { user_id: 1, stars: 75, donations: 1 },
  ]);
  assert.equal(await pay(gift, "gift", true), true);
  assert.deepEqual((await query("select yuki_donors(0) r")).r, []);
  const quote = async () => {
    const b = await order("binance", "USDT", 165);
    await query("update yuki_orders set state='creating' where id=$1", [b]);
    const q = await query("select yuki_quote($1) value", [b]);
    assert(+q.value < 1.65 && +q.value > 1.64);
    assert.equal(
      (await query("select yuki_quote($1) value", [b])).value,
      q.value,
    );
    return q.value;
  };
  assert.notEqual(await quote(), await quote());
  await query("select reset_group(-1)");
  assert.equal(await remaining(), 30);
  assert.equal((await query("select count(*) n from members")).n, 0);
  assert.equal((await query("select count(*) n from groups")).n, 2);
  console.log(
    "Schema, RLS, aggregate, replay, warnings, reputation, backup and reset checks passed.",
  );
} catch (e) {
  console.error(e.message, e.where);
  process.exitCode = 1;
} finally {
  await db.close();
}
