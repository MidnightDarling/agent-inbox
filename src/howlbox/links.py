"""Take web addresses out of what an agent said, so that none of them shows in the panel.

Chinese and Japanese are written without spaces, and their letters can stand anywhere in an address. So where an address ends cannot
always be told from the text. In doubt what follows is taken out with it: no part of a link must show, and a missing word does little harm.
"""
from collections import Counter
import re

GONE = "\u2026"
# How an address begins: with its scheme, with www, or with a host that a path follows.
BEGINS = re.compile(r"(?i)(?<![a-z0-9])(?:[a-z][a-z0-9+.-]{0,30}://|www\.|(?:[a-z0-9-]{1,63}\.){1,8}[a-z]{2,63}(?::\d+)?/)")
PAIRS = dict(zip(")]}\uff09\u300d\u300f\u300b\u3009\u3011\u201d\u2019", "([{\uff08\u300c\u300e\u300a\u3008\u3010\u201c\u2018"))
OPENING = "".join(PAIRS.values())
CLOSES = {opening: closing for closing, opening in PAIRS.items()} | {"<": ">"}
MARKED = {*CLOSES, "`", '"', "'", "*", "**"}
LETTER = r"[\u3005-\u3007\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]"
MARKS = "\u3002\uff01\uff1f\uff0c\uff1b"
# Such a mark inside a name in Chinese: the path or the query goes on after it.
WITHIN = re.compile(rf"(?i)[{MARKS}](?:(?<={LETTER}.){LETTER}*[/?]|(?:{LETTER}|[a-z0-9%._-]){{0,60}}[=&#])")
# A comma in a name in Chinese or in a query belongs to it as well, if a space or a closing mark is what comes next. Before another Chinese
# mark or the end of the line it is taken for one of the sentence.
COMMA = re.compile(rf"[\uff0c\uff1b][^\s\u3002\uff01\uff1f\u2026]{{0,200}}?[\s`\"<>*{re.escape("".join(PAIRS))}]")
SPOKEN = re.compile(LETTER)
APOSTROPHE = re.compile(r"(?i)(?<=[a-z0-9])\u2019(?=[a-z0-9])")
# A sentence that goes on behind the address without a space, as in "打开https://example.com/x看看。": right after a Latin letter, a number
# or ")", with a word that sentences go on with there, and up to a Chinese mark, the end of the line or the next address. Before a space, a
# quotation mark or a bracket that closes around both, nothing tells it from the address. Brackets in that sentence are closed in it.
STOPS = MARKS + re.escape("".join(PAIRS)) + "\u2026\"`<>*"
OPENS = re.escape(OPENING)
# It is looked for only so far into an address, and so is the end of a pair of marks, or a line without any space would take seconds.
LONG = 2000
GOES_ON = re.compile(
    r"(?i)(?<=[a-z0-9)])(?:\u7684|\u306e|\u3092|\u304b\u3089|\u306b\u3042\u308b|\u770b\u770b|\u770b\u4e00\u4e0b|\u770b\u4e00\u770b|\u4e86(?!\u89e3)|\u5427|\u5e76|\u4e26|\u7136\u5f8c|\u7136\u540e|\u8fd9|\u9019"
    r"|[\u91cc\u88e1\u88cf\u4e2d\u4e0a](?:\u7684|\u9762))"
    rf"(?:(?![a-z][a-z0-9+.-]{{0,30}}://|www\.)(?:[^\s/?=&#{STOPS}{OPENS}]|[{OPENS}][^\s{STOPS}{OPENS}]{{0,40}}[{re.escape("".join(PAIRS))}])){{0,60}}?(?=[{MARKS}\u2026]|[.,;:!?]?\Z|[a-z][a-z0-9+.-]{{0,30}}://|www\.)")


def _closed(text, at, mark):
    """Where the pair of marks is closed that `mark` opens right before the address, or None where a space comes first or nothing closes it."""
    closing, depth, until = CLOSES.get(mark, mark), 0, min(len(text), at + LONG)
    while at < until and not text[at].isspace():
        if text.startswith(closing, at) and not (closing in ("'", "\u2019") and APOSTROPHE.match(text, at)):
            if not depth:
                return at
            depth -= 1
        elif text[at] == mark:
            depth += 1
        at += 1
    return None


def _end(text, at):
    """Where an address that no pair of marks closes around ends, whose beginning ends at `at`: at a space, at a mark that closes around more
    than the address, at a Chinese mark or at the sentence right behind it."""
    begun, opened, inside, asks = at, Counter(), 0, False
    while at < len(text):
        sign = text[at]
        if sign.isspace() or sign in "`\"<>" or text.startswith("**", at):
            break
        asks = asks or sign in "?#"
        if sign in PAIRS and not APOSTROPHE.match(text, at):
            # A bracket that was not opened in the address stands around it.
            if not opened[PAIRS[sign]]:
                break
            opened[PAIRS[sign]] -= 1
            inside -= 1
        elif sign in OPENING:
            opened[sign] += 1
            inside += 1
        elif sign in MARKS and not inside:
            if not (WITHIN.match(text, at) or (asks or SPOKEN.match(text, at - 1)) and COMMA.match(text, at)):
                break
        elif not inside and at < begun + LONG and GOES_ON.match(text, at):
            break
        at += 1
    while at > begun and text[at - 1] in ".,;:!?'":
        at -= 1
    return at


def without_links(line):
    """A line with an ellipsis in place of every web address in it. It is meant for the line as it was written, with its marks."""
    parts, at, code = [], 0, False
    while found := BEGINS.search(line, at):
        start = found.start()
        code ^= line.count("`", at, start) % 2 == 1
        mark = "**" if line.endswith("**", 0, start) else line[start - 1:start]
        end = _closed(line, found.end(), mark) if mark and mark in MARKED else None
        if end is None and code:
            end = _closed(line, found.end(), "`")
        if end is None:
            end = _end(line, found.end())
        if line[start - 1:start] == "<" and line[end:end + 1] == ">":
            start, end = start - 1, end + 1
        parts += line[at:start], GONE
        at = end
    return "".join([*parts, line[at:]])
