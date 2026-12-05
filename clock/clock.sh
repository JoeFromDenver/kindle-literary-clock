#!/bin/sh
# Kindle literary clock: boot entry point.
#
# eventHandler runs every file in /mnt/us/scripts/startup in the background at
# boot. This is that file. It takes the screen away from the Kindle framework,
# then loops forever, drawing a new page every minute.
#
# It survives reboots because it lives on the USB partition, which is not
# touched by a firmware update or a reset of the system partition.

CONF=/mnt/us/timelit/clock.conf
[ -f "$CONF" ] && . "$CONF"
: "${FL_INTENSITY:=8}"
: "${FL_INTENSITY_BATTERY:=0}"
: "${START_DELAY:=0}"

PIDFILE=/mnt/us/timelit/clock.pid

# One instance only. A second copy would fight the first for the framebuffer.
if [ -f "$PIDFILE" ]; then
	old=$(cat "$PIDFILE" 2>/dev/null)
	if [ -n "$old" ] && kill -0 "$old" 2>/dev/null; then
		echo "clock already running as pid $old"
		exit 0
	fi
fi
echo $$ > "$PIDFILE"
trap 'rm -f "$PIDFILE"' EXIT INT TERM

# Give the userland a moment. On a cold boot the USB partition is not mounted
# yet when eventHandler fires.
if [ "$START_DELAY" -gt 0 ] 2>/dev/null; then
	sleep "$START_DELAY"
fi

i=0
while [ ! -f /mnt/us/timelit/timelit.sh ] && [ $i -lt 60 ]; do
	sleep 1
	i=$((i+1))
done

# Wait for the framework, then stop it and the X session under it. Otherwise
# the home screen or the boot splash draws over the clock, and a book has to be
# opened to get a blank page.
i=0
while [ $i -lt 60 ]; do
	/sbin/initctl status framework 2>/dev/null | grep -q start/running && break
	sleep 1
	i=$((i+1))
done
/sbin/initctl status framework 2>/dev/null | grep -q start/running && /sbin/stop framework >/dev/null 2>&1
/sbin/initctl status x 2>/dev/null | grep -q start/running && /sbin/stop x >/dev/null 2>&1
sleep 2

# Keep the panel awake, and clear whatever the boot left on it.
lipc-set-prop com.lab126.powerd preventScreenSaver 1 >/dev/null 2>&1
eips -c

# Frontlight follows power: lit on the charger, dark on battery. A clock that
# sits on a shelf should not burn the frontlight when it is unplugged.
light_for_power() {
	if [ "$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null)" = "1" ]; then
		echo "$FL_INTENSITY"
	else
		echo "$FL_INTENSITY_BATTERY"
	fi
}

LAST=""
while :; do
	WANT=$(light_for_power)
	if [ "$WANT" != "$LAST" ]; then
		lipc-set-prop com.lab126.powerd flIntensity "$WANT" >/dev/null 2>&1
		LAST="$WANT"
	fi
	/mnt/us/timelit/timelit.sh
	sleep 55
done
