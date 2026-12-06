#!/usr/bin/env python3
"""Harvest clock-time sentences from Google Books, fiction only.

Uses the public GData volumes feed, which still returns per-volume snippets and
a dc:subject tag, so results can be filtered to fiction without an API key.

    python3 gbooks.py --pages 3 --workers 3

Writes gut/gbooks.jsonl.
"""
import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeparse  # noqa: E402

NS = {"a": "http://www.w3.org/2005/Atom",
      "dc": "http://purl.org/dc/terms",
      "os": "http://a9.com/-/spec/opensearchrss/1.0/"}
UA = "litclock-corpus/1.0 (personal literary clock)"

FICTION_SUBJECTS = re.compile(r"fiction|novel|romance|mystery|fantasy|tales|stories", re.I)
# scanned periodicals and reference works that Google still tags Fiction
BAD_TITLE = re.compile(
    r"(?:#\d|\bvol\.|\bissue\b|magazine|journal|review|reader|anthology of|arithmetic|algebra|geometry|"
    r"trigonometry|calculus|medicine|surgery|anatomy|physiology|chemistry|physics|"
    r"astronomy|geology|dictionary|encyclop|almanac|year ?book|directory|"
    r"catalogue|catalog|textbook|text-book|manual of|handbook|guide to|"
    r"report of|proceedings|transactions|essays|lectures|sermons|"
    r"history of|biography|memoir|letters of|collected works|complete works|"
    r"poems|poetry|verse|hymns|ballads|songs|masterplots|world's greatest|"
    r"plot summaries|study guide|cliffs ?notes|sparknotes|companion to|"
    r"critical (?:study|edition|essays)|casebook|sourcebook|"
    r"bibliography|concordance|glossary|who's who)", re.I)

# --------------------------------------------------------------- queries

def query_phrases(rich=False):
    """One query per distinct clock phrase, covering every minute.

    Bare "midnight" and "noon" are useless as queries because they match book
    titles, so those minutes are reached through prepositional forms instead.
    """
    seen = set()
    out = []

    def add(c):
        c = c.strip()
        if c and c.lower() not in seen:
            seen.add(c.lower())
            out.append(c)

    for minute in range(1440):
        h, m = divmod(minute, 60)
        if minute == 0:
            for c in ("at midnight", "past midnight", "before midnight",
                      "after midnight", "until midnight", "midnight struck",
                      "twelve o'clock", "12 o'clock"):
                add(c)
            continue
        if minute == 720:
            for c in ("at noon", "past noon", "before noon", "after noon",
                      "until noon", "twelve o'clock", "12 o'clock"):
                add(c)
            continue
        ts = timeparse.timestring(minute)
        add(ts)
        if m:
            add("%d:%02d" % (h, m))
            add("%d.%02d" % (h, m))
        if not rich:
            continue
        add("at " + ts)
        h12 = h % 12 or 12
        word = timeparse._word(h12)
        if m:
            # "three fifteen", "eleven forty-five"
            add("%s %s" % (word, timeparse._word(m)))
            add("%d:%02d a.m." % (h12, m))
            add("%d:%02d p.m." % (h12, m))
            add("%s past %s" % (timeparse._word(m), word) if m < 30 else
                "%s to %s" % (timeparse._word(60 - m), timeparse._word((h + 1) % 12 or 12)))
        if m == 0:
            for c in ("%s o'clock" % word, "at %s o'clock" % word,
                      "%s in the morning" % word, "%s in the afternoon" % word,
                      "%s in the evening" % word, "%s at night" % word,
                      "%s a.m." % word, "%s p.m." % word,
                      "%d a.m." % h12, "%d p.m." % h12):
                add(c)
        elif m == 30:
            add("half-past %s" % word)
            add("at half past %s" % word)
        elif m == 15:
            add("quarter past %s" % word)
            add("a quarter past %s" % word)
        elif m == 45:
            add("quarter to %s" % timeparse._word((h + 1) % 12 or 12))
            add("a quarter to %s" % timeparse._word((h + 1) % 12 or 12))
    return out


