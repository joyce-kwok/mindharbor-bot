from __future__ import annotations

import re

CRISIS_PATTERNS = [
    r"自殺",
    r"輕生",
    r"尋死",
    r"想死",
    r"唔想活",
    r"不想活",
    r"跳樓",
    r"割脈",
    r"燒炭",
    r"界手",
    r"鎅手",
    r"傷害自己",
    r"了結生命",
    r"結束生命",
    r"kill\s+myself",
    r"end\s+my\s+life",
    r"commit\s+suicide",
    r"suicidal",
    r"self[- ]?harm",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in CRISIS_PATTERNS]


def is_crisis_message(text: str) -> bool:
    if not text:
        return False
    return any(pattern.search(text) for pattern in _COMPILED)
