import React, { useState } from "react";
import {
  ExternalLink,
  Link2,
  Archive,
  Trash2,
  ArrowDown,
  ArrowUp,
  Check,
  ChevronRight,
  Copy,
  Crown,
  History,
  Plus,
  Pencil,
  RotateCcw,
  Star,
  Wallet,
  Coins,
  QrCode,
  Info,
} from "lucide-react";
import { api, date, useApp, useData } from "../api";
import { Box, Data, Empty, Modal, Toggle } from "../components/common";
import "./plans.css";

const gateways = [
  ["stars", "Telegram Stars", "Stars", Star],
  ["razorpay", "Razorpay UPI", "INR", QrCode],
  ["binance", "Binance Pay", "USDT", Wallet],
  ["nowpayments", "NOWPayments", "USD", Coins],
];
function newPlan() {
  return {
    id: crypto.randomUUID(),
    name: "",
    description: "",
    days: 30,
    history_days: 90,
    state: "draft",
    groups: true,
    csv: true,
    prices: {},
  };
}
function amounts(plan) {
  return Object.fromEntries(
    gateways.map(([id]) => [
      id,
      plan.prices[id]
        ? id === "stars"
          ? String(plan.prices[id])
          : (plan.prices[id] / 100).toFixed(2)
        : "",
    ]),
  );
}
function passDays(n) {
  return n + " day" + (+n === 1 ? "" : "s");
}
function Prices({ plan }) {
  const values = amounts(plan);
  return (
    <div className="plan-prices">
      {gateways
        .filter(([k]) => values[k])
        .map(([k, label, unit, Icon]) => (
          <span key={k} title={label}>
            <Icon />
            {values[k]} {unit}
          </span>
        ))}
      {!Object.values(values).some(Boolean) && <small>No prices set</small>}
    </div>
  );
}
function PlanForm({ item, configured, ready, save, close, busy }) {
  const [draft, edit] = useState(item),
    [rates, setRates] = useState(amounts(item)),
    [error, warn] = useState("");
  function change(key, val) {
    edit((prev) => ({ ...prev, [key]: val }));
    warn("");
  }
  function submit(e) {
    e.preventDefault();
    const prices = {};
    for (const [id, label] of gateways) {
      const s = rates[id].trim();
      if (!s) {
        prices[id] = null;
        continue;
      }
      const stars = id === "stars";
      if (!(stars ? /^\d+$/ : /^\d+(\.\d{1,2})?$/).test(s))
        return warn(
          label +
            " needs " +
            (stars ? "a whole number." : "at most two decimal places."),
        );
      const amount = stars ? Number(s) : Math.round(Number(s) * 100);
      if (
        amount < (["binance", "razorpay"].includes(id) ? 100 : 1) ||
        amount > (stars ? 10000 : 99999999)
      )
        return warn(
          "Check the price for " +
            label +
            ". " +
            (stars
              ? "Use 1 to 10,000 Stars."
              : id === "nowpayments"
                ? "Use 0.01 to 999,999.99."
                : "Use 1 to 999,999.99."),
        );
      prices[id] = amount;
    }
    if (!draft.name.trim()) return warn("Enter a plan name.");
    if (draft.state === "active" && !Object.values(prices).some(Boolean))
      return warn("Set at least one price to activate this plan.");
    save({
      ...draft,
      name: draft.name.trim(),
      description: draft.description.trim(),
      days: Number(draft.days),
      history_days: Number(draft.history_days),
      prices,
    });
  }
  return (
    <Modal drawer title={item.name ? "Edit plan" : "New plan"} close={close}>
      <form className="stack plan-form" onSubmit={submit}>
        <label>
          Plan name
          <input
            required
            maxLength={32}
            value={draft.name}
            onChange={(e) => change("name", e.target.value)}
            placeholder="Yuki Plus"
          />
        </label>
        <label>
          Customer description
          <textarea
            rows={2}
            maxLength={200}
            value={draft.description}
            onChange={(e) => change("description", e.target.value)}
            placeholder="What does this plan include?"
          />
        </label>
        <div className="plan-two">
          <label>
            Access duration (days)
            <input
              required
              type="number"
              min={1}
              max={3650}
              value={draft.days}
              onChange={(e) => change("days", e.target.value)}
            />
          </label>
          <label>
            Report history (days)
            <input
              required
              type="number"
              min={8}
              max={365}
              value={draft.history_days}
              onChange={(e) => change("history_days", e.target.value)}
            />
          </label>
        </div>
        <div className="plan-options">
          {[
            ["groups", "Group reports for admins"],
            ["csv", "CSV exports"],
          ].map(([k, label]) => (
            <div key={k}>
              <span>{label}</span>
              <Toggle
                label={label}
                on={draft[k]}
                onChange={() => change(k, !draft[k])}
              />
            </div>
          ))}
        </div>
        <div>
          <h2>One-time prices</h2>
          <p>
            INR sets the UPI price and USDT sets the Binance Pay price. A Stars
            price switches the Mini App to native invoices. Telegram requires
            Stars for digital plans and may suspend bots that use other methods.
          </p>
        </div>
        <div className="plan-two">
          {gateways.map(([id, label, unit, Icon]) => (
            <label className="plan-rate" key={id}>
              <span>
                <Icon />
                {label}
              </span>
              <div>
                <input
                  inputMode={id === "stars" ? "numeric" : "decimal"}
                  maxLength={12}
                  value={rates[id]}
                  placeholder="Off"
                  onChange={(e) => {
                    setRates({ ...rates, [id]: e.target.value });
                    warn("");
                  }}
                />
                <b>{unit}</b>
              </div>
              <small>
                {id === "stars"
                  ? "Mini App"
                  : !configured[id]
                    ? "Setup needed"
                    : id === "nowpayments" || rates.stars.trim()
                      ? "Website"
                      : "Mini App + Website"}
              </small>
            </label>
          ))}
        </div>
        <label>
          Status
          <select
            value={draft.state}
            onChange={(e) => change("state", e.target.value)}
          >
            <option value="draft">Draft · hidden</option>
            <option value="active">Active · sell when configured</option>
            <option value="archived">Archived · stop sales</option>
          </select>
        </label>
        <small>
          {!ready
            ? "Purchases remain off until the billing SQL is applied. "
            : ""}
          Changes apply to new orders. Existing invoices and passes keep their
          original terms.
        </small>
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        <div className="plan-actions">
          <button type="button" onClick={close}>
            Cancel
          </button>
          <button type="submit" disabled={busy} className="primary">
            <Check />
            {busy
              ? "Saving…"
              : draft.state === "active"
                ? "Save and activate"
                : "Save plan"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
function Manager({ data }) {
  const { notify, refresh } = useApp();
  const [tab, choose] = useState("plans"),
    [edit, set] = useState(null),
    [confirm, ask] = useState(null),
    [busy, wait] = useState(false);
  const plans = data.plans;
  const visible = plans.filter(
    (p) => (p.state === "archived") === (tab === "archive"),
  );
  async function copyStore(id) {
    const link = location.origin + "/pro" + (id ? "?plan=" + id : "");
    try {
      await navigator.clipboard.writeText(link);
      notify("Shop link copied");
    } catch {
      window.prompt("Copy this web address", link);
    }
  }
  async function publish(next) {
    if (busy) return;
    wait(true);
    try {
      await api(
        "/owner/plans",
        { revision: data.revision, plans: next },
        "PUT",
      );
      ask(null);
      set(null);
      refresh();
      notify("Plans saved");
    } catch (e) {
      notify(e.message, true);
    } finally {
      wait(false);
    }
  }
  function replace(plan) {
    return plans.some((x) => x.id === plan.id)
      ? plans.map((x) => (x.id === plan.id ? plan : x))
      : [...plans, plan];
  }
  function save(plan) {
    if (
      plans.some(
        (x) =>
          x.id !== plan.id &&
          x.state !== "archived" &&
          plan.state !== "archived" &&
          x.name.toLowerCase() === plan.name.toLowerCase(),
      )
    )
      return notify("Choose a unique plan name.", true);
    publish(replace(plan));
  }
  function swap(i, other) {
    const a = plans.indexOf(visible[i]),
      b = plans.indexOf(visible[other]);
    const next = [...plans];
    [next[a], next[b]] = [next[b], next[a]];
    publish(next);
  }
  return (
    <div className="stack plan-manager">
      <div className="plan-top">
        <div className="period">
          {[
            ["plans", "Plans"],
            ["archive", "Archived"],
            ["history", "History"],
          ].map(([key, name]) => (
            <button
              key={key}
              aria-pressed={tab === key}
              onClick={() => choose(key)}
            >
              {name}
            </button>
          ))}
        </div>
        <button
          className="primary"
          disabled={busy || plans.length >= 40}
          onClick={() => set(newPlan())}
        >
          <Plus />
          New plan
        </button>
      </div>
      {tab === "plans" && (
        <div className="visibility-note">
          <div>
            <Star />
            <b>Mini App</b>
            <span>
              {plans.filter((p) => data.channels?.[p.id]?.mini).length} with
              checkout
            </span>
          </div>
          <div>
            <Wallet />
            <b>Website</b>
            <span>
              {plans.filter((p) => data.channels?.[p.id]?.web).length} with
              checkout
            </span>
          </div>
          <small>
            {plans.some((p) => p.state === "active")
              ? "Telegram requires Stars for digital plans. Other Mini App payment methods risk bot suspension."
              : "No published plans. Edit a draft, add a price and choose Active."}
          </small>
          <div className="shop-actions">
            <a
              className="btn"
              href="/pro"
              target="_blank"
              rel="noopener noreferrer"
            >
              <ExternalLink />
              View web shop
            </a>
            <button onClick={() => copyStore()}>
              <Link2 />
              Copy shop link
            </button>
          </div>
        </div>
      )}
      {!data.ready && (
        <div className="plan-alert">
          <Info />
          <div>
            You can save plans now. Purchases stay off until the billing SQL is
            applied in Supabase.{" "}
            <a
              href="https://github.com/flicktoon401-alt/Rose-bot-advanced-/blob/main/billing_upgrade.sql"
              target="_blank"
              rel="noopener noreferrer"
            >
              Open billing SQL
            </a>
          </div>
        </div>
      )}
      {tab === "history" ? (
        <Box title="Previous versions" aside={<History />}>
          {data.history.length === 0 ? (
            <Empty text="No previous versions yet." />
          ) : (
            data.history.map((v) => (
              <div className="plan-version" key={v.date}>
                <div>
                  <b>{date(v.date)}</b>
                  {v.plans.map((p) => (
                    <div key={p.id}>
                      <small>
                        {p.name} · {passDays(p.days)} · {p.state}
                      </small>
                      <Prices plan={p} />
                    </div>
                  ))}
                </div>
                <button
                  disabled={busy}
                  onClick={() =>
                    ask({
                      title: "Restore this version?",
                      body: "This replaces the entire current plan list, including prices and availability. Existing orders keep their terms.",
                      plans: v.plans,
                    })
                  }
                >
                  <RotateCcw />
                  Restore
                </button>
              </div>
            ))
          )}
        </Box>
      ) : visible.length === 0 ? (
        <Box>
          <Empty
            text={
              tab === "archive"
                ? "No archived plans."
                : "Create a plan to get started."
            }
          />
        </Box>
      ) : (
        visible.map((p, i) => (
          <Box key={p.id} className="plan-row">
            <div className="plan-top">
              <div className="plan-name">
                <span>
                  <Crown />
                </span>
                <div>
                  <h2>{p.name}</h2>
                  <small>{passDays(p.days)} of access</small>
                </div>
              </div>
              <span className={"plan-state " + p.state}>{p.state}</span>
            </div>
            {p.description && <p>{p.description}</p>}
            <div className="plan-benefits">
              {p.history_days}-day history{p.groups ? " · Group reports" : ""}
              {p.csv ? " · CSV exports" : ""}
            </div>
            <Prices plan={p} />
            {p.state === "active" && (
              <div className="channel-check">
                {gateways
                  .filter(([id]) => p.prices[id])
                  .map(([id, label, , Icon]) => {
                    const available = data.ready && data.configured[id];
                    return (
                      <div key={id} className={available ? "connected" : ""}>
                        <Icon />
                        <span>{label}</span>
                        <b>
                          {!data.ready
                            ? "Billing setup needed"
                            : !data.configured[id]
                              ? "Setup needed"
                              : id === "stars"
                                ? "Mini App"
                                : id === "nowpayments" || p.prices.stars
                                  ? "Website"
                                  : "Mini App + Website"}
                        </b>
                        {!data.configured[id] && (
                          <small>
                            Check Render ·{" "}
                            {data.setup_issues?.[id]?.join(", ") ||
                              "Merchant credentials"}
                          </small>
                        )}
                      </div>
                    );
                  })}
                {Object.keys(p.prices).some(
                  (k) => k !== "stars" && p.prices[k],
                ) && (
                  <div className="shop-actions">
                    <a
                      className="btn"
                      href={"/pro?plan=" + p.id}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <ExternalLink />
                      Preview checkout
                    </a>
                    <button onClick={() => copyStore(p.id)}>
                      <Link2 />
                      Copy link
                    </button>
                  </div>
                )}
              </div>
            )}
            <div className="plan-tools">
              <button onClick={() => set(p)}>
                <Pencil />
                Edit
              </button>
              {tab === "plans" && (
                <button
                  disabled={plans.length >= 40}
                  onClick={() =>
                    set({
                      ...p,
                      id: crypto.randomUUID(),
                      state: "draft",
                      name: p.name.slice(0, 26) + " copy",
                    })
                  }
                >
                  <Copy />
                  Duplicate
                </button>
              )}
              {tab === "archive" ? (
                <button onClick={() => save({ ...p, state: "draft" })}>
                  <RotateCcw />
                  Restore draft
                </button>
              ) : (
                <button
                  onClick={() =>
                    ask({
                      title: "Archive " + p.name + "?",
                      body: "New purchases will stop. Existing passes and pending invoices are preserved.",
                      plans: replace({ ...p, state: "archived" }),
                    })
                  }
                >
                  <Archive />
                  Archive
                </button>
              )}
              {tab === "archive" && (
                <button
                  disabled={busy}
                  onClick={() =>
                    ask({
                      title: "Remove " + p.name + "?",
                      body: "This removes the archived plan from the catalog. Previous versions, orders and purchased access are preserved.",
                      plans: plans.filter((x) => x.id !== p.id),
                    })
                  }
                >
                  <Trash2 />
                  Remove
                </button>
              )}
              {tab === "plans" && visible.length > 1 && (
                <div>
                  <button
                    aria-label="Move up"
                    onClick={() => swap(i, i - 1)}
                    disabled={busy || i === 0}
                  >
                    <ArrowUp />
                  </button>
                  <button
                    aria-label="Move down"
                    onClick={() => swap(i, i + 1)}
                    disabled={busy || i === visible.length - 1}
                  >
                    <ArrowDown />
                  </button>
                </div>
              )}
            </div>
          </Box>
        ))
      )}
      <a className="btn" href="#payments">
        Payment setup and orders <ChevronRight />
      </a>
      {edit && (
        <PlanForm
          item={edit}
          configured={data.configured}
          ready={data.ready}
          busy={busy}
          close={() => set(null)}
          save={save}
        />
      )}
      {confirm && (
        <Modal title={confirm.title} close={() => ask(null)}>
          <p>{confirm.body}</p>
          <button
            className="primary"
            disabled={busy}
            onClick={() => publish(confirm.plans)}
          >
            Confirm
          </button>
        </Modal>
      )}
    </div>
  );
}
export default function Plans() {
  return (
    <Data resource={useData("/owner/plans")}>
      {(data) => <Manager key={data.revision} data={data} />}
    </Data>
  );
}
