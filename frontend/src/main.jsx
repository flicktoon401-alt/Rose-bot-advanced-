import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  UserRound,
  Heart,
  CircleAlert,
  LayoutGrid,
  Crown,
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
  ChevronRight,
  X,
  Check,
  Send,
  LockKeyhole,
} from "lucide-react";
import { api, Context, useData } from "./api";
import Dashboard from "./pages/Dashboard";
import { Members, Log } from "./pages/People";
import Settings from "./pages/Settings";
import Engagement from "./pages/Engagement";
import { Broadcast } from "./pages/Operations";
import "./style.css";
import "./community.css";
import { mini, openSession, webApp } from "./telegram";
import { Modal } from "./components/common";
import Personal from "./pages/Personal";
import { Board, Pro, PublicBoard } from "./pages/Pro";
import "./pro.css";
import "./finish.css";
import "./store.css";
import TelegramLogin from "./components/TelegramLogin";
import { Store } from "./pages/Store";
import { Data } from "./components/common";
import { Paywall } from "./components/Paywall";
const proRoute = location.pathname === "/pro",
  boardRoute = location.pathname === "/leaderboard";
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
if (proRoute) document.title = "Yuki Pro · Plans";
if (ownerRoute) document.title = "Yuki · Super Admin";
function Brand() {
  return (
    <div className="brand">
      <span className="frost">❄️</span>
      Yuki
    </div>
  );
}
function Login() {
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
            : "View your activity and manage your Telegram communities."}
        </p>
        <TelegramLogin />
        <small className="flex justify-center gap-2 mt-8">
          <LockKeyhole />
          {ownerRoute ? "Bot owner only" : "Sign in securely with Telegram"}
        </small>
      </section>
    </div>
  );
}
function GuestStore() {
  const [login, show] = useState(false);
  return (
    <div className="community shop-public">
      <div className="shop-wrap">
        <div className="shop-top">
          <Brand />
          <button className="link" onClick={() => show(true)}>
            Sign in <ChevronRight />
          </button>
          {login && (
            <Modal title="Sign in to Yuki Pro" close={() => show(false)}>
              <p>Use the Telegram account that should receive access.</p>
              <TelegramLogin />
            </Modal>
          )}
        </div>
        <Data resource={useData("/store", 60000)}>
          {(data) => <Store data={data} guest />}
        </Data>
        <footer>
          <LockKeyhole /> Orders are linked to your Telegram account.
        </footer>
      </div>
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
    [pending, pickGroup] = useState(null),
    [failure, fail] = useState("");
  const timer = useRef();
  useEffect(() => {
    if (!mini || (!failure && me === undefined)) return;
    const splash = document.getElementById("launch");
    const delay = window.matchMedia("(prefers-reduced-motion:reduce)").matches
      ? 0
      : Math.max(0, 1150 - performance.now());
    const id = setTimeout(() => {
      splash?.classList.add("launched");
      setTimeout(() => splash?.remove(), 350);
    }, delay);
    return () => clearTimeout(id);
  }, [me, failure]);
  useEffect(() => {
    openSession()
      .then((m) => {
        const query = new URLSearchParams(location.search);
        if (
          m.owner &&
          !ownerRoute &&
          !mini &&
          !proRoute &&
          !query.has("group") &&
          query.get("console") !== "groups"
        ) {
          location.replace("/owner");
          return;
        }
        setMe(m);
        if (ownerRoute) return;
        if (proRoute) {
          go(12);
          return;
        }
        if (query.get("page") === "donate" || query.get("page") === "premium") {
          go(query.get("page") === "donate" ? 13 : 12);
          return;
        }
        if (!m.groups.length) {
          go(10);
          return;
        }
        if (m.groups.some((g) => String(g.chat_id) === query.get("group"))) {
          select(query.get("group"));
          if (query.get("page") === "settings") go(9);
          return;
        }
        if (m.groups.length === 1) select(String(m.groups[0].chat_id));
      })
      .catch((e) =>
        !mini && e.message.includes("Log in") ? setMe(null) : fail(e.message),
      );
    const logout = () => {
      setMe(null);
      if (mini)
        fail(
          "Your session ended. Close this window and reopen Yuki in Telegram.",
        );
    };
    window.addEventListener("logout", logout);
    return () => window.removeEventListener("logout", logout);
  }, []);
  useEffect(() => {
    if (!me || !mini || !webApp()?.isVersionAtLeast("6.1")) return;
    const back = webApp().BackButton;
    const handle = () => {
      const close = document.querySelector(
        '[role="dialog"] button[aria-label="Close"]',
      );
      if (close) close.click();
      else if (open) show(false);
      else {
        go(me.groups.length ? 0 : 10);
        window.scrollTo(0, 0);
      }
    };
    if (pending !== null || open || page !== (me.groups.length ? 0 : 10))
      back.show();
    else back.hide();
    back.onClick(handle);
    return () => back.offClick(handle);
  }, [me, page, open, pending]);
  if (failure)
    return (
      <div className="login">
        <section>
          <Brand />
          <p>{failure}</p>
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
  if (!me) return proRoute ? <GuestStore /> : <Login />;
  const group = me.groups.find((x) => String(x.chat_id) === id),
    base = ownerRoute ? "/owner" : "/groups/" + id;
  const [title, , View] =
      page === 13
        ? ["Donate", Heart, Board]
        : page === 10
          ? ["My activity", UserRound, Personal]
          : page === 11
            ? ["Leaderboard", Trophy, Board]
            : page === 12
              ? ["Yuki Pro", Crown, Pro]
              : nav[page],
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
    navigate,
    async checkAccess() {
      try {
        const user = await api("/me");
        setMe(user);
        if (!user.groups.length)
          return notify(
            "No admin groups yet. Check that Yuki is an administrator.",
          );
        select(user.groups.length === 1 ? String(user.groups[0].chat_id) : "");
        go(0);
      } catch (e) {
        notify(e.message, true);
      }
    },
  };
  function navigate(i) {
    if (!id && i > 0 && i < 10 && me.groups.length > 1) {
      pickGroup(i);
      show(false);
      return;
    }
    if (!id && i > 0 && i < 10 && me.groups.length)
      select(String(me.groups[0].chat_id));
    if (mini && webApp()?.isVersionAtLeast("6.1"))
      webApp().HapticFeedback.selectionChanged();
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
        <div className="shell community">
          {pending !== null && (
            <Modal title="Choose a group" close={() => pickGroup(null)}>
              <div className="stack">
                {me.groups.map((g) => (
                  <button
                    className="justify-start"
                    key={g.chat_id}
                    onClick={() => {
                      select(String(g.chat_id));
                      go(pending);
                      pickGroup(null);
                      window.scrollTo(0, 0);
                    }}
                  >
                    <span className="avatar">{g.title[0]}</span>
                    <span className="truncate">{g.title}</span>
                  </button>
                ))}
              </div>
            </Modal>
          )}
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
            {!!me.groups.length && (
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
            )}
            <nav>
              {!!me.groups.length &&
                nav.map(([name, Icon], i) => (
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
              <small>Community</small>
              <button
                className={page === 11 ? "selected" : ""}
                onClick={() => navigate(11)}
              >
                <Trophy />
                Leaderboard
              </button>
              <button
                className={page === 12 ? "selected" : ""}
                onClick={() => navigate(12)}
              >
                <Crown />
                Yuki Pro
              </button>

              <small>Account</small>
              <button
                className={page === 10 ? "selected" : ""}
                onClick={() => navigate(10)}
              >
                <UserRound />
                My activity
              </button>
              {me.owner && (
                <button
                  onClick={() =>
                    mini
                      ? webApp().openLink(location.origin + "/owner")
                      : location.assign("/owner")
                  }
                >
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
                  {me.owner
                    ? "Owner"
                    : group?.role ||
                      (me.groups.length ? "Administrator" : "Member")}
                </small>
              </div>
              <button
                aria-label="Sign out"
                onClick={async () => {
                  try {
                    await api("/auth/logout", {});
                    if (mini) {
                      fail("Signed out. Reopen Yuki to continue.");
                      webApp().close();
                    }
                    setMe(null);
                  } catch (e) {
                    notify(e.message, true);
                  }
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
              <div className="top-group">
                <span className="frost lg:hidden">❄️</span>
                {page >= 10 ? (
                  "Yuki"
                ) : (
                  <>
                    <b className="truncate">{group?.title || "All groups"}</b>
                    <ChevronDown />
                    <select
                      aria-label="Switch group"
                      value={id}
                      onChange={(e) => {
                        select(e.target.value);
                        if (!e.target.value) go(0);
                      }}
                    >
                      <option value="">All groups</option>
                      {me.groups.map((g) => (
                        <option key={g.chat_id} value={g.chat_id}>
                          {g.title}
                        </option>
                      ))}
                    </select>
                  </>
                )}
              </div>
              <div className="hidden lg:block text-slate-400">/</div>
              <div className="hidden lg:block">{title}</div>
              <span className="flex-1" />
              {page !== 12 && (
                <button
                  className="pro-link"
                  aria-label="Open Yuki Pro"
                  onClick={() => navigate(12)}
                >
                  <Crown />
                  Plans
                </button>
              )}
              <button aria-label="Refresh" onClick={refresh}>
                <RefreshCw />
              </button>
              <button
                className="avatar me-button"
                aria-label="My profile"
                onClick={() => navigate(10)}
              >
                {me.name[0]}
              </button>
            </header>
            <article
              className={page === 12 ? "pass-page" : undefined}
              key={page + id}
            >
              {page !== 0 && page < 10 && (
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
                </div>
              )}
              <Access>
                <Paywall feature={{ 0: "dashboard", 8: "broadcast" }[page]}>
                  <View donations={page === 13} />
                </Paywall>
              </Access>
            </article>
          </main>
          {
            <div className="mobile-tabs lg:hidden">
              {(me.groups.length
                ? [
                    [0, "Home", LayoutDashboard],
                    [1, "Members", UsersRound],
                    [3, "Protect", Shield],
                    [11, "Ranks", Trophy],
                    [-1, "More", LayoutGrid],
                  ]
                : [
                    [10, "My activity", UserRound],
                    [11, "Ranks", Trophy],
                    [13, "Donate", Heart],
                    [12, "Pro", Crown],
                    [-1, "More", LayoutGrid],
                  ]
              ).map(([i, name, Icon]) => (
                <button
                  key={i}
                  className={
                    (i === 11 && page === 13 && me.groups.length > 0) ||
                    i === page ||
                    (i < 0 &&
                      !(
                        me.groups.length ? [0, 1, 3, 11, 13] : [10, 11, 12, 13]
                      ).includes(page))
                      ? "current"
                      : ""
                  }
                  onClick={() => (i < 0 ? show(true) : navigate(i))}
                >
                  <span>
                    <Icon />
                  </span>
                  {name}
                </button>
              ))}
            </div>
          }
        </div>
      )}
      {toast && (
        <div role="status" className={"toast " + (toast.error ? "error" : "")}>
          {toast.error ? <CircleAlert /> : <Check />}
          {toast.message}
        </div>
      )}
    </Context.Provider>
  );
}
function Access({ children }) {
  const context = React.useContext(Context);
  const access = useData("/access", 60000).data;
  return (
    <Context.Provider
      value={{
        ...context,
        locked: access?.locked || {},
        fields: access?.fields || {},
      }}
    >
      {children}
    </Context.Provider>
  );
}
createRoot(document.getElementById("root")).render(
  boardRoute ? <PublicBoard /> : <App />,
);
