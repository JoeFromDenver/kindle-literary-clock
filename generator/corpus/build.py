#!/usr/bin/env python3
"""Consolidate literary-clock quote corpora into one deduped CSV.

Sources are read into a common schema:
    time (HH:MM) | timestring | quote | title | author | flag

Deduping rules, in order:

  1. A quote body is claimed by the highest-priority source that contains it.
     All of that source's time assignments for the body are kept, because the
     upstream corpus deliberately files a passage under every minute it names
     ("between 12.21 and 12.22" serves both 00:21 and 00:22). Lower-priority
     sources cannot add new minutes for an already-claimed body, which stops
     cross-source time drift from re-introducing the same passage.

  2. Within one (title, author, time) bucket, near-duplicate bodies are
     collapsed with token-set similarity. This catches re-punctuated,
     re-truncated and OCR-variant copies of the same passage.

Bodies are compared on a folded key: unicode NFKD, case, punctuation,
whitespace, HTML entities and <br/> all removed.
"""
import csv
import difflib
import html
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src")

# ---------------------------------------------------------------- normalising

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
NONALNUM_RE = re.compile(r"[^a-z0-9 ]+")
TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")


def clean_text(s):
    """Presentation-level cleanup that is safe to keep in the output."""
    if s is None:
        return ""
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = TAG_RE.sub(" ", s)                 # <br/> and friends
    s = html.unescape(s)
    s = s.replace("\u00ad", "")            # soft hyphen
    s = s.replace("\ufeff", "")
    s = WS_RE.sub(" ", s).strip()
    return s


def norm_key(s):
    """Aggressive key used only for comparison, never written out."""
    s = clean_text(s)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = s.replace("&", " and ")
    s = NONALNUM_RE.sub(" ", s)
    return WS_RE.sub(" ", s).strip()


def norm_time(raw):
    """Return (HH:MM, ok). Accepts 00:00, 0:00, 00:00:00, 4:00."""
    if not raw:
        return "", False
    m = TIME_RE.match(str(raw).strip())
    if not m:
        return "", False
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        return "", False
    return "%02d:%02d" % (h, mi), True


FLAG_MAP = {
    "sfw": "sfw", "yes": "sfw", "y": "sfw", "true": "sfw", "safe": "sfw",
    "nsfw": "nsfw", "nswf": "nsfw", "no": "nsfw", "n": "nsfw", "false": "nsfw",
    "unknown": "unknown", "": "unknown", "?": "unknown",
}


def norm_flag(raw):
    return FLAG_MAP.get((raw or "").strip().lower(), "unknown")


# ------------------------------------------------------------------- loaders

def load_pipe_lines(path, flag_col=5):
    """Read a pipe-delimited corpus one line at a time.

    csv.reader merges rows when a quote inside a field is unbalanced, which
    silently swallows 31 rows of the upstream corpus. The format has no
    legitimate embedded newlines, so splitting per line is both safer and
    lossless. A stray pipe inside a quote is folded back into the quote.
    """
    out = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.rstrip("\n").rstrip("\r")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("|")
            if len(parts) < 5:
                continue
            if len(parts) > 6:
                parts = parts[:2] + ["|".join(parts[2:-3])] + parts[-3:]
            flag = (norm_flag(parts[flag_col])
                    if flag_col is not None and len(parts) > flag_col else "unknown")
            out.append({"time": parts[0], "timestring": parts[1], "quote": parts[2],
                        "title": parts[3], "author": parts[4], "flag": flag})
    return out


def load_delimited(path, delim, cols, has_header, flag_col=None):
    """cols = (time, timestring, quote, title, author) as indices or names."""
    out = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        if has_header:
            reader = csv.reader(f, delimiter=delim)
            header = next(reader)
            idx = {}
            for key, want in zip(("time", "timestring", "quote", "title", "author"), cols):
                idx[key] = header.index(want) if isinstance(want, str) else want
            rows = list(reader)
        else:
            rows = list(csv.reader(f, delimiter=delim))
            header = []
            idx = dict(zip(("time", "timestring", "quote", "title", "author"), cols))
        for r in rows:
            if not r or len(r) <= max(idx.values()):
                continue
            flag = "unknown"
            if flag_col is not None:
                if isinstance(flag_col, str):
                    if flag_col in header:
                        flag = norm_flag(r[header.index(flag_col)])
                elif len(r) > flag_col:
                    flag = norm_flag(r[flag_col])
            out.append({
                "time": r[idx["time"]],
                "timestring": r[idx["timestring"]],
                "quote": r[idx["quote"]],
                "title": r[idx["title"]],
                "author": r[idx["author"]],
                "flag": flag,
            })
    return out


