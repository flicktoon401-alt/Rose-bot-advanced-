import React, { useState } from "react";
import {
  Search,
  ShieldCheck,
  Crown,
  KeyRound,
  Check,
  LockKeyhole,
  Unlock,
  ArrowRight,
  Sparkles,
  UsersRound,
  Settings2,
} from "lucide-react";
import { useData, useApp, api } from "../api";
import { Data, Box, Empty } from "../components/common";

export default function Features() {
  return (
    <Data resource={useData("/owner/features")}>
      {(d) => <Editor key={d.revision} data={d} />}
    </Data>
  );
}
const sections = {
  Automation: Sparkles,
  Protection: ShieldCheck,
  Management: Settings2,
  Community: UsersRound,
};
function Editor({ data }) {
  const { notify, refresh } = useApp();
  const [keys, change] = useState(data.locked),
    [query, search] = useState(""),
    [busy, wait] = useState(false);
  const changed =
    keys.filter((k) => !data.locked.includes(k)).length +
    data.locked.filter((k) => !keys.includes(k)).length;
  const results = Object.entries(data.features).filter(([key, v]) =>
    (key + " " + v.label + " " + v.group)
      .toLowerCase()
      .includes(query.toLowerCase().trim()),
  );
  async function save() {
    wait(true);
    try {
      await api(
        "/owner/features",
        { revision: data.revision, locked: keys },
        "PUT",
      );
      notify("Feature access updated");
      refresh();
    } catch (e) {
      notify(e.message, true);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack access-editor">
      <Box className="access-intro">
        <div className="flex items-center gap-3">
          <span className="tool-badge">
            <KeyRound />
          </span>
          <div>
            <h2>
              {keys.length} premium ·{" "}
              {Object.keys(data.features).length - keys.length} free
            </h2>
            <small>All active passes include premium tools.</small>
          </div>
        </div>
        <p>
          Tap a tool to switch between Free and Pro. This applies to each
          account in the dashboard and bot. Existing automations keep running.
          Admin rights still apply.
        </p>
        <a href="#plans">
          {data.sellable
            ? "Manage plans"
            : "No checkout available. Set up a plan before locking tools."}{" "}
          <ArrowRight />
        </a>
      </Box>
      <label className="access-search">
        <Search />
        <input
          type="search"
          placeholder="Find a feature"
          aria-label="Find a feature"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      {!results.length && <Empty text="No matching tools." />}
      {Object.entries(sections).map(([title, Icon]) => {
        const items = results.filter(([k, v]) => v.group === title);
        return (
          items.length > 0 && (
            <Box
              key={title}
              title={
                <span className="flex gap-2 items-center">
                  <Icon />
                  {title}
                </span>
              }
              aside={
                <small>
                  {items.filter(([k]) => keys.includes(k)).length} Pro
                </small>
              }
            >
              <div className="access-grid">
                {items.map(([k, { label }]) => {
                  const pro = keys.includes(k);
                  return (
                    <button
                      key={k}
                      aria-pressed={pro}
                      disabled={busy}
                      onClick={() =>
                        change(pro ? keys.filter((x) => x !== k) : [...keys, k])
                      }
                    >
                      {pro ? <LockKeyhole /> : <Unlock />}
                      <span>{label}</span>
                      <b>
                        {pro && <Crown />}
                        {pro ? "Pro" : "Free"}
                      </b>
                    </button>
                  );
                })}
              </div>
            </Box>
          )
        );
      })}
      {changed > 0 && (
        <div className="access-save">
          <b>{changed} changed</b>
          <button disabled={busy} onClick={() => change(data.locked)}>
            Discard
          </button>
          <button className="primary" disabled={busy} onClick={save}>
            <Check />
            {busy ? "Saving…" : "Save locks"}
          </button>
        </div>
      )}
    </div>
  );
}
