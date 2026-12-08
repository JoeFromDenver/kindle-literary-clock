#!/usr/bin/env python3
"""Find clock times in prose and map them to a minute of the day.

    parse_times(text, allow_bare_hour=False) -> [(minute, phrase), ...]

Conventions follow the upstream literary-clock corpus, verified against its
3,595 annotated rows:

  * "twelve o'clock" with no am/pm hint is midnight, not noon
  * "N minutes past midnight" / "past twelve" -> 00:0N
  * "half past midnight" -> 00:30, "quarter to midnight" -> 23:45
  * "at night" / "in the evening" / "in the afternoon" / pm push past noon
  * "in the morning" / am keep the hour, with 12am folding to 00:00
  * midnight -> 00:00, noon/midday -> 12:00

Candidates are collected with their spans and accepted longest-first, so a
compound like "three minutes after midnight" beats the bare "midnight" inside
it instead of being shadowed by it.
"""
import re
import unicodedata

NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "twenty-one": 21, "twenty-two": 22, "twenty-three": 23, "twenty-four": 24,
}
MINUTE_WORD = {
    "five": 5, "ten": 10, "fifteen": 15, "twenty": 20, "twenty-five": 25,
    "thirty": 30, "thirty-five": 35, "forty": 40, "forty-five": 45,
    "fifty": 50, "fifty-five": 55,
}
# every number word 1..59, so "two minutes past twelve" and "three minutes
# after midnight" parse as compounds instead of falling through to the hour
_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
for _u, _v in zip(_UNITS, range(1, 10)):
    MINUTE_WORD.setdefault(_u, _v)
for _t, _base in (("twenty", 20), ("thirty", 30), ("forty", 40), ("fifty", 50)):
    for _u, _v in zip(_UNITS, range(1, 10)):
        MINUTE_WORD.setdefault("%s-%s" % (_t, _u), _base + _v)
for _w, _v in (("eleven", 11), ("twelve", 12), ("thirteen", 13), ("fourteen", 14),
               ("sixteen", 16), ("seventeen", 17), ("eighteen", 18), ("nineteen", 19)):
    MINUTE_WORD.setdefault(_w, _v)
HOUR_ALT = "|".join(sorted(NUM, key=len, reverse=True))
MIN_ALT = "|".join(sorted(MINUTE_WORD, key=len, reverse=True))

APOS = "['\u2019\u02bc\u2018`\u00b4]"

AM_HINT = (r"(?:a\.?\s?m\.?|in\s+the\s+morning|of\s+the\s+morning|before\s+dawn|"
           r"at\s+dawn|this\s+morning|tomorrow\s+morning)")
PM_HINT = (r"(?:p\.?\s?m\.?|in\s+the\s+afternoon|in\s+the\s+evening|at\s+night|"
           r"of\s+the\s+evening|that\s+night|after\s+dark|at\s+dusk|at\s+sundown|"
           r"this\s+evening|this\s+afternoon|this\s+night|tomorrow\s+night)")
HINT = AM_HINT + "|" + PM_HINT

RE_ARCHAIC = re.compile(r"\b(?P<a>one|two|three|four|five|six|seven|eight|nine)"
                        r"-and-(?P<b>twenty)\b", re.I)
RE_MILITARY = re.compile(r"\b(?P<h>[01]\d|2[0-3])(?P<m>[0-5]\d)\s?h(?:rs?|ours)?\b", re.I)
RE_HHMM = re.compile(r"\b(?P<h>\d{1,2})\s?[:.]\s?(?P<m>\d{2})\b")
RE_CLOCK = re.compile(
    r"\b(?P<h>\d{1,2}|" + HOUR_ALT + r")\s*(?:" + APOS + r"\s?)?o\s?" + APOS + r"?\s?clock\b",
    re.I)
RE_HOUR_AMPM = re.compile(
    r"(?<![:.\d])\b(?P<h>\d{1,2}|" + HOUR_ALT + r")\s*(?P<ap>" + HINT + r")\b", re.I)
RE_HALFQ = re.compile(
    r"\b(?P<q>half|quarter|a\s+quarter)[\s-]*(?:past|after|to|before|of)[\s-]+"
    r"(?P<h>\d{1,2}|" + HOUR_ALT + r"|midnight|noon|midday)\b", re.I)
