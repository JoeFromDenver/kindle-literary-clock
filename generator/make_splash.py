#!/usr/bin/env python3
"""Render a Kindle splash at the panel's size.

The splash is drawn while a page renders and on the way back from Kindle mode.
It is per panel, because eips draws it at the top left with no scaling.

    python3 make_splash.py 758 1024 splash.png
    python3 make_splash.py 600 800 splash.png --ornament clock

All the text is arguments, so a personal splash never has to live in the repo:

    python3 make_splash.py 758 1024 mine.png \
        --line "Mischief managed." \
        --names "JOE & RICHELLE" \
        --footer "I solemnly swear that I am up to no good." \
        --ornament hallows

`--names2` adds a second line under the first, for a family rather than a
couple.

Ornaments: none, clock, hallows.
"""
import argparse
import math

from PIL import Image, ImageDraw, ImageFont

FONT = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio.ttf"
ITAL = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio-Italic.ttf"


def draw_clock(d, cx, cy, R, w):
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=0, width=w)
    for i in range(12):
        a = math.radians(i * 30)
        r0 = R * (0.86 if i % 3 else 0.78)
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)),
                (cx + R * 0.94 * math.sin(a), cy - R * 0.94 * math.cos(a))],
               fill=0, width=w)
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
               fill=0, width=w + extra)


def draw_hallows(d, cx, cy, R, w):
    apex = (cx, cy - R)
    left = (cx - R * math.sqrt(3) / 2, cy + R / 2)
    right = (cx + R * math.sqrt(3) / 2, cy + R / 2)
    d.line([apex, left, right, apex], fill=0, width=w, joint="curve")
    d.ellipse([cx - R / 2, cy - R / 2, cx + R / 2, cy + R / 2], outline=0, width=w)
    d.line([apex, (cx, cy + R / 2)], fill=0, width=w)


def render(W, H, out, title, line, names, names2, footer, ornament):
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    s = H / 800.0

    def font(path, size):
        return ImageFont.truetype(path, int(round(size * s)))

    def center(text, f, y, fill=0, tracking=0):
        if not text:
            return
        if tracking:
            widths = [d.textlength(c, font=f) for c in text]
            total = sum(widths) + tracking * (len(text) - 1)
            x = (W - total) / 2
            for c, w in zip(text, widths):
                d.text((x, y), c, font=f, fill=fill)
                x += w + tracking
        else:
            w = d.textlength(text, font=f)
            d.text(((W - w) / 2, y), text, font=f, fill=fill)

    # Shrink until the line fits the panel, so a long quote cannot run off the
    # edge. eips draws at the top left with no scaling, so this is the only
    # place the width can be enforced.
    def fit(text, path, size, maxw):
        while size > 10:
            f = font(path, size)
            if d.textlength(text, font=f) <= maxw:
                return f
            size -= 2
        return font(path, 10)

    margin = 40 * s
    w = max(2, int(round(3 * s)))

    # The title, rule and ornament sit high on purpose. The Kindle draws "Your
    # Kindle is restarting." at a fixed height on its reboot screen, and the
    # reboot screen is this image, so at the old height that line ran straight
    # through the middle of the ornament. Measured off the panel with a photo of
    # the real thing, the banner occupies 0.405 to 0.425 of the panel height, so
    # the ornament has to finish above 0.40: 220*s centre with an 85*s radius
    # ends at 0.381 and leaves clear paper under it.
    center(title, font(FONT, 15), 70 * s, fill=120, tracking=3 * s)
    d.line([(W * 0.25, 94 * s), (W * 0.75, 94 * s)], fill=170, width=1)

    if ornament == "clock":
        draw_clock(d, W / 2.0, 220 * s, 85 * s, w)
    elif ornament == "hallows":
        draw_hallows(d, W / 2.0, 220 * s, 85 * s, w)

    # With no ornament the block sits higher, or the top half is empty. It still
    # has to clear the banner band.
    if ornament == "none":
        line_y, names_y, names2_y, footer_y = 260, 360, 400, 520
    else:
        line_y, names_y, names2_y, footer_y = 500, 600, 640, 710

    center(line, fit(line, ITAL, 52, W - 2 * margin), line_y * s, fill=0)
    center(names, fit(names, FONT, 20, W - 2 * margin), names_y * s, fill=60, tracking=4 * s)
    if names2:
        center(names2, fit(names2, FONT, 20, W - 2 * margin), names2_y * s, fill=60, tracking=4 * s)
        center(footer, fit(footer, ITAL, 22, W - 2 * margin), footer_y * s, fill=110)
    else:
        center(footer, fit(footer, ITAL, 22, W - 2 * margin), (footer_y - 10) * s, fill=110)

    img.save(out, "PNG", optimize=True)
    print(out, img.size, img.mode)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("width", type=int)
    ap.add_argument("height", type=int)
    ap.add_argument("out")
    ap.add_argument("--title", default="LITERARY CLOCK")
    ap.add_argument("--line", default="Every minute, a line from a book.")
    ap.add_argument("--names", default="")
    ap.add_argument("--names2", default="")
    ap.add_argument("--footer", default="")
    ap.add_argument("--ornament", default="clock", choices=["none", "clock", "hallows"])
    a = ap.parse_args()
    render(a.width, a.height, a.out, a.title, a.line, a.names, a.names2, a.footer, a.ornament)
