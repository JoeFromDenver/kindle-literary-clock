#!/usr/bin/env python3
"""Compose the starting page: the splash with the STARTING block in the foot.

The clock draws this while the first page renders. Drawing the splash and then
the 253 px starting band on top does not work: eips puts an image at the top
left, so the band's headline lands on the splash's title and it reads as a
broken render. One composed image avoids that.

    python3 make_starting_page.py 1072 1448 images/1072x1448/splash.png \\
        images/1072x1448/starting-page.png

The block sits at the foot, well under everything the splash draws, and the
ornament is already high enough that the Kindle's reboot banner falls in clear
paper above it.
"""
import sys

from PIL import Image, ImageDraw, ImageFont

FONT = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio.ttf"
ITAL = "/opt/data/work/kindle-clock/repo/generator/fonts/Gelasio-Italic.ttf"

LABEL, RULE = 120, 170


def main(W, H, splash, out):
    img = Image.open(splash).convert("L").copy()
    d = ImageDraw.Draw(img)
    s = H / 800.0

    label = ImageFont.truetype(FONT, int(round(15 * s)))
    hint = ImageFont.truetype(ITAL, int(round(20 * s)))

    def tracked(text, y, fo, fill, track):
        widths = [d.textlength(c, font=fo) for c in text]
        total = sum(widths) + track * (len(text) - 1)
        x = (W - total) / 2
        for c, w in zip(text, widths):
            d.text((x, y), c, font=fo, fill=fill)
            x += w + track

    tracked("STARTING", 0.895 * H, label, LABEL, 3 * s)
    d.line([(W * 0.25, 0.925 * H), (W * 0.75, 0.925 * H)], fill=RULE, width=1)

    text = "The clock takes about two minutes"
    tw = d.textlength(text, font=hint)
    d.text(((W - tw) / 2, 0.936 * H), text, font=hint, fill=0)

    img.save(out, "PNG", optimize=True)
    print(out, img.size, img.mode)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("usage: make_starting_page.py W H splash.png out.png")
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4])
