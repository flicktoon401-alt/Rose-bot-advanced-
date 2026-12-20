import IceCrown from "../components/IceCrown";
import Benefits from "../components/Benefits";
import React, { useState, useEffect, useRef } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  Check,
  ChevronRight,
  CircleAlert,
  Coins,
  Crown,
  LockKeyhole,
  Info,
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
  return plan.listed || plan.offers || {};
}
function channels(plan) {
  return Object.keys(methods).filter(
    (k) => listed(plan)[k] && (mini ? k !== "nowpayments" : k !== "stars"),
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
  const choices = channels(plan).filter((k) => plan.offers[k] && data.ready);
  const chosen = choices.includes(provider);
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
          const [name, note, Icon] = methods[k];
          return (
            <button
              key={k}
              className={"pay-choice " + k}
              aria-pressed={provider === k}
              disabled={busy}
              onClick={() => select(k)}
            >
              <span className="method-icon">
                <Icon />
              </span>
              <span className="method-name">
                <b>{name}</b>
                <small>{note}</small>
              </span>
              <strong>{price(...listed(plan)[k])}</strong>
              <i>{provider === k && <Check />}</i>
            </button>
          );
        })}
      </div>
      {provider === "binance" && (
        <small className="method-hint">
          The next screen shows a unique six-decimal amount, discounted by less
          than 0.01 USDT. Send that exact amount using Binance Pay.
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
                {price(...plan.offers[provider])}. Use the Telegram account that
                should receive Pro.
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
          <button className="pay-next" disabled={busy || !chosen} onClick={buy}>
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
      {error && (
        <p className="inline-issue" role="alert">
          {error}
        </p>
      )}
    </>
  );
}
function PlanSummary({ plan, data, guest, open, buy, busy, error }) {
  const { me } = useApp();
  const available = channels(plan).filter(
    (k) => data.ready && plan.offers?.[k],
  );
  const name = /^yuki\b/i.test(plan.name) ? plan.name : "Yuki " + plan.name;
  const active = data.active && !me?.owner;
  return (
    <section className="snow-pass">
      <div className="pass-art">
        <IceCrown />
      </div>
      <div className="pass-copy">
        <h1>{name}</h1>
        <p>
          {duration(plan.days)} of access {active ? "" : " · No auto-renewal"}
        </p>
        {plan.description && (
          <p className="pass-description">{plan.description}</p>
        )}
        {data.active && (
          <div className="pass-access">
            <BadgeCheck />
            {data.until
              ? "Active until " + date(data.until)
              : "Owner access · All features included"}
          </div>
        )}
        {!active &&
          (!available.length ? (
            <div className="pass-note">
              <Info />
              <span>
                {mini && !plan.offers?.stars && data.ready
                  ? me?.owner
                    ? "Check the plan prices and payment setup in Super Admin."
                    : "No payment methods are available for this plan right now."
                  : "Purchases for this plan are currently paused."}
              </span>
            </div>
          ) : mini && available.includes("stars") ? (
            !data.active ? (
              <button
                className="start-stars"
                disabled={busy}
                onClick={() => buy(plan, "stars")}
              >
                <Star />
                {busy
                  ? "Preparing invoice…"
                  : "Continue for " + price(...plan.offers.stars)}
              </button>
            ) : (
              <div className="pass-note">
                <Star />
                {price(...plan.offers.stars)} for members
              </div>
            )
          ) : (
            <div className="pay-methods">
              <h2>
                {data.active ? "Payment preview" : "Choose payment method"}
              </h2>
              {available.map((k) => {
                const [method, , Icon] = methods[k];
                return (
                  <button
                    key={k}
                    className={"channel-row " + k}
                    onClick={() => open(plan, k)}
                    aria-haspopup="dialog"
                  >
                    <span className="method-icon">
                      <Icon />
                    </span>
                    <b>{method}</b>
                    <strong>{price(...plan.offers[k])}</strong>
                    <ChevronRight />
                  </button>
                );
              })}
            </div>
          ))}
        {mini &&
          !data.active &&
          available.some((k) => k === "razorpay" || k === "binance") && (
            <small className="billing-note">
              <ShieldCheck />
              Premium activates after payment verification.
            </small>
          )}
        {guest && available.length > 0 && (
          <small className="billing-note">
            <LockKeyhole />
            Sign in with Telegram after choosing a method.
          </small>
        )}
        {!mini && me?.owner && (
          <a className="manage-prices" href="/owner#plans">
            Manage plans <ArrowUpRight />
          </a>
        )}
        {error && (
          <div className="inline-issue" role="alert">
            {error}
          </div>
        )}
      </div>
    </section>
  );
}

