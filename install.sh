#!/bin/sh
# Kindle literary clock installer.
#
# Run this ON the Kindle, over SSH, from the folder you copied to the drive:
#
#     sh /mnt/us/kindle-clock/install.sh
#
# It is safe to run twice. Anything it replaces is backed up first, with a
# timestamp, next to the original.

set -e

SRC=$(cd "$(dirname "$0")" && pwd)
STAMP=$(date +%Y%m%d-%H%M%S)

say()  { echo "== $*"; }
warn() { echo "!! $*" >&2; }
die()  { echo "!! $*" >&2; exit 1; }

# --- sanity ---------------------------------------------------------------
[ -d /mnt/us ] || die "no /mnt/us: this does not look like a Kindle"
{ [ -x /usr/sbin/eips ] || [ -x /sbin/eips ]; } || die "no eips: this does not look like a Kindle"
[ -d "$SRC/clock" ] || die "clock/ is missing next to install.sh"
[ -d "$SRC/images" ] || die "images/ is missing next to install.sh (see README step 2)"

say "installing from $SRC"

# --- 1. the boot hook -----------------------------------------------------
# eventHandler is dos1's tiny upstart job: at boot it runs everything in
# /mnt/us/scripts/startup. It lives on the USB partition, so the clock survives
# reboots and firmware updates without KUAL, and the rootfs is only touched
# once, here.
if [ -x /usr/local/bin/eventHandler.sh ]; then
	say "eventHandler is already installed, leaving it alone"
else
	say "installing eventHandler"
	mntroot rw >/dev/null 2>&1 || true
	cp "$SRC/clock/eventHandler.sh" /usr/local/bin/eventHandler.sh
	chmod 755 /usr/local/bin/eventHandler.sh
	# 5.4.x and older read /etc/init; 5.6 and newer read /etc/upstart.
	if [ -d /etc/upstart ]; then
		cp "$SRC/clock/event_handler.conf" /etc/upstart/event_handler.conf
	else
		cp "$SRC/clock/event_handler.conf" /etc/init/event_handler.conf
	fi
	mntroot ro >/dev/null 2>&1 || true
fi

mkdir -p /mnt/us/scripts/startup

# --- 2. the clock ---------------------------------------------------------
say "installing the clock"
mkdir -p /mnt/us/timelit/tz /mnt/us/timelit/images/metadata
for f in timelit.sh clock.sh; do
	if [ -f "/mnt/us/timelit/$f" ]; then
		cp "/mnt/us/timelit/$f" "/mnt/us/timelit/$f.bak-$STAMP"
	fi
	cp "$SRC/clock/$f" "/mnt/us/timelit/$f"
	chmod 755 "/mnt/us/timelit/$f"
done
if [ -f /mnt/us/timelit/clock.conf ]; then
	say "keeping your existing clock.conf"
else
	cp "$SRC/clock/clock.conf" /mnt/us/timelit/clock.conf
fi
chmod 644 /mnt/us/timelit/clock.conf

# --- 3. the timezone ------------------------------------------------------
# A stock Kindle's /var/local/system/tz is a fixed offset with no transitions,
# which is why daylight saving never works. Replace it with a real zone file.
say "installing the timezone file"
cp "$SRC/clock/tz/America_Denver" /mnt/us/timelit/tz/America_Denver
head -c 4 /mnt/us/timelit/tz/America_Denver | grep -q TZif \
	|| warn "the timezone file does not look like a TZif file; the clock will fall back to UTC"
mntroot rw >/dev/null 2>&1 || true
if [ -f /var/local/system/tz ] && [ ! -f /var/local/system/tz.bak-$STAMP ]; then
	cp /var/local/system/tz /var/local/system/tz.bak-$STAMP
fi
cat /mnt/us/timelit/tz/America_Denver > /var/local/system/tz
mntroot ro >/dev/null 2>&1 || true

# --- 4. the pages ---------------------------------------------------------
say "installing the pages"
cp "$SRC"/images/*.png /mnt/us/timelit/images/metadata/
COUNT=$(ls /mnt/us/timelit/images/metadata/*.png 2>/dev/null | wc -l)
say "$COUNT pages installed"

# --- 5. the startup hook --------------------------------------------------
say "installing the startup hook"
if [ -f /mnt/us/scripts/startup/clock.sh ]; then
	cp /mnt/us/scripts/startup/clock.sh /mnt/us/timelit/clock.sh.bak-$STAMP
fi
cp "$SRC/clock/clock.sh" /mnt/us/scripts/startup/clock.sh
chmod 755 /mnt/us/scripts/startup/clock.sh

say "done"
echo
echo "Next:"
echo "  1. edit /mnt/us/timelit/clock.conf for a different timezone or brightness"
echo "  2. reboot:  reboot"
echo "  3. the clock takes the screen about a minute after boot"
echo
echo "To get the Kindle menu back:  start framework; start x"