def load_sqlite(path):
    """Read the Android app's quotes table.

    A few rows have whole pipe-delimited rows pasted into the quote column,
    newline separated. Those are split back out rather than kept as one
    4,000-character blob.
    """
    con = sqlite3.connect(path)
    cur = con.execute("SELECT time_id, time_phrase, quote, title, author FROM quotes")
    out = []
    for t, ts, q, ti, a in cur:
        if "|" not in (q or ""):
            out.append({"time": t, "timestring": ts, "quote": q, "title": ti,
                        "author": a, "flag": "unknown"})
            continue
        for line in (q or "").split("\n"):
            parts = line.split("|")
            if len(parts) >= 6:
                out.append({"time": parts[0], "timestring": parts[1], "quote": parts[2],
                            "title": parts[3], "author": parts[4],
                            "flag": norm_flag(parts[5])})
            elif len(parts) == 5:
                out.append({"time": parts[0], "timestring": parts[1], "quote": parts[2],
                            "title": parts[3], "author": parts[4], "flag": "unknown"})
    con.close()
    return out


def sources():
    """(label, loader) pairs, in priority order. Earlier wins on ties."""
    return [
        # a pristine copy, so re-running after integrate.py cannot feed the
        # expanded corpus back in as its own base
        ("base", lambda: load_pipe_lines(os.path.join(SRC, "base_original.csv"))),
        ("johannesne", lambda: load_pipe_lines(
            os.path.join(SRC, "johannesne/litclock_annotated.csv"))),
        ("elegantalchemist", lambda: load_delimited(
            os.path.join(SRC, "elegantalchemist/quote to image/litclock_annotated_br2.csv"),
            "|", ("time", "timestring", "quote", "title", "author"), True, flag_col="flag")),
        ("jasperchong", lambda: load_pipe_lines(
            os.path.join(SRC, "jasperchong/litclock_annotated.csv"))),
        # kapoorankush's YES/NO column is not a safety flag: 1,304 quotes the
        # base marks sfw carry "NO"
        ("kapoorankush", lambda: load_pipe_lines(
            os.path.join(SRC, "kapoorankush/image-gen/litclock_annotated.csv"),
            flag_col=None)),
        ("rfnajera", lambda: load_pipe_lines(
            os.path.join(SRC, "rfnajera/litclock_annotated_improved.csv"))),
        ("colmak", lambda: load_delimited(
            os.path.join(SRC, "colmak/quote stuff/allthetimes.csv"),
            ",", ("time-of-text", "text-time", "text", "title", "author"), True)),
        ("robertasmussen", lambda: load_sqlite(
            os.path.join(SRC, "robertasmussen/app/src/main/assets/quotes.db"))),
    ]


# ------------------------------------------------------------------ dedupe

def title_key(title, author):
    return (norm_key(title), norm_key(author))


def tokens(s):
    return set(norm_key(s).split())


