import React from "react";
import {
  UsersRound,
  MessagesSquare,
  Activity,
  UserPlus,
  UserMinus,
  ShieldBan,
  Gavel,
} from "lucide-react";
import { useData, useApp, number, date, pretty } from "../api";
import { Box, Data, Table, Empty } from "../components/common";
import { colors, Spark, Trend, Heat, Split } from "../charts/Trends";
const metrics = [
  ["members", "Total members", UsersRound],
  ["messages", "Messages", MessagesSquare],
  ["active_users", "Active users", Activity],
  ["joins", "Joins", UserPlus],
  ["leaves", "Leaves", UserMinus],
  ["spam_blocked", "Spam blocked", ShieldBan],
  ["actions", "Mod actions", Gavel],
];
export default function Dashboard() {
  const { id, base } = useApp();
  return (
    <Data resource={useData(id ? base + "/dashboard" : "/overview", 20000)}>
      {({ series, hours, actions, top, feed }) => (
        <>
          <div className="metrics">
            {metrics.map(([key, title, Icon], i) => {
              let n = series.at(-1)?.[key] || 0,
                y = series.at(-2)?.[key] || 0,
                p = y ? Math.round((100 * (n - y)) / y) : 0;
              return (
                <Box key={key}>
                  <small className="flex gap-2 items-center">
                    <Icon style={{ color: colors[i] }} />
                    {title}
                  </small>
                  <strong>{number(n)}</strong>
                  <small className={n > y ? "up" : n < y ? "down" : ""}>
                    {!y && n ? "New" : (p > 0 ? "+" : "") + p + "%"}
                  </small>
                  <Spark
                    data={series.slice(-14)}
                    field={key}
                    color={colors[i]}
                  />
                </Box>
              );
            })}
          </div>
          <small className="block mt-2 mb-5">
            Today compared with yesterday · UTC
          </small>
          <div className="dashboard">
            <Trend title="Message volume" field="messages" data={series} />
            <Box title="Live activity" aside={<span className="dot" />}>
              <div className="feed">
                {feed.length ? (
                  feed.map((r) => (
                    <div key={r.id}>
                      <span className="avatar">
                        {r.action[0].toUpperCase()}
                      </span>
                      <div className="truncate flex-1">
                        {pretty(r.action)} {r.user_id && " · " + r.user_id}
                        <small className="block truncate">
                          {r.admin_name} · {r.reason}
                        </small>
                      </div>
                      <small title={date(r.created_at)}>
                        {new Date(r.created_at).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </small>
                    </div>
                  ))
                ) : (
                  <Empty text="Waiting for activity" />
                )}
              </div>
            </Box>
            <Trend title="Joins vs. leaves" data={series} field="joins" bars />
            <Trend
              title="Active users"
              data={series}
              color={colors[1]}
              field="active_users"
            />
            <Heat hours={hours} />
            <Split data={actions} />
          </div>
          <Box title="Top members" className="mt-4">
            <Table
              cols={["Rank", "Member", "Messages", "XP"]}
              rows={top.map((r, i) => [
                i + 1,
                r.name || r.user_id,
                number(r.messages),
                number(r.xp),
              ])}
            />
          </Box>
        </>
      )}
    </Data>
  );
}
