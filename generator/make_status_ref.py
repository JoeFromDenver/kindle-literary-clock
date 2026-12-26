#!/usr/bin/env python3
"""Render the status frame to match Joe's 2136.jpg reference.

Static ink only: clock icon, title, PAUSED, row labels, rules, frontlight
buttons and label, and the three gesture hints. The five values and the
frontlight level stay empty for status.sh to draw with eips.
"""

import sys

from PIL import Image, ImageDraw

sys.path.insert(0, "/data/projects/literary-clock-work")
from layouts import clock, f, rule, square_button, tracked  # noqa: E402

W, H = 1072, 1448
M = 76
INK, GREY, HAIR = 0, 100, 200
OUT = sys.argv[1] if len(sys.argv) > 1 else "/data/projects/literary-clock-work/status-frame-ref.png"

img = Image.new("L", (W, H), 255)
d = ImageDraw.Draw(img)

# Header: clock icon left, title, PAUSED right.
clock(d, 96, 100, 18, 2)
tracked(d, "LITERARY CLOCK", 131, 123, 25, INK, track=4)
tracked(d, "PAUSED", W - M, 123, 20, GREY, track=4, anchor="rs")
rule(d, M, W - M, 142, fill=INK, width=2)

# Five ledger rows: labels only; values are live eips ink, right-aligned to 995.
rows = [
    ("SIGNAL", 202),
    ("BATTERY", 298),
    ("WI-FI", 394),
    ("IP", 490),
    ("UPTIME", 586),
]
for i, (label, y) in enumerate(rows):
    tracked(d, label, 78, y, 18, GREY, track=3)
rule(d, M, W - M, 243, fill=INK, width=1)
rule(d, M, W - M, 340, fill=INK, width=1)
rule(d, M, W - M, 440, fill=INK, width=1)
rule(d, M, W - M, 540, fill=INK, width=1)
rule(d, M, W - M, 651, fill=INK, width=2)

# Bottom divider, then the frontlight cluster on the left.
rule(d, M, W - M, 1236, fill=INK, width=2)
square_button(d, 76, 1265, 104, False)
square_button(d, 329, 1265, 104, True)
tracked(d, "FRONT LIGHT", 253, 1355, 12, GREY, track=2, anchor="ms")

# Gesture hints, right-aligned as one block.
hints = (
    ("tap anywhere", "back to the clock"),
    ("hold 2 s", "power off"),
    ("hold 6 s", "Kindle menu"),
)
gf, af = f(24, True), f(24)
gw = max(d.textlength(g, font=gf) for g, _ in hints)
aw = max(d.textlength(a, font=af) for _, a in hints)
gap = 20
x0 = (W - M) - (gw + gap + aw)
for i, (gesture, action) in enumerate(hints):
    y = (1286, 1320, 1365)[i]
    d.text((x0 + gw, y), gesture, font=gf, fill=GREY, anchor="rs")
    d.text((x0 + gw + gap, y), action, font=af, fill=INK, anchor="ls")

img.save(OUT, "PNG", optimize=True)
print(OUT, img.size, "hints x0", round(x0), "gw", round(gw), "aw", round(aw))
