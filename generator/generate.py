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
    """Span of the phrase in the text, tolerant of how the corpus and the quote
    disagree.

    The corpus phrase and the text differ on apostrophes (straight against
    curly), hyphens ("twenty-three" against "twenty three") and spacing, and an
    exact find leaves the page with no highlight at all: 296 of the 30,188 rows.
    Normalise the punctuation one character for one, so the span still indexes
    the text that gets drawn, and allow any non-word run between the words.
    """
    def norm(s):
        for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'),
                     ("\u201d", '"'), ("\u2014", "-"), ("\u2013", "-")):
            s = s.replace(a, b)
        return s

    t = norm(text).lower()
    words = [w for w in re.split(r"[\s\-]+", norm(phrase).lower()) if w]
    if not words:
        return None
    m = re.search(r"\W*".join(re.escape(w) for w in words), t)
    return m.span() if m else None


def tokenize(quote, phrase):
    """Split into (word, bold) tokens, bolding the first occurrence of phrase."""
    text = clean(quote)
    bold_span = find_phrase(text, phrase) if phrase else None

    tokens = []
    pos = 0
    for m in re.finditer(r"\S+|\n", text):
        word = m.group(0)
        start, end = m.span()
        if word == "\n":
            tokens.append(("\n", False))
            continue
        bold = bool(bold_span and start < bold_span[1] and end > bold_span[0])
        tokens.append((word, bold))
        pos = end
    return tokens


def wrap(tokens, font_r, font_b, max_width):
    """Greedy wrap. Returns list of lines, each a list of (word, bold, width)."""
    space_r = font_r.getlength(" ")
    space_b = font_b.getlength(" ")
    lines, cur, cur_w = [], [], 0.0
    for word, bold in tokens:
        if word == "\n":
            lines.append(cur)
            cur, cur_w = [], 0.0
            continue
        f = font_b if bold else font_r
        w = f.getlength(word)
        sp = space_b if bold else space_r
        # A single token wider than the column is broken at character level.
        # Left whole it runs past the margin and the panel clips it mid-word:
        # "sixty-six--forty-eight" came out as "sixty-six--forty-eigh".
        if w > max_width:
            if cur:
                lines.append(cur)
                cur, cur_w = [], 0.0
            # Prefer a break at a hyphen or a dash inside the token, so a
            # compound splits at its joint rather than mid-syllable.
            parts = [x for x in re.split(r"(?<=[-\u2013\u2014])", word) if x]
            if len(parts) > 1:
                piece = ""
                for part in parts:
                    if piece and f.getlength(piece + part) > max_width:
                        lines.append([(piece, bold, f.getlength(piece))])
                        piece = part
                    else:
                        piece += part
                if piece:
                    cur, cur_w = [(piece, bold, f.getlength(piece))], f.getlength(piece)
                continue
            # No joint to break on: character level, and every character kept.
            piece = ""
            for ch in word:
                if piece and f.getlength(piece + ch) > max_width:
                    lines.append([(piece, bold, f.getlength(piece))])
                    piece = ch
                else:
                    piece += ch
            if piece:
                cur, cur_w = [(piece, bold, f.getlength(piece))], f.getlength(piece)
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
    return lines


def layout(quote, phrase, size):
    font_r = load_font(FONT_REGULAR, size, 400)
    font_b = load_font(FONT_REGULAR, size, 700)
    tokens = tokenize(quote, phrase)
    lines = wrap(tokens, font_r, font_b, W - 2 * MARGIN)
    return font_r, font_b, lines


def attribution(title, author, maxw):
    """Lay out the credit so it always fits, and the author stays whole.

    One line if it fits. Otherwise the title on its own line and the author
    below it, alone. The author is never split across two rows: if the name is
    too wide for the column the type shrinks until it fits, and only a name
    that still will not fit at the floor is trimmed.

    Joe chose the shrink over the wrap after seeing both: at 16px the credit
    still looks deliberate, where a wrapped block competes with the body. Do not
    "fix" the small type without showing him the alternative again.
    """
    sizes = list(range(ATTR_SIZE, 13, -2))

    # 1. the whole credit on one line, unless the title itself carries a comma.
    # "—New Yorker, The, Anonymous" reads as three names rather than a title and
    # an author, so a comma in the title forces the two-line form below.
    if "," not in title:
        for size in sizes:
            f = load_font(FONT_ITALIC, size, 400)
            one = "\u2014%s, %s" % (title, author) if title else "\u2014%s" % author
            if f.getlength(one) <= maxw:
                return [one], size

    # 2. title above, author whole and alone on the bottom row
    for size in sizes:
        f = load_font(FONT_ITALIC, size, 400)
        if f.getlength(author) > maxw:
            continue                      # the name must fit in one piece
        if not title:
            return ["\u2014%s" % author], size
        head = "\u2014%s," % title
        if f.getlength(head) <= maxw:
            return [head, author], size
        # title too long for one row: wrap it, author still whole below
        lines, cur = [], ""
        for word in head.split():
            trial = (cur + " " + word).strip()
            if f.getlength(trial) <= maxw:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        if len(lines) <= 4:
            return lines + [author], size

    # 3. floor: smallest type, author whole, title trimmed to fit above it
    size = sizes[-1]
    f = load_font(FONT_ITALIC, size, 400)

    def trim(text, tail):
        """Shorten text until text+tail fits. Cut counts down, so it ends."""
        cut = len(text)
        while cut > 4 and f.getlength(text[:cut].rstrip(" ,;:") + tail) > maxw:
            cut -= 1
        return text[:cut].rstrip(" ,;:") + tail

    name = author if f.getlength(author) <= maxw else trim(author, "\u2026")
    if not title:
        return ["\u2014%s" % name], size
    head = trim("\u2014%s" % title, "\u2026,")
    return [head, name], size


