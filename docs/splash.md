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
