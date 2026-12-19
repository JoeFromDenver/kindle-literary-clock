# Testing on another Kindle

A checklist for bringing the clock up on a device we have not tried. Written
while testing on a Paperwhite 1 and a Kindle Touch.

## Before you start

Write these down. They decide whether the pages fit and which jailbreak applies:

| What | Where | Why |
|---|---|---|
| Model | Settings > Device Info, or the back of the case | Kindle 4 and Touch are 600x800, Paperwhite is 758x1024 |
| Firmware | Settings > Device Info | The jailbreak and the upstart path differ by version |
| Screen size | `eips -i` once you have SSH, look at `xres` and `yres` | The generator needs it |
| Jailbroken? | KUAL in the library, or the wizard's answer | If not, start at `docs/jailbreak.md` |
| SSH? | `ssh root@<ip>` | If not, install USBNetwork |

## Pages for the screen

The release ships a set for 758x1024 and one for 600x800, and the installer picks
the right one. For a screen with no set, generate it:

```
cd generator
python3 generate.py --size 1072x1448 --out ../images/1072x1448
```

Everything scales from the 758x1024 reference: margins, body size, leading,
attribution, and the touch strip height.

## Install

1. Copy the `kindle-clock` folder to the Kindle drive.
2. `ssh root@<ip>`
3. `sh /mnt/us/kindle-clock/install.sh`
4. `reboot`

## Check, in this order

1. **Boot.** About a minute after boot the screen clears and a quote appears. No
   Kindle menu and no splash screen.
2. **Time.** The quote's time matches the wall clock, in the configured zone.
   `date` over SSH should agree.
3. **Minute tick.** Wait two minutes. The page changes each minute.
4. **Ghosting.** Watch five pages. Every fifth should flash the whole screen.
5. **Frontlight.** On the charger it is lit. Pull the cable and within a minute
   it goes dark. Tap the top strip to toggle it by hand.
6. **Touch.** Tap left, right, and top. Left and right step through the quotes
   for the current minute, and top toggles the light. A tap must never open the
   status page: tap twice, a second apart, and the clock should stay on the
   quotes. Hold for three seconds and the status page opens; tap it to come
   back.
7. **Notices.** With the cable out, set `LOW_BATT=100` in `clock.conf` and
   restart the clock. Within a minute the splash should come up with a BATTERY
   LOW band, and plugging the cable in should return it to the quotes by itself.
   Set `LOW_BATT` back to 2.
   Then `echo 1 > /mnt/us/timelit/lastsync` and wait a minute: the splash should
   come up with TIME NOT CONFIRMED. `date +%s > /mnt/us/timelit/lastsync` clears
   it on the next tick.
   `scripts/test-notice.sh` does all four transitions with a stubbed power
   daemon and captures the panel at each one, if you would rather not drain a
   battery to see them.
8. **Power off.** Hold for three seconds, then hold again for two seconds and let
   go. The panel should flash at two seconds, then the splash should come up with
   a POWERED OFF band and the device should switch off with it on the panel.
   Press the power button to start it again: the boot screen should say STARTING
   and the clock should be back about two minutes later.
   `scripts/test-touch.sh` runs the gesture with `POWEROFF_DRY=1`, which draws
   the notice and stops the clock without switching the device off.
9. **Reboot again.** Everything above should come back on its own.
10. **Uninstall.** `sh /mnt/us/kindle-clock/uninstall.sh` should bring the Kindle
   menu back. Reinstall afterwards.

## What to send back

- Model, firmware, and the output of `eips -i`.
- Anything that did not match the list above, with the screen state at the time.
- `cat /var/log/messages | grep -i clock` if the clock did not start.

## Known differences by model

- **Kindle 4** has no touchscreen. The touch zones do nothing. `touch.sh` fails
  to open the input node and exits, which is harmless. The clock still runs.
- **Kindle Touch and Paperwhite 1** are 5.x and use `/etc/init`, a symlink to
  `/etc/upstart` on 5.4.4. The installer handles both.
- **Paperwhite 2 and later** are 5.6+, where `/etc/init` is gone and only
  `/etc/upstart` exists. The installer checks.
- **Kindle 4** runs 4.1.x, which has no upstart job directory in the same place.
  It may need the eventHandler path instead of the upstart job. Test it and
  record what works.
