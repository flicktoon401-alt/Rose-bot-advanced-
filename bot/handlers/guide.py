"""English onboarding and the command reference shared with Telegram's menu."""

from html import escape

from ..keyboards import keys, mini_app

# A short description for Telegram's command picker and a copyable usage example.
# Keep group actions as code in messages so tapping an example cannot run it.
TOPICS = {
    "Management": {
        "start": ("Meet Yuki and open the main menu", ""),
        "help": ("Browse commands and examples by topic", "warn"),
        "setup": ("Set up Yuki in a group", ""),
        "panel": ("Choose a group and manage its settings", ""),
        "premium": ("Browse Yuki Pro plans and premium tools", ""),
        "donate": ("Support Yuki with Stars and see top donors", ""),
        "dashboard": ("Open Yuki inside Telegram", ""),
        "commands": ("Open the command guide", ""),
        "id": ("Show your Telegram ID and, in a group, its chat ID", ""),
        "connect": ("Select a group to manage in private", "-1001234567890"),
        "info": ("View a member’s activity", "123456789"),
        "set": ("Change one group setting", "timezone Asia/Kolkata"),
        "role": ("Assign an internal role as the group owner", "123456789 moderator"),
        "disable": ("Turn off a command in this group", "rank"),
        "enable": ("Turn a command back on", "rank"),
        "export": ("Download the group’s settings as JSON", ""),
        "import": ("Restore settings from an attached JSON backup", ""),
        "faq": (
            "Save reference text for AI answers",
            "Our support hours are 9 am to 5 pm IST.",
        ),
        "usernote": (
            "Add a note to a member’s moderation history",
            "123456789 Contacted about spam",
        ),
        "resetxp": ("Reset a member’s XP and level", "123456789"),
    },
    "Warnings": {
        "report": ("Reply to a message to alert the admins", "Suspicious link"),
        "warn": ("Record a warning with a reason", "Repeated advertising"),
        "warns": ("Review active warnings", ""),
        "rmwarn": ("Remove the most recent active warning", ""),
        "resetwarns": ("Clear all active warnings", ""),
        "warnlimit": ("Set the warning threshold", "3"),
        "warnmode": ("Choose the action at the warning limit", "tmute"),
    },
    "Moderation": {
        "mute": ("Restrict a member from posting", "Spam"),
        "tmute": ("Mute a member temporarily", "30m Repeated links"),
        "unmute": ("Restore a member’s posting rights", ""),
        "ban": ("Remove a member and block rejoining", "Scam"),
        "tban": ("Temporarily ban a member", "3d Repeated violations"),
        "unban": ("Allow a banned member to rejoin", "123456789"),
        "kick": ("Remove a member who can then rejoin", ""),
        "kickme": ("Leave the group by asking Yuki to remove you", ""),
        "dban": ("Delete the replied message and ban its author", "Spam"),
        "dmute": ("Delete the replied message and mute its author", "Spam"),
        "sban": ("Ban without posting a confirmation", "Spam"),
        "stban": ("Temporarily ban without a confirmation", "2d"),
        "skick": ("Remove without posting a confirmation", ""),
        "smute": ("Mute without posting a confirmation", ""),
        "stmute": ("Temporarily mute without a confirmation", "1h"),
        "sunban": ("Unban without posting a confirmation", "123456789"),
        "sunmute": ("Unmute without posting a confirmation", ""),
        "swarn": ("Warn without posting a confirmation", "Spam"),
    },
    "Group Tools": {
        "promote": ("Promote a member with a custom title as owner", "Support"),
        "demote": ("Remove admin privileges as owner", ""),
        "adminlist": ("List group administrators", ""),
        "admincache": ("Refresh the administrator list", ""),
        "approve": ("Exempt a member from locks, blocklists and flood limits", ""),
        "unapprove": ("Remove a member’s exemption", ""),
        "approved": ("List exempt members", ""),
        "del": ("Delete the message you reply to", ""),
        "purge": ("Delete messages starting with the one you reply to", ""),
        "pin": ("Pin the message you reply to", ""),
        "unpin": ("Unpin the message you reply to", ""),
        "unpinall": ("Remove all pins in the group", ""),
        "pinned": ("Get a link to the pinned message", ""),
    },
    "Protection": {
        "lock": ("Block a type of content", "invitelink"),
        "unlock": ("Allow a type of content again", "invitelink"),
        "locks": ("List active content locks", ""),
        "block": ("Match a pattern and delete, warn, mute or ban", "free*coins warn"),
        "unblock": ("Remove a blocked pattern", "free*coins"),
        "blocklist": ("List blocked patterns", ""),
        "allow": ("Trust a domain, channel or bot", "example.org"),
        "disallow": ("Remove a trusted entry", "example.org"),
        "allowlist": ("List trusted entries", ""),
        "flood": ("Set a message count and time window in seconds", "6 10"),
        "captcha": ("Choose button, math, image or off", "math"),
        "raid": ("Enable raid protection for a duration or turn it off", "15m"),
    },
    "Content": {
        "rules": ("Read the group rules", ""),
        "setrules": ("Publish new group rules", "Be respectful. No unsolicited ads."),
        "setwelcome": (
            "Greet new members by name",
            "Welcome to {chatname}, {first}! Please read /rules.",
        ),
        "setgoodbye": ("Set a farewell message", "Thanks for joining us, {first}!"),
        "save": (
            "Save a note or reply to media to store it",
            "hours Support is open 9–5 IST.",
        ),
        "get": ("Retrieve a note by name", "hours"),
        "notes": ("List saved notes", ""),
        "clear": ("Remove a saved note", "hours"),
        "filter": (
            "Reply automatically to one or more keywords",
            "hi|hello Welcome, {first}!",
        ),
        "stop": ("Remove a filter using its original triggers", "hi|hello"),
        "filters": ("List automatic replies", ""),
    },
    "Community": {
        "rank": ("Check your level, XP and reputation", ""),
        "leaderboard": ("See the top members by XP", ""),
        "rep": ("Reply to thank another member once a day", ""),
        "giveaway": ("Set a duration, minimum XP and prize", "2d 100 Book voucher"),
        "reroll": ("Draw a different winner by giveaway ID", "giveaway-id"),
        "invite": ("Create a tracked invitation link", "April"),
        "schedule": (
            "Schedule a post with a delay and repeat interval",
            "1h 1d Daily check-in",
        ),
        "remind": ("Send a one-time reminder to the group", "30m Team meeting"),
    },
    "Federation": {
        "newfed": (
            "Create a federation and join it as group owner",
            "Community Network",
        ),
        "joinfed": ("Join a federation by ID as group owner", "federation-id"),
        "leavefed": ("Leave the federation as group owner", ""),
        "fedadmin": ("Add a federation administrator", "123456789"),
        "unfedadmin": ("Remove a federation administrator", "123456789"),
        "fban": (
            "Ban across linked groups with a reason and proof",
            "123456789 Scam | https://t.me/example/12",
        ),
        "unfban": ("Lift a shared ban by user ID", "123456789"),
        "fedexport": ("Download shared bans as JSON", ""),
        "fedimport": ("Import shared bans from an attached JSON file", ""),
    },
}
COMMANDS = [key for entries in TOPICS.values() for key in entries]
DESCRIPTIONS = {
    key: desc for entries in TOPICS.values() for key, (desc, _) in entries.items()
}
TIPS = {
    "Warnings": "Reply to a message with <code>/report</code> to notify admins. Admins can reply with <code>/warn Repeated links</code> to record a warning.",
    "Group Tools": "Reply to the message or member you want to manage. For example, reply with <code>/pin</code> to pin a message. Only the owner can promote or demote administrators.",
    "Moderation": "Reply to a member’s message in the group, or put their numeric ID after the command. For example, <code>/tmute 123456789 30m Spam</code>. Only admins can moderate.",
    "Protection": "Admins can set group-wide limits. For example, <code>/flood 6 10</code> triggers on the sixth message in ten seconds. Use <code>/flood 0</code> to turn it off.",
    "Content": "Use <code>{first}</code> for a member’s first name and <code>{chatname}</code> for the group name. Members can also open a saved note with <code>#hours</code>.",
    "Community": "Members can check rankings and give reputation. Admins can schedule posts and run giveaways. Use m for minutes, h for hours and d for days.",
    "Federation": "A federation shares bans across groups. Group owners manage membership. Only federation admins and the federation owner can manage shared bans.",
    "Management": "In private chat, use /panel to select a group before changing its settings. Use /cancel to dismiss an active prompt.",
}