RE_MINPAST = re.compile(
    r"\b(?P<m>\d{1,2}|" + MIN_ALT + r")[\s-]*(?:minutes?|mins?)?[\s-]*"
    r"(?P<dir>past|after|to|before|of)[\s-]+"
    r"(?P<h>\d{1,2}|" + HOUR_ALT + r"|midnight|noon|midday)\b", re.I)
RE_MINPAST_A = re.compile(
    r"\b(?:a|an)\s+minutes?[\s-]*(?:past|after|to|before|of)[\s-]+"
    r"(?P<h>\d{1,2}|" + HOUR_ALT + r"|midnight|noon|midday)\b", re.I)
RE_HOURMIN = re.compile(
    r"\b(?P<h>" + HOUR_ALT + r")(?P<sep>[\s-]+)(?P<m>" + MIN_ALT + r")\b", re.I)
# "twenty-two", "thirty-five" are numbers, not clock readings
COMPOUND_TENS = {"twenty", "thirty", "forty", "fifty"}
COMPOUND_UNITS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine"}
RE_STRIKE = re.compile(
    r"\b(?:struck|striketh|strikes|striking|strike|chimes|chimed|chiming|tolls|tolled)\s+"
    r"(?P<h>\d{1,2}|" + HOUR_ALT + r")\b", re.I)
RE_STRIKE2 = re.compile(
    r"\b(?P<h>\d{1,2}|" + HOUR_ALT + r")\s+(?:had\s+)?(?:struck|striketh|strikes|chimed|tolled)\b", re.I)
RE_LACKS = re.compile(
    r"\b(?:lacks|wants|wanting)\s+(?:\w+\s+){0,2}(?:of\s+)?"
    r"(?P<h>\d{1,2}|" + HOUR_ALT + r")\b", re.I)
RE_OH = re.compile(
    r"\b(?P<h>" + HOUR_ALT + r")\s+oh[\s-]?"
    r"(?P<m>one|two|three|four|five|six|seven|eight|nine)\b", re.I)
RE_MIDNIGHT = re.compile(r"\bmidnight\b", re.I)
RE_NOON = re.compile(r"\b(?:noon|midday|mid-day)\b(?!-)", re.I)
RE_BARE_HOUR = re.compile(r"\b(?P<h>" + HOUR_ALT + r")\b", re.I)

AT_PREP = re.compile(r"\b(?:at|about|around|by|until|till|towards|toward|past|after|"
                     r"before|near|shortly\s+after|shortly\s+before|least|most|"
                     r"read|reads|"
                     r"showed|shows|said|says|marked|marks|struck|strikes|"
                     r"showing|reading|clock|watch)\s*$", re.I)


def _norm(s):
    s = unicodedata.normalize("NFKC", s)
    for a in ("\u2019", "\u2018", "\u02bc", "\u00b4", "`"):
        s = s.replace(a, "'")
    return s


def _hour(tok):
    tok = tok.strip().lower()
    if tok.isdigit():
        v = int(tok)
        return v if 0 <= v <= 24 else None
    return NUM.get(tok)


def _minute(tok):
    tok = tok.strip().lower()
    if tok.isdigit():
        v = int(tok)
        return v if 0 <= v <= 59 else None
    return MINUTE_WORD.get(tok)


def _apply_ampm(hour, hint):
    """Return 0-23 hour. A bare 12 is midnight, matching the upstream corpus."""
    if hour is None:
        return None
    if hour == 24:
        hour = 0
    if not hint:
        return 0 if hour == 12 else hour % 24
    hint = hint.lower()
    if re.search(r"a\.?\s?m|morning|dawn", hint):
        return 0 if hour == 12 else hour % 24
    if re.search(r"night|dark|dusk|sundown", hint) and hour == 12:
        return 0
    if re.search(r"p\.?\s?m|afternoon|evening|night|dark|dusk|sundown", hint):
        return 12 if hour == 12 else (hour % 12) + 12
    return 0 if hour == 12 else hour % 24


def _hint_near(text, start, end, window=45):
    after = text[end:end + window]
    m = re.match(r"\s*(?:,|\.\.\.)?\s*(" + HINT + r")\b", after, re.I)
    if m:
        return m.group(1)
    before = text[max(0, start - window):start]
    m = re.search(r"(" + HINT + r")\s*(?:,|\.\.\.)?\s*$", before, re.I)
    if m:
        return m.group(1)
    return None


