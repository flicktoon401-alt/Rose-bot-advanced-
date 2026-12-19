import { Paywall } from "../components/Paywall";
import React, { useState, useEffect } from "react";
import { Trash2, Plus } from "lucide-react";
import { api, request, useApp, useData, date, pretty, download } from "../api";
import { Data, Box, Toggle, Table, Modal, Submit } from "../components/common";
import { Composer, Preview } from "../components/Composer";
function Fields({ d, title, fields }) {
  const { mutate, locked, fields: byKey } = useApp(),
    [changes, set] = useState({});
  const save = async (patch) => {
    if (await mutate("/settings", patch, "PATCH")) set({});
  };
  return (
    <Box title={title}>
      <div className="fields">
        {fields.split(" ").map((k) => {
          if (locked?.[byKey?.[k]])
            return fields.split(" ").find((x) => byKey[x] === byKey[k]) ===
              k ? (
              <Paywall key={k} feature={byKey[k]} />
            ) : null;
          const f = d.schema[k],
            v = changes[k] ?? d.settings[k],
            update = (x) => set({ ...changes, [k]: x });
          const range = [
            "flood_count",
            "flood_window",
            "ai_threshold",
          ].includes(k);
          return (
            <label key={k} className={f.type === "boolean" ? "control" : ""}>
              {pretty(k)}
              {range ? " · " + v : ""}
              {f.type === "boolean" ? (
                <Toggle label={k} on={v} onChange={update} />
              ) : f.enum ? (
                <select value={v} onChange={(e) => update(e.target.value)}>
                  {f.enum.map((opt) => (
                    <option key={opt}>{opt}</option>
                  ))}
                </select>
              ) : (
                <input
                  type={
                    range ? "range" : f.type === "integer" ? "number" : "text"
                  }
                  min={f.minimum}
                  max={f.maximum}
                  value={v}
                  onChange={(e) =>
                    update(
                      f.type === "integer"
                        ? Number(e.target.value)
                        : e.target.value,
                    )
                  }
                />
              )}
            </label>
          );
        })}
      </div>
      {!!Object.keys(changes).length && (
        <div className="mt-4">
          <Submit onClick={() => save(changes)} />
        </div>
      )}
    </Box>
  );
}
function Grid({ d, table, list, title }) {
  const { mutate } = useApp(),
    [patch, set] = useState({});
  useEffect(() => set({}), [d]);
  return (
    <Box title={title}>
      <div className="fields">
        {list.map((k) => {
          const orig = d[table].some((r) => r.name === k),
            disabled = table === "disabled_commands",
            v = patch[k] ?? (disabled ? !orig : orig);
          return (
            <div className="control" key={k}>
              {disabled ? "/" : ""}
              {k}
              <Toggle
                label={k}
                on={v}
                onChange={async (x) => {
                  set((p) => ({ ...p, [k]: x }));
                  const ok = await mutate(
                    "/items/" + table + "?delete=" + (disabled ? x : !x),
                    { name: k },
                  );
                  set((p) => ({ ...p, [k]: ok ? x : v }));
                }}
              />
            </div>
          );
        })}
      </div>
    </Box>
  );
}
function List({ d, table }) {
  const { mutate } = useApp(),
    [name, set] = useState(""),
    [action, choose] = useState("delete"),
    block = table === "blocklist";
  return (
    <Box title={pretty(table)}>
      <div className="row">
        <input
          value={name}
          placeholder={
            block
              ? "Pattern, e.g. free*coins"
              : "domain.org, @channel or bot ID"
          }
          onChange={(e) => set(e.target.value)}
        />
        {block && (
          <select onChange={(e) => choose(e.target.value)}>
            {["delete", "warn", "mute", "ban"].map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        )}
        <button
          disabled={!name}
          onClick={async () => {
            if (await mutate("/items/" + table, { name, action })) set("");
          }}
        >
          <Plus />
          Add
        </button>
      </div>
      {d[table].map((r) => (
        <div className="line" key={r.name}>
          {r.name} {r.action}
          <button
            aria-label="Remove"
            onClick={() =>
              mutate("/items/" + table + "?delete=true", { name: r.name })
            }
          >
            <Trash2 />
          </button>
        </div>
      ))}
    </Box>
  );
}
function Greetings({ d, k }) {
  const [text, set] = useState(d.settings[k]),
    { mutate } = useApp();
  return (
    <Box title={pretty(k)}>
      <Composer value={text} set={set} />
      <Submit onClick={() => mutate("/settings", { [k]: text }, "PATCH")} />
    </Box>
  );
}
function Library({ d, table }) {
  const { mutate, base } = useApp(),
    [item, set] = useState({}),
    [sample, test] = useState("");
  const match = d[table].find((r) =>
    r.name
      .split("|")
      .some((x) =>
        table === "notes"
          ? sample.toLowerCase() === "#" + x
          : new RegExp(
              "(?<![\\p{L}\\p{N}_])" +
                x.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&") +
                "(?![\\p{L}\\p{N}_])",
              "iu",
            ).test(sample),
      ),
  );
  const path = "/items/" + table;
  return (
    <Box title={pretty(table)}>
      <Table
        cols={["Name", "Message", "Media", ""]}
        rows={d[table].map((r) => [
          r.name,
          r.body,
          r.media?.kind,
          <div className="row">
            <button onClick={() => set(r)}>Edit</button>
            <button
              onClick={() => mutate(path + "?delete=true", { name: r.name })}
            >
              Remove
            </button>
          </div>,
        ])}
      />
      <div className="mt-5 stack">
        <input
          value={item.name || ""}
          placeholder={
            table === "notes" ? "Note name" : "Triggers separated by |"
          }
          onChange={(e) => set({ ...item, name: e.target.value })}
        />
        {item.media?.id &&
          d[table].some(
            (r) => r.name === item.name && r.media?.id === item.media.id,
          ) && (
            <Attachment
              item={item}
              url={
                base + "/media/" + table + "/" + encodeURIComponent(item.name)
              }
            />
          )}
        <Composer
          value={item.body || ""}
          set={(body) => set({ ...item, body })}
          media={item.media}
          attach={(media) => set({ ...item, media })}
        />
        <Submit
          onClick={async () => {
            if (
              await mutate(path, {
                ...item,
                media: item.media?.id ? item.media : null,
              })
            )
              set({});
          }}
        >
          Save reply
        </Submit>
        <input
          placeholder={table === "notes" ? "Try #name" : "Test a trigger…"}
          value={sample}
          onChange={(e) => test(e.target.value)}
        />
        {sample &&
          (match ? (
            <Preview text={match.body} media={match.media} />
          ) : (
            <small>No matching reply</small>
          ))}
      </div>
    </Box>
  );
}
function Attachment({ item, url: path }) {
  const [src, set] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    let uri;
    request(path, undefined, "GET", controller.signal)
      .then((r) => r.blob())
      .then((data) => {
        if (controller.signal.aborted) return;
        uri = URL.createObjectURL(data);
        set({ path, uri });
      })
      .catch((e) => {
        if (!controller.signal.aborted) set({ path, error: e.message });
      });
    return () => {
      controller.abort();
      if (uri) URL.revokeObjectURL(uri);
    };
  }, [path, item.media.id]);
  if (src?.path !== path) return <small>Loading preview…</small>;
  if (src.error) return <small>{src.error}</small>;
  const url = src.uri;
  const k = item.media.kind;
  return ["photo", "sticker"].includes(k) ? (
    <img className="max-h-40" src={url} alt={k} />
  ) : ["audio", "voice"].includes(k) ? (
    <audio controls src={url} />
  ) : k === "document" ? (
    <a href={url} download="attachment">
      Download attachment
    </a>
  ) : (
    <video controls className="max-h-40" src={url} />
  );
}
function Raid() {
  const { base, mutate } = useApp();
  return (
    <Data resource={useData(base + "/raid", 15000)}>
      {(r) => (
        <Box title="Manual raid protection">
          <div className="row">
            <button onClick={() => mutate("/raid?enable=true", {})}>
              Activate
            </button>
            <button onClick={() => mutate("/raid?enable=false", {})}>
              Turn off
            </button>
            <small>
              {new Date(r.expires_at) > new Date()
                ? "Active until " + date(r.expires_at)
                : "Inactive"}
            </small>
          </div>
        </Box>
      )}
    </Data>
  );
}
function Restrictions() {
  const { base, mutate, readonly } = useApp();
  return (
    <Data resource={useData(base + "/restrictions", 30000)}>
      {(data) =>
        ["bans", "mutes"].map((k) => (
          <Box key={k} title={"Active " + k}>
            <Table
              cols={["ID", "Reason", "Remaining", ""]}
              rows={data[k].map((r) => [
                r.user_id,
                r.reason,
                r.expires_at
                  ? Math.max(
                      0,
                      Math.ceil((new Date(r.expires_at) - Date.now()) / 60000),
                    ) + " min"
                  : "Permanent",
                !readonly && (
                  <button
                    onClick={() =>
                      mutate("/members/" + r.user_id, {
                        action: "un" + k.slice(0, -1),
                      })
                    }
                  >
                    Lift
                  </button>
                ),
              ])}
            />
          </Box>
        ))
      }
    </Data>
  );
}
function Federation() {
  const { base, mutate, notify } = useApp(),
    [action, choose] = useState("newfed"),
    [arg, set] = useState("");
  return (
    <Data resource={useData(base + "/federation")}>
      {(f) => (
        <Box title="Federation">
          <p>
            {f.id
              ? f.name + " · " + f.id
              : "Create or join a federation to share bans."}
          </p>
          <div className="row">
            <select onChange={(e) => choose(e.target.value)}>
              {[
                "newfed",
                "joinfed",
                "leavefed",
                "fedadmin",
                "unfedadmin",
                "fban",
                "unfban",
              ].map((x) => (
                <option key={x} value={x}>
                  {
                    {
                      newfed: "Create federation",
                      joinfed: "Join federation",
                      leavefed: "Leave federation",
                      fedadmin: "Add admin",
                      unfedadmin: "Remove admin",
                      fban: "Ban across groups",
                      unfban: "Lift shared ban",
                    }[x]
                  }
                </option>
              ))}
            </select>
            <input
              value={arg}
              placeholder="Name, federation ID or user ID reason | proof"
              onChange={(e) => set(e.target.value)}
            />
            <button onClick={() => mutate("/federation", { action, arg })}>
              Apply
            </button>
          </div>
          {f.id && (
            <>
              <p>
                Admins ·{" "}
                {[f.owner_id, ...f.admins.map((r) => r.user_id)].join(", ")}
              </p>
              <Table
                cols={["ID", "Reason", "Proof"]}
                rows={f.bans.map((r) => [r.user_id, r.reason, r.proof])}
              />
              <div className="row">
                <button
                  onClick={async () => {
                    try {
                      download(
                        "bans.json",
                        await api(base + "/federation", {
                          action: "fedexport",
                        }),
                      );
                    } catch (e) {
                      notify(e.message, true);
                    }
                  }}
                >
                  Export bans
                </button>
                <Upload
                  label="Import bans"
                  onFile={(items) =>
                    mutate("/federation", { action: "fedimport", items })
                  }
                />
              </div>
            </>
          )}
        </Box>
      )}
    </Data>
  );
}
function Upload({ label, onFile }) {
  const { notify } = useApp();
  return (
    <label className="btn">
      {label}
      <input
        hidden
        type="file"
        accept=".json"
        onChange={async (e) => {
          try {
            await onFile(JSON.parse(await e.target.files[0].text()));
          } catch {
            notify("Could not read JSON.", true);
          }
        }}
      />
    </label>
  );
}
function General({ d }) {
  const { base, mutate, group, id } = useApp(),
    [show, modal] = useState(false),
    [input, set] = useState(""),
    [u, who] = useState(""),
    [role, choose] = useState("moderator");
  return (
    <>
      <Fields
        d={d}
        title="Preferences"
        fields="language timezone log_channel anon_admin"
      />
      <Fields
        d={d}
        title="Quiet hours"
        fields="night_mode night_start night_end slow_seconds busy_start busy_end"
      />
      <Paywall feature="disabled_commands">
        <Grid
          d={d}
          table="disabled_commands"
          title="Enabled commands"
          list={d.commands.filter(
            (x) => !["panel", "help", "enable", "connect", "start"].includes(x),
          )}
        />
      </Paywall>
      {group.role === "owner" && (
        <Paywall feature="roles">
          <Box title="Internal roles">
            <div className="row">
              <input
                placeholder="User ID"
                value={u}
                onChange={(e) => who(e.target.value)}
              />
              <select onChange={(e) => choose(e.target.value)}>
                <option>moderator</option>
                <option>admin</option>
                <option>remove</option>
              </select>
              <button
                onClick={() =>
                  mutate(
                    "/roles/" + encodeURIComponent(u) + "?role=" + role,
                    {},
                  )
                }
              >
                Assign
              </button>
            </div>
            {d.roles.map((r) => (
              <p key={r.user_id}>
                {r.user_id} · {r.role}
              </p>
            ))}
          </Box>
        </Paywall>
      )}
      <Paywall feature="backup">
        <Box title="Backup">
          <div className="row">
            <button
              onClick={async () =>
                download("settings.json", await api(base + "/backup"))
              }
            >
              Download JSON
            </button>
            <Upload
              label="Restore JSON"
              onFile={(data) => mutate("/backup", data)}
            />
          </div>
        </Box>
      </Paywall>
      {group.role === "owner" && (
        <Box title="Danger zone">
          <button className="danger" onClick={() => modal(true)}>
            Reset group data
          </button>
        </Box>
      )}
      {show && (
        <Modal title="Delete all group data?" close={() => modal(false)}>
          <p>
            All saved settings, history, roles, schedules and member records
            will be erased. Telegram restrictions remain in place. Type {id} to
            confirm.
          </p>
          <input value={input} onChange={(e) => set(e.target.value)} />
          <button
            className="danger mt-4"
            disabled={input !== id}
            onClick={async () => {
              if (await mutate("/reset?confirm=" + id, {}, "DELETE"))
                modal(false);
            }}
          >
            Permanently reset
          </button>
        </Modal>
      )}
    </>
  );
}
function Editors({ d }) {
  const { page, readonly, mutate } = useApp(),
    [body, set] = useState(d.knowledge);
  useEffect(() => set(d.knowledge), [d.knowledge]);
  return (
    <div className="stack">
      {readonly && <p>Moderator access · settings are read-only.</p>}
      <fieldset disabled={readonly} className="stack">
        {page === 3 && (
          <>
            <Paywall feature="locks">
              <Grid
                d={d}
                table="locks"
                list={d.lock_types}
                title="Content locks"
              />
            </Paywall>
            <Fields
              d={d}
              title="Enforcement"
              fields="lock_warn penalty_seconds"
            />
            <Paywall feature="blocklist">
              <List table="blocklist" d={d} />
            </Paywall>
            <Paywall feature="allowlist">
              <List table="allowlist" d={d} />
            </Paywall>
            <Fields
              d={d}
              title="Antiflood"
              fields="flood_count flood_window flood_mode"
            />
            <small>
              Set count to 0 to disable, or window to 0 for consecutive
              messages.
            </small>
            <Fields
              d={d}
              title="Verification"
              fields="captcha captcha_timeout captcha_text welcome_mute accept_rules intro_question"
            />
            <Paywall feature="raid">
              <Raid />
            </Paywall>
            <Fields
              d={d}
              title="Raid protection"
              fields="raid_threshold raid_window raid_duration raid_mode"
            />
            <Fields
              d={d}
              title={
                d.ai_available
                  ? "Gemini moderation"
                  : "Gemini · API key required"
              }
              fields="ai_moderation ai_action ai_threshold ai_faq"
            />
            <Paywall feature="faq">
              <Box title="FAQ knowledge">
                <textarea
                  rows="5"
                  value={body}
                  onChange={(e) => set(e.target.value)}
                />
                <Submit onClick={() => mutate("/knowledge", { body })} />
              </Box>
            </Paywall>
          </>
        )}
        {page === 4 && (
          <>
            <Fields
              d={d}
              title="Delivery"
              fields="clean_welcome clean_service auto_delete private_rules"
            />
            {["welcome", "goodbye", "rules"].map((k) => (
              <Paywall key={k} feature={k === "rules" ? "rules" : "greetings"}>
                <Greetings key={k + d.settings[k]} d={d} k={k} />
              </Paywall>
            ))}
          </>
        )}
        {page === 5 && (
          <>
            <Fields
              d={d}
              title="Reply behavior"
              fields="private_notes delete_trigger"
            />
            <Paywall feature="notes">
              <Library d={d} table="notes" />
            </Paywall>
            <Paywall feature="filters">
              <Library d={d} table="filters" />
            </Paywall>
          </>
        )}
        {page === 6 && (
          <>
            <Fields
              d={d}
              title="Warnings"
              fields="warn_limit warn_mode penalty_seconds"
            />
            <Restrictions />
            <Paywall feature="federation">
              <Federation />
            </Paywall>
          </>
        )}
        {page === 9 && <General d={d} />}
      </fieldset>
    </div>
  );
}
export { Fields };
export default function Settings() {
  const { base, refresh } = useApp();
  useEffect(() => {
    // EventSource cannot attach a Mini App session header.
    const controller = new AbortController();
    let timer;
    async function listen() {
      try {
        const response = await request(
          base + "/changes",
          undefined,
          "GET",
          controller.signal,
        );
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let pending = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          const chunks = (
            pending + decoder.decode(value, { stream: true })
          ).split("\n\n");
          pending = chunks.pop();
          if (chunks.includes("data: refresh")) refresh();
        }
      } catch {
        if (controller.signal.aborted) return;
      }
      if (!controller.signal.aborted) timer = setTimeout(listen, 3000);
    }
    listen();
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [base]);
  return (
    <Data resource={useData(base + "/settings")}>
      {(d) => <Editors d={d} />}
    </Data>
  );
}
