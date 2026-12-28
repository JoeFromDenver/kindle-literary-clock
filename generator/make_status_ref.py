#!/usr/bin/env python3
"""Render the status frame to match Joe's 2136.jpg reference.

Static ink only: clock icon, title, PAUSED, row labels, rules, frontlight
buttons and label, and the three gesture hints. The five values and the
frontlight level stay empty for status.sh to draw with eips.

Both panels share the top: the same 16x24 cell grid puts the five labels on rows
8, 12, 16, 20 and 24, so status.sh draws the values on the same baselines on
either device. Only the foot differs, because 1024 px has 373 px under the last
rule where 1448 px has 797.

    make_status_ref.py 758x1024 images/758x1024/status.png
    make_status_ref.py 1072x1448 images/1072x1448/status.png
"""

import sys

from PIL import Image, ImageDraw

sys.path.insert(0, "/data/projects/literary-clock-work")
from layouts import clock, f, rule, square_button, tracked  # noqa: E402

SIZE = sys.argv[1] if len(sys.argv) > 1 else "1072x1448"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/data/projects/literary-clock-work/status-frame-ref.png"
W, H = (int(v) for v in SIZE.split("x"))

M = 76
INK, GREY, HAIR = 0, 100, 200

img = Image.new("L", (W, H), 255)
d = ImageDraw.Draw(img)

# Header: clock icon left, title, PAUSED right. The icon is centred on the
# title's cap band, not on the baseline: 25 px caps run 105-122, so the circle
# sits at y 114. At 100 it read 13 px high on both panels.
clock(d, 96, 114, 18, 2)
tracked(d, "LITERARY CLOCK", 131, 123, 25, INK, track=4)
tracked(d, "PAUSED", W - M, 123, 20, GREY, track=4, anchor="rs")
rule(d, M, W - M, 142, fill=INK, width=2)

# Five ledger rows: labels only; values are live eips ink, right-aligned to the
# frame's margin.
rows = [
    ("SIGNAL", 202),
    ("BATTERY", 298),
    ("WI-FI", 394),
    ("IP", 490),
    ("UPTIME", 586),
]
for label, y in rows:
    tracked(d, label, 78, y, 18, GREY, track=3)
rule(d, M, W - M, 243, fill=INK, width=1)
rule(d, M, W - M, 340, fill=INK, width=1)
rule(d, M, W - M, 440, fill=INK, width=1)
rule(d, M, W - M, 540, fill=INK, width=1)
rule(d, M, W - M, 651, fill=INK, width=2)

# Foot: same block, sized to the panel. 1072x1448 has 797 px under the last rule
# and 758x1024 has 373, so the buttons, their label and the hints all shrink.
if H >= 1400:
    foot_rule, btn_y, btn, btn_x = 1236, 1265, 104, (76, 329)
    fl_x, fl_y, fl_size = 253, 1355, 12
    hint_ys, hint_size, gap = (1286, 1320, 1365), 24, 20
else:
    foot_rule, btn_y, btn, btn_x = 812, 857, 88, (76, 300)
    fl_x, fl_y, fl_size = 232, 925, 12
    hint_ys, hint_size, gap = (862, 896, 941), 18, 14

rule(d, M, W - M, foot_rule, fill=INK, width=2)
square_button(d, btn_x[0], btn_y, btn, False)
square_button(d, btn_x[1], btn_y, btn, True)
tracked(d, "FRONT LIGHT", fl_x, fl_y, fl_size, GREY, track=2, anchor="ms")

# Gesture hints, right-aligned as one block.
hints = (
    ("tap anywhere", "back to the clock"),
    ("hold 2 s", "power off"),
    ("hold 6 s", "Kindle menu"),
)
gf, af = f(hint_size, True), f(hint_size)
gw = max(d.textlength(g, font=gf) for g, _ in hints)
aw = max(d.textlength(a, font=af) for _, a in hints)
x0 = (W - M) - (gw + gap + aw)
for i, (gesture, action) in enumerate(hints):
    y = hint_ys[i]
    d.text((x0 + gw, y), gesture, font=gf, fill=GREY, anchor="rs")
    d.text((x0 + gw + gap, y), action, font=af, fill=INK, anchor="ls")

img.save(OUT, "PNG", optimize=True)
print(OUT, img.size, "hints x0", round(x0), "gw", round(gw), "aw", round(aw))
# touch.sh hit-tests the frontlight buttons on these exact rectangles, so the
# geometry is printed with the rest of the block and copied into its BTN_* block.
print(f"shell: BTN_SIZE={btn} BTN_Y={btn_y} BTN_LX={btn_x[0]} BTN_RX={btn_x[1]}")
