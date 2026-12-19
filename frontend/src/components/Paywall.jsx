import React from "react";
import { ArrowUpRight, LockKeyhole } from "lucide-react";
import { useApp } from "../api";
export function Paywall({ feature, children }) {
  const { locked, navigate } = useApp();
  if (!locked?.[feature]) return children;
  return (
    <button className="gate" onClick={() => navigate(12)}>
      <span className="tool-badge">
        <LockKeyhole />
      </span>
      <span>
        <b>{locked[feature]}</b>
        <small>Unlock with Yuki Pro</small>
      </span>
      <ArrowUpRight />
    </button>
  );
}
