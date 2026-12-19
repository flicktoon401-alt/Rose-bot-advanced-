"""Owner-controlled access to interactive tools. Background group safety remains on."""

import json
import time

from . import db, config, plans

# label, section, bot commands (normalized), settings
FEATURES = {}
COMMANDS = {}
SETTINGS = {}


def feature(key, label, group, commands="", settings=""):
    FEATURES[key] = dict(label=label, group=group)
    COMMANDS.update(dict.fromkeys(commands.split(), key))
    SETTINGS.update(dict.fromkeys(settings.split(), key))


group = "Automation"
feature(
    "ai",
    "AI moderation settings",
    group,
    settings="ai_moderation ai_threshold ai_action",
)
feature("faq", "AI answers & knowledge", group, "faq", "ai_faq")
feature("schedule", "Scheduled posts & reminders", group, "schedule remind")
feature("broadcast", "Broadcasts", group)
feature("giveaway", "Giveaways & rerolls", group, "giveaway reroll")
feature("invite", "Invite campaigns", group, "invite")
feature("filters", "Auto-reply editor", group, "filter stop", "delete_trigger")
feature("notes", "Notes editor", group, "save clear", "private_notes")
feature(
    "greetings",
    "Welcome & goodbye editor",
    group,
    "setwelcome setgoodbye",
    "welcome goodbye clean_welcome clean_service auto_delete",
)
feature("rules", "Rules editor", group, "setrules", "rules private_rules")
group = "Protection"
feature("locks", "Content locks", group, "lock unlock", "lock_warn")
feature("blocklist", "Blocklist editor", group, "block unblock")
feature("allowlist", "Allowlist editor", group, "allow disallow")
feature(
    "flood",
    "Anti-flood settings",
    group,
    "flood",
    "flood_count flood_window flood_mode",
)
feature(
    "raid",
    "Raid protection controls",
    group,
    "raid",
    "raid_mode raid_threshold raid_window raid_duration",
)
feature(
    "verification",
    "Captcha & onboarding",
    group,
    "captcha",
    "captcha captcha_timeout captcha_text welcome_mute accept_rules intro_question",
)
feature("night", "Night mode", group, settings="night_mode night_start night_end")
feature(
    "slow", "Busy-hour slow mode", group, settings="slow_seconds busy_start busy_end"
)
feature(
    "warnings",
    "Warning policy",
    group,
    "warnlimit warnmode",
    "warn_limit warn_mode penalty_seconds",
)
group = "Management"
feature(
    "federation",
    "Federation management",
    group,
    "newfed joinfed leavefed fedadmin unfedadmin fban unfban fedexport fedimport",
)
feature("backup", "Backup & restore", group, "export import")
feature("roles", "Internal roles", group, "role")
feature("disabled_commands", "Command controls", group, "disable enable")
feature("log_channel", "Log channel", group, settings="log_channel")
feature("export_log", "Moderation CSV export", group)
feature("purge", "Bulk message deletion", group, "purge")
feature("pin", "Pin management", group, "pin unpin unpinall")
feature("usernote", "Member notes", group, "usernote")
feature("approve", "Member approvals", group, "approve unapprove")
feature("dashboard", "Group analytics dashboard", group)
group = "Community"
feature(
    "xp",
    "XP & level settings",
    group,
    "resetxp",
    "xp xp_cooldown level_alerts top_post",
)
feature("rank", "Member rank", group, "rank")
feature("leaderboard", "Group XP leaderboard", group, "leaderboard")
feature("rep", "Give reputation", group, "rep")
feature("info", "Member info command", group, "info")
feature("personal", "Personal group statistics", group)

EVENT = "premium_locks"
_cache = None


class Locked(PermissionError):
    def __init__(self, key):
        self.key = key
        super().__init__(
            FEATURES[key]["label"] + " requires Yuki Pro. Open /premium to see plans."
        )


async def read(fresh=False):
    global _cache
    async with db.locks["feature_read"]:
        if not fresh and _cache and _cache[0] > time.monotonic():
            return _cache[1]
        rows = await db.get(
            "mod_log",
            chat_id="is.null",
            action="eq." + EVENT,
            source="eq.web",
            select="id,reason",
            order="created_at.desc,id.desc",
            limit=1,
        )
        policy = (
            (rows[0]["id"], frozenset(json.loads(rows[0]["reason"])))
            if rows
            else ("initial", frozenset())
        )
        _cache = (time.monotonic() + 30, policy)
        return policy


async def update(user, revision, locked):
    global _cache
    if set(locked) - FEATURES.keys():
        raise ValueError("Unknown feature.")
    async with db.locks["feature_write"]:
        if (await read(True))[0] != revision:
            return None
        row = await db.log(
            None,
            user.actor,
            EVENT,
            reason=json.dumps(sorted(set(locked))),
            source="web",
        )
        async with db.locks["feature_read"]:
            _cache = (time.monotonic() + 30, (row["id"], frozenset(locked)))
        return row["id"]


async def require(uid, *keys):
    requested = set(keys) & FEATURES.keys()
    if not requested or uid == config.OWNER:
        return
    unavailable = await restricted(uid, requested)
    if unavailable:
        raise Locked(sorted(unavailable)[0])


async def restricted(uid, requested=None):
    if uid == config.OWNER:
        return set()
    locked = (await read())[1] & (
        requested if requested is not None else FEATURES.keys()
    )
    if locked and await plans.orders_available() and await plans.entitlement_for(uid):
        return set()
    return locked


async def settings(uid, changes):
    await require(uid, *(SETTINGS.get(k) for k in changes))