def _anchor_hour(tok, hint, allow_24=False):
    """Hour for a 'past/to X' phrase. midnight/noon/twelve anchor at 0/12/0.

    A spelled-out hour must be 1..12: "fifteen to twenty sheets" is a range,
    not a clock reading, while "twenty to four" still works.
    """
    low = tok.strip().lower()
    if low == "midnight":
        return 0
    if low in ("noon", "midday"):
        return 12
    h = _hour(low)
    if h is None:
        return None
    if not low.isdigit() and not (1 <= h <= 12) and not allow_24:
        return None
    return _apply_ampm(h, hint)


def parse_times(text, allow_bare_hour=False):
    if not text:
        return []
    t = _norm(text)
    # the archaic rewrite below preserves length, so spans taken from `t` map
    # back onto `t0`, which is the text as the author wrote it
    t0 = t
    cands = []  # (start, end, minute, phrase, tier)

    def push(a, b, minute, phrase, tier=1):
        if minute is not None and 0 <= minute < 1440:
            cands.append((a, b, minute, t0[a:b].strip(), tier))

    t = RE_ARCHAIC.sub(lambda m: (m.group("b") + "-" + m.group("a")).ljust(len(m.group(0))), t)

    # single separator only, so the rewrite keeps the string length and the
    # spans still map back onto the original text
    t = re.sub(r"\b(twenty|thirty|forty|fifty)[\s-]"
               r"(one|two|three|four|five|six|seven|eight|nine)\b", r"\1-\2", t)

    for m in RE_MILITARY.finditer(t):
        push(m.start(), m.end(), int(m.group("h")) * 60 + int(m.group("m")), m.group(0), 2)

    for m in RE_HHMM.finditer(t):
        h, mi = int(m.group("h")), int(m.group("m"))
        if h > 24 or mi > 59:
            continue
        hint = _hint_near(t, m.start(), m.end())
        # a bare "3.15" is more often a decimal than a time
        if "." in m.group(0):
            if h == 0:
                continue
            if not hint and not AT_PREP.search(t[max(0, m.start() - 24):m.start()]):
                continue
        # a numeric 12:11 is noon unless the prose says otherwise; only the
        # word "twelve" folds to midnight
        hh = 12 if (h == 12 and not hint) else _apply_ampm(h, hint)
        push(m.start(), m.end(), hh * 60 + mi, m.group(0), 2)

    for m in RE_HALFQ.finditer(t):
        q = m.group("q").lower()
        hint = _hint_near(t, m.start(), m.end())
        h = _anchor_hour(m.group("h"), hint)
        if h is None:
            continue
        if "half" in q:
            hh, mi = h, 30
        elif re.search(r"\b(?:to|before|of)\b", m.group(0), re.I):
            base = _apply_ampm(h, hint) if hint else (h % 24)
            hh, mi = base - 1, 45
        else:
            hh, mi = h, 15
        push(m.start(), m.end(), (hh % 24) * 60 + mi, m.group(0), 2)

    for m in RE_MINPAST_A.finditer(t):
        hint = _hint_near(t, m.start(), m.end())
        h = _anchor_hour(m.group("h"), hint)
        if h is None:
            continue
        if re.search(r"\b(?:to|before|of)\b", m.group(0), re.I):
            hh, mm = h - 1, 59
        else:
            hh, mm = h, 1
        push(m.start(), m.end(), (hh % 24) * 60 + mm, m.group(0), 2)

    for m in RE_MINPAST.finditer(t):
        mi = _minute(m.group("m"))
        hint = _hint_near(t, m.start(), m.end())
        # "fifty-one minutes after fifteen o'clock" is a 24-hour reading
        allow24 = bool(re.search(r"minutes?|mins?", m.group(0), re.I))
        h = _anchor_hour(m.group("h"), hint, allow24)
        if mi is None or h is None or mi > 59:
            continue
        # "34 to 20" and "ten to one" are ranges and odds unless the prose
        # frames them as a clock reading. "eight past midnight" needs no cue:
        # midnight and noon are unambiguous anchors.
        anchored = re.search(r"midnight|noon|midday", m.group("h"), re.I)
        if not anchored and not re.search(r"minutes?|mins?", m.group(0), re.I) and not hint:
            if not AT_PREP.search(t[max(0, m.start() - 24):m.start()]):
                continue
        if re.search(r"\b(?:to|before|of)\b", m.group("dir"), re.I):
            # "to twelve" counts back from 12, not from midnight, unless the
            # prose says night
            base = _apply_ampm(h, hint) if hint else (h % 24)
            hh, mm = base - 1, 60 - mi
        else:
            hh, mm = h, mi
        push(m.start(), m.end(), (hh % 24) * 60 + mm, m.group(0), 2)

    for m in RE_HOURMIN.finditer(t):
        h = _hour(m.group("h"))
        mi = _minute(m.group("m"))
        if h is None or mi is None:
            continue
        if "-" in m.group("sep"):
            if m.group("h").lower() in COMPOUND_TENS and m.group("m").lower() in COMPOUND_UNITS:
                continue
        hint = _hint_near(t, m.start(), m.end())
        # a numeric 12:11 is noon unless the prose says otherwise; only the
        # word "twelve" folds to midnight
        hh = 12 if (h == 12 and not hint) else _apply_ampm(h, hint)
        push(m.start(), m.end(), hh * 60 + mi, m.group(0), 2)

    for m in RE_CLOCK.finditer(t):
        h = _hour(m.group("h"))
        if h is None:
            continue
        hint = _hint_near(t, m.start(), m.end())
        push(m.start(), m.end(), _apply_ampm(h, hint) * 60, m.group(0))

    for m in RE_HOUR_AMPM.finditer(t):
        h = _hour(m.group("h"))
        if h is None:
            continue
        push(m.start(), m.end(), _apply_ampm(h, m.group("ap")) * 60, m.group(0))

    for rx in (RE_STRIKE, RE_STRIKE2):
        for m in rx.finditer(t):
            h = _hour(m.group("h"))
            if h is None:
                continue
            hint = _hint_near(t, m.start(), m.end())
            push(m.start(), m.end(), _apply_ampm(h, hint) * 60, m.group(0))

    for m in RE_LACKS.finditer(t):
        h = _hour(m.group("h"))
        if h is None:
            continue
        hint = _hint_near(t, m.start(), m.end())
        hh = _apply_ampm(h, hint) if hint else h % 24
        push(m.start(), m.end(), ((hh - 1) % 24) * 60 + 55, m.group(0), 2)

    for m in RE_OH.finditer(t):
        h = _hour(m.group("h"))
        mi = _minute(m.group("m"))
        if h is None or mi is None:
            continue
        hint = _hint_near(t, m.start(), m.end())
        push(m.start(), m.end(), _apply_ampm(h, hint) * 60 + mi, m.group(0), 2)

    for m in RE_MIDNIGHT.finditer(t):
        push(m.start(), m.end(), 0, m.group(0))
    for m in RE_NOON.finditer(t):
        push(m.start(), m.end(), 720, m.group(0))

    if allow_bare_hour:
        for m in RE_BARE_HOUR.finditer(t):
            if not AT_PREP.search(t[max(0, m.start() - 14):m.start()]):
                continue
            h = _hour(m.group("h"))
            if h is None:
                continue
            hint = _hint_near(t, m.start(), m.end())
            push(m.start(), m.end(), _apply_ampm(h, hint) * 60, m.group(0))

    # longest span wins, then leftmost
    cands.sort(key=lambda c: (-c[4], -(c[1] - c[0]), c[0]))
    taken = []
    out = []
    for a, b, minute, phrase, _tier in cands:
        if any(not (b <= s or a >= e) for s, e in taken):
            continue
        taken.append((a, b))
        out.append((minute, phrase))
    out.sort(key=lambda x: x[0])
    return out


_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
          "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
          "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def _word(n):
    if n <= 20:
        return _WORDS[n]
    if n < 30:
        return "twenty-" + _WORDS[n - 20]
    if n == 30:
        return "thirty"
    if n < 40:
        return "thirty-" + _WORDS[n - 30]
    if n == 40:
        return "forty"
    if n < 50:
        return "forty-" + _WORDS[n - 40]
    if n == 50:
        return "fifty"
    return "fifty-" + _WORDS[n - 50]


def timestring(minute):
    """Human phrase for a minute, in the style of the corpus."""
    h, m = divmod(minute, 60)
    if minute == 0:
        return "midnight"
    if minute == 720:
        return "noon"
    h12 = h % 12 or 12
    if m == 0:
        return "%s o'clock" % _word(h12)
    if m == 15:
        return "quarter past %s" % _word(h12)
    if m == 30:
        return "half past %s" % _word(h12)
    if m == 45:
        return "quarter to %s" % _word((h + 1) % 12 or 12)
    if m < 30:
        return "%s past %s" % (_word(m), _word(h12))
    return "%s to %s" % (_word(60 - m), _word((h + 1) % 12 or 12))
