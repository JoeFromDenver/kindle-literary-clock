#!/usr/bin/env python3
"""Render the notice band that goes over the splash.

Two conditions take the clock off the quotes: the battery is about to die, and
the time has not been confirmed for too long. Both show the splash with a band
across the top, so the screen still looks like the clock's own furniture rather
than a system dialog.

The band is a full-width strip at the top of the panel, drawn with
`eips -g notice.png` at 0,0 over the splash. Its background is white, which is
what the top of the splash already is, so only the rule and the type show.

    python3 make_notice.py 600 800 lowbatt-600x800.png --kind lowbatt
    python3 make_notice.py 758 1024 staletime-758x1024.png --kind staletime

The band height is H * 110 / 800, and clock.sh computes the same number, so the
two stay in step. The type is the same Gelasio and the same greys as the status
page: letterspaced small caps for the headline, italic for the hint.
"""
import argparse

from PIL import Image, ImageDraw, ImageFont

FONT = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio.ttf"
ITAL = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio-Italic.ttf"

BAND = 140          # band height at the 800 px reference
HEADLINE_Y = 52     # baselines, same reference
HINT_Y = 92
RULE_Y = 130

KINDS = {
    "lowbatt": ("BATTERY LOW", "Plug in to keep the clock running"),
    "staletime": ("TIME NOT CONFIRMED", "Connect Wi-Fi to set the time"),
    "poweroff": ("POWERED OFF", "Plug in and press the power button to start"),
    "starting": ("STARTING", "The clock takes about two minutes"),
    "nomount": ("USB PARTITION MISSING", "Plug into a computer, then restart"),
}


def render(W, H, out, kind):
    headline, hint = KINDS[kind]
    s = H / 800.0
    band = int(H * BAND / 800)

    img = Image.new("L", (W, band), 255)
    d = ImageDraw.Draw(img)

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

    center(headline, ImageFont.truetype(FONT, int(17 * s)), HEADLINE_Y * s, 120, tracking=3 * s)
    center(hint, ImageFont.truetype(ITAL, int(15 * s)), HINT_Y * s, 110)

    d.line([(W * 0.18, RULE_Y * s), (W * 0.82, RULE_Y * s)], fill=170, width=1)

    img.save(out, "PNG", optimize=True)
    print(out, img.size, img.mode, kind)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("width", type=int)
    ap.add_argument("height", type=int)
    ap.add_argument("out")
    ap.add_argument("--kind", required=True, choices=sorted(KINDS))
    a = ap.parse_args()
    render(a.width, a.height, a.out, a.kind)
