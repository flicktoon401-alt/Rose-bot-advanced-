import React from "react";
import { useData, useApp, date, number } from "../api";
import { Data, Box, Table } from "../components/common";
import { Prepare } from "./Engagement";
export function Broadcast() {
  const { base, readonly } = useApp();
  return readonly ? (
    <Box>Only full administrators can broadcast.</Box>
  ) : (
    <div className="stack">
      <Prepare broadcast />
      <Box title="Delivery reports">
        <Data resource={useData(base + "/broadcast", 10000)}>
          {(rows) => (
            <Table
              cols={[
                "Scheduled",
                "Message",
                "Audience",
                "Delivered",
                "Failed",
                "Status",
              ]}
              rows={rows.map((r) => [
                date(r.due),
                r.body,
                r.target,
                r.sent,
                r.failed,
                r.complete
                  ? "Complete"
                  : new Date(r.due) > new Date()
                    ? "Scheduled"
                    : "Sending",
              ])}
            />
          )}
        </Data>
      </Box>
    </div>
  );
}
export function Global() {
  return (
    <Data resource={useData("/global", 30000)}>
      {(d) => (
        <div className="stack">
          <div className="fields">
            <Box title="Distinct users">{number(d.users)}</Box>
            <Box title="Groups">{number(d.groups.length)}</Box>
            <Box title="Uptime">
              {Math.floor(d.uptime / 3600)}h {Math.floor(d.uptime / 60) % 60}m{" "}
              {d.uptime % 60}s
            </Box>
          </div>
          <Box title="Group activity today">
            <Table
              cols={[
                "Group",
                "ID",
                "Members",
                "Messages",
                "Active users",
                "Status",
              ]}
              rows={d.groups.map((r) => [
                r.title,
                r.chat_id,
                number(r.member_count),
                number(r.messages),
                number(r.active_users),
                r.active ? "Connected" : "Inactive",
              ])}
            />
          </Box>
          <Box title="Recent errors">
            <Table
              cols={["Timestamp", "Details"]}
              rows={d.errors.map((r) => [date(r.created_at), r.detail])}
            />
          </Box>
        </div>
      )}
    </Data>
  );
}
