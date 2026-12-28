# Literary Clock

Put an old Kindle to use as a clock on your desk or a shelf. It tells the time
with a line from a book.

> "...which was where he particularly wanted it to be heard. 'At the third
> stroke it will be one... thirty... four... precisely.'"
>
> So Long, and Thanks for All the Fish, Douglas Adams

In addition to the Kindle you'll need a computer, a USB cable, and about an
hour.

![The clock on a shelf](docs/photo.jpg)

![The clock at 01:34](docs/screen.png)

## What you need

- An old Kindle. Tested on a Paperwhite 1 and a Kindle Touch.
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

Follow the instructions the wizard provides, because it stays up to date as
Amazon patches things.

Then come back here to our jailbreak guide, which covers getting SSH onto your
device. When you are done, `ssh root@<kindle-ip>` will let you control your
Kindle directly over WiFi.

### 2. Copy the files across

Unzip the release you downloaded earlier. You get one folder called `kindle-clock`.

Plug the Kindle in. It mounts as a drive called `Kindle`. Copy the `kindle-clock`
folder onto that drive, next to `documents`.

```
Kindle/
  kindle-clock/
    install.sh
    clock/
    images/
      758x1024/
        00/ 01/ ... 23/   <- 29,776 .png files, split by hour
        splash.png  status.png  lowbatt.png  staletime.png
```

The pages are split into hour directories because a FAT32 directory holds at
most 21,844 of these names. `install.sh` puts them in the same layout on the
Kindle.

Eject the Kindle.

### 3. Run the installer

```
ssh root@<kindle-ip>
sh /mnt/us/kindle-clock/install.sh
```

It'll ask you two questions: your timezone, and whether you want the frontlight
on overnight. You can always run this again later.

### 4. Reboot

```
reboot
```

About two minutes after your Kindle reboots the clock will take over. The boot
screen says STARTING while it does, and the Kindle's own interface shouldn't
appear.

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
| `SPLASH` | `/mnt/us/timelit/splash.png` | Image drawn while a page renders and on the way back from Kindle mode. Point it at any PNG that matches the panel, or at `/dev/null` to skip it. |
| `LOW_BATT` | `2` | Battery level, in percent, at which the clock shows the splash with a BATTERY LOW band. `0` disables it. |
| `STALE_DAYS` | `7` | Days without a confirmed time before the clock shows the splash with a TIME NOT CONFIRMED band. `0` disables it. |

The frontlight is off between 22:00 and 06:00, so the clock does not glow in a
dark room. A tap on the top strip overrides that until the next window.

