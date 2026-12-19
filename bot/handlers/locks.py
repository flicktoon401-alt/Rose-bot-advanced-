import re
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit

from .. import db
from .. import utils as t
from .moderation import act


class Flood:
    def __init__(self):
        self.times = defaultdict(deque)
        self.streak = {}
        self.last = {}

    def hit(self, c, u, count, window, at):
        if not count:
            return False
        if window:
            q = self.times[c, u]
            while q and q[0] <= at - window:
                q.popleft()
            q.append(at)
            if len(q) < count:
                return False
            q.clear()
        else:
            self.streak[c] = self.streak.get(c, 0) + 1 if self.last.get(c) == u else 1
            self.last[c] = u
            if self.streak[c] < count:
                return False
            self.streak[c] = 0
        return True


flood = Flood()


def content(m, text, trusted):
    types = {str(m.content_type.value)}
    if m.animation:
        types.add("gif")
    if m.forward_origin:
        types.add("forward")
    if m.via_bot:
        types.add("inline")
    if m.reply_markup:
        types.add("button")
    if m.external_reply:
        types.add("externalreply")
    if m.sender_chat and m.sender_chat.id != m.chat.id:
        types.add("anonchannel")
    for e in m.entities or m.caption_entities or []:
        if e.type in ("url", "text_link"):
            url = e.url or e.extract_from(text)
            try:
                host = (
                    urlsplit(url if "://" in url else "https://" + url).hostname or ""
                ).lower()
            except ValueError:
                host = ""
            if any(host == d or host.endswith("." + d) for d in trusted):
                continue
            types.add("url")
            if re.search(
                r"(?:t\.me|telegram\.me)/(?:joinchat/|\+)", url, re.IGNORECASE
            ):
                types.add("invitelink")
        else:
            types.add(
                {"bot_command": "command", "text_mention": "mention"}.get(
                    e.type, e.type
                )
            )
    return types


async def check(m, g, text):
    s = g["s"]
    u = m.from_user.id if m.from_user else 0
    c = m.chat.id
    if any(x["user_id"] == u for x in g["approvals"]):
        return False
    trusted = {x["name"].lower() for x in g["allowlist"]}
    if any(
        a
        and (str(a.id) in trusted or a.username and "@" + a.username.lower() in trusted)
        for a in (
            m.sender_chat,
            m.via_bot,
            getattr(m.forward_origin, "chat", None),
            getattr(m.forward_origin, "sender_chat", None),
        )
    ):
        return False
    locked = {x["name"] for x in g["locks"]}
    if s.night_mode and t.hours(t.local(s).hour, s.night_start, s.night_end):
        locked.update(
            ["url", "video", "gif", "photo", "sticker", "audio", "document", "voice"]
        )
    types = content(m, text, trusted)
    why = ""
    action = "delete"
    if types & locked:
        why = "Locked: " + ", ".join(sorted(types & locked))
        action = "warn" if s.lock_warn else "delete"
    for item in g["blocklist"]:
        if t.match(text, item["name"]):
            why = "Blocklist: " + item["name"]
            action = item["action"]
            break
    if flood.hit(c, u, s.flood_count, s.flood_window, time.monotonic()):
        why = "Flood"
        action = s.flood_mode
    if not why:
        return False
    await m.delete()
    db.stats.count(c, "spam_blocked")
    await db.log(c, t.SYSTEM, "delete", u, why)
    if action != "delete" and u and not m.sender_chat:
        await act(c, u, action, t.SYSTEM, why, s.penalty_seconds)
    return True
