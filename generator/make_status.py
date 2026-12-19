#!/usr/bin/env python3
"""Render the frame of the status page.

The status page is the one screen with live values, and the device has no font
renderer beyond `eips`, whose bitmap would look nothing like the clock and the
splash. So the frame is rendered here, once per panel, and shipped with the
install; status.sh draws it and then writes the five values with `eips` on the
grid positions below.

**The `eips` cell is not the same on every model.** It is 12x20 on a 600x800
panel and 16x24 on a 758x1024 one, so the cell has to be passed in and the same
numbers used by status.sh. Measure it on a new device by drawing `eips 3 10 Hg`
and reading the ink: the top of the glyph is at 10 * cell_h and the left edge at
3 * cell_w.

The grid is the contract between this script and status.sh:

    row 13   Wi-Fi      row 19   Address    row 25   Uptime
    row 16   Signal     row 22   Battery

`eips` puts the top of a glyph at row*cell_h and the baseline at
row*cell_h + 10, so the serif labels are drawn with anchor "ls" at the same
baseline and they line up.

    python3 make_status.py 600 800 status-600x800.png --cell 12x20
    python3 make_status.py 758 1024 status-758x1024.png --cell 16x24
"""
import argparse
import math

from PIL import Image, ImageDraw, ImageFont

FONT = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio.ttf"
ITAL = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio-Italic.ttf"

ORNAMENT_ROW = 3
TITLE_ROW = 7
RULE_TOP_ROW = 9
TABLE_ROWS = [13, 16, 19, 22, 25]
RULE_BOTTOM_ROW = 29
HINT_ROWS = [32, 34, 36]

LABELS = ["Wi-Fi", "Signal", "Address", "Battery", "Uptime"]

# The controls, as a two-column legend: the gesture, then what it does. Three
# short lines read better than a sentence, and the durations are the whole
# point, so they are the left column.
HINTS = [("Tap anywhere", "back to the clock"),
         ("Hold 2 s", "power off"),
         ("Hold 6 s", "Kindle menu")]

BASELINE = 10   # eips puts the baseline 10 px into the cell, on both panels


def draw_clock(d, cx, cy, R, w):
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=0, width=w)
    for i in range(12):
        a = math.radians(i * 30)
        r0 = R * (0.86 if i % 3 else 0.78)
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                (cx + R * 0.94 * math.sin(a), cy - R * 0.94 * math.cos(a))],
               fill=0, width=w)
    for minutes, length in ((50, 0.55), (10, 0.78)):
        a = math.radians(minutes * 6)
        d.line([(cx, cy), (cx + R * length * math.sin(a), cy - R * length * math.cos(a))],
               fill=0, width=w + 1)


def render(W, H, out, cell_w, cell_h):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    rows = H // cell_h
    # Centre the block: the reference layout runs from row 0 to the last hint.
    off = (rows - (HINT_ROWS[-1] + 1)) // 2

    def y(row):
        return (row + off) * cell_h + BASELINE

    def font(path, size):
        return ImageFont.truetype(path, size)

    def center(text, f, baseline, fill, tracking=0):
        if tracking:
            widths = [d.textlength(c, font=f) for c in text]
            total = sum(widths) + tracking * (len(text) - 1)
            x = (W - total) / 2
            for c, w in zip(text, widths):
                d.text((x, baseline), c, font=f, fill=fill, anchor="ls")
                x += w + tracking
        else:
            d.text((W / 2, baseline), text, font=f, fill=fill, anchor="ms")

    w = 2
    draw_clock(d, W / 2.0, y(ORNAMENT_ROW), 40, w)

    center("A LITERARY CLOCK", font(FONT, 15), y(TITLE_ROW), 120, tracking=3)

    d.line([(W * 0.18, y(RULE_TOP_ROW)), (W * 0.82, y(RULE_TOP_ROW))], fill=170, width=1)

    label_x = W * 0.20
    label_font = font(FONT, 14)
    for row, label in zip(TABLE_ROWS, LABELS):
        d.text((label_x, y(row)), label, font=label_font, fill=110, anchor="ls")

    d.line([(W * 0.18, y(RULE_BOTTOM_ROW)), (W * 0.82, y(RULE_BOTTOM_ROW))], fill=170, width=1)

    gesture_font = font(ITAL, 13)
    action_font = font(FONT, 13)
    for row, (gesture, action) in zip(HINT_ROWS, HINTS):
        d.text((W * 0.22, y(row)), gesture, font=gesture_font, fill=110, anchor="ls")
        d.text((W * 0.48, y(row)), action, font=action_font, fill=0, anchor="ls")

    img.save(out, "PNG", optimize=True)
    print(out, img.size, img.mode, "cell", f"{cell_w}x{cell_h}",
          "value rows:", [r + off for r in TABLE_ROWS],
          "value col:", W * 44 // 100 // cell_w)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("width", type=int)
    ap.add_argument("height", type=int)
    ap.add_argument("out")
    ap.add_argument("--cell", default="12x20", help="eips cell, WxH")
    a = ap.parse_args()
    cw, ch = [int(x) for x in a.cell.lower().split("x")]
    render(a.width, a.height, a.out, cw, ch)
