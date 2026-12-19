#!/bin/sh
# Kindle clock: power the device off, leaving the splash with a POWERED OFF band.
#
# The framework's own shutdown screen is skipped while x is stopped, which it is
# while the clock runs: /etc/init/shutdown_showimage bails with "x/blanket is not
# running" and draws nothing. So the last thing on the panel is whatever this
# script draws, and it stays there until the device is switched on again.
#
# touch.sh starts this with setsid and exits. Stopping the clock kills the job's
# process tree, so without a new session this script would be killed by its own
# `stop kindle_clock`.
#
# The user partition is unmounted and verified before the cut. The shutdown job
# stops the filesystems with a 30 s timeout and powers off anyway, so a cut that
# lands while the clock is writing can leave the FAT dirty; the next boot then
# cannot mount /mnt/us, the framework has no library, usbnet has no auto file,
# and the clock job's exec has nothing to run. The device sits on the boot
# splash, associated with Wi-Fi, with no sshd and no clock. That is the brick
# this script exists to avoid.

# The script and its log live on /mnt/us, which this script unmounts. A shell
# reads a script as it goes, so unmounting the filesystem the script is on would
# kill it halfway through the step that has to finish. Re-exec from /tmp, and
# log to /var/local, which is a real filesystem and survives the cut.
if [ "$POWEROFF_STAGE" != "tmp" ]; then
	cp /mnt/us/timelit/poweroff.sh /tmp/poweroff.sh 2>/dev/null || exit 1
	POWEROFF_STAGE=tmp exec /bin/sh /tmp/poweroff.sh
fi

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${SPLASH:=/mnt/us/timelit/splash.png}"

LOG=/var/local/timelit-poweroff.log
exec >> "$LOG" 2>&1
echo "--- $(date) poweroff start ---"

# Stop the clock and the reader first, so nothing draws over the notice and
# nothing holds the user partition open.
/sbin/stop kindle_clock
echo "kindle_clock: $(/sbin/initctl status kindle_clock 2>&1)"
for p in /proc/[0-9]*; do
	c=$(cat $p/cmdline 2>/dev/null | tr '\0' ' ')
	case "$c" in
	*"/mnt/us/timelit/touch.sh"*) kill -9 "${p#/proc/}" 2>/dev/null ;;
	esac
done
# A copy stuck in wait() does not take TERM, so its lock can outlive it. Clear
# both locks rather than leave the next boot to find them.
rm -f /mnt/us/timelit/clock.lock /mnt/us/timelit/clock.pid
rm -f /mnt/us/timelit/touch.lock /mnt/us/timelit/touch.pid
sleep 1

# The splash with the notice band, the same way clock.sh draws the others.
[ -f "$SPLASH" ] && eips -f -g "$SPLASH"
[ -f /mnt/us/timelit/poweroff.png ] && eips -g /mnt/us/timelit/poweroff.png

# Test hook: draw the notice and stop there, so the gesture can be exercised
# without switching the device off. Before the unmount, so a dry run leaves the
# device usable.
if [ -n "$POWEROFF_DRY" ]; then
	echo "dry run: not shutting down"
	exit 0
fi

# /mnt/us is a FUSE layer (fsp) over a vfat loop mount at /mnt/base-us. Both
# have to come down, in that order: the FUSE layer first, so fsp flushes its
# writes into the vfat, then the vfat itself. Unmounting only the top leaves the
# vfat dirty, which is the failure this whole script is about.
cd /
sync
umount /mnt/us 2>&1
umount /mnt/base-us 2>&1

i=0
while [ $i -lt 5 ]; do
	if ! grep -q " /mnt/us " /proc/mounts && ! grep -q " /mnt/base-us " /proc/mounts; then
		break
	fi
	sleep 1
	sync
	umount /mnt/us 2>&1
	umount /mnt/base-us 2>&1
	i=$((i+1))
done

if grep -q " /mnt/us " /proc/mounts || grep -q " /mnt/base-us " /proc/mounts; then
	# Last resort: detach what is still busy and flush. A lazy unmount is worse
	# than a clean one, but better than cutting the power with writes in flight.
	echo "WARNING: still mounted after $i tries; detaching lazily"
	sync
	umount -l /mnt/us 2>&1
	umount -l /mnt/base-us 2>&1
	sync
	sleep 1
	if grep -q " /mnt/us " /proc/mounts || grep -q " /mnt/base-us " /proc/mounts; then
		echo "WARNING: the user partition is still mounted; the FAT may be dirty on the next boot"
	else
		echo "detached lazily; the FAT may still be dirty on the next boot"
	fi
else
	echo "user partition unmounted cleanly after $i retries"
fi

# -P asks for a power off rather than a halt. The shutdown job stops the
# filesystems and syncs before it cuts the power, so this is the clean path.
sync
echo "shutting down"
/sbin/shutdown -P now

# shutdown blocks until the system is down. If it comes back, the clean path
# failed, so cut the power anyway rather than sit on a dead clock.
sleep 5
echo "shutdown returned; forcing poweroff"
poweroff -f
