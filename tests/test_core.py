from types import SimpleNamespace
import pytest
from bot import utils as t, config
from bot.handlers import captcha, locks, moderation


def test_duration():
    assert t.duration("3d") == 259200
    with pytest.raises(ValueError):
        t.duration("-1s")


def test_globs():
    assert t.match("A FREE offer now", "free*now")
    assert not t.match("hello", "x?")


def test_fillings():
    user = SimpleNamespace(first_name="<Kim>", last_name="", id=4, username=None)
    txt, k = t.render(
        "{mention} {first} {id} [Join](buttonurl://https://example.org)", user
    )
    assert (
        "&lt;Kim&gt;" in txt
        and "id=4" in txt
        and k.inline_keyboard[0][0].text == "Join"
    )


def test_warn():
    s = config.Settings()
    assert moderation.threshold(2, s) is None and moderation.threshold(3, s) == "mute"


def test_flood():
    f = locks.Flood()
    assert [f.hit(1, u, 2, 0, 1) for u in [1, 2, 1, 1]] == [False, False, False, True]
    assert [f.hit(2, 1, 2, 5, i) for i in [1, 7, 8]] == [False, False, True]


def test_captcha():
    q, a = captcha.challenge("math")
    assert sum(map(int, q.split(" =")[0].split(" + "))) == int(a)
    assert captcha.picture("ABCDE").data.startswith(b"\x89PNG")
    assert captcha.stages(
        config.Settings(welcome_mute=True, accept_rules=True, intro_question="?")
    ) == ["captcha", "rules", "intro"]
