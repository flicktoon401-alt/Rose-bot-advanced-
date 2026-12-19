import React, { useRef, useState } from "react";
import { Bold, Italic, Code, Link2, Plus } from "lucide-react";
import { useApp } from "../api";
export function Preview({ text = "", media }) {
  const { group } = useApp();
  const values = {
    first: "Ari",
    last: "Silva",
    mention: "Ari",
    username: "@ari",
    chatname: group?.title,
    id: "123456",
    count: group?.member_count,
    rules: "Group rules",
  };
  return (
    <div className="telegram">
      {text.split("%%%").map((v, i) => {
        const buttons = [
          ...v.matchAll(/\[([^\]]+)\]\(buttonurl:\/\/([^)]+)\)/g),
        ];
        const body = v
          .replace(/\[([^\]]+)\]\(buttonurl:\/\/([^)]+)\)/g, "")
          .replace(/\{(\w+)\}/g, (m, k) => values[k] ?? m);
        return (
          <div key={i}>
            {media?.id && <small>Attached · {media.kind}</small>}
            <div className="bubble">
              {body
                .split(/(\*[^*]+\*|_[^_]+_|`[^`]+`)/)
                .map((part, j) =>
                  j % 2 === 0
                    ? part
                    : React.createElement(
                        { "*": "b", _: "i", "`": "code" }[part[0]],
                        { key: j },
                        part.slice(1, -1),
                      ),
                ) || " "}
            </div>
            {buttons.map(([full, label, url], j) => (
              <div key={j} title={url} className="telegramButton">
                {label} ↗
              </div>
            ))}
          </div>
        );
      })}
    </div>
  );
}
export function Composer({ value, set, media, attach, fillings = true }) {
  const ref = useRef(),
    [link, open] = useState(false),
    [label, name] = useState(""),
    [url, change] = useState("");
  function insert(x, end = "") {
    const el = ref.current,
      a = el.selectionStart,
      b = el.selectionEnd;
    set(value.slice(0, a) + x + value.slice(a, b) + end + value.slice(b));
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(b + x.length, b + x.length);
    });
  }
  return (
    <div className="composer">
      <div className="stack">
        <div className="row">
          {[
            [Bold, "*"],
            [Italic, "_"],
            [Code, "`"],
          ].map(([Icon, ch]) => (
            <button
              key={ch}
              aria-label={"Format " + ch}
              onClick={() => insert(ch, ch)}
            >
              <Icon />
            </button>
          ))}
          <button onClick={() => open(!link)}>
            <Link2 />
            Button
          </button>
          <button onClick={() => insert("\n%%%\n")}>
            <Plus />
            Variant
          </button>
        </div>
        {link && (
          <div className="row">
            <input
              placeholder="Button text"
              value={label}
              onChange={(e) => name(e.target.value)}
            />
            <input
              placeholder="https://…"
              value={url}
              onChange={(e) => change(e.target.value)}
            />
            <button
              disabled={!label || !url.startsWith("https://")}
              onClick={() => {
                insert("[" + label + "](buttonurl://" + url + ")");
                open(false);
              }}
            >
              Insert
            </button>
          </div>
        )}
        <textarea
          ref={ref}
          rows="5"
          placeholder="Write a message…"
          value={value}
          onChange={(e) => set(e.target.value)}
        />
        {fillings && (
          <div className="row">
            {"first last username mention chatname id count rules"
              .split(" ")
              .map((f) => (
                <button
                  className="token"
                  key={f}
                  onClick={() => insert("{" + f + "}")}
                >
                  {"{" + f + "}"}
                </button>
              ))}
          </div>
        )}
        {attach && (
          <div className="row">
            <select
              aria-label="Media type"
              value={media?.kind || "photo"}
              onChange={(e) => attach({ ...media, kind: e.target.value })}
            >
              {[
                "photo",
                "video",
                "sticker",
                "animation",
                "audio",
                "voice",
                "document",
              ].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <input
              placeholder="Telegram file ID (optional)"
              value={media?.id || ""}
              onChange={(e) =>
                attach({ kind: "photo", ...media, id: e.target.value })
              }
            />
          </div>
        )}
      </div>
      <Preview text={value} media={media} />
    </div>
  );
}