def near_dup(a, b, threshold=0.90):
    """Token-set similarity, cheap prefilter on length ratio."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    if min(len(ta), len(tb)) / max(len(ta), len(tb)) < 0.55:
        return False
    return difflib.SequenceMatcher(None, sorted(ta), sorted(tb)).ratio() >= threshold


def main():
    per_source = []
    for label, loader in sources():
        rows = loader()
        usable = []
        for r in rows:
            t, ok = norm_time(r["time"])
            q = clean_text(r["quote"])
            if not ok or len(q) < 15:
                continue
            if not clean_text(r["title"]):
                continue
            # a quote carrying "Title Author HH:MM/phrase/" markers is several
            # rows pasted into one field by an upstream project
            if re.search(r"\d\d:\d\d[|/]", q):
                continue
            r["time"] = t
            r["quote"] = q.replace("|", "/")
            r["timestring"] = clean_text(r["timestring"]).replace("|", "/")
            r["title"] = clean_text(r["title"]).replace("|", "/")
            r["author"] = clean_text(r["author"]).replace("|", "/")
            r["source"] = label
            usable.append(r)
        per_source.append((label, len(rows), usable))
        print("%-18s read %5d  usable %5d" % (label, len(rows), len(usable)), file=sys.stderr)

    # stage 1: a body is claimed by the first source that has it, and every
    # time assignment that source gives it is kept. Later sources cannot add
    # minutes for an already-claimed body.
    claimed = {}
    stage1 = []
    for label, _, rows in per_source:
        by_body = defaultdict(list)
        for r in rows:
            by_body[norm_key(r["quote"])].append(r)
        for k, group in by_body.items():
            if k in claimed:
                prev = claimed[k]
                if prev["flag"] == "unknown":
                    for r in group:
                        if r["flag"] != "unknown":
                            prev["flag"] = r["flag"]
                            break
                continue
            claimed[k] = group[0]
            stage1.extend(group)
    total_in = sum(len(u) for _, _, u in per_source)
    print("stage 1 (body claimed once): %d rows, dropped %d"
          % (len(stage1), total_in - len(stage1)), file=sys.stderr)

    order = {label: i for i, (label, _, _) in enumerate(per_source)}

    # stage 2: near duplicates inside one (title, author, time) bucket
    buckets = defaultdict(list)
    for r in stage1:
        buckets[(title_key(r["title"], r["author"]), r["time"])].append(r)
    final = []
    near = 0
    for _, group in buckets.items():
        group.sort(key=lambda r: order[r["source"]])
        kept = []
        for r in group:
            dup = next((k for k in kept if near_dup(r["quote"], k["quote"])), None)
            if dup is not None:
                near += 1
                if dup["flag"] == "unknown" and r["flag"] != "unknown":
                    dup["flag"] = r["flag"]
                continue
            kept.append(r)
        final.extend(kept)
    print("stage 2 (near-dup collapse): %d rows, dropped %d" % (len(final), near), file=sys.stderr)

    # stage 3: same minute, same opening words, different title string. Catches a
    # passage carried once as a story and once as its parent collection, or
    # truncated at two different lengths.
    prefix = defaultdict(list)
    for r in final:
        prefix[(r["time"], norm_key(r["quote"])[:60])].append(r)
    stage3 = []
    cross = 0
    for _, group in prefix.items():
        group.sort(key=lambda r: order[r["source"]])
        if len(group) == 1:
            stage3.extend(group)
            continue
        kept = []
        for r in group:
            dup = next((k for k in kept if near_dup(r["quote"], k["quote"])), None)
            if dup is not None:
                cross += 1
                if dup["flag"] == "unknown" and r["flag"] != "unknown":
                    dup["flag"] = r["flag"]
                continue
            kept.append(r)
        stage3.extend(kept)
    final = stage3
    print("stage 3 (cross-title near-dup): %d rows, dropped %d" % (len(final), cross), file=sys.stderr)

    # order: base rows in original order, then everything else by time
    final.sort(key=lambda r: (order[r["source"]], r["time"]))

    out = os.path.join(ROOT, "litclock_merged.csv")
    # written by hand: csv.writer with QUOTE_NONE still tries to escape quote
    # characters, and the reader on the other side is a plain split
    with open(out, "w", encoding="utf-8") as f:
        for r in final:
            f.write("|".join([r["time"], r["timestring"], r["quote"],
                              r["title"], r["author"], r["flag"]]) + "\n")
    print("wrote %s: %d rows" % (out, len(final)), file=sys.stderr)

    # ---- report
    contrib = Counter(r["source"] for r in final)
    log = open(os.path.join(ROOT, "build.log"), "w", encoding="utf-8")
    print("%-18s %6s %6s %8s" % ("source", "read", "usable", "kept"), file=log)
    for label, read, usable in per_source:
        print("%-18s %6d %6d %8d" % (label, read, len(usable), contrib[label]), file=log)
    log.close()

    bodies = Counter(norm_key(r["quote"]) for r in final)
    multi = sum(1 for v in bodies.values() if v > 1)
    print("\nunique bodies: %d" % len(bodies), file=sys.stderr)
    print("bodies filed under >1 minute: %d (extra rows: %d)"
          % (multi, sum(v - 1 for v in bodies.values() if v > 1)), file=sys.stderr)
    mins = Counter(r["time"] for r in final)
    print("minutes covered: %d/1440" % len(mins), file=sys.stderr)
    print("quotes per minute: min %d  median %d  max %d"
          % (min(mins.values()), sorted(mins.values())[len(mins) // 2], max(mins.values())),
          file=sys.stderr)
    print("days before a repeat at 1 quote/minute: %.1f" % (len(final) / 1440.0), file=sys.stderr)


if __name__ == "__main__":
    main()