def render(quote, phrase, title, author, out_path, align="top"):
    size = BODY_SIZE
    while size >= 34:
        font_r, font_b, lines = layout(quote, phrase, size)
        lh = int(size * LINE_HEIGHT / BODY_SIZE)
        if MARGIN + len(lines) * lh <= BOTTOM_LIMIT:
            # A short lone token on the last row is a widow: "p.m." alone under a
            # line that had 200px to spare reads as a stray fragment, which is
            # what the panel showed at 10:43. Step down until the row disappears,
            # but only for a genuinely short token, so a long word ending a quote
            # is left at full size. Bounded to six steps.
            if (len(lines) > 1 and len(lines[-1]) == 1
                    and lines[-1][0][2] < (W - 2 * MARGIN) / 4.0):
                for cand in range(size - 3, max(34, size - 18) - 1, -3):
                    _, _, fewer = layout(quote, phrase, cand)
                    lh2 = int(cand * LINE_HEIGHT / BODY_SIZE)
                    if (len(fewer) < len(lines)
                            and MARGIN + len(fewer) * lh2 <= BOTTOM_LIMIT):
                        size = cand
                        font_r, font_b, lines = layout(quote, phrase, cand)
                        lh = lh2
                        break
            break
        size -= 3
    else:
        font_r, font_b, lines = layout(quote, phrase, 34)
        lh = int(34 * LINE_HEIGHT / BODY_SIZE)

    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    # The body sits between the top margin and the line above the attribution.
    # Top-aligned pages start at the margin; centred pages put the block in the
    # middle of that space, so a short quote floats and a long one barely moves.
    y = MARGIN
    if align == "center":
        block = len(lines) * lh
        y = MARGIN + max(0, (BOTTOM_LIMIT - MARGIN - block) // 2)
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

    # attribution, right aligned, pinned to the bottom.
    maxw = W - 2 * MARGIN
    alines, asize = attribution(title, author, maxw)
    af = load_font(FONT_ITALIC, asize, 400)
    step = int(asize * 1.25)
    ay = ATTR_BOTTOM - len(alines) * step
    for line in alines:
        lw = af.getlength(line)
        d.text((W - MARGIN - lw, ay), line, font=af, fill=ATTR_COLOR)
        ay += step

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
    ap.add_argument("--align", choices=["top", "center"], default="top",
                    help="where the body sits vertically on the page")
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
        for root, _dirs, files in os.walk(args.missing):
            for name in files:
                m = re.match(r"quote_(\d{4})_", name)
                if m:
                    have.add(m.group(1))

    made = 0
    failed = []
    for minute in sorted(by_minute):
        if args.missing and minute.replace(":", "") in have:
            continue
        picks = by_minute[minute]
        if args.max_per_minute:
            picks = picks[:args.max_per_minute]
        for i, r in enumerate(picks):
            name = "quote_%s_%d_credits.png" % (minute.replace(":", ""), i)
            # One bad row must not end a 30,000 page build. Record it and go on;
            # the summary at the end names what was skipped.
            try:
                render(r["quote"], r["phrase"], r["title"], r["author"],
                       os.path.join(args.out, name), align=args.align)
            except Exception as exc:
                failed.append((name, exc))
                continue
            made += 1
            if args.limit and made >= args.limit:
                print("rendered %d images into %s" % (made, args.out))
                return 0
    print("rendered %d images into %s" % (made, args.out))
    if failed:
        print("%d pages failed:" % len(failed), file=sys.stderr)
        for name, exc in failed[:10]:
            print("  %s: %s" % (name, exc), file=sys.stderr)
        if len(failed) > 10:
            print("  ... and %d more" % (len(failed) - 10), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
