# Jailbreaking the Kindle and turning on SSH

This is the only part of the project that is not reversible with a file copy.
Read it once before you start.

You need two packages, both from MobileRead's snapshot server. The links below
are direct downloads, so you do not have to hunt through forum threads:

| What | File |
|---|---|
| Jailbreak, firmware 5.0.x to 5.4.4.2 | [kindle-jailbreak-1.16.N-r19426.tar.xz](https://storage.gra.cloud.ovh.net/v1/AUTH_2ac4bfee353948ec8ea7fd1710574097/mr-public/Touch/kindle-jailbreak-1.16.N-r19426.tar.xz) |
| USBNetwork, for SSH | [kindle-usbnet-0.22.N-r19297.tar.xz](https://storage.gra.cloud.ovh.net/v1/AUTH_2ac4bfee353948ec8ea7fd1710574097/mr-public/Touch/kindle-usbnet-0.22.N-r19297.tar.xz) |

Both are `.tar.xz`. On macOS, `tar -xf file.tar.xz` in Terminal works. On
Windows, 7-Zip opens them.

## Check your model and firmware

The menu path differs by model, and on some Kindles there is no **Device Info**
entry at all:

| Model | Where to look |
|---|---|
| Kindle 4 | **Menu > Settings**, then the second page. The version is at the bottom. |
| Kindle Touch | **Settings > Device Settings**, then the menu button in the top right, then **Device Info** |
| Paperwhite | **Menu > Settings > Menu > Device Info** |
| Kindle 3 | **Menu > Settings**, then the second page |
| Anything else | The version is usually on the Settings page itself, under **Version** |

The **model number** is printed in faint grey on the back of the case, near the
bottom: D01200 is a Kindle Touch, D01100 a Kindle 4, EY21 a Paperwhite 1. The
**serial number** is on the same label.

This project was built and tested on a Paperwhite 1 running **5.4.4**, and is
being tested on a Kindle Touch.

If neither the version nor the serial is where this table says, take a photo of
the Settings screen and the back label and open an issue. That is how this table
gets better.

## 1. Jailbreak

This works on firmware **5.0.x to 5.4.4.2**. If your firmware is newer, stop and
open an issue; the method is different.

1. Unpack `kindle-jailbreak-1.16.N-r19426.tar.xz`. Inside is a folder called
   `JailBreak`.
2. Inside that, unzip `kindle-5.4-jailbreak.zip`. You get a folder called
   `kindle-5.4-jailbreak`.
3. Open that folder and copy the **files inside it** to the root of the Kindle
   drive, next to `documents`. Not the folder itself: if the files end up one
   level down, **Update Your Kindle** stays greyed out.

   The root should look like this:

   ```
   Kindle/
     documents/
     Update_jb_$(cd mnt && cd us && sh jb.sh).bin
     bridge.conf
     bridge.sh
     developer.keystore
     gandalf
     jb.sh
     json_simple-1.1.jar
   ```

   One of those names contains `$(...)`. That is deliberate, not a mistake in
   the guide.

4. Eject and unplug the Kindle.
5. On the Kindle: **Menu > Settings > Menu > Update Your Kindle**. On a Kindle
   Touch, "Menu" is the button in the top right of the screen, not a physical
   key.

The updater will not actually run. That is normal. After a few seconds the words
`**** JAILBREAK ****` appear at the bottom of the screen. That is the only
confirmation you get, and you will not see it again.

**Restart the Kindle before installing anything else** (**Menu > Settings >
Menu > Restart**). The developer key the jailbreak installs only becomes active
on the next boot. Copy a package before that restart and the updater rejects it:
the file disappears and **Update Your Kindle** stays greyed out.

If **Update Your Kindle** is greyed out, the files are in the wrong place, or
there is another `.bin` left on the root. Remove everything, restart the Kindle,
and try again.

## 2. USBNetwork, for SSH over Wi-Fi

1. Unpack `kindle-usbnet-0.22.N-r19297.tar.xz`.
2. **Delete everything the jailbreak left on the root first**: the
   `Update_jb_...bin`, `bridge.conf`, `bridge.sh`, `developer.keystore`,
   `gandalf`, `jb.sh` and `json_simple-1.1.jar`. The updater ignores everything
   if more than one `.bin` is sitting there, and **Update Your Kindle** stays
   greyed out.
3. Copy `Update_usbnet_0.22.N_install_touch_pw.bin` to the root of the Kindle
   drive. (`touch_pw` means Touch and Paperwhite. There is a separate
   `pw2_and_up` file for newer devices.) The file itself goes at the root, not
   the `USBNetwork` folder it came in.
4. Eject and unplug.
5. On the Kindle: **Menu > Settings > Menu > Update Your Kindle**. This one
   reboots when it finishes.

If it is still greyed out, restart the Kindle (**Menu > Settings > Menu >
Restart**) with the file in place, and try again. The updater daemon sometimes
misses a file that arrived while it was busy.

On macOS, check the size. macOS writes a metadata sidecar next to every file on
a FAT drive, so the root can show `._Update_usbnet_0.22.N_install_touch_pw.bin`
at 4 KB while the real 15 MB file is missing. The sidecar is not the file.
Delete the `._` files and copy again.

SSH over Wi-Fi is **off** by default. Turn it on by editing the config file on
the Kindle drive with any text editor, before you unplug:

```
/mnt/us/usbnet/etc/config
```

Set these three lines:

```
USE_WIFI="true"
USE_WIFI_SSHD_ONLY="true"
USE_OPENSSH="true"
```

Then reboot the Kindle. You do not need KUAL for any of this.

## 3. Find the Kindle on your network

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

## Optional: keys instead of a password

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

## Credits

The jailbreak is NiLuJe's, built on yifanlu's payload and yossarian17's delivery
method. USBNetwork is NiLuJe's too. Both are maintained in the
[MobileRead developer's corner](https://www.mobileread.com/forums/forumdisplay.php?f=150).