def add_link(username):
    return f"https://t.me/{username}?startgroup=setup&admin=delete_messages+restrict_members+invite_users+pin_messages"


def welcome(first, username):
    text = (
        f"❄️ <b>Welcome, {escape(first)}!</b>\n\n"
        "I’m <b>Yuki</b>, your Telegram group assistant. I can filter spam, welcome new members, and show you how your community is growing.\n\n"
        "<b>Get started</b>\n"
        "1. Tap <b>Add Yuki to a Group</b> and choose your group.\n"
        "2. Grant the admin permissions you need.\n"
        "3. Open /panel to select your group and configure protection.\n\n"
        "<b>Quick commands</b>\n"
        "/setup — Check the permissions Yuki needs\n"
        "/help — Browse commands with examples\n"
        "/dashboard — Open your Mini App inside Telegram\n"
        "/id — Find your Telegram ID"
    )
    return text, keys(
        [("＋ Add Yuki to a Group", add_link(username))],
        [("My Groups", "guide:groups"), ("Command Guide", "guide:help")],
        [("Setup Guide", "guide:setup")],
        [
            ("♛ Yuki Pro", mini_app(page="premium")),
            ("⭐ Donate", mini_app(page="donate")),
        ],
        [("❄️ Open Yuki Mini App", mini_app())],
    )


