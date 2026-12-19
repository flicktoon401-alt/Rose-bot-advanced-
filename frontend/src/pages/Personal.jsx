import { Discover, Paywall } from "../components/Paywall";
import React from "react";
import {
  Plus,
  MessageCircle,
  Star,
  Trophy,
  BookOpen,
  RefreshCw,
} from "lucide-react";
import { useApp, useData, number, date } from "../api";
import { Box, Data } from "../components/common";
import { goTelegram } from "../telegram";

const commands = [
  ["/rank", "Check your level and XP"],
  ["/rules", "Read the group guidelines"],
  ["/leaderboard", "See the top members"],
  ["/report", "Reply to a message to alert admins"],
  ["/help", "Explore all commands"],
];
export default function Personal() {
  const { me, navigate, checkAccess } = useApp();
  const bot = useData("/auth/bot"),
    activity = useData("/personal", 60000);
  return (
    <div className="stack">
      <h1>My activity</h1>
      <Discover />
      <div className="flex flex-wrap gap-3">
        <Data resource={bot}>
          {({ username }) => (
            <a
              className="btn add-yuki"
              onClick={goTelegram}
              href={
                "https://t.me/" +
                username +
                "?startgroup=setup&admin=delete_messages+restrict_members+invite_users+pin_messages"
              }
            >
              <Plus /> Add Yuki to a group
            </a>
          )}
        </Data>
        {me.groups.length ? (
          <button onClick={() => navigate(0)}>Admin overview</button>
        ) : (
          <button onClick={checkAccess}>
            <RefreshCw />
            Check admin access
          </button>
        )}
      </div>
      <div className="dashboard">
        <Paywall feature="personal">
          <Box title="Group statistics">
            <Data resource={activity}>
              {(rows) =>
                rows.length ? (
                  rows.map((r, i) => (
                    <div key={i} className="my-stat">
                      <h2>{r.groups.title}</h2>
                      <small>Last active · {date(r.last_active)}</small>
                      <div className="stat-list">
                        {[
                          [MessageCircle, r.messages_count, "Messages"],
                          [Star, r.xp, "XP"],
                          [Trophy, r.level, "Level"],
                          [BookOpen, r.reputation, "Reputation"],
                        ].map(([Icon, n, label]) => (
                          <div key={label}>
                            <Icon />
                            <b>{number(n)}</b>
                            <small>{label}</small>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))
                ) : (
                  <div className="no-stats">
                    <Trophy />
                    <h2>Start your first conversation</h2>
                    <p>
                      Send a message in a group with Yuki. Your recorded
                      messages, XP and level will appear here after the next
                      update.
                    </p>
                  </div>
                )
              }
            </Data>
          </Box>
        </Paywall>
        <Box title="Group commands">
          {commands.map(([cmd, desc]) => (
            <div className="cmd" key={cmd}>
              <b>{cmd}</b>
              <span>{desc}</span>
            </div>
          ))}
        </Box>
      </div>
      {!me.groups.length && (
        <Box title="Manage a community">
          <p>
            Add Yuki as an administrator, then open the Mini App again with your
            group admin account. Group controls will appear automatically.
          </p>
        </Box>
      )}
    </div>
  );
}
