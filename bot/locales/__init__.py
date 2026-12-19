from . import en, hi, hinglish


def locale(s):
    return {"en": en, "hi": hi, "hinglish": hinglish}[s.language]
