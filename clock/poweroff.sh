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

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${SPLASH:=/mnt/us/timelit/splash.png}"

LOG=/mnt/us/timelit/poweroff.log
exec >> "$LOG" 2>&1
echo "--- $(date) poweroff start ---"

# Stop the clock and the reader first, so nothing draws over the notice.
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
# without switching the device off.
if [ -n "$POWEROFF_DRY" ]; then
	echo "dry run: not shutting down"
	exit 0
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
