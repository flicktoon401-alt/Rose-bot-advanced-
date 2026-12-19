from .. import config, db
from .. import utils as t
from ..keyboards import keys

pending = {}


async def groups(u, web=True):
    rows = await db.all_rows(
        "groups", active="eq.true", select="chat_id,title,member_count", order="chat_id"
    )
    if u == config.OWNER:
        return [{**g, "role": "owner"} for g in rows]
    result = []
    for g in rows:
        try:
            r = await t.role(g["chat_id"], u, web=web)
        except (t.TelegramBadRequest, t.TelegramForbiddenError):
            continue
        if r:
            result.append({**g, "role": r})
    return result


async def menu(u):
    return keys(
        *[[(g["title"], f"pm:{g['chat_id']}:0")] for g in await groups(u, web=False)],
        [("Web dashboard", config.PANEL)],
    )


def page(c, s, i):
    rows = []
    fields = list(config.Settings.model_fields)
    start = i * 6
    for k in fields[start : start + 6]:
        v = getattr(s, k)
        label = k.replace("_", " ").title()
        prefix = f"pm:{c}:{i}:{k}:"
        if type(v) is bool:
            line = [(label + (" · On" if v else " · Off"), prefix + "toggle")]
        elif type(v) is int:
            line = [
                ("−", prefix + "down"),
                (f"{label} · {v}", prefix + "edit"),
                ("+", prefix + "up"),
            ]
        else:
            line = [(f"{label} · {str(v)[:20] or 'Edit'}", prefix + "edit")]
        rows.append(line)
    rows.append(
        [
            ("‹ Previous", f"pm:{c}:{(i - 1) % ((len(fields) + 5) // 6)}"),
            ("Next ›", f"pm:{c}:{(i + 1) % ((len(fields) + 5) // 6)}"),
        ]
    )
    rows.append([("Actions", f"actions:{c}:0"), ("Content & analytics", config.PANEL)])
    return keys(*rows)


async def panel(q, parts):
    c = int(parts[1])
    i = int(parts[2])
    u = q.from_user.id
    role = await t.role(c, u, fresh=True)
    if not role:
        raise PermissionError("Admin access required.")
    await db.put("connections", user_id=u, chat_id=c)
    g = await db.group(c)
    s = g["s"]
    if parts[0] == "actions" or role == "moderator":
        from .commands import COMMANDS

        cmds = (
            [
                x
                for x in COMMANDS
                if x
                not in (
                    "panel",
                    "connect",
                    "start",
                    "report",
                    "kickme",
                    "dban",
                    "dmute",
                )
            ]
            if role != "moderator"
            else ["warn", "mute", "tmute"]
        )
        buttons = [(k, f"run:{c}:{k}") for k in cmds[i : i + 12]]
        return await q.message.edit_text(
            "Choose an action",
            reply_markup=keys(
                *[buttons[j : j + 3] for j in range(0, len(buttons), 3)],
                [
                    ("More", f"actions:{c}:{i + 12 if i + 12 < len(cmds) else 0}"),
                    ("Settings", f"pm:{c}:0"),
                ],
            ),
        )
    if len(parts) > 3:
        k, op = parts[3:]
        v = getattr(s, k)
        if op == "edit":
            pending[u] = (c, k)
            schema = config.Settings.model_json_schema()["properties"][k]
            return await q.message.answer(
                "Send a new value for "
                + k
                + " or /cancel. "
                + ", ".join(schema.get("enum", []))
            )
        s = await db.settings(
            c, {k: not v if op == "toggle" else v + (1 if op == "up" else -1)}
        )
        await db.log(c, (u, q.from_user.full_name), "setting", reason=k)
    await q.message.edit_text(
        f"{g['title']} · {g['member_count']} members\n{role.title()} · Settings {i + 1}",
        reply_markup=page(c, s, i),
    )
