#!/usr/bin/env python3
"""Harvest clock-time sentences from Project Gutenberg fiction.

    python3 harvest.py --ids 1342 11 1661        # specific books
    python3 harvest.py --all                     # every English fiction text

Writes JSONL of candidates to gut/candidates.jsonl, one record per
(sentence, minute) pair, with the source book attached.
"""
import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
GUT = os.path.join(HERE, "gut")
TXT = os.path.join(GUT, "txt")
CATALOG = os.path.join(GUT, "pg_catalog.csv")
UA = "litclock-corpus/1.0 (personal literary clock; contact via github)"

sys.path.insert(0, HERE)
import timeparse  # noqa: E402

# --------------------------------------------------------------- catalogue

def fiction_ids():
    """English fiction text ids from the Gutenberg catalogue."""
    out = []
    with open(CATALOG, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["Type"] != "Text" or r["Language"] != "en":
                continue
            blob = (r["Bookshelves"] + " " + r["Subjects"]).lower()
            if "fiction" in blob or r["LoCC"].startswith("PZ"):
                out.append((int(r["Text#"]), r["Title"], r["Authors"]))
    return out


def meta_map():
    m = {}
    with open(CATALOG, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            m[int(r["Text#"])] = (r["Title"], r["Authors"])
    return m


# ---------------------------------------------------------------- download

def fetch(book_id, retries=3):
    path = os.path.join(TXT, "%d.txt" % book_id)
    if os.path.exists(path) and os.path.getsize(path) > 2000:
        return path
    url = "https://www.gutenberg.org/cache/epub/%d/pg%d.txt" % (book_id, book_id)
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            if len(data) < 2000:
                return None
            with open(path, "wb") as f:
                f.write(data)
            return path
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


# ------------------------------------------------------------------ text

START_RE = re.compile(r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.I | re.S)
END_RE = re.compile(r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.I | re.S)


def body(text):
    m = START_RE.search(text)
    if m:
        text = text[m.end():]
    m = END_RE.search(text)
    if m:
        text = text[:m.start()]
    return text


ABBREV_END = re.compile(
    r"(?:\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|Capt|Col|Gen|Lt|Sgt|Rev|Hon|Messrs|Mme|Mlle|"
    r"vs|etc|e\.g|i\.e|a\.m|p\.m|No|Vol|Ch|pp|cf|Ed|Esq|Bart|Yrs|Ave|Rd|Ft|Mt|"
    r"Co|Corp|Inc|Ltd|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
    r"Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri|Sat|Sun)\.|\.\.\.)$", re.I)
SENT_SPLIT = re.compile(r'(?<=[.!?])["\u201d\u2019\']?\s+(?=[A-Z"\u201c\u2018(\[])')


def sentences(text):
    for para in re.split(r"\n\s*\n", text):
        para = re.sub(r"\s+", " ", para).strip()
        if not para:
            continue
        buf = ""
        for part in SENT_SPLIT.split(para):
            part = part.strip()
            if not part:
                continue
            buf = (buf + " " + part) if buf else part
            if ABBREV_END.search(buf):
                continue          # the split landed inside an abbreviation
            yield buf
            buf = ""
        if buf:
            yield buf


# ------------------------------------------------------------- filtering

DIGITS_RE = re.compile(r"\d")
JUNK_RE = re.compile(
    r"(?:\bCHAPTER\b|\bCONTENTS\b|\bTable of Contents\b|\bPage \d|\bVol\.\s*[IVX]+|"
    r"\bTranscriber|\bProject Gutenberg|\bISBN\b|\bcopyright\b|\bPrinted by\b|"
    r"\bPrice\b|\bper cent\b|\bper centum\b|\bAppendix\b|\bIndex\b|\bFootnote\b)",
    re.I)
MATHY_RE = re.compile(r"(?:\d\s*[+\-*/=]\s*\d|\b\d+\.\d+\b|\bdegrees?\b|\blatitude\b|\blongitude\b)")

# a time phrase only counts when the prose frames it as a clock reading
CTX_RE = re.compile(
    r"(?:\b(?:at|by|until|till|about|around|towards?|past|after|before|near|"
    r"shortly|exactly|precisely|punctually|sharp|struck|strikes|striking|"
    r"clock|watch|o'clock|chimes?|chimed|tolls?|tolled|reads?|showed?|marked)\b"
    r"|\d\s?[:.]\s?\d\d)", re.I)
SELF_CTX_RE = re.compile(r"(?:o'clock|clock|struck|strikes|a\.?m\.?|p\.?m\.?|midnight|noon|midday)", re.I)


TIME_HINT = re.compile(
    r"\d|o'?clock|clock|midnight|noon|midday|struck|strikes|striking|chime|chimed|"
    r"toll|tolled|half|quarter|a\.m|p\.m|"
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b", re.I)


def good_sentence(s, phrase):
    """Reject prose that will not read well on a clock face."""
    n = len(s)
    if n < 55 or n > 330:
        return False
    if JUNK_RE.search(s):
        return False
    if MATHY_RE.search(s):
        return False
    if len(DIGITS_RE.findall(s)) > 6:
        return False
    letters = sum(c.isalpha() for c in s)
    if letters / n < 0.62:
        return False
    if s.isupper():
        return False
    # a sentence that opens lowercase or with stray punctuation was cut mid-way
    if not re.match(r'^["\u201c\u2018(\[]?[A-Z]', s):
        return False
    # unbalanced quotation marks mean the snippet was truncated
    if (s.count('"') + s.count("\u201c") + s.count("\u201d")) % 2:
        return False
    if "***" in s or "\x00" in s:
        return False
    # the time phrase must actually sit inside the sentence
    pos = s.lower().find(phrase.lower())
    if pos < 0:
        return False
    # and the prose must frame it as a clock reading, not a stray number.
    # The cue has to sit within two words of the phrase, otherwise "at once,
    # the chances are ten to one" reads as a clock.
    if not SELF_CTX_RE.search(phrase):
        window = s[max(0, pos - 40):pos]
        words = window.split()
        if not CTX_RE.search(" ".join(words[-2:])):
            return False
    # drop sentences that are mostly a list of names or a stage direction
    if s.count(",") > 9:
        return False
    return True


# ------------------------------------------------------------------ main

def harvest_one(book_id, meta):
    path = fetch(book_id)
    if not path:
        return []
    try:
        raw = open(path, encoding="utf-8", errors="replace").read()
    except Exception:
        return []
    title, author = meta.get(book_id, ("", ""))
    if not title:
        return []
    out = []
    seen = set()
    for s in sentences(body(raw)):
        if not TIME_HINT.search(s):
            continue
        hits = timeparse.parse_times(s)
        if not hits:
            continue
        for minute, phrase in hits:
            if not good_sentence(s, phrase):
                continue
            key = (minute, s[:120])
            if key in seen:
                continue
            seen.add(key)
            out.append({
                "time": "%02d:%02d" % divmod(minute, 60),
                "timestring": timeparse.timestring(minute),
                "quote": s,
                "title": title,
                "author": author,
                "gid": book_id,
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(GUT, "candidates.jsonl"))
    args = ap.parse_args()

    os.makedirs(TXT, exist_ok=True)
    meta = meta_map()
    if args.ids:
        ids = args.ids
    else:
        ids = [i for i, _, _ in fiction_ids()]
    if args.limit:
        ids = ids[:args.limit]
    if args.shards > 1:
        ids = ids[args.shard::args.shards]
    print("books: %d" % len(ids), file=sys.stderr)

    done = 0
    total = 0
    t0 = time.time()
    with open(args.out, "w", encoding="utf-8") as f, \
            ThreadPoolExecutor(max_workers=args.workers) as ex:
        for rows in ex.map(lambda i: harvest_one(i, meta), ids):
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            total += len(rows)
            done += 1
            if done % 200 == 0:
                el = time.time() - t0
                print("%d/%d books, %d candidates, %.0fs (%.1f/s)"
                      % (done, len(ids), total, el, done / el), file=sys.stderr)
    print("done: %d books, %d candidates -> %s" % (done, total, args.out), file=sys.stderr)


if __name__ == "__main__":
    main()
