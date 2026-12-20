import React, { useState } from "react";
import {
  Sparkles,
  Gift,
  CalendarClock,
  MessagesSquare,
  ShieldCheck,
  ChartNoAxesCombined,
  WandSparkles,
  FileDown,
  History,
  Link2,
  NotebookTabs,
  Pin,
  Trash2,
  Users,
  ShieldAlert,
  Check,
  ChevronDown,
} from "lucide-react";

const features = {
  "AI moderation settings": [
    ShieldCheck,
    "AI moderation",
    "Set how Yuki handles spam and abuse.",
  ],
  "Giveaways & rerolls": [
    Gift,
    "Giveaways",
    "Run a draw and pick a new winner if needed.",
  ],
  "Scheduled posts & reminders": [
    CalendarClock,
    "Scheduled posts",
    "Queue messages and recurring reminders.",
  ],
  "AI answers & knowledge": [
    MessagesSquare,
    "AI answers",
    "Answer questions using your own FAQ.",
  ],
  "Auto-reply editor": [
    WandSparkles,
    "Auto-replies",
    "Reply to keywords with text or media.",
  ],
  "Moderation CSV export": [
    FileDown,
    "Moderation exports",
    "Download filtered moderation logs.",
  ],
  "Federation management": [
    Users,
    "Federations",
    "Manage shared bans across groups.",
  ],
  "Invite campaigns": [
    Link2,
    "Invite tracking",
    "See which links bring in active members.",
  ],
  "Notes editor": [
    NotebookTabs,
    "Saved notes",
    "Save frequently shared messages.",
  ],
  "Pin management": [Pin, "Pinned messages", "Keep important updates visible."],
  "Bulk message deletion": [
    Trash2,
    "Bulk cleanup",
    "Remove multiple messages at once.",
  ],
  "Raid protection controls": [
    ShieldAlert,
    "Raid protection",
    "Set join limits and automatic responses.",
  ],
  "Captcha & onboarding": [
    Check,
    "Member verification",
    "Screen new arrivals before they can post.",
  ],
};
export default function Benefits({ plan, tools = [] }) {
  const [all, expand] = useState(false);
  const rows = [
    ...Object.keys(features)
      .filter((label) => tools.includes(label))
      .map((label) => features[label]),
    ...tools
      .filter((label) => !Object.hasOwn(features, label))
      .map((label) => [Sparkles, label]),
    [
      History,
      "Activity history",
      plan.history_days + " days of personal activity.",
    ],
    ...(plan.groups
      ? [
          [
            ChartNoAxesCombined,
            "Group insights",
            "See growth, joins and the busiest hours.",
          ],
        ]
      : []),
    ...(plan.csv
      ? [[FileDown, "Report downloads", "Export your reports as CSV files."]]
      : []),
  ];
  return (
    <section className="included">
      <div className="benefit-heading">
        <h2>What’s included</h2>
        <span>
          {rows.length} {rows.length === 1 ? "benefit" : "benefits"}
        </span>
      </div>
      <div className="tool-list">
        {rows
          .slice(0, all ? undefined : 4)
          .map(([Icon, name, description], i) => (
            <div className={"tool-entry kind-" + (i % 5)} key={name}>
              <span>
                <Icon />
              </span>
              <div>
                <b>{name}</b>
                {description && <small>{description}</small>}
              </div>
            </div>
          ))}
        {rows.length > 4 && (
          <button aria-expanded={all} onClick={() => expand(!all)}>
            {all ? "Show less" : "View all " + rows.length + " benefits"}
            <ChevronDown />
          </button>
        )}
      </div>
      <small className="benefits-note">
        Group management tools require admin permissions.
      </small>
    </section>
  );
}
