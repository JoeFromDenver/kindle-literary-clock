# Troubleshooting

## The screen still shows the Kindle menu

The clock stops the Kindle UI about a minute after boot. If the menu is
still there after two minutes, our boot job didn't run.

```
ssh root@<kindle-ip>
initctl status kindle_clock
```

- `start/running` means the job is up. Check that the interface is stopped:
  `initctl status framework` should say `stop/waiting`.
- `stop/waiting` means the job is not running. Look at the log:
  `tail -50 /var/log/messages | grep -i clock`.

The usual causes:

- `/etc/init/kindle_clock.conf` is missing. Run `install.sh` again.
- `/mnt/us/timelit/clock.sh` is missing or not executable. `chmod 777` it.
- The Kindle booted before the USB partition mounted. The script waits 60
  seconds for it, and a slow card can lose that race. Reboot.

## The clock runs but the time is wrong

```
ssh root@<kindle-ip>
date
```

If that is not your local time, the timezone file is wrong. Check `TZFILE` in
`/mnt/us/timelit/clock.conf`, then confirm the file exists:

```
ls -l /mnt/us/timelit/tz/
TZ=/mnt/us/timelit/tz/America/Denver date
```

Without Wi-Fi the clock drifts. It syncs from Amazon when it's online.

## The clock is stuck on one page

Every minute should have at least one page. Count them:

```
find /mnt/us/timelit/images/metadata -type f -name '*.png' | wc -l
```

You want at least 1440. The pages are in hour subdirectories, so `ls` alone
counts 24. When a minute has no page, `timelit.sh` leaves the previous one on
screen. The full story is in `docs/fat32-page-limit.md`.

## Ghosting builds up

The clock forces a full refresh every fifth page. If you still see ghosts, lower
`REFRESH_EVERY` in `clock.conf` to `3` or `2`. Every refresh flashes the screen,
which is normal for e-ink.

## The frontlight is wrong

```
lipc-get-prop com.lab126.powerd flIntensity
lipc-set-prop com.lab126.powerd flIntensity 8
```

The range is 0 to 24. The clock sets it from `clock.conf` on the charger and on
battery, and checks once a minute, so pulling the cable changes it within a
minute.

## SSH stopped working

The clock stops the Kindle UI, not the network. Wi-Fi and sshd are separate
services and stay up.

If SSH is dead, the Kindle is probably asleep or off the network. Press the power
button, wait, and try again. The device does not answer ping, so test port 22
instead:

```
nc -z <kindle-ip> 22
```

## It sits on the splash and SSH is dead

The screen shows the splash with **USB PARTITION MISSING** across the top, the
Kindle is on Wi-Fi, and port 22 is closed. The user partition did not mount, so
there is nothing to run: the framework has no library, `usbnet` has no `auto`
file, and the clock job has no script.

The usual cause is a power cut while the clock was writing, which leaves the FAT
dirty. The boot guard tries a plain mount and keeps retrying, so plug the Kindle
into a computer and let it mount, then restart it. If it still will not mount,
the partition needs a filesystem check, which means the device's USB recovery
mode rather than anything over the network.

The clock unmounts the user partition before it powers off, so this should not
happen from the power-off gesture. If it does, `/var/local/timelit-poweroff.log`
says whether the unmount succeeded.

## I want the Kindle back

```
ssh root@<kindle-ip>
start framework
start x
```

To stop the clock for good, run `uninstall.sh`, or do it by hand:

```
rm -f /etc/init/kindle_clock.conf /etc/upstart/kindle_clock.conf
rm -f /mnt/us/scripts/startup/clock.sh
reboot
```

## Battery

On battery the clock keeps the screen awake and redraws once a minute, and that
is what costs. Measured on a Kindle Touch over 25 hours: 3.2% an hour, about 29
hours from full. The middle of the discharge is steeper than the ends, so do not
read the first few hours as the average.

**Leave it plugged in full-time.** The battery is a backup for a power cut, not
a way to run the clock: one that dies after a day shows the wrong minute until
someone notices, and the last page stays on the panel. Set
`FL_INTENSITY_BATTERY=0` so the light is off if the cable is pulled, and
`FL_INTENSITY` to whatever you want while it is on the charger.

The clock writes the level and the charging flag to
`/mnt/us/timelit/battery.log` every five minutes, so the real curve for your
device is there after a day.

At `LOW_BATT` (2%) the clock stops showing quotes and puts the splash up with a
BATTERY LOW band, so the last thing on the panel is a warning rather than a
random quote. It resumes by itself when the charger is connected.

## Time

The clock keeps time from the Kindle's own clock and confirms it with `ntpd`
once a day, which needs Wi-Fi. If it has not had a successful sync for
`STALE_DAYS` (7 days), it stops showing quotes and puts the splash up with a
TIME NOT CONFIRMED band, because a clock that is quietly wrong is worse than one
that admits it.

- **It clears itself** on the next successful sync. While stale, the clock
  retries every 15 minutes instead of once a day, so it recovers within a
  quarter of an hour of the network coming back.
- **A dead RTC counts as stale.** A Kindle that sat with a flat battery can boot
  with a 1970 clock. The year check catches that even though the age of the last
  sync looks fine.
- **To clear it by hand**, set the time and record the confirmation:

  ```
  date -s "2026-12-18 21:00:00"
  date +%s > /mnt/us/timelit/lastsync
  ```

  The clock picks it up on the next tick.
- **`lastsync` is the last success, `lastsync.try` the last attempt.** Writing
  the attempt instead of the success is what makes a device that never reached a
  server look confirmed, which is the failure the notice exists to catch.
