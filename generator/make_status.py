#!/usr/bin/env python3
"""Render the frame of the status page.

The status page is the one screen with live values, and the device has no font
renderer beyond `eips`, whose bitmap would look nothing like the clock and the
splash. So the frame is rendered here, once per panel, and shipped with the
install; status.sh draws it, writes the values with `eips` on the grid below,
and fills the two gauges.

Composition: an instrument card. The clock ornament and the page name at the
head, the two quantities -- signal and battery -- as drawn gauges with their
numbers beneath, the three names -- Wi-Fi, IP, uptime -- as a ledger, the
control legend at the foot, and the frontlight buttons under it. Two hairlines
bookend the body and a third closes the legend.

The gauges are why this is a frame and not a text screen: the empty bars and the
empty cell are drawn here in light grey, and status.sh paints the filled ones
black with `eips -d`. A gauge is a static shape with one dynamic fill, which is
what an e-ink panel is good at.

The frontlight buttons are drawn here as boxes with a minus and a plus, and
touch.sh hit-tests the same rectangles. That geometry is the contract between
this script and touch.sh, so it is printed with the rest of the block.

The grid is the contract between this script and status.sh:

    row  2   ornament            row 17   Wi-Fi
    row  5   STATUS              row 19   IP
    row  7   rule                row 21   Uptime
    row  9   SIGNAL / BATTERY    row 23   rule
    rows 10-12  gauge band       row 25   CONTROLS
    row 13   values              rows 27, 29, 31  hints
    row 15   rule                row 33   rule
                                 row 35   BACKLIGHT
                                 row 37   buttons, level between them

`eips` puts the top of a glyph at row*cell_h and the baseline at row*cell_h+10,
so the serif labels are drawn with anchor "ls" at the same baseline and they
line up. The block is 41 rows tall and is centred by measuring the ink, so OFF
is a per-panel constant. status.sh carries the same number.

    python3 make_status.py 1072 1448 status.png --cell 16x24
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
RULE_MID_ROW = 15
WIFI_ROW = 17
IP_ROW = 19
UPTIME_ROW = 21
RULE_BOT_ROW = 23
CONTROLS_ROW = 25
HINT_ROWS = [27, 29, 31]
RULE_BACK_ROW = 33
BACKLIGHT_ROW = 35
BUTTON_ROW = 37
LAST_ROW = 41

GAUGE_LABELS = ["SIGNAL", "BATTERY"]
LEDGER = [(WIFI_ROW, "Wi-Fi"), (IP_ROW, "IP"), (UPTIME_ROW, "Uptime")]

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

# Frontlight buttons: square, sized in panel pixels so the target is the same
# physical size whatever the panel. touch.sh hit-tests these exact rectangles.
BTN_SIZE = 140
BTN_LEFT_CX = 0.26      # button centres, as a fraction of the width
BTN_RIGHT_CX = 0.74

INK = 0         # the values, drawn by eips, are pure black
TITLE_GREY = 70
LABEL_GREY = 105
HEAD_GREY = 150
RULE_GREY = 175
EMPTY_GREY = 205    # the unfilled part of a gauge
BTN_GREY = 120      # the button outline

# Type sizes. These were tuned for the 758x1024 panel and scaled by the panel
# width; the bases were raised after the owner reported the legend unreadable at
# arm's length on the 1072x1448 Paperwhite.
TITLE_BASE = 20
HEAD_BASE = 14
LABEL_BASE = 20
HINT_BASE = 19


def draw_clock(d, cx, cy, R, w):
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=INK, width=w)
    for i in range(12):
        a = math.radians(i * 30)
        r0 = R * (0.84 if i % 3 else 0.74)
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                (cx + R * 0.94 * math.sin(a), cy - R * 0.94 * math.cos(a))],
               fill=INK, width=max(2, w - 1))
    # Twenty past four, the joke the owner asked for: the hour hand a third of
    # the way from 4 towards 5, the minute hand on the 4. The two are only ten
    # degrees apart, so the hour hand is short and thick and the minute hand long
    # and thin; drawn the same weight they merge into one blade that reads as a
    # drawing error rather than a clock at 4:20.
    # Angles in degrees clockwise from twelve, not minutes on a dial: the old
    # `minutes * 6` sent 260 through 1560 degrees, which wraps to 120, so the
    # hour hand sat exactly on the minute hand and the face read as four o'clock
    # with one blade. Minute hand on the 4 (120), hour hand a third of the way
    # from 4 to 5 (130).
    for deg, length, extra in ((130, 0.42, 5), (120, 0.88, 0)):
        a = math.radians(deg)
        d.line([(cx, cy), (cx + R * length * math.sin(a), cy - R * length * math.cos(a))],
               fill=INK, width=w + extra)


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


def buttons(W, y, cell_h):
    """The two frontlight targets, in panel pixels. touch.sh uses the same."""
    size = BTN_SIZE
    top = y(BUTTON_ROW) - cell_h
    lx = int(W * BTN_LEFT_CX - size / 2)
    rx = int(W * BTN_RIGHT_CX - size / 2)
    return {"size": size, "y": top, "lx": lx, "rx": rx}


def draw(W, H, cell_w, cell_h, off, backlight=True):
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
    b = buttons(W, y, cell_h)

    # The ornament is sized from the cell so it can never reach the title: its
    # radius is under a cell and a half, and the title sits three rows down.
    r = min(int(cell_h * 1.35), int(W * 0.045))
    draw_clock(d, W / 2.0, y(ORNAMENT_ROW) - cell_h // 3, r, 2)

    center("STATUS", font(FONT, TITLE_BASE), y(TITLE_ROW), TITLE_GREY, tracking=6)

    d.line([(x0, y(RULE_TOP_ROW)), (x1, y(RULE_TOP_ROW))], fill=RULE_GREY, width=1)

    # The two gauges: empty bars and an empty cell, filled by status.sh.
    head_font = font(FONT, HEAD_BASE)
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

    label_font = font(FONT, LABEL_BASE)
    for row, label in LEDGER:
        d.text((x0, y(row)), label, font=label_font, fill=LABEL_GREY, anchor="ls")

    d.line([(x0, y(RULE_BOT_ROW)), (x1, y(RULE_BOT_ROW))], fill=RULE_GREY, width=1)

    center("CONTROLS", head_font, y(CONTROLS_ROW), HEAD_GREY, tracking=3)

    gesture_font = font(ITAL, HINT_BASE)
    action_font = font(FONT, HINT_BASE)
    # The legend is one block, centred under its heading: the gestures share a
    # column set from the widest of them, and the block is as wide as its widest
    # row, so the three lines read as a table rather than as three sentences.
    gap = W * 0.05
    gesture_w = max(d.textlength(t, font=gesture_font) for t, _ in HINTS)
    block_w = gesture_w + gap + max(d.textlength(a, font=action_font) for _, a in HINTS)
    gx = (W - block_w) / 2
    action_x = gx + gesture_w + gap
    for row, (gesture, action) in zip(HINT_ROWS, HINTS):
        d.text((gx, y(row)), gesture, font=gesture_font, fill=LABEL_GREY, anchor="ls")
        d.text((action_x, y(row)), action, font=action_font, fill=INK, anchor="ls")

    if not backlight:
        return img, g, b

    d.line([(x0, y(RULE_BACK_ROW)), (x1, y(RULE_BACK_ROW))], fill=RULE_GREY, width=1)

    center("BACKLIGHT", head_font, y(BACKLIGHT_ROW), HEAD_GREY, tracking=3)

    # The buttons: an outlined square with a bar (minus) and a bar plus a stem
    # (plus). Drawn as lines, not glyphs, so they stay crisp on the panel.
    size, top = b["size"], b["y"]
    bar = size // 3
    thick = max(4, size // 20)
    for cx, plus in ((b["lx"] + size // 2, False), (b["rx"] + size // 2, True)):
        left = cx - size // 2
        d.rectangle([left, top, left + size - 1, top + size - 1], outline=BTN_GREY, width=2)
        cy = top + size // 2
        d.rectangle([cx - bar // 2, cy - thick // 2, cx + bar // 2, cy + thick // 2 - 1], fill=INK)
        if plus:
            d.rectangle([cx - thick // 2, cy - bar // 2, cx + thick // 2 - 1, cy + bar // 2], fill=INK)

    return img, g, b


def render(W, H, out, cell_w, cell_h, off=None):
    # The frontlight block only exists on a panel tall enough to hold 41 rows.
    # A 600x800 page cannot, so it keeps the older 33-row layout and the
    # frontlight stays on the clock's top-strip tap.
    backlight = (LAST_ROW + 1) * cell_h + BASELINE <= H

    # Measure the ink at off 0, then centre it in whole rows, so the labels stay
    # on the grid the values are drawn on.
    if off is None:
        probe, _, _ = draw(W, H, cell_w, cell_h, 0, backlight)
        box = ImageOps.invert(probe).getbbox() or (0, 0, W, H)
        l, t, r, bt = box
        off = int(round(((H - (bt - t)) / 2.0 - t) / cell_h))

    img, g, b = draw(W, H, cell_w, cell_h, off, backlight)
    img.save(out, "PNG", optimize=True)

    print(out, img.size, img.mode, "cell", f"{cell_w}x{cell_h}", "off", off)
    print("  value rows:", [r + off for r in (VALUE_ROW, WIFI_ROW, IP_ROW, UPTIME_ROW)],
          "hero centres:", g["cx1"], g["cx2"],
          "ledger right edge (cells):", W * 85 // 100 // cell_w)
    print("  shell: OFF=%d BAR_W=%d BAR_PITCH=%d BAR_H0=%d BAR_STEP=%d BAR_BOT=%d "
          "BAR_X0=%d BAT_X=%d BAT_Y=%d BAT_IN_X=%d BAT_IN_Y=%d BAT_IN_W=%d BAT_IN_H=%d "
          "CX1=%d CX2=%d BTN_SIZE=%d BTN_Y=%d BTN_LX=%d BTN_RX=%d LEVEL_ROW=%d"
          % (off, g["bar_w"], g["bar_pitch"], g["bar_h0"], g["bar_step"], g["band_bot"],
             g["bar_x0"], g["bat_x"], g["bat_y"], g["in_x"], g["in_y"],
             g["in_w"], g["in_h"], g["cx1"], g["cx2"],
             b["size"] if backlight else 0, b["y"], b["lx"], b["rx"],
             (BUTTON_ROW + off + 2) if backlight else 0))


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
