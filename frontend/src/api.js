import { useEffect, useState, createContext, useContext } from "react";
export const Context = createContext({});
export const useApp = () => useContext(Context);
let miniToken;
export function setMiniToken(value) {
  miniToken = value;
}
export async function request(
  path,
  data,
  method = data === undefined ? "GET" : "POST",
  signal,
) {
  const r = await fetch("/api" + path, {
    method,
    signal,
    credentials: location.pathname === "/app" ? "omit" : "same-origin",
    headers: {
      ...(miniToken ? { Authorization: "Bearer " + miniToken } : {}),
      "X-Aegis": "1",
      "Content-Type": "application/json",
    },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    if (r.status === 401 && path != "/me")
      window.dispatchEvent(new Event("logout"));
    throw Error(
      Array.isArray(d.detail) ? d.detail[0].msg : d.detail || "Request failed",
    );
  }
  return r;
}
export async function api(...args) {
  return (await request(...args)).json();
}
export function useData(path, ms = 0) {
  const { revision } = useApp(),
    [resource, set] = useState({});
  useEffect(() => {
    if (!path) return;
    let closed = false;
    async function load() {
      try {
        const data = await api(path);
        if (!closed) set({ data, path });
      } catch (e) {
        if (!closed) set({ error: e.message, path });
      }
    }
    load();
    const id = ms && setInterval(load, ms);
    return () => {
      closed = true;
      clearInterval(id);
    };
  }, [path, revision, ms]);
  return path === resource.path ? resource : {};
}
export const pretty = (x) =>
  x.replaceAll("_", " ").replace(/^./, (s) => s.toUpperCase());
export const date = (x) =>
  x
    ? new Date(x).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "—";
export const number = (x) => Number(x || 0).toLocaleString();
export const download = (name, data) => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    data instanceof Blob
      ? data
      : new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
