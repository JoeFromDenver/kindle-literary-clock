#!/usr/bin/env python3
"""Check a corpus file against what generator/generate.py expects.

    python3 validate.py litclock_expanded.csv

generate.py reads the file line by line and splits on "|", so a stray pipe or
newline inside a quote silently corrupts a row. It also bolds the first
occurrence of the time phrase inside the quote, so a phrase that is not present
means the clock shows no highlight.
"""
import csv
import re
import sys
import unicodedata
from collections import Counter

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
FLAGS = {"sfw", "nsfw", "unknown", ""}


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", " and ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def main(path):
    raw = open(path, encoding="utf-8").read()
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines.pop()

    problems = Counter()
    examples = {}
    rows = []
    for i, line in enumerate(lines, 1):
        if not line.strip():
            problems["blank line"] += 1
            continue
        parts = line.split("|")
        if len(parts) != 6:
            problems["field count != 6"] += 1
            examples.setdefault("field count != 6", (i, line[:120]))
            continue
        tm, phrase, quote, title, author, flag = parts
        if not TIME_RE.match(tm):
            problems["bad time"] += 1
            examples.setdefault("bad time", (i, line[:120]))
        if not quote.strip():
            problems["empty quote"] += 1
        if not title.strip():
            problems["empty title"] += 1
        if flag.strip().lower() not in FLAGS:
            problems["bad flag"] += 1
            examples.setdefault("bad flag", (i, line[:120]))
        if "\r" in line:
            problems["carriage return"] += 1
        rows.append((tm, phrase, quote, title, author, flag))

    # phrase present in quote?
    missing = 0
    for tm, phrase, quote, *_ in rows:
        if phrase and phrase.lower() not in quote.lower():
            missing += 1

    # duplicates
    bodies = Counter(norm(q) for _, _, q, _, _, _ in rows)
    dup_bodies = sum(v - 1 for v in bodies.values() if v > 1)
    pairs = Counter((tm, norm(q)) for tm, _, q, _, _, _ in rows)
    dup_pairs = sum(v - 1 for v in pairs.values() if v > 1)

    mins = Counter(tm for tm, *_ in rows)
    print("file            %s" % path)
    print("rows            %d" % len(rows))
    print("minutes covered %d/1440" % len(mins))
    print("unique bodies   %d" % len(bodies))
    print("dup (time,body) %d" % dup_pairs)
    print("dup body only   %d  (same passage filed under several minutes)" % dup_bodies)
    print("phrase missing  %d  (%.1f%% of rows would show no highlight)"
          % (missing, 100.0 * missing / max(1, len(rows))))
    print("flags           %s" % Counter(f.strip() for *_, f in rows).most_common())
    if problems:
        print("\nPROBLEMS")
        for k, v in problems.most_common():
            print("  %-22s %d" % (k, v))
            if k in examples:
                print("      line %d: %s" % examples[k])
    else:
        print("\nno structural problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "litclock_expanded.csv"))
