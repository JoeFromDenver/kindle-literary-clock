#!/usr/bin/env python3
"""Render Kindle clock pages from a litclock-style quote corpus.

Corpus format (pipe separated, one quote per line):
    HH:MM|time phrase|quote|title|author|sfw

Output: 758x1024 PNGs named quote_HHMM_N_credits.png, matching the layout of
the original TimeLit image set: grey serif body, the time phrase in bold black,
attribution in italic at the bottom right.
"""

import argparse
import csv
import os
import random
import re
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 758, 1024
MARGIN = 26
BODY_SIZE = 73
LINE_HEIGHT = 92
BODY_COLOR = 125
BOLD_COLOR = 0
ATTR_SIZE = 28
ATTR_COLOR = 0
ATTR_BOTTOM = 997
BOTTOM_LIMIT = 930
LEVELS = 16


def set_size(w, h):
    """Scale the layout to another panel. 758x1024 is the reference."""
    global W, H, MARGIN, BODY_SIZE, LINE_HEIGHT, ATTR_SIZE, ATTR_BOTTOM, BOTTOM_LIMIT
    s = w / 758.0
    W, H = w, h
    MARGIN = int(round(26 * s))
    BODY_SIZE = int(round(73 * s))
    LINE_HEIGHT = int(round(92 * s))
    ATTR_SIZE = int(round(28 * s))
    ATTR_BOTTOM = h - int(round(27 * s))
    BOTTOM_LIMIT = h - int(round(94 * s))

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_REGULAR = os.path.join(HERE, "fonts", "Gelasio.ttf")
FONT_ITALIC = os.path.join(HERE, "fonts", "Gelasio-Italic.ttf")


def load_font(path, size, weight=None):
    f = ImageFont.truetype(path, size)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
    return f


def read_corpus(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("|")
            if len(parts) < 5:
                continue
            rows.append({
                "time": parts[0].strip(),
                "phrase": parts[1].strip(),
                "quote": parts[2].strip(),
                "title": parts[3].strip(),
                "author": parts[4].strip(),
                "flags": parts[5].strip() if len(parts) > 5 else "",
            })
    return rows


def clean(text):
    text = text.replace("<br/>", "\n").replace("<br />", "\n").replace("<br>", "\n")
    text = text.replace("\u2019", "\u2019").replace("\u201c", "\u201c")
    return re.sub(r"[ \t]+", " ", text).strip()


PERIOD_WORDS = ("dawn", "morning", "midday", "afternoon", "evening", "dusk",
                "nightfall", "twilight", "sunset", "sunrise", "predawn",
                "pre-morning", "night", "daybreak", "daylight", "small hours")
NUMBER_WORDS = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|hundred|quarter|half|past|to|o.clock|oclock)\b")


def is_generic_phrase(phrase):
    """True when the phrase names a period of day rather than a time.

    "dawn" and "early afternoon" are generic. "one minute past midnight",
    "10.07" and "half past three" are not.
    """
    p = phrase.lower().strip()
    if re.search(r"\d", p):
        return False
    if NUMBER_WORDS.search(p):
        return False
    return any(w in p for w in PERIOD_WORDS)


def find_phrase(text, phrase):
    """Locate the time phrase in the quote, tolerating punctuation drift.

    The corpus phrase and the quote can disagree on spacing, hyphens or
    trailing punctuation ("10:33 p.m." against "10:33pm"). An exact find
    misses those and the page renders with no bold at all.
    """
    if not phrase:
        return None
    i = text.lower().find(phrase.lower())
    if i >= 0:
        return (i, i + len(phrase))
    # normalise apostrophes on both sides: "six o'clock" against "six o’clock"
    def flat(x):
        return x.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")

    words = [re.escape(w) for w in flat(phrase).split() if w]
    if not words:
        return None
    m = re.compile(r"\W*".join(words), re.I).search(flat(text))
    return m.span() if m else None


