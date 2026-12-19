import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ShieldCheck,
  Crown,
  Snowflake,
  LayoutDashboard,
  UsersRound,
  ScrollText,
  Shield,
  MessagesSquare,
  BookMarked,
  Scale,
  Trophy,
  Radio,
  Settings2,
  Globe2,
  LogOut,
  Menu,
  RefreshCw,
  ChevronDown,
  X,
  Check,
  Send,
  LockKeyhole,
} from "lucide-react";
import { api, Context } from "./api";
import Dashboard from "./pages/Dashboard";
import { Members, Log } from "./pages/People";
import Settings from "./pages/Settings";
import Engagement from "./pages/Engagement";
import { Broadcast } from "./pages/Operations";
import "./style.css";
const nav = [
  ["Overview", LayoutDashboard, Dashboard],
  ["Members", UsersRound, Members],
  ["Moderation log", ScrollText, Log],
  ["Anti-spam", Shield, Settings],
  ["Welcome & rules", MessagesSquare, Settings],
  ["Notes & filters", BookMarked, Settings],
  ["Warnings & bans", Scale, Settings],
  ["Engagement", Trophy, Engagement],
  ["Broadcast", Radio, Broadcast],
  ["Settings", Settings2, Settings],
];
const ownerRoute = location.pathname === "/owner";
const Owner = React.lazy(() => import("./pages/Owner"));
if (ownerRoute) document.title = "Yuki · Super Admin";
function Brand() {
  if (ownerRoute)
    return (
      <div className="brand">
        <Snowflake />
        Yuki
      </div>
    );
  return (
    <div className="brand">
      <ShieldCheck />
      Aegis
    </div>
  );
}
function Login() {
  const ref = useRef(),
    [error, set] = useState("");
  useEffect(() => {
    window.telegramLogin = async (user) => {
      try {
        await api("/auth/login", user);
        location.reload();
      } catch (e) {
        set(e.message);
      }
    };
    api("/auth/bot")
      .then(({ username }) => {
        const el = document.createElement("script");
        el.async = true;
        el.src = "https://telegram.org/js/telegram-widget.js?22";
        Object.assign(el.dataset, {
          telegramLogin: username,
          size: "large",
          radius: "9",
          onauth: "telegramLogin(user)",
        });
        el.onerror = () =>
          set(
            "Telegram Login could not load. Check your connection and reload.",
          );
        ref.current?.append(el);
      })
      .catch((e) => set(e.message));
  }, []);
  return (
    <div className="login">
      <section>
        <Brand />
        <div className="orbit">
          <Send />
        </div>
        <h1>{ownerRoute ? "Super Admin" : "Community console"}</h1>
        <p>
          {ownerRoute
            ? "Sign in with Yuki’s owner Telegram account."
            : "Sign in with the Telegram account you use to manage your groups."}
        </p>
        <div ref={ref} className="min-h-12" />
        {error && <div className="error">{error}</div>}
        <small className="flex justify-center gap-2 mt-8">
          <LockKeyhole />
          {ownerRoute ? "Bot owner only" : "Administrator access only"}
        </small>
      </section>
    </div>
  );
}
function App() {
  const [me, setMe] = useState(),
    [id, select] = useState(""),
    [page, go] = useState(0),
    [revision, rev] = useState(0),
    [toast, setToast] = useState(),
    [open, show] = useState(false),
    [failure, fail] = useState("");
  const timer = useRef();
  useEffect(() => {
    api("/me")
      .then((m) => {
        const query = new URLSearchParams(location.search);
        if (
          m.owner &&
          !ownerRoute &&
          !query.has("group") &&
          query.get("console") !== "groups"
        ) {
          location.replace("/owner");
          return;
        }
        setMe(m);
        if (ownerRoute) return;
        if (m.groups.some((g) => String(g.chat_id) === query.get("group"))) {
          select(query.get("group"));
          if (query.get("page") === "settings") go(9);
          return;
        }
        if (m.groups.length === 1) select(String(m.groups[0].chat_id));
      })
      .catch((e) =>
        e.message.includes("Log in") ? setMe(null) : fail(e.message),
      );
    window.addEventListener("logout", () => setMe(null));
  }, []);
  if (failure)
    return (
      <div className="login">
        <section>
          {failure}
          <button onClick={() => location.reload()}>Retry</button>
        </section>
      </div>
    );
  if (me === undefined)
    return (
      <div className="login animate-pulse">
        <Brand />
      </div>
    );
  if (!me) return <Login />;
  const group = me.groups.find((x) => String(x.chat_id) === id),
    base = ownerRoute ? "/owner" : "/groups/" + id;
  const [title, , View] = nav[page],
    refresh = () => rev((x) => x + 1);
  function notify(message, error = false) {
    setToast({ message, error });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToast(null), 3700);
  }
  async function mutate(path, data, method = "POST", msg = "Changes saved") {
    try {
      const result = await api(
        ownerRoute && path.startsWith("/groups/") ? path : base + path,
        data,
        method,
      );
      refresh();
      notify(result?.message || msg);
      return true;
    } catch (e) {
      notify(e.message, true);
      return false;
    }
  }
  const context = {
    me,
    group,
    id,
    base,
    revision,
    mutate,
    notify,
    refresh,
    page,
    readonly: group?.role === "moderator",
  };
  function navigate(i) {
    if (!id && i > 0 && me.groups.length) select(String(me.groups[0].chat_id));
    go(i);
    show(false);
    window.scrollTo(0, 0);
  }
  return (
    <Context.Provider value={context}>
      {ownerRoute ? (
        me.owner ? (
          <React.Suspense
            fallback={
              <div className="login">
                <Brand />
              </div>
            }
          >
            <Owner />
          </React.Suspense>
        ) : (
          <div className="login">
            <section>
              <Brand />
              <h1>Owner access required</h1>
              <p>
                Signed in as {me.name}. Only Yuki’s bot owner can access this
                dashboard.
              </p>
              <a className="btn" href="/">
                Group console
              </a>{" "}
              <button
                onClick={() =>
                  api("/auth/logout", {})
                    .then(() => setMe(null))
                    .catch((e) => notify(e.message, true))
                }
              >
                Switch account
              </button>
            </section>
          </div>
        )
      ) : (
        <div className="shell">
          {open && (
            <div className="veil lg:hidden" onClick={() => show(false)} />
          )}
          <aside className={open ? "shown" : ""}>
            <div className="flex items-center justify-between">
              <Brand />
              <button className="lg:hidden" onClick={() => show(false)}>
                <X />
              </button>
            </div>
            <div className="workspace">
              <span className="avatar">{group?.title[0] || <Globe2 />}</span>
              <div className="truncate">{group?.title || "All groups"}</div>
              <ChevronDown />
              <select
                aria-label="Select group"
                value={id}
                onChange={(e) => {
                  select(e.target.value);
                  if (!e.target.value) go(0);
                  show(false);
                }}
              >
                <option value="">All groups</option>
                {me.groups.map((g) => (
                  <option key={g.chat_id} value={g.chat_id}>
                    {g.title}
                  </option>
                ))}
              </select>
            </div>
            <nav>
              {nav.map(([name, Icon], i) => (
                <React.Fragment key={name}>
                  {[0, 3, 7, 9].includes(i) && (
                    <small>
                      {
                        {
                          0: "Workspace",
                          3: "Moderation",
                          7: "Community",
                          9: "System",
                        }[i]
                      }
                    </small>
                  )}
                  <button
                    onClick={() => navigate(i)}
                    className={page === i ? "selected" : ""}
                  >
                    <Icon />
                    {name}
                  </button>
                </React.Fragment>
              ))}
              {me.owner && (
                <button onClick={() => location.assign("/owner")}>
                  <Crown />
                  Super Admin
                </button>
              )}
            </nav>
            <div className="profile">
              <span className="avatar">{me.name[0]}</span>
              <div className="flex-1 truncate">
                {me.name}
                <small className="block capitalize">
                  {me.owner ? "Owner" : group?.role || "Administrator"}
                </small>
              </div>
              <button
                aria-label="Sign out"
                onClick={async () => {
                  await api("/auth/logout", {});
                  setMe(null);
                }}
              >
                <LogOut />
              </button>
            </div>
          </aside>
          <main>
            <header>
              <button
                aria-label="Menu"
                className="lg:hidden"
                onClick={() => show(true)}
              >
                <Menu />
              </button>
              <span className="truncate">{group?.title || "All groups"}</span>
              <span className="opacity-40">/</span>
              {title}
              <span className="flex-1" />
              <button aria-label="Refresh" onClick={refresh}>
                <RefreshCw />
              </button>
            </header>
            <article key={page + id}>
              <div className="heading">
                <div>
                  <h1>{title}</h1>
                  <p>
                    {
                      [
                        "Community activity and moderation at a glance.",
                        "Search members and review their activity.",
                        "Review actions taken by admins and automations.",
                        "Control what reaches your group.",
                        "Design the first steps for new members.",
                        "Manage saved messages and automatic replies.",
                        "Set escalation rules and review restrictions.",
                        "Manage rewards, posts and campaigns.",
                        "Send an announcement and track delivery.",
                        "Configure group preferences and permissions.",
                      ][page]
                    }
                  </p>
                </div>
                {page === 0 && (
                  <span className="live">
                    <i />
                    Live overview
                  </span>
                )}
              </div>
              {!me.groups.length ? (
                <div className="box">
                  Add the bot as an administrator in a Telegram group, then
                  reload.
                </div>
              ) : (
                <View />
              )}
            </article>
          </main>
        </div>
      )}
      {toast && (
        <div role="status" className={"toast " + (toast.error ? "error" : "")}>
          <Check />
          {toast.message}
        </div>
      )}
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")).render(<App />);
