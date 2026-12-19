import React from "react";
import { useData, useApp, date } from "../api";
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
