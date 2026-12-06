#!/usr/bin/env python3
"""Fill sparse minutes from Google Books, one minute at a time.

Bare "3:17" is drowned by scripture citations and book titles, and
"three seventeen" by tables of contents. "at 3:17" is the form that actually
appears in prose, so this campaign queries each minute through prepositional
and am/pm forms only.

The volumes feed rate-limits hard, so the campaign is resumable: every finished
minute is appended to a done file and skipped on the next run. Run it in short
bursts whenever the quota has recovered.

    python3 minute_campaign.py --sparse --pages 10
    python3 minute_campaign.py --sparse --pages 10 --shard 1 --shards 4
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gbooks  # noqa: E402


def phrases_for(minute):
    h, m = divmod(minute, 60)
    h12 = h % 12 or 12
    suffix = "a.m." if h < 12 else "p.m."
    return ["at %d:%02d" % (h, m),
            "at %d.%02d" % (h, m),
            "at %d:%02d %s" % (h12, m, suffix),
            "by %d:%02d" % (h, m),
            "until %d:%02d" % (h, m)]


def sparse_order():
    counts = Counter()
    path = os.path.join(HERE, "litclock_merged.csv")
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.reader(f, delimiter="|"):
                if r:
                    counts[r[0]] += 1
    return sorted(range(1440), key=lambda m: (counts["%02d:%02d" % divmod(m, 60)], m))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=10)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(HERE, "gut", "gbooks_minutes.jsonl"))
    ap.add_argument("--done", default=os.path.join(HERE, "gut", "minutes_done.txt"))
    ap.add_argument("--sparse", action="store_true")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--budget", type=int, default=0,
                    help="stop after this many minutes (0 = no limit)")
    args = ap.parse_args()

    done = set()
    if os.path.exists(args.done):
        done = {int(x) for x in open(args.done).read().split() if x.strip()}

    order = sparse_order() if args.sparse else list(range(1440))
    todo = [m for m in order if m not in done and m % args.shards == args.shard]
    if args.budget:
        todo = todo[:args.budget]
    print("minutes to do: %d (already done: %d)" % (len(todo), len(done)), file=sys.stderr)

    seen = set()
    total = 0
    t0 = time.time()
    done_fh = open(args.done, "a", encoding="utf-8")

    def work(minute):
        rows = []
        for ph in phrases_for(minute):
            got = gbooks.harvest_phrase(ph, args.pages)
            if got is None:
                return minute, rows, False
            rows.extend(got)
        return minute, rows, True

    with open(args.out, "a", encoding="utf-8") as f, \
            ThreadPoolExecutor(max_workers=args.workers) as ex:
        for minute, rows, ok in ex.map(work, todo):
            if not ok:
                print("feed refused at minute %d, stopping" % minute, file=sys.stderr)
                break
            for r in rows:
                key = (r["title"].lower(), re.sub(r"\W+", "", r["quote"].lower())[:120])
                if key in seen:
                    continue
                seen.add(key)
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                total += 1
            f.flush()
            done_fh.write("%d\n" % minute)
            done_fh.flush()
            if len(done) % 25 == 0:
                el = time.time() - t0
                print("%d minutes, %d rows, %.0fs" % (len(done), total, el), file=sys.stderr)
    done_fh.close()
    print("done: %d rows -> %s" % (total, args.out), file=sys.stderr)


if __name__ == "__main__":
    main()
