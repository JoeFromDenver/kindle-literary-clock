# Kindle Literary Clock

An old Kindle on a shelf that tells the time with a line from a book. Every
minute it shows a different quote, and the time is inside the sentence:

> "It was nine twenty-one. With one minute to go, there was no sign of Herbert's
> mother."

You need an old Kindle, a computer, and about an hour. No Linux experience.

![The clock on a shelf](docs/photo.jpg)

![A page](docs/screen.png)

## What you need

- An old Kindle. Tested on a Paperwhite 1 and a Kindle Touch.
- A computer with a USB cable.
- About an hour.
- The release zip for your screen: `kindle-clock-758x1024.zip` for a Paperwhite 1
  or 2, `kindle-clock-600x800.zip` for a Touch or Kindle 4.

Step 1 is the only part that takes real work. It jailbreaks the Kindle and turns
on SSH, which is how you get a shell on the device.

## Install

### 1. Jailbreak and enable SSH

Run the [KindleModding wizard](https://kindlemodding.org/jailbreak-wizard.html)
with your serial number and firmware. Both are in Settings, under Device Info,
and the serial is also on the back of the case. The exact menu path varies by
model, so [docs/jailbreak.md](docs/jailbreak.md) has a table for it.

Follow the page the wizard sends you to. That table changes as Amazon patches
things, so it is a better source than a copy here.

Then come back. The jailbreak guide covers the part the wizard does not: getting
SSH onto the device. When you are done, `ssh root@<kindle-ip>` gives you a
prompt.

### 2. Copy the files across

Unzip the release. You get one folder called `kindle-clock`.

Plug the Kindle in. It mounts as a drive called `Kindle`. Copy the folder onto
that drive, next to `documents`.

```
Kindle/
  kindle-clock/
    install.sh
    clock/
    images/
      758x1024/      <- 3646 .png files
```

Eject the Kindle.

### 3. Run the installer

```
ssh root@<kindle-ip>
sh /mnt/us/kindle-clock/install.sh
```

It prints what it does and backs up anything it replaces. It asks two questions:
your timezone, and whether you want the frontlight on overnight. Safe to run
twice.

### 4. Reboot

```
reboot
```

About a minute after boot the screen clears and the clock takes over. The
Kindle's own interface never appears.

## Settings

Edit `/mnt/us/timelit/clock.conf` over SSH, then reboot.

| Setting | Default | What it does |
|---|---|---|
| `FL_INTENSITY` | `8` | Frontlight brightness on the charger, 0 to 24. `0` is off. |
| `FL_INTENSITY_BATTERY` | `0` | Frontlight brightness on battery. |
| `NIGHTLIGHT` | `0` | `0` turns the frontlight off overnight. `1` leaves it on all night. |
| `NIGHT_START` | `2200` | Start of the night window, local time, HHMM. |
| `NIGHT_END` | `0600` | End of the night window. |
| `REFRESH_EVERY` | `5` | Full e-ink refresh every N pages, which clears ghosting. |
| `TZFILE` | `America/Denver` | Which timezone file to use. |
| `START_DELAY` | `0` | Seconds to wait before taking the screen at boot. |

The frontlight is off between 22:00 and 06:00, so the clock does not glow in a
dark room. The installer asks once whether you want it on overnight. A tap on the
top strip overrides either way until the next window.

The installer also asks for your timezone: a menu of regions and cities, 65 zones
in total. To change it later, edit `TZFILE` and reboot, or run `install.sh` again.
For a zone that is not in the menu, copy the file from `/usr/share/zoneinfo` on
any Linux machine to `/mnt/us/timelit/tz/`, keeping the path, and point `TZFILE`
at it.

## Touch

If your Kindle has one, there are a few controls.

| Where | What it does |
|---|---|
| Top strip, about the top inch | Toggle the frontlight |
| Left third | Previous quote for this minute |
| Right third | Next quote for this minute |
| Middle | Nothing, so a pocket tap is harmless |

A press longer than a second is ignored, so a resting finger changes nothing. The
frontlight row only applies to a Paperwhite. The zones are in `clock/touch.py`.

## Getting the Kindle menu back

```
ssh root@<kindle-ip>
start framework
start x
```

Reboot to put the clock back.

## Uninstall

```
ssh root@<kindle-ip>
sh /mnt/us/kindle-clock/uninstall.sh
```

That stops the clock, removes the boot job, and starts the framework. The pages
stay in `/mnt/us/timelit`. Delete that folder to remove everything.

## Making your own pages

The pages come from a shared corpus and our own additions. You can change the
quotes, the type, or the whole look. The generator runs on your computer and
needs Python 3 and Pillow.

```
cd generator
python3 -m pip install -r requirements.txt
python3 generate.py --out ../images
```

Options:

```
--author "Frank Herbert"     only quotes by that author
--book "Dune"                only quotes from that book
--genre period               only quotes tagged with that word
--sfw                        skip quotes flagged nsfw
--only 09:59                 render a single minute
--missing ../images          only fill minutes that have no page yet
--max-per-minute 1           at most one page per minute instead of every quote
--size 600x800               panel size; 758x1024 is the reference
--levels 16                  grey levels per page; 16 matches the panel
--extra data/herbert.csv     add another corpus file
--limit 20                   stop after 20 pages
```

`data/litclock_annotated.csv` is the starting library: 3626 quotes covering 1432
of the 1440 minutes. `data/herbert.csv` adds 20 Frank Herbert quotes, which fills
the minutes the first file cannot.

The generator prefers a quote that names a time over one that names a period.

The release holds every quote, 3646 pages. For a lighter set, one page per
minute:

```
python3 generate.py --max-per-minute 1 --out ../images
```

That is 1440 pages and about 47 MB instead of 120 MB.

To add your own quotes, write a file in the same format and pass it with
`--extra`:

```
HH:MM|the phrase to bold|the quote|Book Title|Author|optional tags
```

## How it works

- `/etc/init/kindle_clock.conf` starts the clock when the Kindle boots up and
  restarts it if it dies.
- `clock.sh` waits for the USB partition and the framework, stops the framework
  and X, sets the frontlight, clears the screen, and loops.
- `timelit.sh` runs once a minute. It works out the minute, picks a page, and
  draws it with `eips`.
- `touch.py` maps taps to zones.
- Every fifth page uses a full waveform update, which flashes the panel and
  clears ghosting.
- The timezone is a real tzfile on the USB partition, read through `TZ=`. That is
  why daylight saving works.
- `install.sh` writes `/etc/ntp.conf`, and `clock.sh` runs `ntpd -q` once a day,
  so an offline Kindle corrects its clock.

There is no network dependency and no live text rendering. The Kindle shows a
picture, which is why it runs for years on a 2012 processor.

The clock needs no Python. It rotates through the pages in shell, which saves a
process launch and a few megabytes on a 256 MB device. The touch zones are the
only Python left, and only on models that have a touchscreen.

## Troubleshooting

[docs/troubleshooting.md](docs/troubleshooting.md) covers the failures we have
seen. [docs/testing.md](docs/testing.md) is the checklist for a second device.
[docs/models.md](docs/models.md) says what differs by model.

## Credits

The idea and the original build are **Jaap Meijers' Literary Clock**
([Instructables](https://www.instructables.com/id/Literary-Clock-Made-From-E-reader/)).
The quotes were crowdsourced by **The Guardian** for its literary clock art
project, and the annotated corpus is maintained in
[JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock).

This repository adds the boot takeover, the daylight-saving fix, the ghosting
refresh, the page generator, and the Frank Herbert set. See [NOTICE.md](NOTICE.md).

The code is MIT. The quote corpus is CC BY-NC-SA 2.5, and the quotes themselves
belong to their authors.
