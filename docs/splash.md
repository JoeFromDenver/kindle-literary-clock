# Splash and gift screens

The repo ships a **generic** splash for every panel, in `images/<panel>/splash.png`.
An install that carries someone's name should not commit that name, so the
personal screens are made from the same generator and copied to the device. This
page is how that works.

## What the generic splash says

```
LITERARY CLOCK
Every minute, a line from a book.
```

with the clock ornament, drawn at 4:20.

## Why the title and ornament sit high

The Kindle draws "Your Kindle is restarting." at a fixed height on its reboot
screen, and the reboot screen is this splash: `clock/install_splash.sh` stands the
same image in for `/usr/share/blanket/shutdown/bg_reboot.png` and the u-boot
screens. At the old height that line ran straight through the middle of the
ornament. A photo of the panel is how it was measured: the banner occupies 0.405
to 0.425 of the panel height, so the ornament has to finish above 0.40. The
generator puts its centre at `220*s` with an `85*s` radius, which ends at 0.381
and leaves clear paper under it. The title and rule moved up with it.

If you change the layout, keep that band clear, or the boot screen comes back with
the banner across the clock face.

## The starting page

`images/<panel>/starting-page.png` is the splash with a STARTING block composed
into the foot, and `install.sh` copies it to `/mnt/us/timelit/starting-page.png`.
The clock draws it while the first page renders, so a boot says what it is doing
instead of sitting on a bare splash.

It is one image rather than the `starting.png` band drawn over the splash, because
`eips` puts an image at the top left: a 253 px band there covers the splash's
title and reads as a broken render. The band is still shipped and still used as
the fallback when no starting page is installed.

```
generator/make_starting_page.py 1072 1448 \
    images/1072x1448/splash.png images/1072x1448/starting-page.png
```

## Making a personal one

Everything on the splash is an argument:

```sh
generator/make_splash.py 1072 1448 mine.png \
    --line "As you wish." \
    --names "KEANON, CHRISTY," \
    --names2 "KAYLEIGH & CONNOR" \
    --footer "Have fun storming the castle."
```

`generator/make-gift-splash.sh` wraps the same call with short flags, and is what
an installer should use:

```sh
generator/make-gift-splash.sh -w 1072 -h 1448 -o splash.png \
    -l "As you wish." \
    -n "KEANON, CHRISTY," -N "KAYLEIGH & CONNOR" \
    -f "Have fun storming the castle."
```

Both need python3 with Pillow, which the page generator needs anyway.

## The knobs

| Flag | What it is | Default |
|---|---|---|
| `-t` | the tracked header | `LITERARY CLOCK` |
| `-l` | the italic line; a quote works well | `Every minute, a line from a book.` |
| `-n` | the first names line | none |
| `-N` | a second names line, for a family | none |
| `-f` | an italic footer | none |
| `-r` | ornament: `clock`, `hallows` or `none` | `clock` |

The names are drawn in tracked capitals, so write them as they should appear.

**The panel size matters.** `eips` draws the splash at the top left with no
scaling, so a 758x1024 image on a 1072x1448 panel sits in the corner with the
rest of the screen white. Generate at the panel's own size.

## Where the splash goes on the device

`install.sh` copies `images/<panel>/splash.png` to `/mnt/us/timelit/splash.png`,
and `clock/install_splash.sh` stands that one image in for:

- the sleep rotation, `/usr/share/blanket/screensaver/<prefix>_ss*.png`
- the reboot and critical-battery screens, `/usr/share/blanket/shutdown/`
- the framework's own background, `/usr/share/blanket/<prefix>_defaultbg.png`
- the u-boot screens, `/opt/amazon/low_level_screens/{splash,critbatt,hibernation}.png`

Originals are copied to `/mnt/us/timelit/splash-backup` once, so re-running never
overwrites the backup with an already-replaced screen.

## Keeping personal text out of git

`images/` is gitignored, so a personal splash can sit there on your own machine
without being committed. The rule the project follows: generate the personal
screens, copy them to the device, and leave the repo generic. The device-local
gift splash is the model: `images/1072x1448/splash.png` in the repo stays
generic, and the personal one is written straight to `/mnt/us/timelit/splash.png`.