def setup(username):
    return (
        "<b>Set up Yuki in your group</b>\n\n"
        "Open your group’s <b>Administrators</b> settings and add Yuki. Enable permissions for the features you want.\n\n"
        "• <b>Delete messages</b> for spam removal and cleanup\n"
        "• <b>Ban users</b> for mutes, bans and join verification\n"
        "• <b>Invite users</b> for tracked invite links\n"
        "• <b>Pin messages</b> for announcements\n"
        "• <b>Add new admins</b> only if you use admin promotion\n\n"
        "<b>Try it</b>\nSelect your group in /panel. Send /rules to see its guidelines, or /locks to check which types of content are blocked.",
        keys(
            [("Add Yuki to a Group", add_link(username))],
            [("My Groups", "guide:groups"), ("Main Menu", "guide:home")],
        ),
    )


def index(private=True):
    buttons = [(name, "help:" + name) for name in TOPICS]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    if private:
        rows.append([("Main Menu", "guide:home")])
    return (
        "<b>Yuki’s command guide</b>\n\nChoose a topic to see instructions and examples. For a single command, try <code>/help tmute</code>.\n\n"
        "Members can use /rules, /rank and /leaderboard in a group. Reply to a message with /report to alert the admins.",
        keys(*rows),
    )


def reference(topic, private=True, command=None):
    entries = TOPICS[topic]
    rows = []
    for name, (description, example) in entries.items():
        if command and name != command:
            continue
        usage = f"/{name} {example}".strip()
        rows.append(f"<code>{escape(usage)}</code>\n{escape(description)}")
    nav = [("All Commands", "guide:help")]
    if private:
        nav.append(("Main Menu", "guide:home"))
    return f"<b>{topic}</b>\n{TIPS[topic]}\n\n" + "\n\n".join(rows), keys(nav)


def help_page(query="", private=True):
    query = query.strip().lower().lstrip("/")
    if not query:
        return index(private)
    for topic, entries in TOPICS.items():
        if query in entries:
            return reference(topic, private, query)
    for topic in TOPICS:
        if query == topic.lower() or query == topic.lower().replace(" ", ""):
            return reference(topic, private)
    _, keyboard = index(private)
    return (
        "I couldn’t find that command. Choose a topic below or try <code>/help warn</code>.",
        keyboard,
    )


def group_start(title, username):
    return (
        f"❄️ <b>Welcome to {escape(title)}!</b>\n\n"
        "I’m Yuki. Use /rules to read the group guidelines, /rank to check your progress, or /help to explore commands.\n\n"
        "To report a problem, reply to the message with /report.",
        keys(
            [("Open Yuki in Private", f"https://t.me/{username}?start=home")],
            [("Command Guide", "guide:help")],
        ),
    )


NAVIGATION = {
    "donate",
    "premium",
    "start",
    "help",
    "commands",
    "setup",
    "panel",
    "dashboard",
    "connect",
}


def dashboard():
    return (
        "<b>Yuki Mini App</b>\n\nOpen your dashboard here in Telegram. Check your messages, level and XP. Group admins can also review activity and manage protection.",
        keys([("Open Dashboard", mini_app())], [("Main Menu", "guide:home")]),
    )


def private_link(cmd, username):
    section = "panel" if cmd == "connect" else cmd
    return (
        "Open Yuki in private to continue. Your group settings stay private.",
        keys([("Open Yuki", f"https://t.me/{username}?start={section}")]),
    )
