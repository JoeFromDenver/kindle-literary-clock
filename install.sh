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

# --- 1. the clock ---------------------------------------------------------
say "installing the clock"
mkdir -p /mnt/us/timelit/tz /mnt/us/timelit/images/metadata
for f in timelit.sh clock.sh touch.py; do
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

# --- 2. the timezone ------------------------------------------------------
# A stock Kindle's /var/local/system/tz is a fixed offset with no transitions,
# which is why daylight saving never works. Replace it with a real zone file.
say "installing the timezone file"
cp "$SRC/clock/tz/America_Denver" /mnt/us/timelit/tz/America_Denver
dd if=/mnt/us/timelit/tz/America_Denver bs=1 count=4 2>/dev/null | grep -q TZif \
	|| warn "the timezone file does not look like a TZif file; the clock will fall back to UTC"
mntroot rw >/dev/null 2>&1 || true
if [ -f /var/local/system/tz ] && [ ! -f /var/local/system/tz.bak-$STAMP ]; then
	cp /var/local/system/tz /var/local/system/tz.bak-$STAMP
fi
cat /mnt/us/timelit/tz/America_Denver > /var/local/system/tz
mntroot ro >/dev/null 2>&1 || true

# --- 3. the pages ---------------------------------------------------------
say "installing the pages"
cp "$SRC"/images/*.png /mnt/us/timelit/images/metadata/
COUNT=$(ls /mnt/us/timelit/images/metadata/*.png 2>/dev/null | wc -l)
say "$COUNT pages installed"

# --- 4. the boot job ------------------------------------------------------
# An upstart job on the system partition. It starts the clock once the Kindle
# userland is up and restarts it if it dies. 5.4.x and older read /etc/init;
# 5.6 and newer read /etc/upstart. On 5.4.4 /etc/init is a symlink to
# /etc/upstart, so either path works.
say "installing the boot job"
mntroot rw >/dev/null 2>&1 || true
if [ -d /etc/upstart ]; then
	JOBDIR=/etc/upstart
else
	JOBDIR=/etc/init
fi
if [ -f "$JOBDIR/kindle_clock.conf" ]; then
	cp "$JOBDIR/kindle_clock.conf" "$JOBDIR/kindle_clock.conf.bak-$STAMP"
fi
cp "$SRC/clock/kindle_clock.conf" "$JOBDIR/kindle_clock.conf"
chmod 644 "$JOBDIR/kindle_clock.conf"
mntroot ro >/dev/null 2>&1 || true

# --- 5. optional: dos1's eventHandler -------------------------------------
# Not installed by default. If the Kindle already runs eventHandler, a copy of
# clock.sh in /mnt/us/scripts/startup gives a second autostart path that lives
# on the USB partition and survives a firmware update. The PID file in clock.sh
# keeps the two copies from fighting. See README "How it works".

# --- 6. ntp ---------------------------------------------------------------
# The clock corrects itself once a day with `ntpd -q`. That needs a config
# file, and a stock Kindle has none.
say "installing the ntp config"
mntroot rw >/dev/null 2>&1 || true
if [ -f /etc/ntp.conf ] && [ ! -f /etc/ntp.conf.bak-$STAMP ]; then
	cp /etc/ntp.conf /etc/ntp.conf.bak-$STAMP
fi
printf 'server 132.163.97.1\nserver 132.163.96.1\n' > /etc/ntp.conf
mntroot ro >/dev/null 2>&1 || true

# --- 7. nightlight --------------------------------------------------------
# The frontlight is off between 22:00 and 06:00 by default, so the clock does
# not glow in a dark room. Ask once, if there is a terminal to ask on.
if [ -t 0 ]; then
	echo
	printf "Leave the frontlight on overnight (nightlight mode)? [y/N] "
	read answer
	case "$answer" in
		y|Y|yes|YES) nl=1 ;;
		*) nl=0 ;;
	esac
	if grep -q '^NIGHTLIGHT=' /mnt/us/timelit/clock.conf 2>/dev/null; then
		sed "s/^NIGHTLIGHT=.*/NIGHTLIGHT=$nl/" /mnt/us/timelit/clock.conf > /mnt/us/timelit/clock.conf.tmp \
			&& mv /mnt/us/timelit/clock.conf.tmp /mnt/us/timelit/clock.conf
	else
		echo "NIGHTLIGHT=$nl" >> /mnt/us/timelit/clock.conf
	fi
	say "nightlight mode: $nl"
fi

say "done"
echo
echo "Next:"
echo "  1. edit /mnt/us/timelit/clock.conf for a different timezone or brightness"
echo "  2. reboot:  reboot"
echo "  3. the clock takes the screen about a minute after boot"
echo
echo "To get the Kindle menu back:  start framework; start x"