The splash is the easiest thing to personalise. `generator/make_splash.py`
renders one at the right size, and the section on [the splash](#the-splash) below
has the flags. Copy the result to `/mnt/us/timelit/splash.png`, or anywhere else
and point `SPLASH` at it. The size has to match the panel, because `eips` draws
it at the top left with no scaling.

The installer also asks for your timezone: a menu of regions and cities, 65 zones
in total. To change it later, edit `TZFILE` and reboot, or run `install.sh` again.
For a zone that is not in the menu, copy the file from `/usr/share/zoneinfo` on
any Linux machine to `/mnt/us/timelit/tz/`, keeping the path, and point `TZFILE`
at it.

## Touch

If your Kindle has a touchscreen, there are a few controls.

| Gesture | What it does |
|---|---|
| Hold 3 s anywhere | Status page: Wi-Fi, signal, address, battery, uptime |
| Tap the minus or plus button on the status page | Frontlight down or up, redrawn in place |
| Tap anywhere else on the status page | Back to the clock |
| Hold 2 s on the status page, then let go | Power the device off |
| Hold 6 s anywhere | Hand the screen to the Kindle menu |
| Tap the top strip | Frontlight on or off (Paperwhite only) |
| Tap the left third | Previous quote for this minute |
| Tap the right third | Next quote for this minute |

The status page opens while your finger is still down, so the screen changing is
the signal to let go. A tap on it returns to the clock, and the page appearing is
the feedback, so there is no flash to wait for.

The status page's hold flashes the panel at two seconds, so the hold has
feedback, and letting go then powers the device off. Holding on to six seconds
hands the screen to the Kindle menu instead. The controls are printed on the
status page as a legend, so nothing has to be remembered.

The reader is `clock/touch.sh`. It handles every model we have tested, and
[docs/touch.md](docs/touch.md) explains what differs between them and how to add
a new one.

## Making it yours

The splash ships generic: `LITERARY CLOCK`, one line, no names. Everything on it
is an argument, so a gift can carry a quote, a name or two and a footer without
any of that going into the repository. [docs/splash.md](docs/splash.md) has the
two commands, the knobs and where the image has to land on the device.

## Turning it off

Hold for three seconds to open the status page, then hold again for two seconds
and let go. The splash comes up with a POWERED OFF band and the device switches
off, leaving that on the panel. Plug it in and press the power button to start it
again.

## Getting the Kindle menu back

Hold for six seconds, from the clock or from the status page. The clock stops,
the Kindle menu starts, and you can change Wi-Fi or read a book.

To come back, tap **Lit Clock**: in the library on a Kindle Touch, or in KUAL on
a Paperwhite 1. The clock returns with the splash, and the menu stops.

If you would rather do it over SSH:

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

That stops the clock, removes our boot changes, and starts the Kindle UI. Quote pages
stay in `/mnt/us/timelit`. Delete that folder to remove everything.

## Making your own pages

Quote pages come from a shared library and our own additions. You can change the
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
--size 600x800               screen size; 758x1024 is the reference
--levels 16                  grey levels per page; 16 matches the screen
--extra data/herbert.csv     add another quote file
--limit 20                   stop after 20 pages
```

`data/litclock_annotated.csv` is the starting library: 29,983 quotes covering all
1440 minutes of the day, consolidated from eight community collections and
deduplicated. `data/herbert.csv` adds 20 Frank Herbert quotes, because I'm a
lifelong fan. `data/princess_bride.csv` adds 16 from *The Princess Bride*.

The generator prefers a quote that names a time over one that names a period.

The full library is 29,983 pages, or 29,776 with `--sfw` to skip the 227 rows
flagged nsfw. For a lighter set, you can limit yourself to one page per minute:

```
python3 generate.py --max-per-minute 1 --out ../images
```

1440 pages is about 33 MB instead of about 690 MB for the full library.

To add your own quotes, write a file in the same format and pass it with
`--extra`:

```
HH:MM|the phrase to bold|the quote|Book Title|Author|optional tags
```

## The splash

The clock draws a splash while a page renders and on the way back from the Kindle
menu. It is a PNG the size of your panel, and `SPLASH` in `clock.conf` points at
it.

`generator/make_splash.py` renders one:

```
python3 make_splash.py 758 1024 splash.png
python3 make_splash.py 600 800  splash.png --ornament clock
```

The text is all arguments, so a personal one never has to live in the repo:

```
python3 make_splash.py 758 1024 mine.png \
    --line "Mischief managed." \
    --names "JOE & RICHELLE" \
    --footer "I solemnly swear that I am up to no good." \
    --ornament hallows
```

Ornaments are `none`, `clock` and `hallows`. Copy the result to
`/mnt/us/timelit/splash.png`, or anywhere else and point `SPLASH` at it. The size
has to match the panel, because `eips` draws it at the top left with no scaling.

The installer also copies the splash over the sleep and shutdown screens, so a
Kindle that runs out of battery shows it instead of the last clock page. That is
three surfaces: the low-level critical battery screen, the blanket shutdown
images (critbatt, reboot, shipping, cust_service) and the blanket screensaver.
Re-run `install.sh` after changing the splash to update them.

The installer keeps a personal splash. If `/mnt/us/timelit/splash.png` differs
from the stock one in the image set, it says so and leaves it alone, and the
starting page with it, so an upgrade never puts the stock text back over a named
clock. Delete the device's `splash.png` and `starting-page.png` before running
the installer to take the stock pair back.

## Where the quotes come from

The library began as the Guardian's crowdsourced list and has been growing since.
Plot how many quotes exist for each minute of the day and a pattern appears:

![How many quotes exist for each minute](docs/coverage.png)

The dark stripes are :00, :15, :30 and :45. Writers name quarter hours far more
often than odd minutes, so midnight is easy to fill and 11:47 is hard.

## How it works

- `/etc/init/kindle_clock.conf` starts the clock when the Kindle boots up and
  restarts it if it dies.
- `clock.sh` waits for the USB partition and the Kindle UI, stops it, sets the
  frontlight, clears the screen, and loops.
- `timelit.sh` runs once a minute. It works out the minute, picks a page, and
  draws it with `eips`.
- `touch.sh` reads the touchscreen. A tap steps the quote, a hold opens the
  status page.
- Closing the cover, or letting the screen time out, hands the panel back to
  `powerd`: the clock draws the splash, stops drawing, and the device sleeps.
  Opening the cover draws the splash again, holds it a few seconds, and then
  draws the current minute, so a wake never shows the minute from before the
  sleep.
- A new minute is drawn with a full screen update, which flashes to clear
  ghosting. Stepping through the quotes for the same minute uses a partial
  update, so it does not flash.
- Timezones are on the USB partition, read through `TZ=`, which lets the clock
  adjust to daylight saving on its own.
- `install.sh` writes `/etc/ntp.conf`, and `clock.sh` runs `ntpd -q` once a day,
  so a Kindle that has been offline is corrected as soon as it is back on Wi-Fi.

Displaying each quote as an image uses very little power and doesn't require
Internet access. What costs is waking up to draw the next minute, and the
frontlight. Measured on a Kindle Touch with the panel held awake: 3.2% an hour,
so about 29 hours from full. With the cover closed between glances the device
sleeps and draws nothing, which is much cheaper, but nobody has run that down
over a full charge yet.

**Leave it plugged in full-time.** Treat the battery as a backup for a power cut
rather than a way to run the clock: one that dies after a day shows the wrong
minute until someone notices. The charger also keeps the frontlight at
`FL_INTENSITY`, which is what that setting is for.

## When it cannot run

Three conditions take the clock off the quotes and put the splash up with a band
across the top, because a clock that is dying, wrong or not running at all is
worse than one that says so:

| Band | When | Clears |
|---|---|---|
| BATTERY LOW | the battery is at `LOW_BATT` and the cable is out | when the charger is connected |
| TIME NOT CONFIRMED | no successful time sync for `STALE_DAYS`, or the clock booted with no time at all | on the next successful sync |
| USB PARTITION MISSING | `/mnt/us` did not mount at boot, so there is nothing to run | when the partition mounts |

The first two are drawn over the splash, so the screen still looks like the clock
rather than a system dialog, and both clear on their own: the clock checks once a
minute, so plugging the cable in is the whole fix for the first one.

The third is drawn by the boot guard, which runs from the system partition
because everything else lives on the partition that failed. It waits for the
mount, tries a plain vfat mount itself if the framework's `fsp` did not manage
one, and keeps retrying, so a partition that comes back starts the clock without
a reboot. The reason is logged to `/var/local/timelit-boot.log`.

The time is confirmed by `ntpd`, which needs Wi-Fi. While the time is stale the
clock retries every 15 minutes instead of once a day, so it recovers within a
quarter of an hour of the network coming back. `/mnt/us/timelit/lastsync` holds
the epoch of the last success, and `lastsync.try` the last attempt.

While a notice is up the touch reader ignores taps, so a stray finger cannot
draw a quote over it.

The bands are rendered per panel by `generator/make_notice.py` and shipped in
`images/<panel>/`, the same way as the splash and the status page.

## Troubleshooting

[docs/troubleshooting.md](docs/troubleshooting.md) covers the failures we have
seen. [docs/testing.md](docs/testing.md) is the checklist for a new device.
[docs/models.md](docs/models.md) says what differs by model.

## Credits

The idea and the original build are **Jaap Meijers' Literary Clock**
([Instructables](https://www.instructables.com/id/Literary-Clock-Made-From-E-reader/)).
The quotes were crowdsourced by **The Guardian** for its literary clock art
project, and the annotated corpus is maintained in
[JohsEnevoldsen/literature-clock](https://github.com/JohsEnevoldsen/literature-clock).

This repository adds the boot takeover, daylight-saving fix, ghosting refresh,
page generator, and more quotes like the Frank Herbert set. See
[NOTICE.md](NOTICE.md).

The code is MIT. The quote library is CC BY-NC-SA 2.5, and the quotes themselves
belong to their authors.
