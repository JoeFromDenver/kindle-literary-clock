#!/usr/bin/env python3
"""Render the frame of the status page.

The status page is the one screen with live values, and the device has no font
renderer beyond `eips`, whose bitmap would look nothing like the clock and the
splash. So the frame is rendered here, once per panel, and shipped with the
install; status.sh draws it, writes the four values with `eips` on the grid
below, and fills the two gauges.

The composition is an instrument card. The clock ornament and the page name at
the head, then the two readings that are quantities -- signal and battery -- as
drawn gauges with their numbers beneath them, then the two that are names,
Wi-Fi and uptime, as a ledger, then the control legend at the foot. Two
hairlines bookend the body. The gauges carry the hierarchy, so the page needs no
group headings and no third rule.

The gauges are why this is a frame and not a text screen: the empty bars and the
empty cell are drawn here in light grey, and status.sh paints the filled ones
black with `eips -d`. A gauge is a static shape with one dynamic fill, which is
what an e-ink panel is good at, and it reads at a glance in a way a bitmap
number does not.

The grid is the contract between this script and status.sh:

    row  2   ornament            row 16   rule
    row  5   STATUS              row 19   Wi-Fi
    row  7   rule                row 22   Uptime
    row  9   SIGNAL / BATTERY    row 24   rule
    rows 10-12  gauge band       row 26   CONTROLS
    row 13   values              rows 28, 30, 32  hints

`eips` puts the top of a glyph at row*cell_h and the baseline at row*cell_h+10,
so the serif labels are drawn with anchor "ls" at the same baseline and they
line up. The block is 33 rows tall and is centred by measuring the ink, so OFF
is a per-panel constant: 5 on 758x1024, 4 on 600x800. status.sh carries the same
number.

The two hero values are centred on the gauge above them; the two ledger values
are right-aligned to the 85% column. status.sh computes both from the value's
length, so the frame only has to leave the space empty.

The gauge geometry is derived from the cell, not from the panel, so both sides
compute the same integers from CELL_W and CELL_H. `--shell` prints the block
status.sh needs.

    python3 make_status.py 758 1024 status.png --cell 16x24
    python3 make_status.py 600 800 status.png --cell 12x20
"""
import argparse
import math

from PIL import Image, ImageDraw, ImageFont, ImageOps

FONT = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio.ttf"
ITAL = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio-Italic.ttf"

ORNAMENT_ROW = 2
TITLE_ROW = 5
RULE_TOP_ROW = 7
GAUGE_LABEL_ROW = 9
VALUE_ROW = 13
RULE_MID_ROW = 16
WIFI_ROW = 19
UPTIME_ROW = 22
RULE_BOT_ROW = 24
CONTROLS_ROW = 26
HINT_ROWS = [28, 30, 32]
LAST_ROW = 32

GAUGE_LABELS = ["SIGNAL", "BATTERY"]
LEDGER = [(WIFI_ROW, "Wi-Fi"), (UPTIME_ROW, "Uptime")]

# The controls, as a two-column legend: the gesture, then what it does. Three
# short lines read better than a sentence, and the durations are the whole
# point, so they are the left column.
HINTS = [("Tap anywhere", "back to the clock"),
         ("Hold 2 s", "power off"),
         ("Hold 6 s", "Kindle menu")]

BASELINE = 10   # eips puts the baseline 10 px into the cell, on both panels

# The content column, as a fraction of the panel width. status.sh right-aligns
# the ledger values to the same edge, and centres the hero values on the two
# gauge centres below.
LEFT = 0.15
RIGHT = 0.85
CX1 = 0.325     # signal gauge centre
CX2 = 0.675     # battery gauge centre

INK = 0         # the values, drawn by eips, are pure black
TITLE_GREY = 70
LABEL_GREY = 105
HEAD_GREY = 150
RULE_GREY = 175
EMPTY_GREY = 205    # the unfilled part of a gauge


