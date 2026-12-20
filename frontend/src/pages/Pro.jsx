import { Store, price } from "./Store";
import React, { useState, useEffect } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  Trophy,
  Heart,
  Crown,
  Activity,
  ReceiptText,
  Send,
  Download,
  Star,
  Clock3,
  Copy,
  Share2,
  Check,
  Flame,
} from "lucide-react";
import {
  api,
  request,
  useApp,
  useData,
  date,
  number,
  download,
  pretty,
} from "../api";
import { Box, Data, Empty, Modal } from "../components/common";
import { Trend } from "../charts/Trends";
import { mini, webApp } from "../telegram";

export function PublicBoard() {
  return (
    <div className="community">
      <div className="public-ranks">
        <div className="brand mb-6">
          <span className="frost">❄️</span>
          Yuki
        </div>
        <Board standalone />
      </div>
    </div>
  );
}
export function Board({ standalone = false, donations = false }) {
  const { navigate } = useApp();
  const [support, toggle] = useState(donations || location.hash === "#donors"),
    [period, choose] = useState("all"),
    [copied, set] = useState(false);
  const donors = standalone ? support : donations;
  const resource = useData(
    (donors ? "/donations" : "/leaderboard") + "?window=" + period,
    30000,
  );
  function select(on) {
    if (standalone) {
      toggle(on);
      history.replaceState(null, "", on ? "#donors" : "#xp");
    } else navigate(on ? 13 : 11);
  }
  async function share() {
    const url = location.origin + "/leaderboard" + (donors ? "#donors" : "#xp");
    try {
      if (mini && webApp().isVersionAtLeast("6.1"))
        webApp().openTelegramLink(
          "https://t.me/share/url?url=" + encodeURIComponent(url),
        );
      else if (navigator.share)
        await navigator.share({ url, title: "Yuki leaderboard" });
      else {
        await navigator.clipboard.writeText(url);
        set(true);
      }
    } catch (e) {
      if (e.name !== "AbortError") window.prompt("Copy leaderboard URL", url);
    }
  }
  return (
    <div className="stack board-page">
      <div className="pro-title">
        <h1>Leaderboard</h1>
        <button onClick={share}>
          <Share2 />
          {copied ? "Copied" : "Share"}
        </button>
      </div>
      <div className="board-switch">
        <button aria-pressed={!donors} onClick={() => select(false)}>
          <Trophy />
          Member XP
        </button>
        <button aria-pressed={donors} onClick={() => select(true)}>
          <Heart />
          Top donors
        </button>
      </div>
      {donors && <Donate ready={resource.data?.ready} />}
      <Box className="rank-box">
        <div className="pro-title">
          <h2>{donors ? "Top supporters" : "Top 50 by XP"}</h2>
          <div className="period">
            {[
              ["week", "7 days"],
              ["all", "All time"],
            ].map(([k, v]) => (
              <button
                key={k}
                aria-pressed={period === k}
                onClick={() => choose(k)}
              >
                {v}
              </button>
            ))}
          </div>
        </div>
        {!standalone && <Identity />}
        <Data resource={resource}>
          {(d) => {
            const list = donors ? d.leaders : d;
            return list.length ? (
              <ol>
                {list.map((r, i) => (
                  <li key={r.alias}>
                    <span className="pos">{i < 3 ? <Trophy /> : i + 1}</span>
                    <div className="min-w-0 flex-1">
                      <b>{r.alias}</b>
                      <small className="block">
                        {donors
                          ? number(r.donations) +
                            (r.donations === 1 ? " donation" : " donations")
                          : number(r.messages) + " messages"}
                      </small>
                    </div>
                    <strong>
                      {donors ? (
                        <>
                          <span className="mini-star">★</span> {number(r.stars)}
                        </>
                      ) : (
                        number(r.xp) + " XP"
                      )}
                    </strong>
                  </li>
                ))}
              </ol>
            ) : (
              <Empty
                text={
                  donors
                    ? "No donations in this period yet."
                    : "No activity recorded yet."
                }
              />
            );
          }}
        </Data>
        <small className="block mt-4">
          {donors
            ? "Only verified donations count. Refunds are deducted."
            : "Combined activity across Yuki groups."}{" "}
          Rankings use aliases and refresh every 30 seconds.
        </small>
      </Box>
    </div>
  );
}
function Donate({ ready }) {
  const { notify, refresh } = useApp();
  const [amount, set] = useState("50"),
    [order, view] = useState(null),
    [busy, wait] = useState(false);
  const bot = useData(mini ? null : "/auth/bot");
  const valid = /^\d{1,5}$/.test(amount) && +amount > 0 && +amount <= 10000;
  async function donate() {
    wait(true);
    try {
      const invoice = await api("/donations", { amount: +amount });
      view(invoice);
      refresh();
    } catch (e) {
      notify(e.message, true);
    } finally {
      wait(false);
    }
  }
  return (
    <Box className="support-card">
      <div className="star-scene" aria-hidden="true">
        <div>★</div>
        <span>✦</span>
        <i>✦</i>
      </div>
      <h2>Support Yuki</h2>
      <p>Help keep Yuki running with a one-time gift of Telegram Stars.</p>
      {mini ? (
        <>
          <div className="gift-options">
            {[10, 50, 100, 500].map((n) => (
              <button
                key={n}
                aria-pressed={+amount === n}
                onClick={() => set(String(n))}
              >
                <span>★</span>
                {n}
              </button>
            ))}
          </div>
          <label className="custom-stars">
            <span>Custom amount</span>
            <input
              aria-label="Custom amount"
              inputMode="numeric"
              value={amount}
              maxLength={5}
              onChange={(e) => set(e.target.value)}
            />
            <b>Stars</b>
          </label>
          {!valid && <small>Use a whole number from 1 to 10,000.</small>}
          <button
            className="gift-cta"
            disabled={!ready || busy || !valid}
            onClick={donate}
          >
            <Heart />
            {busy
              ? "Preparing invoice…"
              : valid
                ? "Donate " + number(+amount) + " Stars"
                : "Donate Stars"}
          </button>
        </>
      ) : (
        <Data resource={bot}>
          {(b) => (
            <a
              className="btn gift-cta"
              href={"https://t.me/" + b.username + "?start=donate"}
            >
              <Send />
              Donate in Telegram
            </a>
          )}
        </Data>
      )}
      {ready === false && (
        <p role="alert">Donations are paused while billing is being set up.</p>
      )}
      <small>
        Public rankings show your alias and total Stars. Donations don’t unlock
        Pro.
      </small>
      {order && (
        <Checkout
          order={order}
          close={() => {
            view(null);
            refresh();
          }}
        />
      )}
    </Box>
  );
}
function Identity() {
  const resource = useData("/pro");
  return resource.data?.alias ? (
    <div className="my-rank">
      <Star />
      Your alias · {resource.data.alias}
    </div>
  ) : null;
}
const names = {
  stars: "Telegram Stars",
  razorpay: "UPI QR · Razorpay",
  binance: "Binance Pay",
  nowpayments: "Crypto · NOWPayments",
};
function UpiPayment({ src }) {
  const [large, expand] = useState(false);
  const [failed, fail] = useState(false);
  const [retry, reload] = useState(0);
  return failed ? (
    <div role="alert">
      <p>
        Couldn’t load the payment QR. Retry this order before starting a new
        one.
      </p>
      <button
        onClick={() => {
          fail(false);
          reload((n) => n + 1);
        }}
      >
        Reload QR
      </button>
    </div>
  ) : (
    <>
      <button
        type="button"
        aria-pressed={large}
        className={"upi-image" + (large ? " expanded" : "")}
        onClick={() => expand(!large)}
      >
        <img
          key={retry}
          alt="Single-use UPI QR code"
          src={src}
          onError={() => fail(true)}
        />
        <small>{large ? "Reduce QR size" : "Enlarge QR"}</small>
      </button>
      <p>
        Scan with a UPI app, or take a screenshot and select it from your UPI
        app’s gallery. Check the amount before paying.
      </p>
    </>
  );
}
function Checkout({ order, close }) {
  const { notify, refresh } = useApp();
  const [current, update] = useState(order),
    [error, setError] = useState("");
  const { provider, state, checkout: c } = current;
  const complete = state === "paid";
  useEffect(() => {
    let cancelled = false,
      running = false,
      finished = false,
      timer;
    async function poll() {
      if (cancelled || finished || running || document.hidden) return;
      clearTimeout(timer);
      running = true;
      try {
        const next = await api("/pro/orders/" + order.id);
        if (cancelled) return;
        update(next);
        setError("");
        if (next.state !== "pending") {
          finished = true;
          refresh();
          return;
        }
      } catch (e) {
        if (!cancelled) setError(e.message);
      } finally {
        running = false;
      }
      if (!cancelled)
        timer = setTimeout(poll, provider === "stars" ? 3000 : 10000);
    }
    poll();
    document.addEventListener("visibilitychange", poll);
    window.addEventListener("focus", poll);
    return () => {
      cancelled = true;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", poll);
      window.removeEventListener("focus", poll);
    };
  }, [order.id]);
  return (
    <Modal title={names[provider]} close={close}>
      <div className="stack checkout">
        <b>
          {order.terms.name} ·{" "}
          {order.terms.days > 0 && duration(order.terms.days) + " · "}
          {c.usdt ? c.usdt + " USDT" : price(order.amount, order.currency)}
        </b>
        {state === "pending" ? (
          <>
            {c.invoice && (
              <button
                className="primary"
                onClick={() => {
                  if (!webApp()?.isVersionAtLeast("6.1"))
                    return notify(
                      "Update Telegram to open this invoice.",
                      true,
                    );
                  try {
                    webApp().openInvoice(c.invoice, (result) => {
                      if (result === "cancelled") notify("Payment cancelled");
                      if (result === "failed") notify("Payment failed.", true);
                    });
                  } catch {
                    notify("Could not open the invoice. Reopen Yuki.", true);
                  }
                }}
              >
                Pay with Stars <Star />
              </button>
            )}
            {c.image && <UpiPayment src={c.image} />}
            {c.pay_id && (
              <>
                <strong>Binance Pay ID · {c.pay_id}</strong>
                <button
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(c.pay_id);
                      notify("Pay ID copied");
                    } catch {
                      notify("Select the Pay ID to copy it.", true);
                    }
                  }}
                >
                  <Copy />
                  Copy Pay ID
                </button>
                <strong>Send exactly {c.usdt} USDT</strong>
                <button
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(c.usdt);
                      notify("Exact amount copied");
                    } catch {
                      notify("Select the amount to copy it.", true);
                    }
                  }}
                >
                  <Copy />
                  Copy exact amount
                </button>
                <small>
                  Use Binance Pay transfer to this Pay ID. A discount smaller
                  than one cent identifies your payment. Do not round the amount
                  or send an on-chain transfer.
                </small>
              </>
            )}
            {c.address && (
              <>
                <QRCodeSVG value={c.address} size={206} marginSize={3} />
                <strong>
                  Send exactly {c.amount} {c.coin.toUpperCase()}
                </strong>
                <small>
                  Verify the network first. This QR contains only the deposit
                  address. Network fees are extra.
                </small>
                <code>{c.address}</code>
                <button
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(c.address);
                      notify("Address copied");
                    } catch {
                      notify("Select the address to copy it.", true);
                    }
                  }}
                >
                  <Copy />
                  Copy address
                </button>
                {c.memo && <b>Required memo · {c.memo}</b>}
              </>
            )}
            <small>
              Pay before {date(order.expires_at)}. Return here for automatic
              confirmation. If you already paid, do not pay twice.
            </small>
            <span className="pill">
              <Clock3 />
              Awaiting confirmation
            </span>
          </>
        ) : complete ? (
          <div className="my-rank">
            <Check />
            {order.terms.kind === "donation"
              ? "Donation verified · Thank you!"
              : "Payment verified · Premium active"}
          </div>
        ) : (
          <p>
            {pretty(state)}. If payment is in progress, check your history
            before creating another order.
          </p>
        )}
        {error && <small className="error">{error}</small>}
        <small>Order ID · {current.id}</small>
      </div>
    </Modal>
  );
}
function duration(n) {
  return n + " day" + (n === 1 ? "" : "s");
}
function Reports({ terms }) {
  const active = !!terms;
  const days = terms?.history_days || 7;
  const { me, notify } = useApp();
  const [scope, select] = useState("");
  const path = scope
    ? "/groups/" + scope + "/pro"
    : "/pro/activity?days=" + days;
  const report = useData(path);
  const [metric, choose] = useState("messages");
  return (
    <Box
      title={active ? "Pro reports" : "Weekly activity"}
      aside={<small>{duration(days)} · UTC</small>}
    >
      {terms?.groups && me.groups.length > 0 && (
        <select
          className="mb-4"
          value={scope}
          aria-label="Report scope"
          onChange={(e) => {
            select(e.target.value);
            choose("messages");
          }}
        >
          <option value="">My activity</option>
          {me.groups.map((g) => (
            <option value={g.chat_id} key={g.chat_id}>
              {g.title}
            </option>
          ))}
        </select>
      )}
      <Data resource={report}>
        {(result) => {
          const rows = scope ? result.series : result;
          const total = (k) => rows.reduce((n, r) => n + r[k], 0);
          const peak = result.hours?.indexOf(Math.max(...(result.hours || [])));
          const keys = Object.keys(rows[0] || {}).filter((k) => k !== "day");
          let streak = 0;
          for (const r of [...rows].reverse()) {
            if (!r.messages) break;
            streak++;
          }
          return (
            <div className="stack">
              <div className="pro-totals">
                <div>
                  <small>Messages</small>
                  <b>{number(total("messages"))}</b>
                </div>
                <div>
                  <small>{scope ? "Net growth" : "XP earned"}</small>
                  <b>
                    {number(
                      scope ? total("joins") - total("leaves") : total("xp"),
                    )}
                  </b>
                </div>
                <div>
                  <small>{scope ? "Busiest hour" : "Day streak"}</small>
                  <b>
                    {scope ? (
                      result.hours[peak] ? (
                        String(peak).padStart(2, "0") + ":00"
                      ) : (
                        "—"
                      )
                    ) : (
                      <>
                        <Flame />
                        {streak}
                      </>
                    )}
                  </b>
                </div>
              </div>
              <Trend
                data={rows}
                title={pretty(metric)}
                field={metric}
                color="#386fde"
                aside={
                  <select
                    aria-label="Chart metric"
                    className="pro-select"
                    value={metric}
                    onChange={(e) => choose(e.target.value)}
                  >
                    {keys.map((k) => (
                      <option value={k} key={k}>
                        {pretty(k)}
                      </option>
                    ))}
                  </select>
                }
              />
              {terms?.csv && (
                <button
                  onClick={async () => {
                    try {
                      download(
                        "yuki-report.csv",
                        await (
                          await request(
                            path + (scope ? "?" : "&") + "export=true",
                          )
                        ).blob(),
                      );
                    } catch (e) {
                      notify(e.message, true);
                    }
                  }}
                >
                  <Download />
                  Export {days}-day CSV
                </button>
              )}
            </div>
          );
        }}
      </Data>
    </Box>
  );
}
function Plan({ data }) {
  const [order, view] = useState(null),
    [tab, setTab] = useState("plan");
  const { refresh } = useApp();
  return (
    <div className="stack pro-content">
      <div className="pass-nav" role="group" aria-label="Premium">
        {[
          [Crown, "plan", "Plan"],
          [Activity, "activity", "Activity"],
          [ReceiptText, "payments", "Payments"],
        ].map(([Icon, key, label]) => (
          <button
            key={key}
            aria-pressed={tab === key}
            onClick={() => setTab(key)}
          >
            <Icon />
            {label}
          </button>
        ))}
      </div>
      {tab === "plan" && <Store data={data} onOrder={view} />}
      {tab === "activity" && (
        <Reports key={data.terms?.id || "free"} terms={data.terms} />
      )}
      {tab === "payments" && (
        <>
          {data.orders.length === 0 && (
            <Box>
              <Empty text="No payments or donations yet." />
            </Box>
          )}
          {data.orders.length > 0 && (
            <Box title="Payments & donations">
              {data.orders.map((r) => (
                <div className="order-row" key={r.id}>
                  <div>
                    <b>
                      {r.terms.name}{" "}
                      {r.terms.days > 0 && " · " + duration(r.terms.days)}
                      <br />
                      {price(r.amount, r.currency)} · {names[r.provider]}
                    </b>
                    <small>{date(r.created_at)}</small>
                    <small>{r.id}</small>
                  </div>
                  {["pending", "expired"].includes(r.state) ? (
                    <button onClick={() => view(r)}>
                      {r.state === "pending" ? "Resume" : "Recheck"}
                    </button>
                  ) : (
                    <b>{pretty(r.state)}</b>
                  )}
                </div>
              ))}
            </Box>
          )}
          <small>
            Payment help · Send /paysupport and your order ID in your private
            chat with Yuki.
          </small>
        </>
      )}
      {order && (
        <Checkout
          order={order}
          close={() => {
            view(null);
            refresh();
          }}
        />
      )}
    </div>
  );
}
export function Pro() {
  return (
    <Data resource={useData("/pro", 30000)}>{(d) => <Plan data={d} />}</Data>
  );
}
