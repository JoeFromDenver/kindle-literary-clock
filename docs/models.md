# Models

The pages are drawn at the panel's native size, so the set has to match the
screen. The installer reads the framebuffer (`eips -i`) and picks
`images/<width>x<height>/` from the release, so you do not have to know your
panel size or choose anything.

| Model | Model no. | Panel | Firmware | Status |
|---|---|---|---|---|
| Kindle Paperwhite 1 (2012) | EY21 | 758x1024 | 5.4.4 | **tested**, the reference build |
| Kindle Touch (2011) | D01200 | 600x800 | 5.3.7.3 | **tested** |
| Kindle 4 (2011) | D01100 | 600x800 | 4.1.x | untested |
| Kindle Paperwhite 2 (2013) | DP75SDI | 758x1024 | 5.6.x | untested |
| Kindle Paperwhite 3 and later | — | 1072x1448 | 5.7+ | untested, needs a new set |

The model number is printed in faint grey on the back of the case, near the
bottom. It is the reliable way to identify an old Kindle when the Settings menu
does not say.

"Tested" means someone ran the install on that device and watched it work for a
day, not that it ought to work.

## What differs by model

**Kindle Touch.** No frontlight, so `flIntensity` does not exist and the
brightness settings do nothing. No Python either, so `touch.py` cannot run and
the touch zones are Paperwhite-only. The clock itself works the same.

**Getting SSH onto a Touch is harder than on a Paperwhite.** The Settings menu
refuses the USBNetwork package on 5.3.7.3 even though the package lists the
device, so it has to be installed by hand. The route that worked:

1. Jailbreak, then the universal hotfix, then run the hotfix booklet.
2. KUAL is obsolete and will not launch on this firmware. Use a **scriptlet**
   instead: any `.sh` in `documents` is indexed as a book and runs as root when
   tapped.
3. A scriptlet that untars the USBNetwork payload into `/mnt/us/usbnet`, copies
   the two upstart jobs into `/etc/upstart`, and creates the `/usr/sbin/sshd`
   symlink gets SSH up without the updater at all.
4. The job only starts the daemon when `/mnt/us/usbnet/auto` exists. The package
   ships it as `DISABLED_auto`; rename it.
5. The root password is not `mario` and is not derivable from the serial on this
   firmware. Install a key into `/mnt/us/usbnet/etc/authorized_keys` instead.

## If your panel has no set in the zip

The installer says so and stops before it copies anything:

```
!! no pages for 600x800 in .../images
```

Generate the set on your computer, then copy it into the zip folder:

```
cd generator
python3 generate.py --size 600x800 --out ../images/600x800
```

Re-run `install.sh`. It will find `images/600x800/` and use it.

## Adding a model to this table

Run the install, then send the model, the firmware, and the output of `eips -i`.
If the panel is new, generate its set and add it to the release so the next
person does not have to.
