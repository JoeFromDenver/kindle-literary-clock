# Troubleshooting

## The screen still shows the Kindle menu

The clock stops the Kindle's interface about a minute after boot. If the menu is
still there after two minutes, the boot job did not run.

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

With no Wi-Fi the clock drifts. It syncs from Amazon when it is online.

## The clock is stuck on one page

Every minute should have at least one page. Count them:

```
ls /mnt/us/timelit/images/metadata/ | wc -l
```

You want at least 1440. When a minute has no page, `timelit.sh` leaves the
previous one on screen.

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

The clock stops the Kindle's interface, not the network. Wi-Fi and sshd are
separate services and stay up.

If SSH is dead, the Kindle is probably asleep or off the network. Press the power
button, wait, and try again. The device does not answer ping, so test port 22
instead:

```
nc -z <kindle-ip> 22
```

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

On battery the clock keeps the screen awake and redraws once a minute. A
Paperwhite lasts a few days like that, not weeks. Leave it on the charger if it
lives on a shelf, and set `FL_INTENSITY_BATTERY=0` so the light is off when the
cable is pulled.
