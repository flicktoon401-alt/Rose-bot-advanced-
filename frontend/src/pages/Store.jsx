import React, { useState, useEffect, useRef } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  CalendarDays,
  Check,
  ChevronRight,
  CircleAlert,
  Coins,
  Crown,
  Download,
  ChartColumn,
  History,
  LockKeyhole,
  QrCode,
  ShieldCheck,
  Star,
  Wallet,
  X,
} from "lucide-react";
import { api, useApp, number, date } from "../api";
import { mini } from "../telegram";
import TelegramLogin from "../components/TelegramLogin";

const methods = {
  razorpay: ["UPI", "Scan a Razorpay QR code", QrCode],
  binance: ["Binance Pay", "Transfer USDT to a Pay ID", Wallet],
  nowpayments: ["Crypto", "NOWPayments · wallet transfer", Coins],
  stars: ["Telegram Stars", "Pay inside Telegram", Star],
};
export function price(amount, unit) {
  if (unit === "XTR") return number(amount) + " Stars";
  const value = (amount / 100).toFixed(2);
  return (
    (unit === "INR" ? "₹" : unit === "USD" ? "$" : "") +
    value +
    (unit === "USDT" ? " USDT" : "")
  );
}
function duration(n) {
  return n + (n === 1 ? " day" : " days");
}
function listed(plan) {
  return plan.listed || plan.offers;
}
function channels(plan) {
  return Object.keys(methods).filter(
    (k) => listed(plan)[k] && (k === "stars") === mini,
  );
}
function remember(plan, provider) {
  if (location.pathname !== "/pro") return;
  const url = new URL(location.href);
  for (const [key, value] of [
    ["plan", plan],
    ["method", provider],
  ]) {
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  history.replaceState(null, "", url);
}
function Sheet({ close, busy, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const node = ref.current,
      previous = document.activeElement,
      overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    node.focus();
    function key(e) {
      if (e.key === "Escape")
        node.querySelector("[aria-label='Close']")?.click();
      if (e.key !== "Tab") return;
      const focus = [
          ...node.querySelectorAll("button:not(:disabled),a[href],iframe"),
        ],
        first = focus[0],
        last = focus.at(-1);
      if (e.shiftKey && [node, first].includes(document.activeElement)) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    }
    window.addEventListener("keydown", key);
    return () => {
      document.body.style.overflow = overflow;
      window.removeEventListener("keydown", key);
      previous?.focus({ preventScroll: true });
    };
  }, []);
  return (
    <div
      className="method-veil"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !busy) close();
      }}
    >
      <section
        className="method-sheet"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-title"
        tabIndex={-1}
        ref={ref}
      >
        <div className="sheet-title">
          <h2 id="sheet-title">Payment method</h2>
          <button aria-label="Close" disabled={busy} onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
