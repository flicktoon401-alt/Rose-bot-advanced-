import React from "react";
import { Crown, ArrowUpRight, LockKeyhole } from "lucide-react";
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
export function Discover() {
  const { navigate } = useApp();
  return (
    <div className="discover">
      <button onClick={() => navigate(12)}>
        <Crown />
        <span>
          Yuki Pro<small>Explore plans</small>
        </span>
        <ArrowUpRight />
      </button>
      <button onClick={() => navigate(13)}>
        <span className="mini-star">★</span>
        <span>
          Donate<small>Top supporters</small>
        </span>
        <ArrowUpRight />
      </button>
    </div>
  );
}
