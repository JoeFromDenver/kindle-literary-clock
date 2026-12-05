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

- A **jailbroken Kindle**. Tested on a Kindle Paperwhite 1 (2012) running
  firmware 5.4.4. Other Kindle 4/5 models should work; see
  [docs/jailbreak.md](docs/jailbreak.md).
- **SSH access** to the Kindle over Wi-Fi. The jailbreak guide covers it.
- A **computer** with a USB cable, to copy files across.
- The **pages**: 1440 images, one per minute of the day. Download
  `kindle-clock-images.zip` from the Releases page and unzip it. It is about
  62 MB.

## Install

### 1. Jailbreak and enable SSH

Follow [docs/jailbreak.md](docs/jailbreak.md). When you are done you can run
`ssh root@<kindle-ip>` from a terminal and get a prompt. The default root
password on a jailbroken Kindle is `mario`.

### 2. Copy the files across

Plug the Kindle into your computer with the USB cable. It mounts as a drive
called `Kindle`. Copy the whole `kindle-clock` folder from this repository onto
that drive, next to the `documents` folder. Then copy the `images` folder from
the zip into `kindle-clock/images`.

You should end up with:

```
Kindle/
  kindle-clock/
    install.sh
    clock/
    images/          <- 1440 .png files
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
| `REFRESH_EVERY` | `5` | Full e-ink refresh every N pages, which clears ghosting. |
| `TZFILE` | `America/Denver` | Which timezone file to use. |

For another timezone, copy the matching file from `/usr/share/zoneinfo` on any
Linux machine to `/mnt/us/timelit/tz/`, and point `TZFILE` at it. The file is
plain data, so it works on any architecture.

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
pages and scripts stay in `/mnt/us/timelit`; delete that folder to remove
everything.

## Making your own pages

The pages are generated from a quote corpus, so you can change the quotes,
the type, or the whole look.

```
cd generator
pip install pillow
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
--max-per-minute 1           one page per minute instead of every quote
--extra data/herbert.csv     add another corpus file
```

`data/litclock_annotated.csv` is the shared corpus, 3600 quotes covering 1432
of the 1440 minutes. `data/herbert.csv` fills the last eight with Frank Herbert,
and adds a handful more across the day. It is loaded automatically.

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
  Kindle userland is up, and restarts it if it ever dies.
- `clock.sh` waits for the USB partition and the Kindle framework, stops the
  framework and the X session under it, sets the frontlight, clears the screen,
  and then loops.
- `timelit.sh` runs once a minute: it works out the current minute, picks a page
  for that minute, and draws it with `eips`, the Kindle's framebuffer tool.
- Every fifth page is drawn with a full waveform update (`eips -f`), which
  flashes the panel and clears the ghosting that e-ink accumulates.

There is no network dependency and no live text rendering. The Kindle is just
showing a picture, which is why it runs for years on a 2012 processor.

## Troubleshooting

See [docs/troubleshooting.md](docs/troubleshooting.md).

## Credits

The idea and the original build are **Jaap Meijers' Literary Clock**
([Instructables](https://www.instructables.com/id/Literary-Clock-Made-From-E-reader/)).
The quotes were crowdsourced by **The Guardian** for its literary clock art
project, and the annotated corpus is maintained in
[JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock).

This repository adds the boot takeover, the daylight-saving fix, the ghosting
refresh, the page generator, and the Frank Herbert set. See [NOTICE.md](NOTICE.md).

Code is MIT. Quotes belong to their authors.
