#!/usr/bin/env python3
"""Merge the consolidated corpus with harvested candidates.

    python3 merge.py

Reads  litclock_merged.csv   (base + the eight community repos, deduped)
       gut/candidates.jsonl  (Project Gutenberg harvest)
       gut/gbooks.jsonl      (Google Books harvest)

Writes litclock_expanded.csv  in the corpus format:
       time|timestring|quote|title|author|flag

New rows are deduped against the corpus and against each other, scored for how
well they will read on a clock face, and capped per minute so no single minute
is swamped by one prolific source.
"""
import csv
import difflib
import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeparse  # noqa: E402

MERGED = os.path.join(HERE, "litclock_merged.csv")
OUT = os.path.join(HERE, "litclock_expanded.csv")
PER_MINUTE_CAP = 250

# ---------------------------------------------------------------- normalising

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
NONALNUM_RE = re.compile(r"[^a-z0-9 ]+")


def clean(s):
    if s is None:
        return ""
    s = TAG_RE.sub(" ", s)
    s = s.replace("\u00ad", "").replace("\ufeff", "")
    return WS_RE.sub(" ", s).strip()


def norm(s):
    s = clean(s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", " and ")
    return WS_RE.sub(" ", NONALNUM_RE.sub(" ", s)).strip()


def tokens(s):
    return set(norm(s).split())


def clean_author(a):
    """Gutenberg writes "Doyle, Arthur Conan, 1859-1930; Illustrator [X]".

    A clock face wants "Arthur Conan Doyle".
    """
    a = (a or "").split(";")[0].strip()
    a = re.sub(r"\[[^\]]*\]", " ", a)
    a = re.sub(r",?\s*(?:author|editor|illustrator|translator|compiler|contributor|"
               r"joint author|ed\.|tr\.|ill\.)\s*$", "", a, flags=re.I)
    a = re.sub(r",?\s*\d{3,4}\??\s*-\s*\d{0,4}\s*$", "", a)
    a = re.sub(r",?\s*\d{3,4}\s*$", "", a)
    a = a.strip(" ,;.")
    if "," in a:
        last, first = a.split(",", 1)
        a = (first.strip() + " " + last.strip()).strip()
    a = re.sub(r"\s+", " ", a).strip(" ,;.")
    return a or "Anonymous"


def clean_title(t):
    t = (t or "").strip()
    t = re.sub(r'^"+|"+$', "", t).strip()
    t = re.sub(r"\s+", " ", t)
    return t


def near(a, b, threshold=0.90):
    return near_tk(tokens(a), tokens(b), threshold)


def near_tk(ta, tb, threshold=0.90):
    """Token-set similarity on precomputed sets."""
    if not ta or not tb:
        return False
    if min(len(ta), len(tb)) / max(len(ta), len(tb)) < 0.55:
        return False
    return difflib.SequenceMatcher(None, sorted(ta), sorted(tb)).ratio() >= threshold


# ------------------------------------------------------------------- scoring

CTX = re.compile(
    r"(?:\b(?:at|by|until|till|about|around|towards?|past|after|before|near|"
    r"shortly|exactly|precisely|punctually|sharp|struck|strikes|striking|"
    r"clock|watch|o'clock|chimes?|chimed|tolls?|tolled|reads?|showed?|marked)\b"
    r"|\d\s?[:.]\s?\d\d)", re.I)
SELF_CTX = re.compile(r"(?:o'clock|clock|struck|strikes|a\.?m\.?|p\.?m\.?|midnight|noon|midday)", re.I)

# "hell" and "damn" are too common in ordinary prose to flag; keep the words
# that would actually raise an eyebrow on a shelf
PROFANITY = re.compile(
    r"\b(?:fuck\w*|shit\w*|cunt\w*|bastard\w*|bitch\w*|asshole\w*|"
    r"cock\w*|prick\w*|whore\w*|slut\w*|tits?\b|nigg\w*|bollocks)\b", re.I)

# a hyphen that joins two lowercase fragments is usually a line-break artifact
HYPHEN_ARTIFACT = re.compile(r"\b[a-z]{2,}-[a-z]{2,}\b")
KNOWN_HYPHENS = re.compile(
    r"\b(?:half-past|quarter-past|twenty-|thirty-|forty-|fifty-|to-day|to-night|"
    r"to-morrow|good-bye|good-night|any-thing|every-thing|some-thing|no-thing|"
    r"some-body|any-body|every-body|no-body|my-self|your-self|him-self|her-self|"
    r"it-self|our-selves|them-selves|can-not|do-not|did-not|was-not|were-not|"
    r"is-not|are-not|will-not|would-not|could-not|should-not|shall-not|"
    r"may-not|might-not|has-not|have-not|had-not|does-not|did-not|"
    r"grand-mother|grand-father|step-mother|step-father|"
    r"well-known|ill-tempered|self-|mid-|re-|un-|in-|out-|over-|under-)", re.I)


RE_DOUBLED = re.compile(r"\b(\w+)\s+\1\b", re.I)
RE_CAPS_RUN = re.compile(r"\b[A-Z]{3,}(?:\s+[A-Z]{3,}){2,}\b")
RE_STRAY = re.compile(r"(?:\b\w\b\s*){4,}")
RE_OCR_HYPHEN = re.compile(r"\b[a-z]{2,}-[a-z]{2,}\b")
KNOWN_HYPHENS = re.compile(
    r"\b(?:half-past|quarter-past|twenty-|thirty-|forty-|fifty-|to-day|to-night|"
    r"to-morrow|good-bye|good-night|any-thing|every-thing|some-thing|no-thing|"
    r"some-body|any-body|every-body|no-body|my-self|your-self|him-self|her-self|"
    r"it-self|our-selves|them-selves|can-not|do-not|did-not|was-not|were-not|"
    r"is-not|are-not|will-not|would-not|could-not|should-not|shall-not|"
    r"may-not|might-not|has-not|have-not|had-not|does-not|grand-mother|"
    r"grand-father|step-mother|step-father|well-known|ill-tempered|self-|mid-)", re.I)


def text_ok(q):
    """Reject prose that will read badly on a clock face."""
    if len(q) > 330 or len(q) < 55:
        return False
    if not re.match(r'^["\u201c\u2018(\[]?[A-Z0-9]', q):
        return False
    if not re.search(r'[.!?\u201d"]$', q):
        return False
    if (q.count('"') + q.count("\u201c") + q.count("\u201d")) % 2:
        return False
    if RE_DOUBLED.search(q) or RE_CAPS_RUN.search(q) or RE_STRAY.search(q):
        return False
    if RE_OCR_HYPHEN.search(q) and not KNOWN_HYPHENS.search(q):
        return False
    if len(re.findall(r"\d", q)) > 6:
        return False
    return True


def score(row):
    """Higher is better. Rewards clean, self-contained, mid-length prose."""
    q = row["quote"]
    n = len(q)
    s = 0.0
    # length sweet spot for a clock face
    if 90 <= n <= 200:
        s += 3.0
    elif 70 <= n <= 260:
        s += 2.0
    elif 55 <= n <= 330:
        s += 1.0
    # a named clock reference reads better than a bare number
    if re.search(r"o'clock|clock|struck|strikes|chimes|tolled|watch", q, re.I):
        s += 2.0
    if re.search(r"\b(?:at|by|until|till|about|towards?|past|after|before)\s+"
                 r"(?:\w+\s+){0,3}(?:\d{1,2}|one|two|three|four|five|six|seven|"
                 r"eight|nine|ten|eleven|twelve|midnight|noon)", q, re.I):
        s += 1.5
    # dialogue fragments and OCR damage
    if q.count('"') + q.count("\u201c") + q.count("\u201d") > 4:
        s -= 1.0
    if HYPHEN_ARTIFACT.search(q) and not KNOWN_HYPHENS.search(q):
        s -= 1.5
    if re.search(r"\b\w{1,2}\s+\w{1,2}\s+\w{1,2}\b", q):
        s -= 0.5
    if re.search(r"[A-Z]{4,}", q):
        s -= 1.0
    # a sentence that opens with the time reads like a clock
    if re.match(r'^["\u201c]?(?:\d{1,2}|one|two|three|four|five|six|seven|eight|'
                r'nine|ten|eleven|twelve|midnight|noon|half|quarter)\b', q, re.I):
        s += 1.0
    # very long titles are usually omnibus editions
    if len(row["title"]) > 70:
        s -= 1.0
    return s


# ---------------------------------------------------------------------- main

def repair_phrase(row):
    """Make the timestring the text actually present in the quote.

    The clock bolds the phrase inside the quote. A canonical phrase that the
    author never wrote ("10:33 p.m." against "ten thirty-three last night")
    renders with no highlight at all. If the assigned minute is not in the
    quote either, the row is re-filed under the first time it does name.
    Returns None when the quote names no time at all.
    """
    q = row["quote"]
    ph = (row.get("timestring") or "").strip()
    if ph and ph.lower() in q.lower():
        return row
    hits = timeparse.parse_times(q)
    for minute, found in hits:
        if "%02d:%02d" % divmod(minute, 60) == row["time"]:
            row["timestring"] = WS_RE.sub(" ", found).strip()
            return row
    if hits:
        minute, found = hits[0]
        row["time"] = "%02d:%02d" % divmod(minute, 60)
        row["timestring"] = WS_RE.sub(" ", found).strip()
        return row
    return None


def repair_quotes(row):
    """Collapse doubled quote marks left by CSV escaping: ""word"" -> "word"."""
    q = row["quote"]
    if '""' in q:
        row["quote"] = re.sub(r'"{2,}', '"', q)
    return row


def load_corpus():
    """Read the pipe file one line at a time.

    csv.reader treats a quote inside a field as an opening quote and swallows
    the following rows, which is how the doubled quotes survived. The format
    has no embedded newlines, so a plain split is both safe and lossless.
    """
    rows = []
    with open(MERGED, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if not line.strip():
                continue
            r = line.split("|")
            if len(r) < 6:
                continue
            if len(r) > 6:
                r = r[:2] + ["|".join(r[2:-3])] + r[-3:]
            rows.append({"time": r[0], "timestring": r[1], "quote": r[2],
                         "title": r[3], "author": r[4], "flag": r[5],
                         "src": "corpus"})
    return rows


def load_jsonl(path, src):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            r["src"] = src
            out.append(r)
    return out


def main():
    corpus = load_corpus()
    repaired = []
    refiled = dropped_notime = 0
    for r in corpus:
        repair_quotes(r)
        before = r["time"]
        out = repair_phrase(r)
        if out is None:
            dropped_notime += 1
            continue
        if out["time"] != before:
            refiled += 1
        repaired.append(out)
    corpus = repaired
    print("corpus rows: %d (re-filed %d, dropped %d with no time in the text)"
          % (len(corpus), refiled, dropped_notime), file=sys.stderr)

    cands = []
    shards = sorted(glob.glob(os.path.join(HERE, "gut", "cand_s*.jsonl")))
    if not shards:
        shards = [os.path.join(HERE, "gut", "candidates.jsonl")]
    for path in shards:
        cands += load_jsonl(path, "gutenberg")
    for path in sorted(glob.glob(os.path.join(HERE, "gut", "gbooks*.jsonl"))) + \
            sorted(glob.glob(os.path.join(HERE, "gut", "mc_*.jsonl"))):
        if os.path.basename(path).startswith("gb_test"):
            continue
        cands += load_jsonl(path, "gbooks")
    for path in sorted(glob.glob(os.path.join(HERE, "gut", "ia*_s*.jsonl"))):
        cands += load_jsonl(path, "archive")
    print("candidates: %d" % len(cands), file=sys.stderr)

    # bodies already in the corpus, plus a title+author index for near-dup work
    have = set()
    # index by (book, first three words): two truncations of one passage share
    # an opening, so this keeps the near-dup scan O(1) instead of O(bucket)
    by_book = defaultdict(list)
    for r in corpus:
        k = norm(r["quote"])
        have.add(k)
        sig = (norm(r["title"]), norm(r["author"]), tuple(k.split()[:3]))
        by_book[sig].append(tokens(r["quote"]))

    kept = []
    dropped_exact = dropped_near = dropped_bad = 0
    for r in cands:
        q = clean(r.get("quote", "")).replace("|", "/")
        t = clean_title(clean(r.get("title", "")).replace("|", "/"))
        a = clean_author(clean(r.get("author", "")).replace("|", "/"))
        tm = r.get("time", "")
        if not q or not t or not re.fullmatch(r"\d\d:\d\d", tm or ""):
            dropped_bad += 1
            continue
        k = norm(q)
        if len(k) < 40 or not text_ok(q):
            dropped_bad += 1
            continue
        # "from four to five in the afternoon" is a range, not a clock reading
        ph = (r.get("timestring") or "").lower()
        pos = q.lower().find(ph) if ph else -1
        if pos > 0 and re.search(r"\bfrom\s+(?:\w+\s+){0,2}$", q[max(0, pos - 30):pos]):
            dropped_bad += 1
            continue
        if k in have:
            dropped_exact += 1
            continue
        tk = tokens(q)
        sig = (norm(t), norm(a), tuple(k.split()[:3]))
        if any(near_tk(tk, prev) for prev in by_book.get(sig, ())):
            dropped_near += 1
            continue
        have.add(k)
        by_book[sig].append(tk)
        # the clock bolds the phrase inside the quote, so keep the author's own
        # wording rather than a canonical timestring
        phrase = None
        for minute, ph in timeparse.parse_times(q):
            if "%02d:%02d" % divmod(minute, 60) == tm:
                phrase = WS_RE.sub(" ", ph).strip()
                break
        # a harvested row whose assigned minute is not actually in the text
        # would render with no highlight at all
        if not phrase:
            dropped_bad += 1
            continue
        # the prose has to frame the time as a clock reading
        if phrase:
            pos = q.lower().find(phrase.lower())
            if pos >= 0 and not SELF_CTX.search(phrase):
                words = q[max(0, pos - 40):pos].split()
                if not CTX.search(" ".join(words[-2:])):
                    dropped_bad += 1
                    continue
        r.update({"quote": q, "title": t, "author": a, "time": tm})
        if phrase:
            r["timestring"] = phrase
        r["flag"] = "nsfw" if PROFANITY.search(q) else "unknown"
        r["score"] = score(r)
        kept.append(r)

    print("new rows: %d (exact dup %d, near dup %d, malformed %d)"
          % (len(kept), dropped_exact, dropped_near, dropped_bad), file=sys.stderr)

    # cap per minute, best first, but keep source variety
    by_min = defaultdict(list)
    for r in kept:
        by_min[r["time"]].append(r)
    capped = []
    for tm, group in by_min.items():
        group.sort(key=lambda r: -r["score"])
        capped.extend(group[:PER_MINUTE_CAP])
    capped.sort(key=lambda r: (r["time"], -r["score"]))
    print("after per-minute cap of %d: %d" % (PER_MINUTE_CAP, len(capped)), file=sys.stderr)

    # A passage that names two times belongs under both. The upstream corpus
    # does this where its curators noticed; this pass does it everywhere the
    # text actually names a second clock time.
    seen_pairs = {(r["time"], norm(r["quote"])) for r in corpus + capped}
    extra = []
    for r in corpus + capped:
        n = 0
        for minute, ph in timeparse.parse_times(r["quote"]):
            tm = "%02d:%02d" % divmod(minute, 60)
            if tm == r["time"]:
                continue
            key = (tm, norm(r["quote"]))
            if key in seen_pairs:
                continue
            # the phrase must be text the author actually wrote, otherwise the
            # page renders with no highlight
            ph = WS_RE.sub(" ", ph).strip()
            if ph.lower() not in r["quote"].lower():
                continue
            seen_pairs.add(key)
            extra.append({"time": tm, "timestring": ph,
                          "quote": r["quote"], "title": r["title"],
                          "author": r["author"], "flag": r["flag"]})
            n += 1
            if n >= 3:
                break
    extra.sort(key=lambda r: r["time"])
    print("multi-time expansion: %d extra rows" % len(extra), file=sys.stderr)

    with open(OUT, "w", encoding="utf-8") as f:
        for r in corpus + capped + extra:
            f.write("|".join([r["time"], r["timestring"], r["quote"],
                              r["title"], r["author"], r["flag"]]) + "\n")
    print("wrote %s: %d rows" % (OUT, len(corpus) + len(capped) + len(extra)), file=sys.stderr)

    # the additions on their own, so they can be reviewed apart from the base
    new_path = os.path.join(HERE, "litclock_new.csv")
    with open(new_path, "w", encoding="utf-8") as f:
        for r in capped:
            f.write("|".join([r["time"], r["timestring"], r["quote"],
                              r["title"], r["author"], r["flag"]]) + "\n")
    print("wrote %s: %d rows" % (new_path, len(capped)), file=sys.stderr)

    # ---- report
    mins = Counter(r["time"] for r in corpus + capped + extra)
    print("\nminutes covered: %d/1440" % len(mins), file=sys.stderr)
    vals = sorted(mins.values())
    print("quotes per minute: min %d  median %d  max %d"
          % (vals[0], vals[len(vals) // 2], vals[-1]), file=sys.stderr)
    print("days before a repeat at 1 quote/minute: %.1f"
          % ((len(corpus) + len(capped) + len(extra)) / 1440.0), file=sys.stderr)
    print("by source: %s" % Counter(r["src"] for r in capped).most_common(), file=sys.stderr)
    print("flagged nsfw: %d" % sum(1 for r in capped if r["flag"] == "nsfw"), file=sys.stderr)


if __name__ == "__main__":
    main()
