import React, { useState, useEffect } from "react";
import { QRCodeSVG } from "qrcode.react";
import {
  Trophy,
  Crown,
  Download,
  Star,
  Clock3,
  Copy,
  ShieldCheck,
  ChartNoAxesCombined,
  CalendarRange,
  Share2,
  Check,
  Flame,
  ChevronRight,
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
export function Board({ standalone = false }) {
  const [period, choose] = useState("week"),
    [copied, set] = useState(false);
  const ranks = useData("/leaderboard?window=" + period, 60000);
  return (
    <div className="stack">
      <div className="pro-title">
        <h1>Leaderboard</h1>
        <button
          onClick={async () => {
            const url = location.origin + "/leaderboard";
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
              if (e.name !== "AbortError")
                window.prompt("Copy leaderboard URL", url);
            }
          }}
        >
          <Share2 />
          {copied ? "Copied" : "Share"}
        </button>
      </div>
      <Box className="rank-box">
        <div className="pro-title">
          <h2>Top 50 by XP</h2>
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
        <Data resource={ranks}>
          {(list) =>
            list.length ? (
              <ol>
                {list.map((r, i) => (
                  <li key={r.alias}>
                    <span className="pos">{i < 3 ? <Trophy /> : i + 1}</span>
                    <div className="min-w-0 flex-1">
                      <b>{r.alias}</b>
                      <small className="block">
                        {number(r.messages)} messages
                      </small>
                    </div>
                    <strong>{number(r.xp)} XP</strong>
                  </li>
                ))}
              </ol>
            ) : (
              <Empty text="No activity recorded yet." />
            )
          }
        </Data>
        <small className="block mt-4">
          Combined activity across Yuki groups. Players use private aliases.
          Scores update every minute.
        </small>
      </Box>
    </div>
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
function price(amount, unit) {
  if (unit === "XTR") return number(amount) + " Stars";
  return (
    (unit === "INR" ? "₹" : unit === "USD" ? "$" : "") +
    (amount / 100).toFixed(2) +
    (unit === "USDT" ? " USDT" : "")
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
      timer;
    async function poll() {
      try {
        const next = await api("/pro/orders/" + order.id);
        if (cancelled) return;
        update(next);
        setError("");
        if (next.state !== "pending") {
          refresh();
          return;
        }
      } catch (e) {
        if (!cancelled) setError(e.message);
      }
      if (!cancelled)
        timer = setTimeout(poll, provider === "stars" ? 3000 : 10000);
    }
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [order.id]);
  return (
    <Modal title={names[provider]} close={close}>
      <div className="stack checkout">
        <b>
          {order.terms.name} · {duration(order.terms.days)} ·{" "}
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
            {c.image && (
              <>
                <img alt="Single-use UPI QR code" src={c.image} />
                <p>
                  Scan with your UPI app and check the amount before paying.
                </p>
              </>
            )}
            {c.pay_id && (
              <>
                <strong>Binance Pay ID · {c.pay_id}</strong>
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
              Pay before {date(order.expires_at)}. Confirmation is automatic. If
              you already paid, keep your order ID and do not pay twice.
            </small>
            <span className="pill">
              <Clock3 />
              Awaiting confirmation
            </span>
          </>
        ) : complete ? (
          <div className="my-rank">
            <Check />
            Payment verified · Pro active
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
  const [busy, set] = useState(false),
    [order, view] = useState(null),
    [offer, review] = useState(null);
  const { notify, refresh } = useApp();
  async function buy() {
    set(true);
    try {
      const { provider, plan, revision } = offer;
      const [amount, currency] = plan.offers[provider];
      const pending = await api("/pro/orders", {
        provider,
        amount,
        currency,
        plan_id: plan.id,
        revision,
      });
      review(null);
      view(pending);
      refresh();
    } catch (e) {
      review(null);
      refresh();
      notify(e.message, true);
    } finally {
      set(false);
    }
  }
  const available = data.active ? [data.terms] : data.plans;
  return (
    <div className="stack">
      {!data.active && (
        <div>
          <h1>Choose your plan</h1>
          <p>One-time payment · No automatic renewal</p>
        </div>
      )}
      {available.map((plan) => (
        <Box key={plan.id} className="pro-card">
          <div className="pro-title">
            <h2>
              <Crown /> {plan.name}
            </h2>
            <span className="pill">
              {data.active ? "Active" : duration(plan.days)}
            </span>
          </div>
          {plan.description && <p>{plan.description}</p>}
          {data.active && (
            <p>
              {data.until
                ? "Access until " + date(data.until)
                : "Included with your owner account."}
            </p>
          )}
          <div className="perks">
            <span>
              <CalendarRange />
              {plan.history_days}-day activity history
            </span>
            {plan.groups && (
              <span>
                <ChartNoAxesCombined />
                Group growth and peak hours for admins
              </span>
            )}
            {plan.csv && (
              <span>
                <Download />
                Downloadable CSV reports
              </span>
            )}
          </div>
          {!data.active &&
            Object.entries(plan.offers).map(([key, priceInfo]) => (
              <button
                className="offer"
                key={key}
                onClick={() =>
                  review({ provider: key, plan, revision: data.revision })
                }
              >
                <span>{names[key]}</span>
                <b>{price(...priceInfo)}</b>
                <ChevronRight />
              </button>
            ))}
        </Box>
      ))}
      {!available.length && (
        <Box title="Yuki Pro">
          Purchases are not available yet. Your weekly report is free.
        </Box>
      )}
      <Reports key={data.terms?.id || "free"} terms={data.terms} />
      {data.orders.length > 0 && (
        <Box title="Purchase history">
          {data.orders.map((r) => (
            <div className="order-row" key={r.id}>
              <div>
                <b>
                  {r.terms.name} · {duration(r.terms.days)}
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
        Payment help · Send /paysupport and your order ID in your private chat
        with Yuki.
      </small>
      {offer && (
        <Modal title="Confirm purchase" close={() => review(null)}>
          <div className="stack">
            <b>
              {names[offer.provider]} ·{" "}
              {price(...offer.plan.offers[offer.provider])}
            </b>
            <p>
              {duration(offer.plan.days)} of {offer.plan.name} for your Telegram
              account. Access starts after verified payment. Admin tools still
              require group permissions.
            </p>
            <button className="primary" disabled={busy} onClick={buy}>
              <ShieldCheck />
              {busy ? "Creating order…" : "Continue to payment"}
            </button>
          </div>
        </Modal>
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
