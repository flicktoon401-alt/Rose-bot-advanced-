from .. import config, db
from .. import utils as t
from ..keyboards import keys, mini_app
from . import guide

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


async def picker(u, username):
    available = await groups(u, web=False)
    rows = [[(g["title"], f"pm:{g['chat_id']}:0")] for g in available]
    if available:
        text = "<b>My groups</b>\n\nSelect a group to open its settings and run commands from this chat."
    else:
        text = "<b>No groups connected yet</b>\n\nAdd Yuki as an administrator in a group you manage, then send /panel to refresh this list."
    return text, keys(
        *rows,
        [("Add Yuki to a Group", guide.add_link(username))],
        [("Main Menu", "guide:home"), ("Open Yuki", mini_app())],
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
    rows.append([("Actions", f"actions:{c}:0"), ("Dashboard", mini_app(c))])
    rows.append([("My Groups", "guide:groups"), ("Main Menu", "guide:home")])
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
                if x not in guide.NAVIGATION
                and x
                not in (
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
                [("My Groups", "guide:groups"), ("Main Menu", "guide:home")],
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
        from .. import premium

        await premium.settings(u, [k])
        s = await db.settings(
            c, {k: not v if op == "toggle" else v + (1 if op == "up" else -1)}
        )
        await db.log(c, (u, q.from_user.full_name), "setting", reason=k)
    await q.message.edit_text(
        f"{g['title']} · {g['member_count']} members\n{role.title()} · Settings {i + 1}",
        reply_markup=page(c, s, i),
    )


async def owner_panel():
    data = await db.rpc("global_stats")
    active = [g for g in data["groups"] if g["active"]]
    url = config.PANEL + "/owner"
    return (
        "<b>❄️ Yuki · Super Admin</b>\n\n"
        f"Connected groups  ·  <b>{len(active):,}</b>\n"
        f"Unique members recorded  ·  <b>{data['users']:,}</b>\n"
        f"Messages today (UTC)  ·  <b>{sum(g['messages'] for g in active):,}</b>\n\n"
        "Open your private dashboard to inspect activity, manage groups and schedule announcements. "
        "Use /owner to return here.",
        keys(
            [("Open Super Admin Panel", url)],
            [("Groups", url + "#groups"), ("User Directory", url + "#users")],
            [("Audit Log", url + "#audit"), ("System Health", url + "#system")],
            [("Plans", url + "#plans"), ("Feature locks", url + "#features")],
            [("Global Broadcast", url + "#broadcast")],
            [("Manage in Telegram", "guide:groups"), ("Main Menu", "guide:home")],
        ),
    )
