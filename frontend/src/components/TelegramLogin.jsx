import React, { useEffect, useRef, useState } from "react";
import { api } from "../api";
export default function TelegramLogin() {
  const ref = useRef(),
    [error, set] = useState("");
  useEffect(() => {
    let alive = true;
    window.telegramLogin = async (user) => {
      try {
        await api("/auth/login", user);
        location.reload();
      } catch (e) {
        set(e.message);
      }
    };
    api("/auth/bot")
      .then(({ username }) => {
        if (!alive) return;
        const el = document.createElement("script");
        el.async = true;
        el.src = "https://telegram.org/js/telegram-widget.js?22";
        Object.assign(el.dataset, {
          telegramLogin: username,
          size: "large",
          radius: "12",
          onauth: "telegramLogin(user)",
        });
        el.onerror = () =>
          set(
            "Telegram Login could not load. Check your connection and reload.",
          );
        ref.current?.append(el);
      })
      .catch((e) => set(e.message));
    return () => {
      alive = false;
      delete window.telegramLogin;
    };
  }, []);
  return (
    <>
      <div ref={ref} className="min-h-12" />
      {error && <div className="error">{error}</div>}
    </>
  );
}
