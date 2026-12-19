import React from "react";
import {
  ResponsiveContainer as Frame,
  AreaChart,
  Area,
  Tooltip,
  XAxis,
  YAxis,
  CartesianGrid,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import { Box, Empty } from "../components/common";
import { number } from "../api";
export const colors = [
  "#007e68",
  "#6653ca",
  "#2468c2",
  "#a75708",
  "#ca385c",
  "#08748b",
  "#8b49b4",
];
const tip = (
  <Tooltip
    contentStyle={{
      background: "var(--panel)",
      border: "1px solid var(--line)",
      borderRadius: 9,
      color: "var(--ink)",
      boxShadow: "0 5px 18px #1a36491a",
    }}
    cursor={{ fill: "#0077620b", stroke: "#a5b5c8" }}
  />
);
export function Spark({ data, field, color }) {
  return (
    <div className="spark">
      <Frame>
        <AreaChart data={data}>
          <defs>
            <linearGradient id={field} x1="0" x2="0" y1="0" y2="1">
              <stop stopColor={color} stopOpacity=".28" />
              <stop offset="100%" stopColor={color} stopOpacity="0" />
            </linearGradient>
          </defs>
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey={field}
            stroke={color}
            strokeWidth={1.65}
            fill={"url(#" + field + ")"}
          />
        </AreaChart>
      </Frame>
    </div>
  );
}
export function Trend({
  data,
  field,
  title,
  color = colors[0],
  bars = false,
  aside,
}) {
  const Chart = bars ? BarChart : AreaChart;
  return (
    <Box title={title} aside={aside ?? <small>Last 30 days</small>}>
      <div className="chart">
        <Frame>
          <Chart
            data={data}
            margin={{ right: 6, top: 5, bottom: 0, left: -20 }}
          >
            <defs>
              <linearGradient id={"fill" + field} x1="0" y1="0" x2="0" y2="1">
                <stop stopColor={color} stopOpacity=".26" />
                <stop offset="100%" stopColor={color} stopOpacity=".01" />
              </linearGradient>
            </defs>
            <CartesianGrid
              vertical={false}
              stroke="var(--line)"
              strokeDasharray="3 4"
            />
            <XAxis
              dataKey="day"
              axisLine={false}
              tickLine={false}
              minTickGap={22}
              tickMargin={12}
              tickFormatter={(v) => v.slice(5)}
            />
            <YAxis axisLine={false} tickLine={false} allowDecimals={false} />
            {tip}
            {bars ? (
              [
                <Bar
                  key="joins"
                  dataKey="joins"
                  fill={color}
                  radius={[3, 3, 0, 0]}
                />,
                <Bar
                  key="leaves"
                  dataKey="leaves"
                  fill={colors[4]}
                  radius={[3, 3, 0, 0]}
                />,
              ]
            ) : (
              <Area
                type="monotone"
                dataKey={field}
                stroke={color}
                strokeWidth={2.4}
                fill={"url(#fill" + field + ")"}
              />
            )}
          </Chart>
        </Frame>
      </div>
      {bars && (
        <small className="legend">
          <i style={{ background: color }} />
          Joins
          <i style={{ background: colors[4] }} />
          Leaves
        </small>
      )}
    </Box>
  );
}
export function Heat({ hours }) {
  const max = Math.max(1, ...hours.map((h) => h.messages));
  return (
    <Box title="Messages by hour" aside={<small>UTC · 30 days</small>}>
      <div className="heat">
        {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d, i) => (
          <React.Fragment key={d}>
            <small>{d}</small>
            {Array.from({ length: 24 }, (_, j) => {
              const n =
                hours.find((h) => h.weekday === i + 1 && h.hour === j)
                  ?.messages || 0;
              return (
                <i
                  key={j}
                  title={d + " " + j + ":00 · " + number(n)}
                  style={{
                    background:
                      "rgba(0,126,104," + (0.07 + (0.93 * n) / max) + ")",
                  }}
                />
              );
            })}
          </React.Fragment>
        ))}
      </div>
      <div className="flex justify-between ml-9 mt-2">
        {["00", "06", "12", "18", "23"].map((h) => (
          <small key={h}>{h}</small>
        ))}
      </div>
    </Box>
  );
}
export function Split({ data }) {
  return (
    <Box title="Moderation" aside={<small>Last 30 days</small>}>
      {data.length ? (
        <div className="flex items-center gap-5">
          <div className="w-1/2 h-44">
            <Frame>
              <PieChart>
                <Pie
                  data={data}
                  dataKey="count"
                  nameKey="action"
                  innerRadius="66%"
                  outerRadius="95%"
                  stroke="none"
                  paddingAngle={3}
                >
                  {data.map((a, i) => (
                    <Cell key={a.action} fill={colors[i]} />
                  ))}
                </Pie>
                {tip}
              </PieChart>
            </Frame>
          </div>
          <div className="flex-1">
            {data.map((a, i) => (
              <div
                key={a.action}
                className="flex justify-between py-1 capitalize"
              >
                <span style={{ color: colors[i] }}>{a.action}</span>
                {number(a.count)}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <Empty />
      )}
    </Box>
  );
}
