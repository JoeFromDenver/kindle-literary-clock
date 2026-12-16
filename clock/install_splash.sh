#!/bin/sh
# Make the clock's splash the sleep, shutdown and boot screen.
#
#   install_splash.sh /mnt/us/timelit/splash.png bg_xsmall
#
# The Kindle draws its own screensaver when it sleeps, its own image on reboot
# and on critical battery, and its own splash at boot. All of them live under
# /usr/share/blanket, which is on the read-write rootfs, so the clock's splash
# can stand in for every one.
#
# Originals are copied to /mnt/us/timelit/splash-backup once, so re-running this
# never overwrites the backup with an already-replaced screen.

SPLASH=$1
PREFIX=$2

[ -f "$SPLASH" ] || { echo "no splash at $SPLASH"; exit 1; }
[ -n "$PREFIX" ] || { echo "usage: $0 splash.png bg_xsmall|bg_medium"; exit 1; }

SS=/usr/share/blanket/screensaver
SD=/usr/share/blanket/shutdown
BK=/mnt/us/timelit/splash-backup

# The rootfs is mounted read-only in normal use. Remount it for the copy and
# put it back afterwards, so a crash mid-install cannot leave it writable.
mount -o remount,rw / 2>/dev/null
trap 'mount -o remount,ro / 2>/dev/null' EXIT INT TERM

mkdir -p "$BK"

n=0

for f in "$SS"/${PREFIX}_ss*.png; do
	[ -f "$f" ] || continue
	b="$BK/$(basename "$f")"
	[ -f "$b" ] || cp "$f" "$b"
	cp "$SPLASH" "$f"
	n=$((n + 1))
done

for name in ${PREFIX}_reboot.png ${PREFIX}_critbatt.png; do
	f="$SD/$name"
	[ -f "$f" ] || continue
	b="$BK/$name"
	[ -f "$b" ] || cp "$f" "$b"
	cp "$SPLASH" "$f"
	n=$((n + 1))
done

# The boot splash is a symlink into blanket/, so replacing the target covers
# both the link and the file it points at.
BOOT=/usr/share/blanket/${PREFIX}_defaultbg.png
if [ -f "$BOOT" ]; then
	b="$BK/${PREFIX}_defaultbg.png"
	[ -f "$b" ] || cp "$BOOT" "$b"
	cp "$SPLASH" "$BOOT"
	n=$((n + 1))
fi

echo "installed $n screens from $SPLASH"
