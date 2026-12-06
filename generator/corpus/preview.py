#!/usr/bin/env python3
"""Render a sample of the corpus as a chat widget.

    python3 preview.py [litclock_new.csv] [out.html]
"""
import csv
import html
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "litclock_new.csv")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "preview.html")

    rows = []
    with open(src, encoding="utf-8", newline="") as f:
        for r in csv.reader(f, delimiter="|"):
            if len(r) >= 6:
                rows.append(r)

    random.seed(11)
    sample = random.sample(rows, min(14, len(rows)))
    sample.sort(key=lambda r: r[0])

    cards = []
    for tm, phrase, quote, title, author, flag in sample:
        q = html.escape(quote)
        # bold the phrase the way the clock does
        low, ph = q.lower(), html.escape(phrase).lower()
        i = low.find(ph)
        if i >= 0:
            q = q[:i] + "<b>" + q[i:i + len(ph)] + "</b>" + q[i + len(ph):]
        cards.append(
            '<div class="card"><div class="t">%s</div>'
            '<div class="q">%s</div>'
            '<div class="a">%s &middot; %s</div></div>'
            % (tm, q, html.escape(title), html.escape(author)))

    doc = """<!doctype html><meta charset="utf-8">
<style>
  .wrap { display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:14px; }
  .card { border:1px solid var(--border); border-radius:10px; padding:14px 16px;
          background:var(--card); display:flex; flex-direction:column; gap:8px; }
  .t { font-variant-numeric:tabular-nums; font-size:12px; letter-spacing:.08em;
       color:var(--muted-foreground); }
  .q { font-size:15px; line-height:1.45; color:var(--foreground); }
  .q b { font-weight:700; }
  .a { font-size:12px; color:var(--muted-foreground); font-style:italic; margin-top:auto; }
  h3 { margin:0 0 12px; font-size:13px; font-weight:600; letter-spacing:.04em;
       text-transform:uppercase; color:var(--muted-foreground); }
</style>
<h3>%d new passages, sampled</h3>
<div class="wrap">%s</div>
""" % (len(rows), "".join(cards))
    open(out, "w", encoding="utf-8").write(doc)
    print(out)


if __name__ == "__main__":
    main()