def tokenize(quote, phrase):
    """Split into (word, bold) tokens, bolding the first occurrence of phrase."""
    text = clean(quote)
    bold_span = find_phrase(text, phrase)

    tokens = []
    for m in re.finditer(r"\S+|\n", text):
        word = m.group(0)
        start, end = m.span()
        if word == "\n":
            tokens.append(("\n", False))
            continue
        bold = bool(bold_span and start < bold_span[1] and end > bold_span[0])
        tokens.append((word, bold))
    return tokens


def wrap(tokens, font_r, font_b, max_width):
    """Greedy wrap. Returns list of lines, each a list of (word, bold, width).

    A word wider than the column is broken at character level rather than
    allowed to run past the margin.
    """
    space_r = font_r.getlength(" ")
    space_b = font_b.getlength(" ")

    def pieces(word, bold):
        """Split an over-wide word into chunks that fit."""
        f = font_b if bold else font_r
        out, chunk = [], ""
        for ch in word:
            if chunk and f.getlength(chunk + ch) > max_width:
                out.append((chunk, bold, f.getlength(chunk)))
                chunk = ch
            else:
                chunk += ch
        if chunk:
            out.append((chunk, bold, f.getlength(chunk)))
        return out

    lines, cur, cur_w = [], [], 0.0
    for word, bold in tokens:
        if word == "\n":
            lines.append(cur)
            cur, cur_w = [], 0.0
            continue
        f = font_b if bold else font_r
        w = f.getlength(word)
        sp = space_b if bold else space_r
        if w > max_width:
            if cur:
                lines.append(cur)
                cur, cur_w = [], 0.0
            for chunk in pieces(word, bold):
                lines.append([chunk])
            continue
        add = w if not cur else sp + w
        if cur and cur_w + add > max_width:
            lines.append(cur)
            cur, cur_w = [(word, bold, w)], w
        else:
            cur.append((word, bold, w))
            cur_w += add
    if cur:
        lines.append(cur)

    # A lone closing quote mark on its own line reads as an empty line and
    # throws the vertical centring off. Pull it back onto the previous line.
    if len(lines) > 1 and len(lines[-1]) == 1:
        word, bold, w = lines[-1][0]
        if word and all(c in "\"'\u201d\u2019!?.,;:" for c in word):
            prev = lines[-2]
            f = font_b if bold else font_r
            sp = space_b if bold else space_r
            prev_w = sum(x[2] for x in prev) + sp * (len(prev) - 1)
            # a quote mark may hang a few pixels past the column, which is
            # better than leaving it alone on a line
            if prev_w + sp + w <= max_width + 14:
                prev.append((word, bold, w))
                lines.pop()
    return lines


def layout(quote, phrase, size):
    font_r = load_font(FONT_REGULAR, size, 400)
    font_b = load_font(FONT_REGULAR, size, 700)
    tokens = tokenize(quote, phrase)
    lines = wrap(tokens, font_r, font_b, W - 2 * MARGIN)
    return font_r, font_b, lines


def fit_attribution(text, max_width, max_lines=3):
    """Wrap the attribution to the column, shrinking the font if it must.

    A long title used to be split once at the title/author boundary and then
    allowed to run past the left margin. This wraps properly and steps the
    size down until the block fits in at most `max_lines` lines.
    """
    size = ATTR_SIZE
    lines = []
    while size >= 18:
        font = load_font(FONT_ITALIC, size, 400)
        words = text.split()
        lines, cur = [], ""
        for w in words:
            trial = (cur + " " + w).strip()
            if not cur or font.getlength(trial) <= max_width:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        widest = max((font.getlength(l) for l in lines), default=0)
        if len(lines) <= max_lines and widest <= max_width:
            return font, lines
        size -= 2
    # still too long at the floor: trim the title and mark the elision
    font = load_font(FONT_ITALIC, 18, 400)
    words = text.split()
    while len(words) > 4:
        words.pop()
        trial = " ".join(words).rstrip(",;:") + "\u2026"
        lines, cur = [], ""
        for w in trial.split():
            t = (cur + " " + w).strip()
            if not cur or font.getlength(t) <= max_width:
                cur = t
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) <= max_lines:
            return font, lines
    return font, lines


