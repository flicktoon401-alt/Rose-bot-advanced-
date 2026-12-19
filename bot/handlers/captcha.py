from ..locales import locale
import random
from datetime import datetime
import secrets
from io import BytesIO

from aiogram.types import BufferedInputFile
from PIL import Image, ImageDraw, ImageFont

from .. import db
from .. import utils as t
from ..keyboards import keys
from .moderation import act, restrict


def challenge(mode):
    a, b = secrets.randbelow(15) + 1, secrets.randbelow(15) + 1
    if mode == "math":
        return f"{a} + {b} = ?", str(a + b)
    if mode == "image":
        return "Select the code in the image", "".join(
            secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(5)
        )
    return "Tap to verify", "Verify"


def picture(code):
    im = Image.new("RGB", (260, 90), "#1b2135")
    draw = ImageDraw.Draw(im)
    for _ in range(50):
        draw.line(
            [
                random.randrange(260),
                random.randrange(90),
                random.randrange(260),
                random.randrange(90),
            ],
            fill="#303b59",
        )
    for i, ch in enumerate(code):
        draw.text(
            (18 + 46 * i, random.randint(6, 25)),
            ch,
            font=ImageFont.load_default(size=46),
            fill="#e5eeff",
        )
    out = BytesIO()
    im.save(out, "PNG")
    return BufferedInputFile(out.getvalue(), filename="verify.png")


def stages(s):
    return [
        k
        for k, v in [
            ("captcha", s.captcha != "off" or s.welcome_mute),
            ("rules", s.accept_rules),
            ("intro", s.intro_question),
        ]
        if v
    ]


async def advance(c, u, s, previous=None):
    seq = stages(s)
    i = seq.index(previous) + 1 if previous in seq else 0
    if not seq and previous is None:
        return
    k = dict(chat_id=c, user_id=u)
    if i >= len(seq):
        if not await db.one("mutes", **k):
            await restrict(c, u, False)
        await db.remove("captcha_pending", **k)
        await db.log(c, t.SYSTEM, "verified", u)
        return
    if previous is None:
        await t.require(c, "restrict_members")
        await restrict(
            c, u, True, t.after(min(31536000, s.captcha_timeout * len(seq) + 600))
        )
    stage = seq[i]
    answer = ""
    photo = None
    if stage == "intro":
        kb = keys(
            [
                (
                    locale(s).intro,
                    f"https://t.me/{(await t.bot.me()).username}?start=intro_{abs(c)}",
                )
            ]
        )
        text = s.intro_question
    else:
        if stage == "rules":
            text = s.rules or "Please accept our rules."
            answer = "Accept"
        else:
            q, answer = challenge(s.captcha)
            text = s.captcha_text + "\n" + q
            if s.captcha == "image":
                photo = picture(answer)
        choices = {answer}
        if stage == "captcha" and s.captcha in ("math", "image"):
            while len(choices) < 4:
                choices.add(challenge(s.captcha)[1])
        choices = list(choices)
        random.shuffle(choices)
        kb = keys(*[[(v, f"verify:{u}:{v}")] for v in choices])
    msg = (
        await t.bot.send_photo(c, photo, caption=text[:1024], reply_markup=kb)
        if photo
        else await t.bot.send_message(c, text[:4000], reply_markup=kb)
    )
    await db.put(
        "captcha_pending",
        **k,
        stage=stage,
        answer=answer,
        expires_at=t.after(s.captcha_timeout).isoformat(),
        message_id=msg.message_id,
    )


async def solve(c, u, answer, mid=None):
    async with db.locks["verify", c, u]:
        row = await db.one("captcha_pending", chat_id=c, user_id=u)
        if not row or datetime.fromisoformat(row["expires_at"]) <= db.now():
            return "Expired"
        if row["stage"] == "intro":
            if mid or not answer.strip():
                return "Please answer in private."
            await t.bot.send_message(c, f"Introduction from {u}\n{answer[:3500]}")
        elif mid != row["message_id"] or answer != row["answer"]:
            return locale((await db.group(c))["s"]).retry
        await advance(c, u, (await db.group(c))["s"], row["stage"])
        try:
            await t.bot.delete_message(c, row["message_id"])
        except t.TelegramBadRequest:
            pass
        return locale((await db.group(c))["s"]).verified


async def timeout(row):
    c = row["chat_id"]
    u = row["user_id"]
    async with db.locks["verify", c, u]:
        if await db.one(
            "captcha_pending", chat_id=c, user_id=u, message_id=row["message_id"]
        ):
            await act(c, u, "kick", t.SYSTEM, "Verification timed out")
            await db.remove("captcha_pending", chat_id=c, user_id=u)
            await t.bot.delete_message(c, row["message_id"])