function BillingChoice({
  plan,
  provider,
  select,
  data,
  guest,
  busy,
  error,
  buy,
}) {
  const { me } = useApp();
  const choices = channels(plan);
  const ready = choices.filter((k) => plan.offers[k] && data.ready);
  const chosen = ready.includes(provider);
  return (
    <>
      <div className="chosen-plan">
        <span>
          <Crown />
        </span>
        <div>
          <b>{plan.name}</b>
          <small>{duration(plan.days)} · One-time payment</small>
        </div>
      </div>
      <div className="method-options">
        {choices.map((k) => {
          const [name, note, Icon] = methods[k],
            enabled = ready.includes(k);
          return (
            <button
              key={k}
              className={"pay-choice " + k}
              aria-pressed={provider === k}
              disabled={!enabled || busy}
              onClick={() => select(k)}
            >
              <span className="method-icon">
                <Icon />
              </span>
              <span className="method-name">
                <b>{name}</b>
                <small>{enabled ? note : "Temporarily unavailable"}</small>
              </span>
              <strong>{price(...listed(plan)[k])}</strong>
              <i>{provider === k && <Check />}</i>
            </button>
          );
        })}
      </div>
      {!ready.length ? (
        <p className="method-info">
          {mini && !choices.length
            ? "This plan has no Stars price. Purchases in Telegram require Telegram Stars."
            : "Payment is unavailable for this plan. Try another plan or check back later."}
        </p>
      ) : (
        <>
          {provider === "binance" && (
            <small className="method-hint">
              The next screen shows a unique six-decimal amount, discounted by
              less than 0.01 USDT. Send that exact amount using Binance Pay.
            </small>
          )}
          {data.active ? (
            <div className="method-info">
              <BadgeCheck />
              <div>
                {me?.owner
                  ? "Owner preview · Your account already has full access. Customers can choose a method above to pay."
                  : "You already have access until " + date(data.until) + "."}
              </div>
            </div>
          ) : guest ? (
            <div className="checkout-login">
              {chosen ? (
                <>
                  <small>
                    Sign in to review your payment for{" "}
                    {price(...plan.offers[provider])}. Use the Telegram account
                    that should receive Pro.
                  </small>
                  <TelegramLogin />
                </>
              ) : (
                <small>Select a payment method to continue.</small>
              )}
            </div>
          ) : (
            <>
              {chosen && (
                <div className="checkout-total">
                  <span>Plan price</span>
                  <b>{price(...plan.offers[provider])}</b>
                </div>
              )}
              <button
                className="pay-next"
                disabled={busy || !chosen}
                onClick={buy}
              >
                <LockKeyhole />
                {busy
                  ? "Creating order…"
                  : chosen
                    ? "Continue with " + methods[provider][0]
                    : "Choose a payment method"}
                <ArrowRight />
              </button>
              <small className="security-line">
                <ShieldCheck /> Access starts after payment verification.
              </small>
            </>
          )}
        </>
      )}
      {error && (
        <p className="inline-issue" role="alert">
          {error}
        </p>
      )}
    </>
  );
}
export function Store({ data, guest = false, onOrder }) {
  const { me, refresh } = useApp();
  const query = new URLSearchParams(location.search);
  const [id, pick] = useState(() =>
    location.pathname === "/pro" ? query.get("plan") : null,
  );
  const [choice, choose] = useState(() => query.get("method"));
  const [busy, setBusy] = useState(false),
    [error, fail] = useState("");
  const selected = data.plans.find((p) => p.id === id);
  const [seen, rev] = useState(data.revision);
  const changed = data.revision !== seen;
  useEffect(() => {
    if (changed) {
      choose(null);
      rev(data.revision);
      if (id)
        fail("The available plans changed. Please review the updated price.");
    }
  }, [changed, id, data.revision]);
  function open(plan) {
    const key = plan?.id || null;
    pick(key);
    choose(null);
    fail("");
    rev(data.revision);
    remember(key, null);
  }
  function select(k) {
    choose(k);
    fail("");
    remember(id, k);
  }
  async function buy() {
    if (!selected || !choice || busy || guest || data.active || changed) return;
    const [amount, currency] = selected.offers[choice];
    setBusy(true);
    fail("");
    try {
      const order = await api("/pro/orders", {
        provider: choice,
        plan_id: id,
        revision: data.revision,
        amount,
        currency,
      });
      open(null);
      onOrder(order);
      refresh();
    } catch (e) {
      fail(e.message);
      choose(null);
      remember(id, null);
      refresh();
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="store">
      <div className="pass-banner">
        <div className="contours" aria-hidden="true">
          {Array.from({ length: 16 }, (_, i) => (
            <i key={i} style={{ "--n": i }} />
          ))}
        </div>
        <div className="pass-brand">
          <Crown /> YUKI PRO
        </div>
        <h1>{data.active ? "Premium access" : "Choose your plan"}</h1>
        <p>
          {data.active
            ? data.until
              ? data.terms.name + " · Active until " + date(data.until)
              : "Full access is included with your owner account."
            : "One payment for your Telegram account. No automatic renewal."}
        </p>
        {me?.owner && !mini && (
          <a href="/owner#plans">
            Manage plans <ArrowUpRight />
          </a>
        )}
      </div>
      {data.plans.length > 0 && (
        <div className="store-heading">
          <h2>{data.active ? "Published plans" : "Membership options"}</h2>
          <span>
            {data.plans.length} {data.plans.length === 1 ? "plan" : "plans"}
          </span>
        </div>
      )}
      <div className="membership-list">
        {data.plans.map((p, index) => {
          const available = channels(p);
          const valid = available.some((k) => p.offers[k]) && data.ready;
          return (
            <button
              key={p.id}
              className={"membership shade-" + (index % 3)}
              onClick={() => open(p)}
              aria-haspopup="dialog"
            >
              <span className="tier-head">
                <span className="tier-glyph">
                  <CalendarDays />
                </span>
                <span className="tier-title">
                  <b>{p.name}</b>
                  <small>{duration(p.days)} of access</small>
                </span>
                <ChevronRight />
              </span>
              {p.description && (
                <span className="tier-description">{p.description}</span>
              )}
              <span className="tier-benefits">
                <span>
                  <History />
                  {duration(p.history_days)} of activity history
                </span>
                {p.groups && (
                  <span>
                    <ChartColumn />
                    Group reports for admins
                  </span>
                )}
                {p.csv && (
                  <span>
                    <Download />
                    CSV exports
                  </span>
                )}
              </span>
              <span className="tier-prices">
                {available.map((k) => (
                  <span key={k}>
                    {methods[k][0]} <b>{price(...listed(p)[k])}</b>
                  </span>
                ))}
              </span>
              <span className="tier-action">
                {!valid
                  ? mini && !available.length
                    ? "No Stars price · View details"
                    : "Checkout unavailable · Details"
                  : data.active
                    ? "Preview payment methods"
                    : "Choose payment method"}
                <ArrowRight />
              </span>
            </button>
          );
        })}
      </div>
      {!data.plans.length && (
        <div className="empty-shop">
          <CalendarDays />
          <h2>No plans available here yet</h2>
          <p>
            {me?.owner && !mini
              ? "Publish a plan with a web price under Manage plans."
              : "There are no plans for sale right now. Check back later."}
          </p>
        </div>
      )}
      {id && !selected && (
        <div className="inline-issue">
          <CircleAlert /> This plan is no longer available.{" "}
          <button onClick={() => open(null)}>Dismiss</button>
        </div>
      )}
      {!!data.premium_tools?.length && (
        <details className="premium-list">
          <summary>
            Included in every plan · {data.premium_tools.length} tools
          </summary>
          <div>
            {data.premium_tools.map((v) => (
              <span key={v}>
                <Check />
                {v}
              </span>
            ))}
          </div>
        </details>
      )}
      {selected && (
        <Sheet busy={busy} close={() => open(null)}>
          <BillingChoice
            plan={selected}
            provider={changed ? null : choice}
            select={select}
            data={data}
            guest={guest}
            busy={busy}
            error={error}
            buy={buy}
          />
        </Sheet>
      )}
    </div>
  );
}
