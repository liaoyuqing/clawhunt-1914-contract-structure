"""Clause numbering families and canonical clause_no normalisation.

Supported families (requirement 1):
  第一条 / 第1条   -> level 1, canonical "N"
  一、            -> level 1, canonical "N" (Chinese numeral converted)
  （一）          -> level 2, canonical "<current top>.<n>"
  1. / 1.1 / 1.1.1 -> level equals the number of dotted segments, kept literal
  Article 1       -> level 1, canonical "N"

Chapter (章) headings are level 1 and section (节) headings are level 2, so the
same document may mix 第一章 with 第二条 without losing the nesting.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

CN_DIGITS = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}

CN_NUMERAL = "零〇一二三四五六七八九十百两"

BOUNDARY = r"(?=$|[\s、，。：:；;．.）)、])"

RE_ARTICLE = re.compile(
    r"^第\s*(?P<num>[0-9]{1,3}|[" + CN_NUMERAL + r"]{1,4})\s*条" + BOUNDARY
)
RE_CHAPTER = re.compile(
    r"^第\s*(?P<num>[0-9]{1,3}|[" + CN_NUMERAL + r"]{1,4})\s*章" + BOUNDARY
)
RE_SECTION = re.compile(
    r"^第\s*(?P<num>[0-9]{1,3}|[" + CN_NUMERAL + r"]{1,4})\s*节" + BOUNDARY
)
RE_CN_ITEM = re.compile(
    r"^(?P<num>[" + CN_NUMERAL + r"]{1,4})\s*[、.．]\s*"
)
RE_PAREN_ITEM = re.compile(
    r"^[（(]\s*(?P<num>[0-9]{1,3}|[" + CN_NUMERAL + r"]{1,4})\s*[）)]\s*"
)
RE_DOTTED = re.compile(
    r"^(?P<num>[0-9]{1,3}(?:[.．][0-9]{1,3}){0,2})(?P<tail>[.．、]|\s|$)"
)
RE_ARTICLE_EN = re.compile(
    r"^Article\s+(?P<num>[0-9]{1,3}(?:\.[0-9]{1,3}){0,2})\b[\s.：:]?",
    re.IGNORECASE,
)


def cn_to_int(text: str) -> Optional[int]:
    """Convert a Chinese numeral (一 .. 一百九十九) to an int."""
    if not text or any(ch not in CN_DIGITS and ch not in "十百" for ch in text):
        return None
    total = 0
    section = 0
    num = 0
    for ch in text:
        if ch in CN_DIGITS:
            num = CN_DIGITS[ch]
        elif ch == "十":
            section += (num or 1) * 10
            num = 0
        elif ch == "百":
            section += (num or 1) * 100
            num = 0
        else:
            return None
    return section + num


def parse_number_token(token: str) -> Optional[int]:
    token = token.strip()
    if not token:
        return None
    if token.isdigit():
        return int(token)
    return cn_to_int(token)


@dataclass(frozen=True)
class NumberMatch:
    """A recognised clause heading: canonical number, level and consumed width."""

    clause_no: str
    level: int
    heading: str
    consumed: int
    family: str


def _dotted_no(num: str) -> str:
    return ".".join(part.lstrip("0") or "0" for part in num.replace("．", ".").split("."))


def detect_number(text: str, current_top: Optional[int] = None) -> Optional[NumberMatch]:
    """Return the heading match for one line, or None when the line is body text."""
    stripped = text.strip()
    if not stripped:
        return None

    for pattern, family, level in (
        (RE_ARTICLE, "第N条", 1),
        (RE_CHAPTER, "第N章", 1),
        (RE_SECTION, "第N节", 2),
    ):
        match = pattern.match(stripped)
        if match:
            value = parse_number_token(match.group("num"))
            if value is None:
                continue
            if level == 1:
                return NumberMatch(str(value), 1, stripped, len(stripped), family)
            parent = current_top if current_top is not None else value
            return NumberMatch("%d.%d" % (parent, value), 2, stripped, len(stripped), family)

    match = RE_PAREN_ITEM.match(stripped)
    if match:
        value = parse_number_token(match.group("num"))
        if value is not None:
            parent = current_top if current_top is not None else 1
            return NumberMatch("%d.%d" % (parent, value), 2, stripped, len(stripped), "（N）")

    match = RE_CN_ITEM.match(stripped)
    if match:
        value = parse_number_token(match.group("num"))
        if value is not None:
            return NumberMatch(str(value), 1, stripped, len(stripped), "N、")

    match = RE_DOTTED.match(stripped)
    if match:
        num = match.group("num")
        segments = num.replace("．", ".").split(".")
        # A dotted number must be followed by body text or punctuation, never by
        # another digit run: "2026.11" style dates inside prose are rejected by the
        # segment width limit and by the trailing boundary above.
        tail = match.group("tail")
        if not tail.strip() and "." not in num and "．" not in num:
            # "12 台设备" style body lines start with a bare number; only the
            # "N." / "N.N" written forms open a clause.
            return None
        if all(len(seg) <= 3 for seg in segments):
            return NumberMatch(_dotted_no(num), len(segments), stripped, len(stripped), "DOTTED")

    match = RE_ARTICLE_EN.match(stripped)
    if match:
        num = match.group("num")
        segments = num.split(".")
        return NumberMatch(_dotted_no(num), len(segments), stripped, len(stripped), "Article N")

    return None


def is_clause_heading(text: str) -> bool:
    """True when the line opens a clause (used by the cross-page merge rule)."""
    return detect_number(text) is not None


def normalise_clause_no(text: str, current_top: Optional[int] = None) -> Optional[str]:
    match = detect_number(text, current_top)
    return match.clause_no if match else None