def draw_clock(d, cx, cy, R, w):
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=INK, width=w)
    for i in range(12):
        a = math.radians(i * 30)
        r0 = R * (0.86 if i % 3 else 0.78)
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                (cx + R * 0.94 * math.sin(a), cy - R * 0.94 * math.cos(a))],
               fill=INK, width=w)
    for minutes, length in ((50, 0.55), (10, 0.78)):
        a = math.radians(minutes * 6)
        d.line([(cx, cy), (cx + R * length * math.sin(a), cy - R * length * math.cos(a))],
               fill=INK, width=w + 1)


def geometry(W, cell_w, cell_h, y):
    """Every gauge number, derived from the cell so status.sh can match it."""
    band_top = y(GAUGE_LABEL_ROW) + (cell_h * 7) // 12
    band_bot = y(VALUE_ROW) - cell_h
    band_h = band_bot - band_top
    g = {
        "band_top": band_top,
        "band_bot": band_bot,
        "band_h": band_h,
        "bar_w": (cell_w * 5) // 4,
        "bar_pitch": (cell_w * 15) // 8,
        "bar_h0": (band_h * 22) // 100,
        "bar_step": (band_h * 16) // 100,
        "bat_w": (cell_w * 25) // 4,
        "bat_h": (band_h * 72) // 100,
        "bat_border": max(2, cell_w // 5),
        "nub_w": cell_w // 2,
        "cx1": W * 325 // 1000,
        "cx2": W * 675 // 1000,
    }
    g["bar_span"] = g["bar_pitch"] * 4 + g["bar_w"]
    g["bar_x0"] = g["cx1"] - g["bar_span"] // 2
    g["nub_h"] = g["bat_h"] * 43 // 100
    g["bat_x"] = g["cx2"] - (g["bat_w"] + g["nub_w"]) // 2
    g["bat_y"] = band_bot - g["bat_h"]
    g["in_x"] = g["bat_x"] + g["bat_border"]
    g["in_y"] = g["bat_y"] + g["bat_border"]
    g["in_w"] = g["bat_w"] - 2 * g["bat_border"]
    g["in_h"] = g["bat_h"] - 2 * g["bat_border"]
    return g


def draw(W, H, cell_w, cell_h, off):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    def y(row):
        return (row + off) * cell_h + BASELINE

    def font(path, base):
        # Scale the type with the panel so the 600x800 page keeps the same
        # proportion as the 758x1024 one, with a floor that stays legible.
        return ImageFont.truetype(path, max(9, int(round(base * W / 758.0))))

    def center(text, f, baseline, fill, tracking=0, cx=None):
        cx = W / 2.0 if cx is None else cx
        if tracking:
            widths = [d.textlength(c, font=f) for c in text]
            total = sum(widths) + tracking * (len(text) - 1)
            x = cx - total / 2
            for c, w in zip(text, widths):
                d.text((x, baseline), c, font=f, fill=fill, anchor="ls")
                x += w + tracking
        else:
            d.text((cx, baseline), text, font=f, fill=fill, anchor="ms")

    x0, x1 = W * LEFT, W * RIGHT
    g = geometry(W, cell_w, cell_h, y)

    draw_clock(d, W / 2.0, y(ORNAMENT_ROW), W * 0.060, 2)

    center("STATUS", font(FONT, 15), y(TITLE_ROW), TITLE_GREY, tracking=5)

    d.line([(x0, y(RULE_TOP_ROW)), (x1, y(RULE_TOP_ROW))], fill=RULE_GREY, width=1)

    # The two gauges: empty bars and an empty cell, filled by status.sh.
    head_font = font(FONT, 10)
    for cx, text in zip((g["cx1"], g["cx2"]), GAUGE_LABELS):
        center(text, head_font, y(GAUGE_LABEL_ROW), HEAD_GREY, tracking=3, cx=cx)

    for i in range(5):
        h = g["bar_h0"] + i * g["bar_step"]
        bx = g["bar_x0"] + i * g["bar_pitch"]
        d.rectangle([bx, g["band_bot"] - h, bx + g["bar_w"] - 1, g["band_bot"] - 1],
                    fill=EMPTY_GREY)

    bx, by = g["bat_x"], g["bat_y"]
    d.rectangle([bx, by, bx + g["bat_w"] - 1, by + g["bat_h"] - 1], fill=INK)
    # The cell's interior stays white: the outline is the scale, so an empty
    # battery reads as empty and the fill has nothing to cover.
    d.rectangle([g["in_x"], g["in_y"],
                 g["in_x"] + g["in_w"] - 1, g["in_y"] + g["in_h"] - 1], fill=255)
    ny = by + (g["bat_h"] - g["nub_h"]) // 2
    d.rectangle([bx + g["bat_w"], ny, bx + g["bat_w"] + g["nub_w"] - 1, ny + g["nub_h"] - 1],
                fill=INK)

    d.line([(x0, y(RULE_MID_ROW)), (x1, y(RULE_MID_ROW))], fill=RULE_GREY, width=1)

    label_font = font(FONT, 14)
    for row, label in LEDGER:
        d.text((x0, y(row)), label, font=label_font, fill=LABEL_GREY, anchor="ls")

    d.line([(x0, y(RULE_BOT_ROW)), (x1, y(RULE_BOT_ROW))], fill=RULE_GREY, width=1)

    center("CONTROLS", head_font, y(CONTROLS_ROW), HEAD_GREY, tracking=3)

    gesture_font = font(ITAL, 13)
    action_font = font(FONT, 13)
    # The legend is one block, centred under its heading: the gestures share a
    # column set from the widest of them, and the block is as wide as its widest
    # row, so the three lines read as a table rather than as three sentences.
    gap = W * 0.045
    gesture_w = max(d.textlength(t, font=gesture_font) for t, _ in HINTS)
    block_w = gesture_w + gap + max(d.textlength(a, font=action_font) for _, a in HINTS)
    gx = (W - block_w) / 2
    action_x = gx + gesture_w + gap
    for row, (gesture, action) in zip(HINT_ROWS, HINTS):
        d.text((gx, y(row)), gesture, font=gesture_font, fill=LABEL_GREY, anchor="ls")
        d.text((action_x, y(row)), action, font=action_font, fill=INK, anchor="ls")

    return img, g


def render(W, H, out, cell_w, cell_h, off=None):
    # Measure the ink at off 0, then centre it in whole rows, so the labels stay
    # on the grid the values are drawn on.
    if off is None:
        probe, _ = draw(W, H, cell_w, cell_h, 0)
        box = ImageOps.invert(probe).getbbox() or (0, 0, W, H)
        l, t, r, b = box
        off = int(round(((H - (b - t)) / 2.0 - t) / cell_h))

    img, g = draw(W, H, cell_w, cell_h, off)
    img.save(out, "PNG", optimize=True)

    print(out, img.size, img.mode, "cell", f"{cell_w}x{cell_h}", "off", off)
    print("  value rows:", [r + off for r in (VALUE_ROW, WIFI_ROW, UPTIME_ROW)],
          "hero centres:", g["cx1"], g["cx2"],
          "ledger right edge (cells):", W * 85 // 100 // cell_w)
    print("  shell: OFF=%d BAR_W=%d BAR_PITCH=%d BAR_H0=%d BAR_STEP=%d BAR_BOT=%d "
          "BAR_X0=%d BAT_X=%d BAT_Y=%d BAT_IN_X=%d BAT_IN_Y=%d BAT_IN_W=%d BAT_IN_H=%d "
          "CX1=%d CX2=%d"
          % (off, g["bar_w"], g["bar_pitch"], g["bar_h0"], g["bar_step"], g["band_bot"],
             g["bar_x0"], g["bat_x"], g["bat_y"], g["in_x"], g["in_y"],
             g["in_w"], g["in_h"], g["cx1"], g["cx2"]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("width", type=int)
    ap.add_argument("height", type=int)
    ap.add_argument("out")
    ap.add_argument("--cell", default="12x20", help="eips cell, WxH")
    ap.add_argument("--off", type=int, default=None, help="row offset; measured if omitted")
    a = ap.parse_args()
    cw, ch = [int(x) for x in a.cell.lower().split("x")]
    render(a.width, a.height, a.out, cw, ch, a.off)
