import { Discover } from "../components/Paywall";
import React, { useState } from "react";
import {
  UsersRound,
  MessagesSquare,
  Activity,
  UserPlus,
  UserMinus,
  ShieldBan,
  Gavel,
  ShieldCheck,
  Megaphone,
  ChevronRight,
  CalendarClock,
  Settings,
  ScrollText,
  MessageCircleHeart,
  ArrowUpRight,
  Ban,
  UserCheck,
  TriangleAlert,
} from "lucide-react";
import { useData, useApp, number, date, pretty } from "../api";
import { Box, Data, Table, Empty } from "../components/common";

import { Spark, Trend, Heat, Split } from "../charts/Trends";
const metrics = [
  ["members", "Total members", UsersRound],
  ["messages", "Messages", MessagesSquare],
  ["active_users", "Active users", Activity],
  ["spam_blocked", "Spam blocked", ShieldBan],
  ["joins", "Joins", UserPlus],
  ["leaves", "Leaves", UserMinus],
  ["actions", "Mod actions", Gavel],
];
export default function Dashboard() {
  const { id, base, navigate, readonly } = useApp();
  const [field, choose] = useState(1),
    [days, range] = useState(30);
  const colors = [
    "#2367d8",
    "#7352d3",
    "#028575",
    "#cf6033",
    "#08815e",
    "#cb4560",
    "#3a649a",
  ];
  const shortcuts = readonly
    ? [
        [1, "Members", UsersRound],
        [2, "Log", ScrollText],
        [6, "Warnings", Gavel],
        [10, "My stats", UserCheck],
      ]
    : [
        [3, "Anti-spam", ShieldCheck],
        [4, "Welcome", MessageCircleHeart],
        [7, "Schedule", CalendarClock],
        [8, "Broadcast", Megaphone],
        [9, "Settings", Settings],
      ];
  function chart(i) {
    choose(i);
    document
      .getElementById("activity-charts")
      ?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  return (
    <Data resource={useData(id ? base + "/dashboard" : "/overview", 20000)}>
      {({ series, hours, actions, top, feed }) => (
        <>
          <div className="action-head">
            <h1>Quick actions</h1>
            <button className="link" onClick={() => navigate(2)}>
              <i />
              Live activity
              <ChevronRight />
            </button>
          </div>
          <div className="quick">
            {shortcuts.map(([i, label, Icon]) => (
              <button onClick={() => navigate(i)} key={i}>
                <span>
                  <Icon />
                </span>
                {label}
                <ChevronRight className="shallow" />
              </button>
            ))}
          </div>
          <Discover />
          <div className="dayline">
            <h2>Today’s overview</h2>
            <small>vs. yesterday · UTC</small>
          </div>
          <div className="metrics">
            {metrics.map(([key, title, Icon], i) => {
              const n = series.at(-1)?.[key] || 0,
                y = series.at(-2)?.[key] || 0,
                p = y ? Math.round((100 * (n - y)) / y) : 0;
              return (
                <button
                  key={key}
                  aria-pressed={i === field}
                  className={"box kpi " + (i > 3 ? "minor" : "")}
                  style={{ "--kpi": colors[i] }}
                  onClick={() => chart(i)}
                >
                  <small>
                    <Icon />
                    {title}
                  </small>
                  <strong>{number(n)}</strong>
                  <small
                    className={
                      !y && n ? "up" : p > 0 ? "up" : p < 0 ? "down" : ""
                    }
                  >
                    {!y && n ? "New" : (p > 0 ? "+" : "") + p + "%"}
                  </small>
                  <Spark
                    data={series.slice(-14)}
                    field={key}
                    color={colors[i]}
                  />
                </button>
              );
            })}
          </div>
          <div className="dashboard" id="activity-charts">
            <Trend
              title={metrics[field][1]}
              field={metrics[field][0]}
              color={colors[field]}
              data={series.slice(-days)}
              aside={
                <div className="period">
                  {[7, 14, 30].map((n) => (
                    <button
                      key={n}
                      aria-pressed={n === days}
                      onClick={() => range(n)}
                    >
                      {n}D
                    </button>
                  ))}
                </div>
              }
            />
            <Box
              title="Live activity"
              aside={
                <button className="link" onClick={() => navigate(2)}>
                  View log <ArrowUpRight />
                </button>
              }
            >
              <div className="feed">
                {feed.length ? (
                  feed.map((r) => {
                    const Icon =
                      {
                        join: UserPlus,
                        leave: UserMinus,
                        approve: UserCheck,
                        ban: Ban,
                        warn: TriangleAlert,
                      }[r.action] || ShieldCheck;
                    return (
                      <div key={r.id}>
                        <span className={"avatar action-" + r.action}>
                          <Icon />
                        </span>
                        <div className="truncate flex-1">
                          {pretty(r.action)} {r.user_id && " · " + r.user_id}
                          <small className="block truncate">
                            {[r.admin_name, r.reason]
                              .filter(Boolean)
                              .join(" · ") || "Yuki"}
                          </small>
                        </div>
                        <small title={date(r.created_at)}>
                          {new Date(r.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </small>
                      </div>
                    );
                  })
                ) : (
                  <Empty text="Waiting for activity" />
                )}
              </div>
            </Box>
            <Trend title="Joins vs. leaves" data={series} field="joins" bars />
            <Trend
              title="Active users"
              data={series}
              color={colors[2]}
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