def fetch(phrase, start, n=20, retries=3):
    url = "https://www.google.com/books/feeds/volumes?" + urllib.parse.urlencode(
        {"q": '"%s" subject:Fiction' % phrase, "max-results": n, "start-index": start})
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as resp:
                return ET.fromstring(resp.read())
        except Exception:
            time.sleep(1.2 * (attempt + 1))
    return None


# ------------------------------------------------------------ text repair

def deocr(s):
    """Undo the spacing damage that OCR leaves in snippets."""
    s = html.unescape(html.unescape(s or ""))
    s = s.replace("\u00a0", " ").replace("\u00ad", "")
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)          # "word ," -> "word,"
    s = re.sub(r"([(\[])\s+", r"\1", s)
    s = re.sub(r"\s+([)\]])(?=\s|$)", r"\1", s)
    s = re.sub(r"(?<=\w)\s*-\s*(?=\w)", "-", s)     # "half - past" -> "half-past"
    s = re.sub(r"(?<=\w)\s+'\s*(?=\w)", "'", s)     # "don ' t" -> "don't"
    s = re.sub(r"\s+", " ", s).strip()
    return s


SENT_END = re.compile(r'(?<=[.!?])["\u201d\u2019]?\s+(?=[A-Z"\u201c\u2018])')
SENT_END_LOOSE = re.compile(r'(?<=[.!?])["\u201d\u2019]?\s+(?=[a-z0-9])')
LEAD_JUNK = re.compile(r"^(?:\.\.\.|\u2026|\[|\()\s*")
# a snippet that starts mid-sentence often begins with the time preposition
LEAD_PREP = re.compile(r"^(?:at|by|until|till|about|around|towards?|past|after|"
                       r"before|near|shortly|just)\b", re.I)
TAIL_JUNK = re.compile(r"(?:\s*(?:\.\.\.|\u2026))$")


def best_sentence(snippet, phrase):
    """Pull the complete sentence around the match out of a snippet."""
    s = deocr(snippet)
    s = LEAD_JUNK.sub("", s)
    s = TAIL_JUNK.sub("", s)
    low = s.lower()
    p = phrase.lower()
    pos = low.find(p)
    if pos < 0:
        # OCR may have split the phrase; fall back to a looser search
        loose = re.sub(r"[^a-z0-9 ]", "", p)
        pos = re.sub(r"[^a-z0-9 ]", "", low).find(loose)
        if pos < 0:
            return None
    # sentence boundaries around the match
    start = 0
    for rx in (SENT_END, SENT_END_LOOSE):
        for m in rx.finditer(s):
            if m.end() <= pos and m.end() > start:
                start = m.end()
    end = len(s)
    m = SENT_END.search(s, pos)
    if m:
        end = m.end()
    sent = s[start:end].strip()
    if sent and sent[0].islower() and LEAD_PREP.match(sent):
        sent = sent[0].upper() + sent[1:]
    return sent or None


BAD_CHARS = re.compile(r"[\u0600-\u06ff\u0400-\u04ff\u4e00-\u9fff]|(?:\b\w\b\s*){4,}")
# front matter, publisher boilerplate and chapter headings read badly on a clock
CAPS_RUN = re.compile(r"\b[A-Z]{3,}(?:\s+[A-Z]{3,}){2,}\b")
# chapter headings and cast lists: "ELEVEN: Gus TWELVE: Tess THIRTEEN: Gus"
LABEL_RUN = re.compile(r"(?:\b[A-Za-z]{3,}\s*:\s*\w+\s*){3,}")
CTX = re.compile(
    r"(?:\b(?:at|by|until|till|about|around|towards?|past|after|before|near|"
    r"shortly|exactly|precisely|punctually|sharp|struck|strikes|striking|"
    r"clock|watch|o'clock|chimes?|chimed|tolls?|tolled|reads?|showed?|marked)\b"
    r"|\d\s?[:.]\s?\d\d)", re.I)
