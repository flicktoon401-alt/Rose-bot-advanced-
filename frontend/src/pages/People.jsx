import { Paywall } from "../components/Paywall";
import React, { useState } from "react";
import {
  request,
  download,
  useApp,
  useData,
  date,
  pretty,
  number,
} from "../api";
import { Box, Table, Data, Pager, Modal, Submit } from "../components/common";
export function Profile({ row, close }) {
  const { base, mutate, readonly, group } = useApp(),
    [seconds, duration] = useState(3600),
    [action, set] = useState("warn"),
    [reason, write] = useState(""),
    [page, move] = useState(0);
  const path = "/members/" + row.user_id;
  return (
    <Modal title={row.name || String(row.user_id)} drawer close={close}>
      <p>
        {group.title} · {row.username && "@" + row.username} · {row.user_id}
      </p>
      <Box title="Member action" className="my-5">
        <div className="stack">
          <select value={action} onChange={(e) => set(e.target.value)}>
            {(readonly
              ? ["warn", "mute", "tmute"]
              : [
                  "warn",
                  "tmute",
                  "tban",
                  ...(group.role === "owner" ? ["promote", "demote"] : []),
                  "mute",
                  "unmute",
                  "ban",
                  "unban",
                  "kick",
                  "approve",
                  "unapprove",
                  "resetwarns",
                  "resetxp",
                  "usernote",
                ]
            ).map((x) => (
              <option value={x} key={x}>
                {{
                  usernote: "Add private note",
                  tmute: "Timed mute",
                  tban: "Timed ban",
                  resetxp: "Reset XP",
                  resetwarns: "Reset warnings",
                }[x] || pretty(x)}
              </option>
            ))}
          </select>
          <Paywall
            feature={{ unapprove: "approve", resetxp: "xp" }[action] || action}
          >
            {["tmute", "tban"].includes(action) && (
              <label>
                Duration in seconds
                <input
                  type="number"
                  min="31"
                  max="31536000"
                  value={seconds}
                  onChange={(e) => duration(+e.target.value)}
                />
              </label>
            )}
            <textarea
              placeholder={
                action === "promote" ? "Custom title" : "Reason or note"
              }
              value={reason}
              onChange={(e) => write(e.target.value)}
            />
            <Submit
              onClick={async () => {
                if (await mutate(path, { action, reason, seconds })) write("");
              }}
            >
              Apply action
            </Submit>
          </Paywall>
        </div>
      </Box>
      <h2>Full history</h2>
      <Data resource={useData(base + path + "?page=" + page)}>
        {(items) => (
          <>
            <Table
              cols={["Action", "Admin", "Reason", "Date"]}
              rows={items.map((r) => [
                r.action,
                r.admin_name,
                r.reason,
                date(r.created_at),
              ])}
            />
            <Pager page={page} set={move} next={items.length === 100} />
          </>
        )}
      </Data>
    </Modal>
  );
}
export function Members() {
  const { base } = useApp(),
    [q, search] = useState(""),
    [page, set] = useState(0),
    [row, select] = useState();
  return (
    <Box>
      <input
        type="search"
        className="mb-4"
        placeholder="Search name, username or ID"
        value={q}
        onChange={(e) => {
          search(e.target.value);
          set(0);
        }}
      />
      <Data
        resource={useData(
          base + "/members?" + new URLSearchParams({ q, page }),
        )}
      >
        {(rows) => (
          <>
            <Table
              cols={[
                "Member",
                "User ID",
                "Joined",
                "Messages",
                "XP",
                "Level",
                "Warns",
                "Status",
              ]}
              rows={rows.map((r) => [
                <div>
                  {r.name}
                  <small className="block">
                    {r.username && "@" + r.username}
                  </small>
                </div>,
                r.user_id,
                date(r.joined_at),
                number(r.messages_count),
                number(r.xp),
                r.level,
                r.warns,
                <span className="pill">{r.status}</span>,
              ])}
              onRow={(i) => select(rows[i])}
            />
            <Pager page={page} set={set} next={rows.length === 50} />
          </>
        )}
      </Data>
      {row && <Profile row={row} close={() => select(null)} />}
    </Box>
  );
}
export function Log() {
  const { base, notify } = useApp(),
    [filters, update] = useState({}),
    [page, set] = useState(0);
  const url =
    base +
    "/log?" +
    new URLSearchParams(
      Object.entries({ ...filters, page }).filter(([, v]) => v !== ""),
    );
  return (
    <Box>
      <div className="fields mb-5">
        {["q", "action", "admin_id", "user_id", "start", "end"].map((k) => (
          <label key={k}>
            {k === "q" ? "Search reason" : pretty(k)}
            <input
              type={
                ["start", "end"].includes(k)
                  ? "date"
                  : k.endsWith("id")
                    ? "number"
                    : "text"
              }
              onChange={(e) => {
                update({ ...filters, [k]: e.target.value });
                set(0);
              }}
            />
          </label>
        ))}
      </div>
      <Paywall feature="export_log">
        <button
          onClick={async () => {
            try {
              download(
                "moderation.csv",
                await (await request(url + "&download=true")).blob(),
              );
            } catch (e) {
              notify(e.message, true);
            }
          }}
        >
          Export CSV
        </button>
      </Paywall>
      <Data resource={useData(url)}>
        {(rows) => (
          <>
            <Table
              cols={["Date", "Action", "Admin", "Target", "Details", "Source"]}
              rows={rows.map((r) => [
                date(r.created_at),
                <span className="pill">{r.action}</span>,
                r.admin_name,
                r.user_id,
                r.reason,
                r.source,
              ])}
            />
            <Pager page={page} set={set} next={rows.length === 50} />
          </>
        )}
      </Data>
    </Box>
  );
}
