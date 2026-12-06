#!/usr/bin/env python3
"""Render the per-minute coverage of a corpus as a chat widget.

    python3 histogram.py [litclock_expanded.csv] [out.html]
"""
import csv
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "litclock_expanded.csv")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "coverage.html")

    counts = Counter()
    with open(src, encoding="utf-8", newline="") as f:
        for r in csv.reader(f, delimiter="|"):
            if r:
                counts[r[0]] += 1

    total = sum(counts.values())
    vals = sorted(counts.get("%02d:%02d" % divmod(m, 60), 0) for m in range(1440))
    median = vals[720]
    lo = vals[0]
    empty = sum(1 for v in vals if v == 0)
    days = total / 1440.0

    rows = []
    for h in range(24):
        cells = []
        for m in range(60):
            key = "%02d:%02d" % (h, m)
            c = counts.get(key, 0)
            # log scale so a 200-quote minute does not flatten everything else
            t = 0.0 if c == 0 else min(1.0, (c ** 0.45) / (max(vals) ** 0.45))
            op = 0.06 + t * 0.94
            cells.append('<i style="background:var(--accent,#7c8cff);opacity:%.2f" '
                         'title="%s — %d quotes"></i>' % (op, key, c))
        rows.append('<div class="hr"><span class="hl">%02d</span>%s</div>' % (h, "".join(cells)))

    doc = """<!doctype html><meta charset="utf-8">
<style>
  .stat { display:flex; gap:26px; flex-wrap:wrap; margin:0 0 14px; }
  .stat div { font-size:12px; color:var(--muted-foreground); }
  .stat b { display:block; font-size:19px; color:var(--foreground); font-weight:600;
            font-variant-numeric:tabular-nums; }
  .grid { display:flex; flex-direction:column; gap:2px; overflow:hidden; }
  .hr { display:flex; align-items:center; gap:6px; }
  .hl { width:20px; font-size:10px; color:var(--muted-foreground);
        font-variant-numeric:tabular-nums; text-align:right; }
  .hr i { flex:1 1 0; min-width:0; height:11px; border-radius:2px; display:block; }
  .axis { display:flex; gap:6px; margin-top:6px; padding-left:26px; }
  .axis span { flex:1 1 0; min-width:0; font-size:9px; color:var(--muted-foreground);
               text-align:center; }
  .axis span.hide { visibility:hidden; }
</style>
<div class="stat">
  <div><b>%s</b>quotes</div>
  <div><b>%d</b>minutes empty</div>
  <div><b>%d</b>median per minute</div>
  <div><b>%d</b>max per minute</div>
  <div><b>%.1f</b>days before a repeat</div>
</div>
<div class="grid">%s</div>
<div class="axis">%s</div>
""" % (format(total, ","), empty, median, vals[-1], days,
       "".join(rows),
       "".join('<span class="%s">%d</span>' % ("" if m % 15 == 0 else "hide", m)
               for m in range(60)))
    open(out, "w", encoding="utf-8").write(doc)
    print(out)


if __name__ == "__main__":
    main()
