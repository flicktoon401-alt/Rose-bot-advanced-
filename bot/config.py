from os import getenv
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

load_dotenv()
TOKEN = getenv("BOT_TOKEN", "")
URL = getenv("SUPABASE_URL", "").rstrip("/")
KEY = getenv("SUPABASE_SERVICE_KEY", "")
OWNER = int(getenv("OWNER_ID") or 0)
SECRET = getenv("JWT_SECRET", "")
PANEL = (getenv("PANEL_URL") or getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
GEMINI = getenv("GEMINI_API_KEY", "")
CUSTOM_EMOJI = {"🛡": "", "✅": "", "🏆": ""}
LOCKS = [
    "url",
    "invitelink",
    "forward",
    "sticker",
    "gif",
    "photo",
    "video",
    "audio",
    "voice",
    "document",
    "contact",
    "location",
    "poll",
    "bot",
    "command",
    "inline",
    "button",
    "cashtag",
    "hashtag",
    "mention",
    "anonchannel",
    "externalreply",
]
TABLES = (
    "locks",
    "disabled_commands",
    "blocklist",
    "allowlist",
    "notes",
    "filters",
    "approvals",
    "group_roles",
    "ai_knowledge",
)
Hour = Annotated[int, Field(ge=0, le=23)]
Duration = Annotated[int, Field(ge=31, le=31536000)]
Punishment = Literal["kick", "ban", "mute", "tmute", "tban"]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=3900)
    language: Literal["en", "hi", "hinglish"] = "en"
    timezone: str = "UTC"
    log_channel: int = 0
    anon_admin: bool = False
    warn_limit: int = Field(3, ge=1, le=100)
    warn_mode: Punishment = "mute"
    penalty_seconds: Duration = 3600
    lock_warn: bool = False
    flood_count: int = Field(0, ge=0, le=100)
    flood_window: int = Field(10, ge=0, le=600)
    flood_mode: Punishment = "tmute"
    captcha: Literal["off", "button", "math", "image"] = "off"
    captcha_timeout: Duration = 300
    captcha_text: str = "Verify to start chatting"
    welcome_mute: bool = False
    accept_rules: bool = False
    intro_question: str = ""
    raid_threshold: int = Field(0, ge=0, le=500)
    raid_window: int = Field(60, ge=1, le=3600)
    raid_duration: Duration = 900
    raid_mode: Literal["tban", "tmute"] = "tmute"
    welcome: str = "Welcome, {mention}!"
    goodbye: str = ""
    clean_welcome: bool = False
    clean_service: bool = False
    auto_delete: int = Field(0, ge=0, le=172800)
    rules: str = ""
    private_rules: bool = False
    private_notes: bool = False
    delete_trigger: bool = False
    ai_moderation: bool = False
    ai_threshold: int = Field(90, ge=1, le=100)
    ai_action: Literal["warn", "mute", "delete"] = "delete"
    ai_faq: bool = False
    xp: int = Field(5, ge=0, le=100)
    xp_cooldown: int = Field(60, ge=1, le=86400)
    level_alerts: bool = True
    top_post: Literal["off", "daily", "weekly"] = "off"
    slow_seconds: int = Field(0, ge=0, le=3600)
    busy_start: Hour = 17
    busy_end: Hour = 21
    night_mode: bool = False
    night_start: Hour = 23
    night_end: Hour = 7

    @field_validator("timezone")
    @classmethod
    def zone(cls, v):
        try:
            ZoneInfo(v)
        except ZoneInfoNotFoundError:
            raise ValueError("Unknown IANA timezone")
        return v