export function Store({ data, guest = false, onOrder }) {
  const { me, refresh } = useApp();
  const query = new URLSearchParams(location.search);
  const web = location.pathname === "/pro";
  const plans = data.plans;
  const [id, pick] = useState(() => (web ? query.get("plan") : null));
  const [sheet, show] = useState(() => web && !!query.get("plan"));
  const [choice, choose] = useState(() => (web ? query.get("method") : null));
  const [busy, setBusy] = useState(false),
    [error, fail] = useState("");
  const requested = plans.find((p) => p.id === id);
  const primary =
    data.active && !me?.owner
      ? data.terms
      : requested ||
        plans.find((p) => channels(p).some((k) => p.offers[k])) ||
        plans[0];
  const [seen, rev] = useState(data.revision);
  const changed = data.revision !== seen;
  const dialog =
    sheet &&
    requested &&
    data.ready &&
    channels(requested).some((k) => requested.offers[k]) &&
    (!data.active || me?.owner);
  useEffect(() => {
    if (changed) {
      choose(null);
      rev(data.revision);
      if (id)
        fail("The available plans changed. Please review the updated price.");
    }
  }, [changed, id, data.revision]);
  function open(plan, method = null) {
    pick(plan.id);
    choose(method);
    fail("");
    rev(data.revision);
    remember(plan.id, method);
    show(true);
  }
  function close() {
    show(false);
    choose(null);
    fail("");
    remember(null, null);
  }
  function select(k) {
    choose(k);
    fail("");
    remember(id, k);
  }
  async function buy(plan, provider) {
    if (
      !plan?.offers[provider] ||
      busy ||
      guest ||
      data.active ||
      changed ||
      !data.ready ||
      !channels(plan).includes(provider)
    )
      return;
    const [amount, currency] = plan.offers[provider];
    setBusy(true);
    fail("");
    try {
      const order = await api("/pro/orders", {
        provider,
        plan_id: plan.id,
        revision: data.revision,
        amount,
        currency,
      });
      close();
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
      {plans.length > 1 && (!data.active || me?.owner) && (
        <div
          className="plan-switch"
          role="group"
          aria-label="Select membership"
        >
          {plans.map((p) => (
            <button
              key={p.id}
              aria-pressed={primary.id === p.id}
              onClick={() => {
                close();
                pick(p.id);
              }}
              disabled={busy}
            >
              {p.name}
              <small>{duration(p.days)}</small>
            </button>
          ))}
        </div>
      )}
      {id && !requested && (
        <div className="inline-issue">
          <CircleAlert /> This plan is no longer available.{" "}
          <button
            onClick={() => {
              close();
              pick(null);
            }}
          >
            Dismiss
          </button>
        </div>
      )}
      {primary ? (
        <div className="pass-layout">
          <PlanSummary
            plan={primary}
            data={data}
            guest={guest}
            open={open}
            buy={buy}
            busy={busy}
            error={!dialog ? error : ""}
          />
          <Benefits
            key={primary.id}
            plan={primary}
            tools={data.premium_tools}
          />
        </div>
      ) : (
        <div className="empty-shop">
          <IceCrown />
          <h1>Yuki Premium</h1>
          <p>There are no plans for sale right now.</p>
          {me?.owner && !mini && <a href="/owner#plans">Manage plans</a>}
        </div>
      )}
      {dialog && (
        <Sheet busy={busy} close={close}>
          <BillingChoice
            plan={requested}
            provider={changed ? null : choice}
            select={select}
            data={data}
            guest={guest}
            busy={busy}
            error={error}
            buy={() => buy(requested, choice)}
          />
        </Sheet>
      )}
    </div>
  );
}
