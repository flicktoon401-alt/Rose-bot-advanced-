import React, { useState } from "react";
import { X, ChevronLeft, ChevronRight, Inbox, Check } from "lucide-react";
export function Data({ resource, children }) {
  if (resource.error) return <div className="box error">{resource.error}</div>;
  if (resource.data === undefined)
    return (
      <div className="grid gap-4 animate-pulse">
        <div className="box h-32" />
        <div className="box h-72" />
      </div>
    );
  return children(resource.data);
}
export function Box({ title, aside, children, className = "" }) {
  return (
    <section className={"box " + className}>
      {title && (
        <div className="flex justify-between items-center gap-2 mb-5">
          <h2>{title}</h2>
          {aside}
        </div>
      )}
      {children}
    </section>
  );
}
export function Toggle({ on, onChange, label }) {
  return (
    <button
      type="button"
      role="switch"
      aria-label={label}
      aria-checked={!!on}
      className={"switch " + (on ? "on" : "")}
      onClick={() => onChange(!on)}
    >
      <i />
    </button>
  );
}
export function Table({ cols, rows = [], onRow }) {
  return rows.length ? (
    <div className="overflow-auto">
      <table>
        <thead>
          <tr>
            {cols.map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={i}
              onClick={() => onRow?.(i)}
              className={onRow ? "cursor-pointer" : ""}
            >
              {row.map((cell, j) => (
                <td key={j}>{cell ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty />
  );
}
export function Empty({ text = "Nothing to show yet" }) {
  return (
    <div className="empty">
      <Inbox size={20} />
      {text}
    </div>
  );
}
export function Modal({ title, close, children, drawer = false }) {
  return (
    <div
      className="veil"
      onMouseDown={(e) => e.currentTarget === e.target && close()}
    >
      <section
        role="dialog"
        aria-label={title}
        className={drawer ? "drawer" : "dialog"}
      >
        <div className="flex justify-between items-center mb-6">
          <h2>{title}</h2>
          <button aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
export function Pager({ page, set, next }) {
  return (
    <div className="flex justify-end items-center mt-4 gap-2">
      <button disabled={!page} onClick={() => set(page - 1)}>
        <ChevronLeft />
      </button>
      {page + 1}
      <button disabled={!next} onClick={() => set(page + 1)}>
        <ChevronRight />
      </button>
    </div>
  );
}
export function Submit({ children = "Save changes", onClick }) {
  const [busy, set] = useState(false);
  return (
    <button
      className="primary"
      disabled={busy}
      onClick={async () => {
        set(true);
        try {
          await onClick();
        } finally {
          set(false);
        }
      }}
    >
      <Check />
      {busy ? "Saving…" : children}
    </button>
  );
}