def has_widow(lines):
    """True when the last line is a lone punctuation mark.

    It reads as an empty line and throws the vertical centring off, so the
    layout steps down a size until the mark joins the line above.
    """
    if len(lines) < 2 or len(lines[-1]) != 1:
        return False
    word = lines[-1][0][0]
    return bool(word) and all(c in "\"'\u201d\u2019!?.,;:" for c in word)


def fit_body(quote, phrase, floor=26, bottom=None):
    """Largest size at which the quote fits above the attribution.

    If even the floor overflows, the quote is trimmed at a sentence boundary
    so the page never runs into the attribution.
    """
    limit = BOTTOM_LIMIT if bottom is None else bottom
    text = quote
    while True:
        size = BODY_SIZE
        while size >= floor:
            font_r, font_b, lines = layout(text, phrase, size)
            lh = int(size * LINE_HEIGHT / BODY_SIZE)
            # leave room for descenders below the last baseline
            if MARGIN + len(lines) * lh <= limit - 10 and not has_widow(lines):
                return font_r, font_b, lines, lh, text
            size -= 3
        # still too tall: drop the last sentence and try again
        cut = max(text.rfind(". "), text.rfind("! "), text.rfind("? "))
        if cut > 60:
            text = text[:cut + 1].rstrip()
            continue
        # single long sentence: cut at a word boundary and mark the elision
        words = text.split()
        while len(words) > 8:
            words.pop()
            trial = " ".join(words).rstrip(",;:") + "\u2026"
            font_r, font_b, lines = layout(trial, phrase, floor)
            lh = int(floor * LINE_HEIGHT / BODY_SIZE)
            if MARGIN + len(lines) * lh <= limit - 10:
                return font_r, font_b, lines, lh, trial
        font_r, font_b, lines = layout(text, phrase, floor)
        return font_r, font_b, lines, int(floor * LINE_HEIGHT / BODY_SIZE), text


