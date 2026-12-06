# Kindle Literary Clock

An old Kindle on a shelf that tells the time with a line from a book. Every
minute it shows a different quote, and the time is always inside the sentence:
*"It was nine twenty-one. With one minute to go, there was no sign of Herbert's
mother."*

This is a complete, from-scratch guide. You do not need to know Linux. You need
an old Kindle, a computer, and about an hour.

![The clock on a shelf](docs/photo.jpg)

![A page](docs/screen.png)

## What you need

- A **jailbroken Kindle**. Built and tested on a Kindle Paperwhite 1 (2012)
  running firmware **5.4.4**. Other Kindle 4/5 models should work; see
  [docs/jailbreak.md](docs/jailbreak.md).
- **SSH access** to the Kindle over Wi-Fi. The jailbreak guide covers it.
- A **computer** with a USB cable, to copy files across.
- The **release zip for your panel**, from the Releases page:
  `kindle-clock-758x1024.zip` for a Paperwhite 1 or 2, or
  `kindle-clock-600x800.zip` for a Kindle Touch or Kindle 4. The installer reads
  the panel and uses the matching set, so you only need the one.

## Install

### 1. Jailbreak and enable SSH

Run the [KindleModding jailbreak wizard](https://kindlemodding.org/jailbreak-wizard.html)
with your serial number and firmware, and follow the page it sends you to. That
table is maintained by the community and changes as Amazon patches things, so it
is a better source than a copy in here.

Then come back: [docs/jailbreak.md](docs/jailbreak.md) covers the part the wizard
does not, which is getting SSH onto the device. When you are done you can run
`ssh root@<kindle-ip>` and get a prompt.

### 2. Copy the files across

Download the zip for your panel and unzip it. You get one folder called
`kindle-clock`.

Plug the Kindle into your computer with the USB cable. It mounts as a drive
called `Kindle`. Copy the whole `kindle-clock` folder onto that drive, next to
the `documents` folder.

You should end up with:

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

From your computer:

```
ssh root@<kindle-ip>
sh /mnt/us/kindle-clock/install.sh
```

It prints what it is doing and backs up anything it replaces. It is safe to run
twice.

### 4. Reboot

```
reboot
```

About a minute after boot the screen clears and the clock takes over. No book
needs to be opened, and the Kindle menu never appears.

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

The frontlight is off between 22:00 and 06:00 by default, so the clock does not
glow in a dark room. The installer asks once whether you want it on overnight;
answer yes and it sets `NIGHTLIGHT=1`. A tap on the top strip still overrides
either way until the next window boundary.

The installer asks for your timezone and offers a menu: United States, Canada,
Europe, Asia, Australia and Pacific, South America, Africa and the Middle East,
UTC, or a zone name you type. 65 zones ship with the release, so the common ones
need no extra files.

To change it later, edit `TZFILE` in `clock.conf` and reboot, or run
`install.sh` again and pick a different zone. For a zone that is not in the
menu, copy the matching file from `/usr/share/zoneinfo` on any Linux machine to
`/mnt/us/timelit/tz/`, keeping the path, and point `TZFILE` at it. The files are
plain data, so they work on any architecture.

## Touch

The touchscreen still works once the framework is stopped, so the clock uses it:

| Where | What it does |
|---|---|
| Top strip, about the top inch | Toggle the frontlight |
| Left third | Previous quote for this minute |
| Right third | Next quote for this minute |
| Middle | Nothing, so a pocket tap is harmless |

A press held longer than a second is ignored, so resting a finger on the screen
does not change anything. The zones live in `clock/touch.py`; the strip height
is `TOP_STRIP` and the thirds are computed from the screen width.

## Getting the Kindle menu back

The clock stops the Kindle's user interface so it cannot draw over the screen.
To get it back:

```
ssh root@<kindle-ip>
start framework
start x
```

To put the clock back, reboot.

## Uninstall

```
ssh root@<kindle-ip>
sh /mnt/us/kindle-clock/uninstall.sh
```

That stops the clock, removes the boot job, and starts the framework again. The
pages and scripts stay in `/mnt/us/timelit`, but nothing starts them at boot any
more. Run `install.sh` again to bring the clock back, or delete
`/mnt/us/timelit` to remove everything.

## Making your own pages

The pages are generated from a quote corpus, so you can change the quotes,
the type, or the whole look. The generator runs on your computer, not on the
Kindle: it needs Python 3 and Pillow.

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

`data/litclock_annotated.csv` is the shared corpus: 3626 quotes covering 1432
of the 1440 minutes. `data/herbert.csv` adds 20 Frank Herbert quotes. Eight of
them fill the minutes the main corpus cannot cover (06:07, 06:18, 08:21, 10:28,
11:46, 12:31, 13:36, 18:44); the other twelve add pages across the day. It is
loaded automatically; `--extra` is for your own files.

The generator prefers a quote that names an actual time over one that names a
period, so a one-page-per-minute build is as precise as the corpus allows. Seven
pages still use a period phrase, all of them Herbert, because no exact-time
quote exists for those minutes.

The release zip holds every quote in the corpus: 3646 pages, so each minute has
its own variety and the touch zones have something to step through. To rebuild
it:

```
python3 generate.py --out ../images
```

For a lighter set, one page per minute:

```
python3 generate.py --max-per-minute 1 --out ../images
```

That is 1440 pages and about 47 MB instead of 120 MB.

So a Frank Herbert clock is one command:

```
python3 generate.py --author "Frank Herbert" --out ../images
```

To add your own, write a file in the same format and pass it with `--extra`:

```
HH:MM|the phrase to bold|the quote|Book Title|Author|optional tags
```

## How it works

- `/etc/init/kindle_clock.conf` is an upstart job. It starts the clock once the
  Kindle userland is up, and restarts it if it ever dies. On 5.4.4 `/etc/init`
  is a symlink to `/etc/upstart`, so the same file works on both layouts.
- `clock.sh` waits for the USB partition and the Kindle framework, stops the
  framework and the X session under it, sets the frontlight, clears the screen,
  and then loops.
- `timelit.sh` runs once a minute: it works out the current minute, picks a page
  for that minute, and draws it with `eips`, the Kindle's framebuffer tool.
- `touch.py` reads the touchscreen and maps taps to zones: top strip for the
  frontlight, left and right thirds to step through the quotes for the minute.
- Every fifth page is drawn with a full waveform update (`eips -f`), which
  flashes the panel and clears the ghosting that e-ink accumulates.
- The timezone comes from a real tzfile on the USB partition, read through
  `TZ=`. That is what makes daylight saving work without touching anything
  twice a year.
- `install.sh` writes `/etc/ntp.conf`, and `clock.sh` runs `ntpd -q` once a day,
  so a Kindle that has been offline for a while corrects its clock.

There is no network dependency and no live text rendering. The Kindle is just
showing a picture, which is why it runs for years on a 2012 processor.

Nothing on the Kindle needs Python. The original project shelled out to Python
2.7 once a minute to pick a quote; this one rotates through the pages in shell,
which saves a process launch and a few megabytes on a 256 MB device. Python 2.7
reached end of life in January 2020, so the generator is Python 3 and runs on
your computer, never on the Kindle.

If the Kindle already runs dos1's `eventHandler`, you can also copy
`clock/clock.sh` to `/mnt/us/scripts/startup/clock.sh`. That path lives on the
USB partition, so it survives a firmware update that wipes the system partition.
A PID file keeps the two copies from fighting. The installer does not do this
for you, because two autostart paths are one more thing to debug.

## Troubleshooting

See [docs/troubleshooting.md](docs/troubleshooting.md). For a second device or a
different model, [docs/testing.md](docs/testing.md) has the checklist.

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
