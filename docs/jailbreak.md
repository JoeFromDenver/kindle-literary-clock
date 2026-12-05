# Jailbreaking the Kindle and turning on SSH

This is the only part of the project that is not reversible with a file copy.
Read it once before you start.

## Check your firmware

The menu path differs by model, and on some Kindles there is no **Device Info**
entry at all:

| Model | Where to look |
|---|---|
| Kindle 4 | **Menu > Settings**, then the second page. The version is at the bottom. |
| Kindle Touch, Paperwhite | **Menu > Settings > Menu > Device Info** |
| Kindle 3 | **Menu > Settings**, then the second page |
| Anything else | The version is usually on the Settings page itself, under **Version** |

The **serial number** is printed on the back of the case, on a small label, and
on the box. You need it for the root password later, not for the jailbreak.

Write both down. This project was built and tested on **5.4.4** (Kindle
Paperwhite 1, 2012).

If neither the version nor the serial is where this table says, take a photo of
the Settings screen and the back label and open an issue. That is how this table
gets better.

## 1. Jailbreak

The jailbreak for Kindle 5.x is maintained on MobileRead. The thread for your
firmware version has the exact file names and any model-specific notes:

- <https://www.mobileread.com/forums/forumdisplay.php?f=150> — the Kindle
  developers' corner
- <https://wiki.mobileread.com/wiki/Kindle_Touch_Hacking> — the wiki index

The shape of it, for 5.x:

1. Download the jailbreak package for your firmware.
2. Plug the Kindle in over USB. Copy the `.bin` file to the **root** of the
   Kindle drive, next to `documents`.
3. Eject, unplug.
4. On the Kindle: **Menu > Settings > Menu > Update Your Kindle**.
5. It reboots. When it comes back, the jailbreak is installed.

If **Update Your Kindle** is greyed out, the file is in the wrong place or is
for a different firmware. Do not force it.

## 2. KUAL and MRPI

KUAL is the launcher you will use to turn SSH on. MRPI installs packages.

1. Download **KUAL** and **MRPI** from their MobileRead threads.
2. Copy the `extensions` folder from each package to the root of the Kindle
   drive, merging with the existing `extensions` folder.
3. Eject, unplug, and open KUAL from the Kindle's library.

## 3. USBNetwork, for SSH over Wi-Fi

The USBNetwork hack by NiLuJe provides the sshd that this project uses. It is
the reason the key file lives at `/mnt/us/usbnet/etc/authorized_keys`.

1. Download the USBNetwork package for your model from MobileRead.
2. Install it with MRPI (copy the `.bin` to the root, then **Update Your
   Kindle**), or by hand if the package says so.
3. Open **KUAL > USBNetwork > Toggle USBNetwork** and set it to **Wi-Fi**.

### The root password

There is no single default. It depends on the model and the firmware:

- **Kindle 4 on firmware 4.0.1:** `mario`.
- **Kindle 4 on 4.1.1 and later, and most Kindle 5 devices:** derived from the
  serial number. Find the serial in **Settings > Device Info**, enter it at
  <https://www.sven.de/kindle/>, and it prints the password.
- **Some jailbreaks** leave the main partition's password alone, and USBNetwork
  accepts any password or keys only. If a password is refused, try an empty one.

If none of that works, set one yourself over USB networking. Plug the Kindle in,
switch USBNetwork to **USB**, then:

```
ssh root@192.168.15.244
mntroot rw
passwd
mntroot ro
```

Change it to something you will remember. The clock does not care what it is.

## 4. Find the Kindle on your network

Look in your router's client list for a device called `Kindle`, or run:

```
ping kindle.local
```

Then:

```
ssh root@<kindle-ip>
```

If SSH refuses the connection, the USBNetwork toggle is off, or sshd has not
started. Reboot and try again.

## 5. Optional: keys instead of a password

```
ssh-copy-id -f -i ~/.ssh/id_ed25519.pub root@<kindle-ip>
```

On this device the key file is `/mnt/us/usbnet/etc/authorized_keys`, which is on
the USB partition, so it survives a reboot. The stock `~/.ssh` path does not:
root's home is `/tmp/root`, which is memory.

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