def render(quote, phrase, title, author, out_path):
    # Lay the attribution out first: the body is centred in what is left, so a
    # three-line attribution does not leave the quote looking top-heavy.
    maxw = W - 2 * MARGIN
    one = "\u2014%s, %s" % (title, author) if title else "\u2014%s" % author
    af, alines = fit_attribution(one, maxw)
    attr_lh = int(af.size * 1.25)
    attr_top = ATTR_BOTTOM - len(alines) * attr_lh

    body_bottom = min(BOTTOM_LIMIT, attr_top - 22)
    font_r, font_b, lines, lh, _text = fit_body(quote, phrase, bottom=body_bottom)

    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    # Centre the block in the column. A short quote pinned to the top leaves a
    # void below it; centred, the white space reads as deliberate.
    block = len(lines) * lh
    avail = body_bottom - MARGIN
    y = MARGIN + max(0, (avail - block) // 2)
    for line in lines:
        x = MARGIN
        for i, (word, bold, w) in enumerate(line):
            f = font_b if bold else font_r
            color = BOLD_COLOR if bold else BODY_COLOR
            d.text((x, y), word, font=f, fill=color)
            x += w
            if i < len(line) - 1:
                x += (font_b if bold else font_r).getlength(" ")
        y += lh

    ay = attr_top
    for line in alines:
        lw = af.getlength(line)
        # never let a long title push the line past the left margin
        d.text((max(MARGIN, W - MARGIN - lw), ay), line, font=af, fill=ATTR_COLOR)
        ay += attr_lh

    # The panel has 16 grey levels, so quantising to 16 loses nothing on the
    # device and cuts the file by about a third.
    if LEVELS:
        step = 255 // (LEVELS - 1)
        img = img.point(lambda v: int(round(v / step)) * step)

    img.save(out_path, "PNG", optimize=True)
    return out_path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=os.path.join(HERE, "data", "litclock_annotated.csv"))
    ap.add_argument("--extra", action="append", default=[],
                    help="additional corpus file, used to fill minutes the main corpus lacks")
    ap.add_argument("--out", default=os.path.join(HERE, "images", "metadata"))
    ap.add_argument("--only", help="render one minute, HH:MM")
    ap.add_argument("--author", help="only quotes by this author (substring, case insensitive)")
    ap.add_argument("--book", help="only quotes from this title (substring)")
    ap.add_argument("--genre", help="only quotes whose flags field contains this tag")
    ap.add_argument("--limit", type=int, default=0, help="stop after N images")
    ap.add_argument("--missing", metavar="DIR",
                    help="only render minutes that have no image in DIR yet")
    ap.add_argument("--max-per-minute", type=int, default=0, metavar="N",
                    help="render at most N pages per minute (0 = every quote)")
    ap.add_argument("--sfw", action="store_true", help="skip quotes flagged nsfw")
    ap.add_argument("--levels", type=int, default=16,
                    help="grey levels per page; 16 matches the panel, 0 = full")
    ap.add_argument("--size", default="758x1024", metavar="WxH",
                    help="panel size; 758x1024 (Paperwhite 1) is the reference, "
                         "600x800 for a Kindle 4 or Touch")
    args = ap.parse_args()

    global LEVELS
    LEVELS = args.levels
    try:
        sw, sh = [int(x) for x in args.size.lower().split("x")]
        set_size(sw, sh)
    except ValueError:
        print("--size wants WxH, for example 600x800", file=sys.stderr)
        return 2

    rows = read_corpus(args.csv)
    # The Herbert set ships alongside the main corpus; include it unless the
    # caller already named it.
    default_extra = os.path.join(HERE, "data", "herbert.csv")
    extras = list(args.extra)
    if os.path.exists(default_extra) and default_extra not in extras:
        extras.append(default_extra)
    for extra in extras:
        rows += read_corpus(extra)

    def keep(r):
        if args.sfw and "nsfw" in r["flags"]:
            return False
        if args.author and args.author.lower() not in r["author"].lower():
            return False
        if args.book and args.book.lower() not in r["title"].lower():
            return False
        if args.genre and args.genre.lower() not in r["flags"].lower():
            return False
        if args.only and r["time"] != args.only:
            return False
        return True

    rows = [r for r in rows if keep(r)]
    if not rows:
        print("no quotes matched", file=sys.stderr)
        return 1

    os.makedirs(args.out, exist_ok=True)
    by_minute = {}
    for r in rows:
        by_minute.setdefault(r["time"], []).append(r)

    # Prefer a quote that names an actual time over one that names a period,
    # so a one-page-per-minute build is as precise as the corpus allows.
    for minute in by_minute:
        by_minute[minute].sort(key=lambda r: is_generic_phrase(r["phrase"]))

    # --missing DIR: only render minutes that have no image in DIR yet
    have = set()
    if args.missing:
        for name in os.listdir(args.missing):
            m = re.match(r"quote_(\d{4})_", name)
            if m:
                have.add(m.group(1))

    made = 0
    for minute in sorted(by_minute):
        if args.missing and minute.replace(":", "") in have:
            continue
        picks = by_minute[minute]
        if args.max_per_minute:
            picks = picks[:args.max_per_minute]
        for i, r in enumerate(picks):
            name = "quote_%s_%d_credits.png" % (minute.replace(":", ""), i)
            render(r["quote"], r["phrase"], r["title"], r["author"],
                   os.path.join(args.out, name))
            made += 1
            if args.limit and made >= args.limit:
                print("rendered %d images into %s" % (made, args.out))
                return 0
    print("rendered %d images into %s" % (made, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
