# Jailbreaking the Kindle and turning on SSH

This is the only part of the project that is not reversible with a file copy.
Read it once before you start.

## Start with the wizard, not with this page

Which jailbreak works depends on the model and the firmware, and it changes as
Amazon patches things. Rather than keep a copy of that table here and watch it
rot, use the one the community maintains:

**<https://kindlemodding.org/jailbreak-wizard.html>**

Enter the first eight characters of your serial number and your firmware
version. It names the jailbreak for your device and links its own page. Follow
that page exactly, then come back here when you have a shell.

One thing the wizard's page does not always say: restart the Kindle after the
jailbreak, before you copy anything else. The developer key only becomes active
on the next boot. Copy a package before that restart and the updater swallows it
and leaves **Update Your Kindle** greyed out.

You need two things from the device first:

| What | Where |
|---|---|
| Serial number | Printed on the back of the case, and in **Settings > Device Info** |
| Firmware version | **Settings > Device Info**, or the bottom of the Settings page |

The menu path differs by model, and on some Kindles there is no **Device Info**
entry at all:

| Model | Where to look |
|---|---|
| Kindle 4 | **Menu > Settings**, then the second page |
| Kindle Touch | **Settings > Device Settings**, then the menu button in the top right, then **Device Info** |
| Paperwhite | **Menu > Settings > Menu > Device Info** |
| Kindle 3 | **Menu > Settings**, then the second page |

The **model number** is printed in faint grey on the back, near the bottom:
D01200 is a Kindle Touch, D01100 a Kindle 4, EY21 a Paperwhite 1.

## Then get SSH onto it

The jailbreak alone does not give you a shell. You need **USBNetwork**, which is
NiLuJe's package:

[kindle-usbnet-0.22.N-r19297.tar.xz](https://storage.gra.cloud.ovh.net/v1/AUTH_2ac4bfee353948ec8ea7fd1710574097/mr-public/Touch/kindle-usbnet-0.22.N-r19297.tar.xz)

It is a `.tar.xz`: on macOS `tar -xf file.tar.xz` works, on Windows 7-Zip opens
it. Inside is `Update_usbnet_0.22.N_install_touch_pw.bin` for a Touch or
Paperwhite, and a `pw2_and_up` variant for newer devices.

### On a Paperwhite, the Settings menu works

1. Delete everything the jailbreak left on the root. The updater ignores
   everything when more than one `.bin` is sitting there.
2. Copy the `.bin` to the root, next to `documents`. The file itself, not the
   folder it came in.
3. Eject, unplug, then **Menu > Settings > Menu > Update Your Kindle**.
4. Edit `/mnt/us/usbnet/etc/config` on the drive and set `USE_WIFI="true"`,
   `USE_WIFI_SSHD_ONLY="true"`, `USE_OPENSSH="true"`.
5. Reboot.

### On a Kindle Touch, the menu refuses it

On 5.3.7.3 the updater rejects the USBNetwork package even though the package
lists the device, and KUAL no longer launches on that firmware. The route that
works is a **scriptlet**: any `.sh` file in `documents` is indexed as a book and
runs as root when you tap it.

1. Jailbreak, then install the universal hotfix and run its booklet.
2. Put a scriptlet in `documents` that untars the USBNetwork payload into
   `/mnt/us/usbnet`, copies `usbnet.conf` and `usbnet-preinit.conf` into
   `/etc/upstart`, and symlinks `/usr/sbin/sshd` to
   `/mnt/us/usbnet/sbin/sshd`. The symlink has to be made with `mntroot rw`
   first, or it fails silently on the read-only root.
3. Rename `/mnt/us/usbnet/DISABLED_auto` to `auto`. The upstart job only starts
   the daemon when that file exists, and logs `usbnet is disabled` without it.
4. Reboot.

`docs/models.md` has the full sequence.

## Find the Kindle on your network

Look in your router's client list for a device called `Kindle`, or run:

```
ping kindle.local
```

Then:

```
ssh root@<kindle-ip>
```

If SSH refuses the connection, the config edit did not take, or sshd has not
started. Reboot and try again.

## The root password

There is no single default. It depends on the model and the firmware:

- **Kindle 4 on firmware 4.0.1:** `mario`.
- **Kindle 4 on 4.1.1 and later, and most Kindle 5 devices:** derived from the
  serial number. Enter the serial at <https://www.sven.de/kindle/> and it prints
  the password.
- **Kindle Touch on 5.3.7.3:** neither of the above worked. Install a key
  instead, which is better anyway.

## Keys instead of a password

```
ssh-copy-id -f -i ~/.ssh/id_ed25519.pub root@<kindle-ip>
```

The key file is `/mnt/us/usbnet/etc/authorized_keys`, on the USB partition, so it
survives a reboot. The stock `~/.ssh` path does not: root's home is `/tmp/root`,
which is memory.

If you cannot log in at all, a scriptlet can append the key for you. That is how
the Touch was done.

## Undo

The jailbreak itself is not removable without a factory reset. Everything this
project installs is removable:

```
rm -f /etc/init/kindle_clock.conf /etc/upstart/kindle_clock.conf
rm -f /mnt/us/scripts/startup/clock.sh
rm -rf /mnt/us/timelit
reboot
```

The Kindle comes back to its normal self.

## Credits

The jailbreak is NiLuJe's, built on yifanlu's payload and yossarian17's delivery
method. USBNetwork is NiLuJe's too. The wizard and the hotfix are maintained by
[KindleModding](https://kindlemodding.org/).
