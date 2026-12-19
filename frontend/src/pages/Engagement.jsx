import { Paywall } from "../components/Paywall";
import React, { useState } from "react";
import { useApp, useData, date, number } from "../api";
import { Box, Table, Data, Submit } from "../components/common";
import { Composer } from "../components/Composer";
import { Fields } from "./Settings";
export function Prepare({ broadcast = false }) {
  const [body, set] = useState(""),
    [media, attach] = useState(null),
    [due, time] = useState(""),
    [n, amount] = useState(0),
    [kind, choose] = useState(broadcast ? "group" : "post");
  const { mutate, notify } = useApp();
  async function send() {
    if ((!body && !media?.id) || (!broadcast && kind !== "invite" && !due))
      return notify("Complete the message and delivery time.", true);
    const ok = await mutate(
      broadcast ? "/broadcast" : "/engagement/" + kind,
      {
        body,
        media: media?.id ? media : null,
        due: (due ? new Date(due) : new Date()).toISOString(),
        target: kind,
        min_xp: kind === "giveaway" ? n : 0,
        interval_seconds: kind === "post" ? n : 0,
      },
      "POST",
      broadcast ? "Broadcast queued" : "Saved",
    );
    if (ok) {
      set("");
      attach(null);
      time("");
    }
  }
  return (
    <Box title={broadcast ? "New broadcast" : "Create"}>
      <div className="fields mb-4">
        <label>
          {broadcast ? "Audience" : "Type"}
          <select
            value={kind}
            onChange={(e) => {
              choose(e.target.value);
              amount(0);
            }}
          >
            {(broadcast
              ? ["group", "admins"]
              : ["post", "giveaway", "invite"]
            ).map((k) => (
              <option value={k} key={k}>
                {
                  {
                    group: "This group",
                    admins: "Group admins",

                    post: "Scheduled post",
                    giveaway: "Giveaway",
                    invite: "Invite campaign",
                  }[k]
                }
              </option>
            ))}
          </select>
        </label>
        {kind !== "invite" && (
          <label>
            {kind === "giveaway"
              ? "Entry deadline"
              : broadcast
                ? "Send at (blank for now)"
                : "Post at"}{" "}
            · local time
            <input
              type="datetime-local"
              value={due}
              onChange={(e) => time(e.target.value)}
            />
          </label>
        )}
        {!broadcast && kind !== "invite" && (
          <label>
            {kind === "giveaway" ? "Minimum XP" : "Repeat seconds · 0 for once"}
            <input
              type="number"
              min="0"
              value={n}
              onChange={(e) => amount(+e.target.value)}
            />
          </label>
        )}
      </div>
      <Paywall feature={kind === "post" ? "schedule" : kind}>
        {["invite", "giveaway"].includes(kind) ? (
          <input
            className="mb-4"
            value={body}
            onChange={(e) => set(e.target.value)}
            placeholder={kind === "invite" ? "Campaign name" : "Giveaway prize"}
          />
        ) : (
          <Composer
            value={body}
            set={set}
            media={media}
            attach={attach}
            fillings={false}
          />
        )}
        <Submit onClick={send}>
          {broadcast ? (due ? "Schedule broadcast" : "Send now") : "Create"}
        </Submit>
      </Paywall>
    </Box>
  );
}
export default function Engagement() {
  const { base, mutate, readonly } = useApp();
  const action = (k, body) =>
    mutate("/engagement/" + k, { body, due: new Date().toISOString() });
  return (
    <fieldset disabled={readonly} className="stack">
      <Data resource={useData(base + "/settings")}>
        {(d) => (
          <Fields
            title="Experience"
            fields="xp xp_cooldown level_alerts top_post"
            d={d}
          />
        )}
      </Data>
      <Prepare />
      <Data resource={useData(base + "/engagement", 30000)}>
        {(d) => (
          <>
            <Box title="Scheduled posts">
              <Table
                cols={["Message", "Next send", "Repeat", ""]}
                rows={d.posts.map((r) => [
                  r.payload.body,
                  date(r.due),
                  r.interval_seconds ? r.interval_seconds + "s" : "Once",
                  <button onClick={() => action("cancel", r.id)}>
                    Cancel
                  </button>,
                ])}
              />
            </Box>
            <Box title="Giveaways">
              <Table
                cols={["Prize", "Deadline", "Winner", ""]}
                rows={d.giveaways.map((r) => [
                  r.body,
                  date(r.due),
                  r.winner || (r.closed ? "No winner" : "Open"),
                  r.closed && (
                    <Paywall feature="giveaway">
                      <button onClick={() => action("reroll", r.id)}>
                        Reroll
                      </button>
                    </Paywall>
                  ),
                ])}
              />
            </Box>
            <Paywall feature="invite">
              <Box title="Campaigns">
                <Table
                  cols={["Name", "Link", "Joins", "Active", "Conversion"]}
                  rows={d.links.map((r) => [
                    r.name,
                    r.link,
                    r.joins,
                    r.converted,
                    r.joins
                      ? Math.round((100 * r.converted) / r.joins) + "%"
                      : "—",
                  ])}
                />
              </Box>
            </Paywall>
            <Paywall feature="leaderboard">
              <Box title="Leaderboard">
                <Table
                  cols={["Member", "XP"]}
                  rows={d.leaders.map((r) => [
                    r.name || r.user_id,
                    number(r.xp),
                  ])}
                />
              </Box>
            </Paywall>
          </>
        )}
      </Data>
    </fieldset>
  );
}
