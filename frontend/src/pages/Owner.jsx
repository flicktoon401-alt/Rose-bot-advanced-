import React, { useState, useEffect } from "react";
import {
  Wallet,
  Tags,
  LockKeyhole,
  Crown,
  LayoutGrid,
  Users,
  MessagesSquare,
  ScrollText,
  Radio,
  Activity,
  ArrowUpRight,
  ArrowRight,
  Settings2,
  LogOut,
  RefreshCw,
  Menu,
  X,
  ShieldCheck,
  MessageSquareText,
  Clock3,
  Shield,
  Database,
  Bot,
  ChevronRight,
  KeyRound,
  Sparkles,
  Download,
} from "lucide-react";
import {
  Context,
  api,
  useApp,
  useData,
  date,
  pretty,
  number,
  download,
} from "../api";
import {
  Data,
  Box,
  Table,
  Pager,
  Empty,
  Modal,
  Submit,
} from "../components/common";
import { Composer, Preview } from "../components/Composer";
import { Trend } from "../charts/Trends";
import { Profile } from "./People";
import "./owner.css";
import Plans from "./Plans";
import Features from "./Features";

const pages = {
  overview: [
    "Overview",
    LayoutGrid,
    Overview,
    "Activity across all connected groups · UTC",
  ],
  groups: [
    "Groups",
    MessagesSquare,
    Groups,
    "Open a group to manage its members, rules and permissions.",
  ],
  users: [
    "User directory",
    Users,
    Directory,
    "Find a member across groups or look up a private chat.",
  ],
  audit: [
    "Audit log",
    ScrollText,
    Audit,
    "Review actions from Telegram, the web panel and automations.",
  ],
  broadcast: [
    "Global broadcast",
    Radio,
    Broadcast,
    "Send a message now or schedule it in your local time zone.",
  ],
  plans: [
    "Plans",
    Tags,
    Plans,
    "Manage pricing, access and features for new purchases.",
  ],
  features: [
    "Feature locks",
    LockKeyhole,
    Features,
    "Choose which tools require a Yuki Pro pass.",
  ],
  payments: [
    "Payments",
    Wallet,
    Payments,
    "Review Yuki Pro orders and checkout configuration.",
  ],
  system: [
    "System & security",
    Activity,
    System,
    "Check services, review errors and secure your account.",
  ],
};
function section() {
  const key = location.hash.slice(1);
  return Object.hasOwn(pages, key) ? key : "overview";
}
function Status({ ok, yes, no }) {
  return (
    <span className={"y-status " + (ok ? "" : "off")}>
      <i />
      {ok ? yes : no}
    </span>
  );
}
function uptime(sec) {
  return [
    Math.floor(sec / 86400) + "d",
    (Math.floor(sec / 3600) % 24) + "h",
    (Math.floor(sec / 60) % 60) + "m",
    (sec % 60) + "s",
  ]
    .slice(sec >= 86400 ? 0 : sec >= 3600 ? 1 : 2)
    .slice(0, 2)
    .join(" ");
}
export default function Owner() {
  const [key, go] = useState(section),
    [open, show] = useState(false);
  const { me, refresh, notify } = useApp();
  const resource = useData("/global", 30000);
  const [title, , View, subtitle] = pages[key];
  useEffect(() => {
    function change() {
      go(section());
      show(false);
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  return (
    <div className="shell yuki">
      {open && <div className="veil lg:hidden" onClick={() => show(false)} />}
      <aside className={open ? "shown" : ""}>
        <div className="y-brand">
          <span>❄️</span>
          Yuki
          <button
            className="lg:hidden ml-auto"
            aria-label="Close menu"
            onClick={() => show(false)}
          >
            <X />
          </button>
        </div>
        <nav>
          {Object.entries(pages).map(([id, [name, Icon]]) => (
            <React.Fragment key={id}>
              {id === "overview" && <small>Management</small>}
              {id === "plans" && <small>Monetization</small>}
              {id === "broadcast" && <small>Operations</small>}
              <button
                className={id === key ? "selected" : ""}
                onClick={() => {
                  location.hash = id;
                  show(false);
                }}
              >
                <Icon />
                {name}
              </button>
            </React.Fragment>
          ))}
          <small>Workspace</small>
          <button onClick={() => location.assign("/?console=groups")}>
            <ArrowUpRight />
            Group console
          </button>
        </nav>
        <div className="y-account">
          <Crown /> Super Admin
        </div>
        <div className="profile">
          <span className="avatar">{me.name[0]}</span>
          <div className="truncate flex-1">
            {me.name}
            <small className="block">Bot owner</small>
          </div>
          <button
            aria-label="Sign out"
            onClick={() =>
              api("/auth/logout", {})
                .then(() => location.reload())
                .catch((e) => notify(e.message, true))
            }
          >
            <LogOut />
          </button>
        </div>
      </aside>
      <main>
        <header>
          <button
            className="lg:hidden"
            aria-label="Menu"
            onClick={() => show(true)}
          >
            <Menu />
          </button>
          <Crown className="text-indigo-600" />
          <b>Super Admin</b>
          <ChevronRight className="hidden sm:block text-slate-400" />
          <span className="hidden sm:block">{title}</span>
          <div className="flex-1" />
          {resource.data && (
            <Status
              ok={resource.data.polling}
              yes="Bot online"
              no="Check bot"
            />
          )}
          <button aria-label="Refresh" onClick={refresh}>
            <RefreshCw />
          </button>
        </header>
        <article key={key}>
          <div className="heading">
            <div>
              <h1>{key === "overview" ? "Bot overview" : title}</h1>
              <p>{subtitle}</p>
            </div>
            {key === "overview" && (
              <a className="y-send" href="#broadcast">
                <Radio />
                New broadcast
              </a>
            )}
          </div>
          {["overview", "payments", "plans", "features"].includes(key) && (
            <div className="owner-jump">
              {["plans", "features", "payments"].map((id) => {
                const [label, Icon] = pages[id];
                return (
                  <a
                    key={id}
                    href={"#" + id}
                    aria-current={key === id ? "page" : undefined}
                  >
                    <Icon />
                    {label}
                  </a>
                );
              })}
            </div>
          )}
          {["plans", "features", "payments"].includes(key) ? (
            <View />
          ) : (
            <Data resource={resource}>
              {(d) => (
                <View
                  d={d}
                  groups={new Map(d.groups.map((g) => [g.chat_id, g]))}
                />
              )}
            </Data>
          )}
        </article>
      </main>
    </div>
  );
}
function Overview({ d, groups }) {
  const report = useData("/overview", 60000),
    recent = useData("/owner/log", 30000);
  const active = d.groups
    .filter((g) => g.active)
    .sort((a, b) => b.messages - a.messages);
  const [field, pick] = useState("messages");
  const day = report.data?.series?.at(-1);
  const cards = [
    [
      "Connected groups",
      number(active.length),
      MessagesSquare,
      "#5751cf",
      "#eeedff",
      "#groups",
    ],
    ["Unique members", number(d.users), Users, "#168375", "#dcf8ef", "#users"],
    [
      "Messages today",
      number(active.reduce((n, g) => n + g.messages, 0)),
      MessageSquareText,
      "#2369cc",
      "#e3f0ff",
      "/?console=groups",
    ],
    [
      "Spam blocked today",
      day ? number(day.spam_blocked) : "—",
      ShieldCheck,
      "#c45b17",
      "#fff0df",
      "#audit",
    ],
  ];
  return (
    <div className="stack">
      <div className="y-cards">
        {cards.map(([name, value, Icon, color, background, href]) => (
          <a key={name} className="box" href={href}>
            <span style={{ color, background }}>
              <Icon />
            </span>
            <ArrowUpRight className="float-right text-slate-400" />
            <strong>{value}</strong>
            {name}
          </a>
        ))}
      </div>
      <div className="y-panels">
        <div className="min-w-0 relative">
          <Data resource={report}>
            {(r) => (
              <>
                <Trend
                  title="Group activity"
                  color="#6256df"
                  field={field}
                  data={r.series}
                />
                <select
                  className="y-metric"
                  value={field}
                  aria-label="Chart metric"
                  onChange={(e) => pick(e.target.value)}
                >
                  {[
                    "messages",
                    "active_users",
                    "joins",
                    "leaves",
                    "spam_blocked",
                    "actions",
                  ].map((x) => (
                    <option key={x} value={x}>
                      {pretty(x)}
                    </option>
                  ))}
                </select>
              </>
            )}
          </Data>
        </div>
        <Box title="Busiest groups" aside={<a href="#groups">View all →</a>}>
          {active.length ? (
            <div className="y-ranking">
              {active.slice(0, 5).map((g, i) => (
                <a key={g.chat_id} href={"/?group=" + g.chat_id}>
                  <span className="avatar">{g.title[0]}</span>
                  <div className="flex-1 min-w-0">
                    <div className="flex gap-2 justify-between">
                      <b className="truncate">{g.title}</b>
                      <small>{number(g.messages)}</small>
                    </div>
                    <div className="y-bar">
                      <div
                        style={{
                          width:
                            (g.messages / Math.max(1, active[0].messages)) *
                              100 +
                            "%",
                        }}
                      />
                    </div>
                  </div>
                </a>
              ))}
            </div>
          ) : (
            <Empty text="Add Yuki as a group admin to get started." />
          )}
          <small>Ranked by messages today</small>
        </Box>
      </div>
      <Box
        title="Recent activity"
        aside={<a href="#audit">Full audit log →</a>}
      >
        <Data resource={recent}>
          {(rows) => <LogTable rows={rows.slice(0, 6)} groups={groups} />}
        </Data>
      </Box>
    </div>
  );
}
function Groups({ d }) {
  const [q, search] = useState(""),
    [status, set] = useState("all"),
    [sort, order] = useState("member_count"),
    [page, move] = useState(0);
  const rows = d.groups
    .filter(
      (g) =>
        (g.title + " " + g.chat_id)
          .toLowerCase()
          .includes(q.trim().toLowerCase()) &&
        (status === "all" || g.active === (status === "active")),
    )
    .sort((a, b) => b[sort] - a[sort]);
  return (
    <Box
      title={number(rows.length) + " groups"}
      aside={
        <button onClick={() => download("groups.json", rows)}>
          <Download />
          Export
        </button>
      }
    >
      <div className="y-filters" onChange={() => move(0)}>
        <input
          type="search"
          placeholder="Group name or ID"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Connection"
          value={status}
          onChange={(e) => set(e.target.value)}
        >
          <option value="all">All groups</option>
          <option value="active">Connected</option>
          <option value="inactive">Inactive</option>
        </select>
        <select
          aria-label="Sort groups"
          value={sort}
          onChange={(e) => order(e.target.value)}
        >
          <option value="member_count">Most members</option>
          <option value="messages">Most messages</option>
          <option value="active_users">Most active users</option>
        </select>
      </div>
      <Table
        cols={[
          "Group",
          "Connection",
          "Members",
          "Messages today",
          "Active today",
          "Manage",
        ]}
        rows={rows.slice(page * 25, page * 25 + 25).map((g) => [
          <>
            <b>{g.title}</b>
            <small className="block">{g.chat_id}</small>
          </>,
          <Status ok={g.active} yes="Connected" no="Inactive" />,
          number(g.member_count),
          number(g.messages),
          number(g.active_users),
          g.active ? (
            <div className="flex gap-2">
              <a className="btn" href={"/?group=" + g.chat_id}>
                Open <ArrowUpRight />
              </a>
              <a
                className="btn"
                aria-label={"Settings for " + g.title}
                href={"/?group=" + g.chat_id + "&page=settings"}
              >
                <Settings2 />
              </a>
            </div>
          ) : null,
        ])}
      />
      <Pager page={page} next={rows.length > 25 * (page + 1)} set={move} />
    </Box>
  );
}
function Directory({ groups }) {
  const ctx = useApp(),
    [scope, set] = useState("members"),
    [q, search] = useState(""),
    [page, move] = useState(0),
    [row, select] = useState(null);
  const group = groups.get(row?.chat_id),
    base = "/groups/" + row?.chat_id;
  const members = scope === "members";
  const resource = useData(
    "/owner/users?" + new URLSearchParams({ scope, q, page }),
  );
  return (
    <Box>
      <div className="y-filters" onChange={() => move(0)}>
        <input
          type="search"
          placeholder={members ? "Name, @username or ID" : "Name or ID"}
          maxLength={80}
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Directory"
          value={scope}
          onChange={(e) => set(e.target.value)}
        >
          <option value="members">Group memberships</option>
          <option value="bot_users">Private chats</option>
        </select>
      </div>
      <Data resource={resource}>
        {(rows) => (
          <>
            <Table
              cols={
                members
                  ? [
                      "Member",
                      "Group",
                      "Messages",
                      "XP",
                      "Status",
                      "Last active",
                      "Profile",
                    ]
                  : ["Name", "User ID", "First contact", "Groups"]
              }
              rows={rows.slice(0, 25).map((r) =>
                members
                  ? [
                      <>
                        <b>{r.name}</b>
                        <small className="block">
                          {r.username && "@" + r.username + " · "}
                          {r.user_id}
                        </small>
                      </>,
                      groups.get(r.chat_id)?.title,
                      number(r.messages_count),
                      number(r.xp),
                      r.status,
                      date(r.last_active),
                      <button
                        disabled={!groups.get(r.chat_id)?.active}
                        onClick={() => select(r)}
                      >
                        Manage <ArrowRight />
                      </button>,
                    ]
                  : [
                      r.name,
                      r.user_id,
                      date(r.created_at),
                      <button
                        onClick={() => {
                          set("members");
                          search(String(r.user_id));
                          move(0);
                        }}
                      >
                        Find memberships
                      </button>,
                    ],
              )}
            />
            <Pager page={page} set={move} next={rows.length > 25} />
          </>
        )}
      </Data>
      {row && group?.active && (
        <Context.Provider
          value={{
            ...ctx,
            group: { ...group, role: "owner" },
            base,
            mutate: (path, ...args) => ctx.mutate(base + path, ...args),
          }}
        >
          <Profile row={row} close={() => select(null)} />
        </Context.Provider>
      )}
    </Box>
  );
}
function LogTable({ rows, groups }) {
  return (
    <Table
      cols={[
        "Action",
        "Group",
        "Admin",
        "Target ID",
        "Reason",
        "Source",
        "Time",
      ]}
      rows={rows.map((r) => [
        <span className="pill">{pretty(r.action)}</span>,
        groups.get(r.chat_id)?.title || r.chat_id || "Bot-wide",
        r.admin_name || "Yuki",
        r.user_id,
        r.action === "plan_catalog"
          ? "Updated plans and prices"
          : r.action === "premium_locks"
            ? "Updated feature access"
            : r.reason || "—",
        r.source,
        date(r.created_at),
      ])}
    />
  );
}
function Audit({ groups }) {
  const [query, set] = useState({}),
    [page, move] = useState(0);
  function filter(e) {
    const { name, value } = e.target;
    const next = { ...query, [name]: value };
    if (!value) delete next[name];
    set(next);
    move(0);
  }
  const resource = useData(
    "/owner/log?" + new URLSearchParams({ ...query, page }),
    30000,
  );
  return (
    <Box>
      <div className="y-filters">
        <select name="chat_id" aria-label="Group" onChange={filter}>
          <option value="">All groups</option>
          {[...groups.values()].map((g) => (
            <option value={g.chat_id} key={g.chat_id}>
              {g.title}
            </option>
          ))}
        </select>
        <select name="source" aria-label="Source" onChange={filter}>
          <option value="">All sources</option>
          <option value="web">Web</option>
          <option value="bot">Bot</option>
        </select>
        <input
          name="user_id"
          inputMode="numeric"
          placeholder="Target ID"
          onChange={filter}
        />
        <input name="action" placeholder="Action, e.g. ban" onChange={filter} />
      </div>
      <Data resource={resource}>
        {(rows) => (
          <>
            <LogTable groups={groups} rows={rows.slice(0, 25)} />
            <Pager page={page} set={move} next={rows.length > 25} />
          </>
        )}
      </Data>
    </Box>
  );
}
function Broadcast({ d }) {
  const { mutate, notify } = useApp(),
    [body, write] = useState(""),
    [media, attach] = useState(null),
    [target, pick] = useState("groups"),
    [due, time] = useState(""),
    [confirm, ask] = useState(null);
  const reports = useData("/owner/broadcasts", 10000);
  function review() {
    if (!body.trim() && !media?.id)
      return notify("Enter a message or attach media.", true);
    if (due && new Date(due) <= new Date())
      return notify("Choose a future time or clear the schedule.", true);
    ask("send");
  }
  async function save() {
    if (confirm === "send") {
      if (due && new Date(due) <= new Date()) {
        ask(null);
        return notify("Choose a future time.", true);
      }
      if (
        !(await mutate(
          "/broadcasts",
          {
            target,
            body,
            media: media?.id ? media : null,
            due: (due ? new Date(due) : new Date()).toISOString(),
          },
          "POST",
          "Broadcast queued",
        ))
      )
        return;
      write("");
      attach(null);
      time("");
    } else if (!(await mutate("/broadcasts/" + confirm, undefined, "DELETE")))
      return;
    ask(null);
  }
  return (
    <div className="stack">
      <Box title="New announcement">
        <div className="stack">
          <div className="fields">
            <label>
              Audience
              <select value={target} onChange={(e) => pick(e.target.value)}>
                <option value="groups">All connected groups</option>
                <option value="users">All private chats</option>
              </select>
            </label>
            <label>
              Send at · Leave blank for immediate delivery
              <input
                type="datetime-local"
                value={due}
                onChange={(e) => time(e.target.value)}
              />
            </label>
          </div>
          <Composer
            value={body}
            set={write}
            media={media}
            attach={attach}
            fillings={false}
          />
          <button className="primary" onClick={review}>
            <Radio />
            Review broadcast
          </button>
        </div>
      </Box>
      <Box title="Delivery reports">
        <Data resource={reports}>
          {(rows) => (
            <Table
              cols={[
                "Delivery time",
                "Audience",
                "Message",
                "Sent",
                "Failed",
                "Status",
              ]}
              rows={rows.map((r) => [
                date(r.due),
                r.target,
                r.body || r.media?.kind,
                number(r.sent),
                number(r.failed),
                r.complete ? (
                  "Complete"
                ) : new Date(r.due) > new Date() ? (
                  <button className="danger" onClick={() => ask(r.id)}>
                    Cancel scheduled
                  </button>
                ) : (
                  "Sending"
                ),
              ])}
            />
          )}
        </Data>
      </Box>
      {confirm && (
        <Modal
          title={
            confirm === "send"
              ? "Confirm global broadcast"
              : "Cancel scheduled broadcast?"
          }
          close={() => ask(null)}
        >
          <div className="stack">
            {confirm === "send" ? (
              <>
                <b>
                  {target === "groups"
                    ? "All connected groups (" +
                      number(d.groups.filter((g) => g.active).length) +
                      " currently)"
                    : "Everyone who has messaged Yuki privately"}{" "}
                  · {due ? date(due) : "Send now"}
                </b>
                <Preview text={body} media={media} />
                <p>
                  Delivery uses the audience at send time. Sent messages cannot
                  be recalled here.
                </p>
              </>
            ) : (
              <p>This removes the announcement from the delivery queue.</p>
            )}
            <Submit onClick={save}>
              {confirm !== "send"
                ? "Cancel broadcast"
                : due
                  ? "Schedule broadcast"
                  : "Send broadcast"}
            </Submit>
          </div>
        </Modal>
      )}
    </div>
  );
}
function Payments() {
  const [page, move] = useState(0);
  const resource = useData("/owner/payments?page=" + page, 30000);
  const labels = {
    stars: "Telegram Stars",
    razorpay: "Razorpay UPI",
    binance: "Binance Pay",
    nowpayments: "NOWPayments",
  };
  function amount(n, c) {
    return (c === "XTR" ? n : (n / 100).toFixed(2)) + " " + c;
  }
  return (
    <Data resource={resource}>
      {(d) => (
        <div className="stack">
          <Box
            title="Checkout configuration"
            aside={<a href="#plans">Manage plans →</a>}
          >
            <p>
              {d.ready
                ? "Credentials are verified at checkout. Set prices and availability in Plans."
                : "Apply the billing SQL in Supabase to enable checkout. Plans can be edited now."}
            </p>
            {Object.entries(labels).map(([k, name]) => (
              <div className="line" key={k}>
                <div>
                  {name}
                  {!!d.setup_issues?.[k]?.length && (
                    <small className="block break-all">
                      Check Render · {d.setup_issues[k].join(", ")}
                    </small>
                  )}
                </div>
                <Status
                  ok={!!d.configured[k]}
                  yes={k === "stars" ? "Mini App" : "Configured"}
                  no="Setup needed"
                />
              </div>
            ))}
          </Box>
          <Box title="Orders">
            <Table
              cols={[
                "Created",
                "Plan",
                "Provider",
                "Amount",
                "State",
                "User ID",
                "Order ID",
              ]}
              rows={d.orders
                .slice(0, 25)
                .map((o) => [
                  date(o.created_at),
                  o.terms.kind === "donation"
                    ? "Stars donation"
                    : o.terms.name + " · " + o.terms.days + "d",
                  labels[o.provider],
                  amount(o.amount, o.currency),
                  pretty(o.state),
                  o.user_id,
                  o.id,
                ])}
            />
            <Pager page={page} next={d.orders.length > 25} set={move} />
          </Box>
          <Box title="Payment support">
            Filter the audit log by <b>payment_support</b> to view requests
            submitted with /paysupport.
          </Box>
        </div>
      )}
    </Data>
  );
}
function System({ d }) {
  const [open, show] = useState(false),
    { mutate } = useApp();
  return (
    <div className="stack">
      <Box title="Service health">
        {[
          [
            Bot,
            "Telegram polling",
            <Status ok={d.polling} yes="Online" no="Interrupted" />,
          ],
          [Database, "Supabase", <Status ok yes="Connected" />],
          [Sparkles, "Gemini", d.ai ? "Key configured" : "Disabled"],
          [Clock3, "Process uptime", uptime(d.uptime)],
        ].map(([Icon, name, v]) => (
          <div key={name} className="line">
            <div className="flex items-center gap-3">
              <Icon />
              {name}
            </div>
            {v}
          </div>
        ))}
      </Box>
      <Box title="Owner security">
        <p>Revoke your other web sessions. This browser will stay signed in.</p>
        <div className="flex flex-wrap gap-3">
          <button onClick={() => show(true)}>
            <KeyRound />
            Sign out other sessions
          </button>
          <a href="/api/docs" className="btn">
            <Shield />
            API documentation
          </a>
        </div>
      </Box>
      <Box title="Recent application errors" aside={<small>Latest 100</small>}>
        <Table
          cols={["Time", "Details"]}
          rows={d.errors.map((e) => [date(e.created_at), e.detail])}
        />
      </Box>
      {open && (
        <Modal title="Sign out other owner sessions?" close={() => show(false)}>
          <p>You will need to log in again on your other devices.</p>
          <Submit
            onClick={async () => {
              if (await mutate("/sign-out-others", {})) show(false);
            }}
          >
            Confirm sign out
          </Submit>
        </Modal>
      )}
    </div>
  );
}