SELF_CTX = re.compile(r"(?:o'clock|clock|struck|strikes|a\.?m\.?|p\.?m\.?|midnight|noon|midday)", re.I)
BOILER = re.compile(
    r"(?:front cover|back cover|title page|copyright|all rights reserved|"
    r"published by|an original publication|printed in|thorndike|"
    r"pre-publication|praise for|also by|a novel by|isbn|"
    r"send your letters|correspondence|subscribe|newsletter)", re.I)


def good(sent, phrase, title=""):
    n = len(sent)
    if n < 55 or n > 330:
        return False
    if BAD_CHARS.search(sent):
        return False
    if CAPS_RUN.search(sent):
        return False
    if LABEL_RUN.search(sent):
        return False
    if BOILER.search(sent):
        return False
    # a match driven by the book's own title is front matter, not prose
    if title and phrase.lower() in title.lower():
        return False
    if not re.match(r'^["\u201c\u2018(\[]?[A-Z]', sent):
        return False
    if not re.search(r'[.!?]["\u201d\u2019]?$', sent):
        return False
    letters = sum(c.isalpha() for c in sent)
    if letters / n < 0.66:
        return False
    if len(re.findall(r"\d", sent)) > 6:
        return False
    if sent.count(",") > 9:
        return False
    if re.search(r"\s\d{1,4}\.$", sent):
        return False
    pos = sent.lower().find(phrase.lower())
    if pos < 0:
        return False
    # the prose has to frame it as a clock reading: "eight to five is a bummer"
    # is a work schedule, not a time
    if not SELF_CTX.search(phrase):
        words = sent[max(0, pos - 40):pos].split()
        if not CTX.search(" ".join(words[-2:])):
            return False
    return True


def harvest_phrase(phrase, pages):
    """Return the rows for one phrase, or None if the feed refused us."""
    out = []
    for page in range(pages):
        root = fetch(phrase, 1 + page * 20)
        if root is None:
            if page == 0:
                return None      # rate limited or unreachable, not "no results"
            break
        entries = root.findall("a:entry", NS)
        if not entries:
            break
        for e in entries:
            title = (e.findtext("dc:title", namespaces=NS) or "").strip()
            author = (e.findtext("dc:creator", namespaces=NS) or "").strip()
            subs = [s.text or "" for s in e.findall("dc:subject", NS)]
            if not title or not author:
                continue
            if BAD_TITLE.search(title):
                continue
            if not any(FICTION_SUBJECTS.search(s) for s in subs):
                continue
            snip = e.findtext("dc:description", namespaces=NS) or ""
            sent = best_sentence(snip, phrase)
            if not sent or not good(sent, phrase, title):
                continue
            hits = timeparse.parse_times(sent)
            if not hits:
                continue
            for minute, ph in hits:
                out.append({
                    "time": "%02d:%02d" % divmod(minute, 60),
                    "timestring": timeparse.timestring(minute),
                    "quote": sent,
                    "title": title,
                    "author": author,
                    "gid": e.findtext("dc:identifier", namespaces=NS) or "",
                    "src": "gbooks",
                })
        time.sleep(0.15)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=3)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rich", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "gut", "gbooks.jsonl"))
    args = ap.parse_args()

    phrases = query_phrases(rich=args.rich)
    if args.limit:
        phrases = phrases[:args.limit]
    print("phrases: %d" % len(phrases), file=sys.stderr)

    done = total = 0
    seen = set()
    t0 = time.time()
    with open(args.out, "w", encoding="utf-8") as f, \
            ThreadPoolExecutor(max_workers=args.workers) as ex:
        for rows in ex.map(lambda p: harvest_phrase(p, args.pages), phrases):
            for r in rows:
                key = (r["title"].lower(), re.sub(r"\W+", "", r["quote"].lower())[:120])
                if key in seen:
                    continue
                seen.add(key)
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                total += 1
            done += 1
            if done % 50 == 0:
                el = time.time() - t0
                print("%d/%d phrases, %d rows, %.0fs (%.1f/s)"
                      % (done, len(phrases), total, el, done / el), file=sys.stderr)
    print("done: %d phrases, %d rows -> %s" % (done, total, args.out), file=sys.stderr)


if __name__ == "__main__":
    main()
